
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.network import Section, Station
from app.models.timetable import Train
from app.models.user import User
from app.schemas.network import (
    MasterBulkImportResult,
    SectionCreate,
    SectionOut,
    SectionUpdate,
    StationCreate,
    StationOut,
    StationUpdate,
)
from app.schemas.timetable import TrainCreate, TrainOut, TrainUpdate
from app.services.audit import record_audit
from app.services.master_import import bulk_import_stations, bulk_import_trains

router = APIRouter(tags=["Network & Rolling Stock Study Master"])


@router.get("/stations", response_model=list[StationOut])
def list_stations(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[StationOut]:
    return [StationOut.model_validate(s) for s in db.query(Station).order_by(Station.km_from_origin, Station.code).all()]


@router.post("/stations", response_model=StationOut, status_code=status.HTTP_201_CREATED)
def create_station(
    payload: StationCreate,
    user: User = Depends(require_roles("admin", "planner")),
    db: Session = Depends(get_db),
) -> StationOut:
    code_upper = payload.code.upper()
    if db.query(Station).filter(Station.code == code_upper).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Station code '{code_upper}' already exists.")

    station = Station(**payload.model_dump(exclude={"code"}), code=code_upper)
    db.add(station)
    db.flush()
    record_audit(
        db,
        actor=user,
        action="create",
        entity_type="station",
        entity_id=str(station.id),
        summary=f"Created station {station.code} ({station.name})",
    )
    db.commit()
    db.refresh(station)
    return StationOut.model_validate(station)


@router.patch("/stations/{station_id}", response_model=StationOut)
def update_station(
    station_id: int,
    payload: StationUpdate,
    user: User = Depends(require_roles("admin", "planner")),
    db: Session = Depends(get_db),
) -> StationOut:
    station = db.query(Station).filter(Station.id == station_id).first()
    if not station:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Station not found.")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(station, field, value)

    record_audit(
        db,
        actor=user,
        action="update",
        entity_type="station",
        entity_id=str(station.id),
        summary=f"Updated station {station.code}",
    )
    db.commit()
    db.refresh(station)
    return StationOut.model_validate(station)


@router.delete("/stations/{station_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_station(
    station_id: int,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> None:
    station = db.query(Station).filter(Station.id == station_id).first()
    if not station:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Station not found.")
    try:
        db.delete(station)
        record_audit(
            db,
            actor=user,
            action="delete",
            entity_type="station",
            entity_id=str(station_id),
            summary=f"Deleted station {station.code}",
        )
        db.commit()
    except IntegrityError as err:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Station cannot be deleted because it is referenced by sections or schedules.",
        ) from err


@router.get("/sections", response_model=list[SectionOut])
def list_sections(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SectionOut]:
    sections = (
        db.query(Section)
        .options(joinedload(Section.from_station), joinedload(Section.to_station))
        .order_by(Section.code)
        .all()
    )
    return [SectionOut.model_validate(s) for s in sections]


@router.post("/sections", response_model=SectionOut, status_code=status.HTTP_201_CREATED)
def create_section(
    payload: SectionCreate,
    user: User = Depends(require_roles("admin", "planner")),
    db: Session = Depends(get_db),
) -> SectionOut:
    code_upper = payload.code.upper()
    if db.query(Section).filter(Section.code == code_upper).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Section code '{code_upper}' already exists.")

    from_stn = db.query(Station).filter(Station.id == payload.from_station_id).first()
    to_stn = db.query(Station).filter(Station.id == payload.to_station_id).first()
    if not from_stn or not to_stn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Endpoint station not found.")

    section = Section(**payload.model_dump(exclude={"code"}), code=code_upper)
    db.add(section)
    db.flush()
    record_audit(
        db,
        actor=user,
        action="create",
        entity_type="section",
        entity_id=str(section.id),
        summary=f"Created section {section.code} ({from_stn.code} -> {to_stn.code})",
    )
    db.commit()
    db.refresh(section)
    return SectionOut.model_validate(section)


@router.patch("/sections/{section_id}", response_model=SectionOut)
def update_section(
    section_id: int,
    payload: SectionUpdate,
    user: User = Depends(require_roles("admin", "planner")),
    db: Session = Depends(get_db),
) -> SectionOut:
    section = (
        db.query(Section)
        .options(joinedload(Section.from_station), joinedload(Section.to_station))
        .filter(Section.id == section_id)
        .first()
    )
    if not section:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Section not found.")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(section, field, value)

    record_audit(
        db,
        actor=user,
        action="update",
        entity_type="section",
        entity_id=str(section.id),
        summary=f"Updated section {section.code}",
    )
    db.commit()
    db.refresh(section)
    return SectionOut.model_validate(section)


@router.delete("/sections/{section_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_section(
    section_id: int,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> None:
    section = db.query(Section).filter(Section.id == section_id).first()
    if not section:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Section not found.")
    db.delete(section)
    record_audit(
        db,
        actor=user,
        action="delete",
        entity_type="section",
        entity_id=str(section_id),
        summary=f"Deleted section {section.code}",
    )
    db.commit()


@router.get("/trains", response_model=list[TrainOut])
def list_trains(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TrainOut]:
    return [TrainOut.model_validate(t) for t in db.query(Train).order_by(Train.train_number).all()]


@router.post("/trains", response_model=TrainOut, status_code=status.HTTP_201_CREATED)
def create_train(
    payload: TrainCreate,
    user: User = Depends(require_roles("admin", "planner")),
    db: Session = Depends(get_db),
) -> TrainOut:
    tno = payload.train_number.upper()
    if db.query(Train).filter(Train.train_number == tno).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Train '{tno}' already exists.")

    train = Train(**payload.model_dump(exclude={"train_number"}), train_number=tno)
    db.add(train)
    db.flush()
    record_audit(
        db,
        actor=user,
        action="create",
        entity_type="train",
        entity_id=str(train.id),
        summary=f"Created study train {train.train_number} ({train.name})",
    )
    db.commit()
    db.refresh(train)
    return TrainOut.model_validate(train)


@router.patch("/trains/{train_id}", response_model=TrainOut)
def update_train(
    train_id: int,
    payload: TrainUpdate,
    user: User = Depends(require_roles("admin", "planner")),
    db: Session = Depends(get_db),
) -> TrainOut:
    train = db.query(Train).filter(Train.id == train_id).first()
    if not train:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Train not found.")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(train, field, value)

    record_audit(
        db,
        actor=user,
        action="update",
        entity_type="train",
        entity_id=str(train.id),
        summary=f"Updated study train {train.train_number}",
    )
    db.commit()
    db.refresh(train)
    return TrainOut.model_validate(train)


@router.delete("/trains/{train_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_train(
    train_id: int,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> None:
    train = db.query(Train).filter(Train.id == train_id).first()
    if not train:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Train not found.")
    try:
        db.delete(train)
        record_audit(
            db,
            actor=user,
            action="delete",
            entity_type="train",
            entity_id=str(train_id),
            summary=f"Deleted study train {train.train_number}",
        )
        db.commit()
    except IntegrityError as err:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Train cannot be deleted because it is used in existing timetable schedules.",
        ) from err


@router.post("/stations/import", response_model=MasterBulkImportResult)
async def import_stations_master(
    fmt: str = Form(..., pattern="^(csv|json)$"),
    dry_run: bool = Form(True),
    provenance: str = Form("USER_IMPORTED_DATASET"),
    file: UploadFile = File(...),
    user: User = Depends(require_roles("admin", "planner")),
    db: Session = Depends(get_db),
) -> MasterBulkImportResult:
    raw_bytes = await file.read()
    try:
        raw_text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must be UTF-8 encoded.",
        ) from err
    return bulk_import_stations(
        db,
        raw_text,
        fmt=fmt,
        dry_run=dry_run,
        default_provenance=provenance.strip() or "USER_IMPORTED_DATASET",
        actor=user,
    )


@router.post("/trains/import", response_model=MasterBulkImportResult)
async def import_trains_master(
    fmt: str = Form(..., pattern="^(csv|json)$"),
    dry_run: bool = Form(True),
    provenance: str = Form("USER_IMPORTED_DATASET"),
    file: UploadFile = File(...),
    user: User = Depends(require_roles("admin", "planner")),
    db: Session = Depends(get_db),
) -> MasterBulkImportResult:
    raw_bytes = await file.read()
    try:
        raw_text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must be UTF-8 encoded.",
        ) from err
    return bulk_import_trains(
        db,
        raw_text,
        fmt=fmt,
        dry_run=dry_run,
        default_provenance=provenance.strip() or "USER_IMPORTED_DATASET",
        actor=user,
    )
