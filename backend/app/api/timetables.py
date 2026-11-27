from datetime import date, timedelta
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_roles
from app.core.config import get_settings
from app.core.database import get_db
from app.models.audit import AuditLog
from app.models.network import Station
from app.models.timetable import ScheduleStop, TimetableVersion, Train, TrainSchedule
from app.models.user import User
from app.schemas.timetable import (
    AuditLogOut,
    BulkImportResult,
    ScheduleStopOut,
    TimetableVersionCreate,
    TimetableVersionOut,
    TimetableVersionStatusChange,
    TimetableVersionUpdate,
    TrainScheduleOut,
    TrainScheduleUpsert,
    ValidationReport,
    VersionCompareReport,
)
from app.services.audit import record_audit
from app.services.compare import compare_versions
from app.services.export_import import bulk_import_schedules, export_version_to_csv, export_version_to_pdf
from app.services.time_math import DAY_NAMES, active_day_indices, to_journey_minutes
from app.services.validation import validate_timetable_version

router = APIRouter(tags=["Timetable Versions, Schedules & Analysis"])

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "sample_data"


def _serialize_schedule(sched: TrainSchedule, stations: dict[int, Station]) -> TrainScheduleOut:
    ordered_stops = sorted(sched.stops, key=lambda s: s.stop_sequence)
    stop_outs: list[ScheduleStopOut] = []
    prev_dep_abs: int | None = None

    for stop in ordered_stops:
        stn = stations.get(stop.station_id)
        arr_abs = to_journey_minutes(stop.arrival_time, stop.arrival_day_offset)
        dep_abs = to_journey_minutes(stop.departure_time, stop.departure_day_offset)

        halt_min = (dep_abs - arr_abs) if (arr_abs is not None and dep_abs is not None) else None
        sec_run = (arr_abs - prev_dep_abs) if (prev_dep_abs is not None and arr_abs is not None) else None
        prev_dep_abs = dep_abs

        stop_outs.append(
            ScheduleStopOut(
                id=stop.id,
                stop_sequence=stop.stop_sequence,
                station_id=stop.station_id,
                section_id=stop.section_id,
                arrival_time=stop.arrival_time,
                arrival_day_offset=stop.arrival_day_offset,
                departure_time=stop.departure_time,
                departure_day_offset=stop.departure_day_offset,
                platform_number=stop.platform_number,
                min_halt_minutes=stop.min_halt_minutes,
                is_technical_halt=stop.is_technical_halt,
                distance_km=stop.distance_km,
                remarks=stop.remarks,
                station_code=stn.code if stn else None,
                station_name=stn.name if stn else None,
                halt_minutes=halt_min,
                section_run_minutes=sec_run,
            )
        )

    return TrainScheduleOut(
        id=sched.id,
        version_id=sched.version_id,
        train_id=sched.train_id,
        train_number=sched.train.train_number,
        train_name=sched.train.name,
        service_type=sched.train.service_type,
        running_days_mask=sched.running_days_mask,
        is_active=sched.is_active,
        notes=sched.notes,
        created_at=sched.created_at,
        updated_at=sched.updated_at,
        stops=stop_outs,
    )


def _get_version_or_404(db: Session, version_id: int) -> TimetableVersion:
    ver = db.query(TimetableVersion).filter(TimetableVersion.id == version_id).first()
    if not ver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timetable version not found.")
    return ver


@router.get("/versions", response_model=list[TimetableVersionOut])
def list_versions(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TimetableVersionOut]:
    versions = db.query(TimetableVersion).order_by(TimetableVersion.created_at.desc()).all()
    return [TimetableVersionOut.model_validate(v) for v in versions]


@router.post("/versions", response_model=TimetableVersionOut, status_code=status.HTTP_201_CREATED)
def create_version(
    payload: TimetableVersionCreate,
    user: User = Depends(require_roles("admin", "planner")),
    db: Session = Depends(get_db),
) -> TimetableVersionOut:
    code_upper = payload.version_code.upper()
    if db.query(TimetableVersion).filter(TimetableVersion.version_code == code_upper).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Version code '{code_upper}' already exists.")

    base_ver: TimetableVersion | None = None
    if payload.clone_from_version_id is not None:
        base_ver = _get_version_or_404(db, payload.clone_from_version_id)

    ver = TimetableVersion(
        version_code=code_upper,
        title=payload.title,
        description=payload.description,
        status="draft",
        base_version_id=base_ver.id if base_ver else None,
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
        created_by_id=user.id,
    )
    db.add(ver)
    db.flush()

    if base_ver is not None:
        base_schedules = (
            db.query(TrainSchedule)
            .options(joinedload(TrainSchedule.stops))
            .filter(TrainSchedule.version_id == base_ver.id)
            .all()
        )
        for bs in base_schedules:
            cloned_sched = TrainSchedule(
                version_id=ver.id,
                train_id=bs.train_id,
                running_days_mask=bs.running_days_mask,
                is_active=bs.is_active,
                notes=bs.notes,
            )
            db.add(cloned_sched)
            db.flush()
            for stop in bs.stops:
                db.add(
                    ScheduleStop(
                        train_schedule_id=cloned_sched.id,
                        stop_sequence=stop.stop_sequence,
                        station_id=stop.station_id,
                        section_id=stop.section_id,
                        arrival_time=stop.arrival_time,
                        arrival_day_offset=stop.arrival_day_offset,
                        departure_time=stop.departure_time,
                        departure_day_offset=stop.departure_day_offset,
                        platform_number=stop.platform_number,
                        min_halt_minutes=stop.min_halt_minutes,
                        is_technical_halt=stop.is_technical_halt,
                        distance_km=stop.distance_km,
                        remarks=stop.remarks,
                    )
                )

    record_audit(
        db,
        actor=user,
        action="clone" if base_ver else "create",
        entity_type="timetable_version",
        entity_id=str(ver.id),
        version_id=ver.id,
        summary=(
            f"Cloned timetable version {ver.version_code} from {base_ver.version_code}"
            if base_ver
            else f"Created draft timetable version {ver.version_code}"
        ),
    )
    db.commit()
    db.refresh(ver)
    return TimetableVersionOut.model_validate(ver)


@router.get("/versions/compare", response_model=VersionCompareReport)
def compare_timetable_versions(
    base_id: int = Query(..., gt=0),
    target_id: int = Query(..., gt=0),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VersionCompareReport:
    base_ver = _get_version_or_404(db, base_id)
    target_ver = _get_version_or_404(db, target_id)
    return compare_versions(db, base_ver, target_ver)


@router.get("/versions/{version_id}", response_model=TimetableVersionOut)
def get_version(
    version_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TimetableVersionOut:
    return TimetableVersionOut.model_validate(_get_version_or_404(db, version_id))


@router.patch("/versions/{version_id}", response_model=TimetableVersionOut)
def update_version(
    version_id: int,
    payload: TimetableVersionUpdate,
    user: User = Depends(require_roles("admin", "planner")),
    db: Session = Depends(get_db),
) -> TimetableVersionOut:
    ver = _get_version_or_404(db, version_id)
    if ver.status not in {"draft", "in_review"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only draft or in_review versions can be edited. Clone to a new draft instead.",
        )

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(ver, field, value)

    record_audit(
        db,
        actor=user,
        action="update",
        entity_type="timetable_version",
        entity_id=str(ver.id),
        version_id=ver.id,
        summary=f"Updated metadata for {ver.version_code}",
    )
    db.commit()
    db.refresh(ver)
    return TimetableVersionOut.model_validate(ver)


@router.post("/versions/{version_id}/status", response_model=TimetableVersionOut)
def change_version_status(
    version_id: int,
    payload: TimetableVersionStatusChange,
    user: User = Depends(require_roles("admin", "planner", "reviewer")),
    db: Session = Depends(get_db),
) -> TimetableVersionOut:
    ver = _get_version_or_404(db, version_id)
    old_status = ver.status
    new_status = payload.status

    if old_status == new_status:
        return TimetableVersionOut.model_validate(ver)

    if new_status == "in_review":
        if user.role not in {"admin", "planner"}:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admin or planner can submit for review.")
        if old_status != "draft":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only draft versions can be submitted for review.")
    elif new_status in {"published", "draft"} and old_status == "in_review":
        if user.role not in {"admin", "reviewer"}:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admin or reviewer can approve or return a version in review.")
        ver.reviewed_by_id = user.id
    elif new_status == "archived":
        if user.role != "admin":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admin can archive versions.")
    elif new_status == "published" and old_status == "draft":
        if user.role != "admin":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admin can publish directly from draft.")
        ver.reviewed_by_id = user.id
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Transition '{old_status}' -> '{new_status}' is not allowed.",
        )

    ver.status = new_status
    if payload.review_notes is not None:
        ver.review_notes = payload.review_notes

    record_audit(
        db,
        actor=user,
        action="status_change",
        entity_type="timetable_version",
        entity_id=str(ver.id),
        version_id=ver.id,
        summary=f"Changed {ver.version_code} status from '{old_status}' to '{new_status}'",
        diff={"from": old_status, "to": new_status, "review_notes": payload.review_notes},
    )
    db.commit()
    db.refresh(ver)
    return TimetableVersionOut.model_validate(ver)


@router.delete("/versions/{version_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_version(
    version_id: int,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> None:
    ver = _get_version_or_404(db, version_id)
    if ver.status == "published":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Published versions cannot be deleted; archive instead.")
    db.delete(ver)
    record_audit(
        db,
        actor=user,
        action="delete",
        entity_type="timetable_version",
        entity_id=str(version_id),
        summary=f"Deleted timetable version {ver.version_code}",
    )
    db.commit()


@router.get("/versions/{version_id}/schedules", response_model=list[TrainScheduleOut])
def list_version_schedules(
    version_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TrainScheduleOut]:
    _get_version_or_404(db, version_id)
    stations = {s.id: s for s in db.query(Station).all()}
    schedules = (
        db.query(TrainSchedule)
        .options(joinedload(TrainSchedule.train), joinedload(TrainSchedule.stops))
        .filter(TrainSchedule.version_id == version_id)
        .all()
    )
    schedules.sort(key=lambda s: s.train.train_number)
    return [_serialize_schedule(sc, stations) for sc in schedules]


@router.put("/versions/{version_id}/schedules", response_model=TrainScheduleOut)
def upsert_train_schedule(
    version_id: int,
    payload: TrainScheduleUpsert,
    user: User = Depends(require_roles("admin", "planner")),
    db: Session = Depends(get_db),
) -> TrainScheduleOut:
    ver = _get_version_or_404(db, version_id)
    if ver.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Schedules can only be modified in 'draft' versions.",
        )

    train = db.query(Train).filter(Train.id == payload.train_id).first()
    if not train:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Train not found.")

    stations = {s.id: s for s in db.query(Station).all()}
    seen_sequences = set()
    for st in payload.stops:
        if st.station_id not in stations:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Station ID {st.station_id} not found.")
        if st.stop_sequence in seen_sequences:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Duplicate stop_sequence {st.stop_sequence}.")
        seen_sequences.add(st.stop_sequence)

    existing = (
        db.query(TrainSchedule)
        .options(joinedload(TrainSchedule.stops))
        .filter(TrainSchedule.version_id == ver.id, TrainSchedule.train_id == train.id)
        .first()
    )

    if existing:
        action = "update"
        existing.running_days_mask = payload.running_days_mask
        existing.is_active = payload.is_active
        existing.notes = payload.notes
        existing.stops.clear()
        db.flush()
        sched = existing
    else:
        action = "create"
        sched = TrainSchedule(
            version_id=ver.id,
            train_id=train.id,
            running_days_mask=payload.running_days_mask,
            is_active=payload.is_active,
            notes=payload.notes,
        )
        db.add(sched)
        db.flush()

    for st in sorted(payload.stops, key=lambda x: x.stop_sequence):
        db.add(ScheduleStop(train_schedule_id=sched.id, **st.model_dump()))

    record_audit(
        db,
        actor=user,
        action=action,
        entity_type="train_schedule",
        entity_id=str(sched.id),
        version_id=ver.id,
        summary=f"{action.capitalize()}d schedule for Train {train.train_number} in {ver.version_code} ({len(payload.stops)} stops)",
    )
    db.commit()

    refreshed = (
        db.query(TrainSchedule)
        .options(joinedload(TrainSchedule.train), joinedload(TrainSchedule.stops))
        .filter(TrainSchedule.id == sched.id)
        .first()
    )
    return _serialize_schedule(refreshed, stations)


@router.delete("/versions/{version_id}/schedules/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_train_schedule(
    version_id: int,
    schedule_id: int,
    user: User = Depends(require_roles("admin", "planner")),
    db: Session = Depends(get_db),
) -> None:
    ver = _get_version_or_404(db, version_id)
    if ver.status != "draft":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Schedules can only be removed from 'draft' versions.")

    sched = (
        db.query(TrainSchedule)
        .options(joinedload(TrainSchedule.train))
        .filter(TrainSchedule.id == schedule_id, TrainSchedule.version_id == version_id)
        .first()
    )
    if not sched:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found.")

    tno = sched.train.train_number
    db.delete(sched)
    record_audit(
        db,
        actor=user,
        action="delete",
        entity_type="train_schedule",
        entity_id=str(schedule_id),
        version_id=version_id,
        summary=f"Removed Train {tno} from {ver.version_code}",
    )
    db.commit()


@router.get("/versions/{version_id}/station-board/{station_id}")
def get_station_board(
    version_id: int,
    station_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ver = _get_version_or_404(db, version_id)
    station = db.query(Station).filter(Station.id == station_id).first()
    if not station:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Station not found.")

    schedules = (
        db.query(TrainSchedule)
        .options(joinedload(TrainSchedule.train), joinedload(TrainSchedule.stops))
        .filter(TrainSchedule.version_id == version_id, TrainSchedule.is_active.is_(True))
        .all()
    )

    entries: list[dict[str, Any]] = []
    for sched in schedules:
        ordered = sorted(sched.stops, key=lambda s: s.stop_sequence)
        origin_code = ordered[0].station_id if ordered else None
        dest_code = ordered[-1].station_id if ordered else None
        for idx, stop in enumerate(ordered):
            if stop.station_id != station_id:
                continue
            arr_abs = to_journey_minutes(stop.arrival_time, stop.arrival_day_offset)
            dep_abs = to_journey_minutes(stop.departure_time, stop.departure_day_offset)
            halt = (dep_abs - arr_abs) if (arr_abs is not None and dep_abs is not None) else None
            sort_time = stop.arrival_time or stop.departure_time or "99:99"
            entries.append(
                {
                    "train_schedule_id": sched.id,
                    "train_number": sched.train.train_number,
                    "train_name": sched.train.name,
                    "service_type": sched.train.service_type,
                    "running_days_mask": sched.running_days_mask,
                    "stop_sequence": stop.stop_sequence,
                    "role_at_station": "origin" if idx == 0 else ("destination" if idx == len(ordered) - 1 else "halt"),
                    "arrival_time": stop.arrival_time,
                    "arrival_day_offset": stop.arrival_day_offset,
                    "departure_time": stop.departure_time,
                    "departure_day_offset": stop.departure_day_offset,
                    "halt_minutes": halt,
                    "platform_number": stop.platform_number,
                    "is_technical_halt": stop.is_technical_halt,
                    "remarks": stop.remarks,
                    "_sort_key": sort_time,
                    "origin_station_id": origin_code,
                    "destination_station_id": dest_code,
                }
            )

    entries.sort(key=lambda e: (e["_sort_key"], e["train_number"]))
    for e in entries:
        e.pop("_sort_key", None)

    return {
        "version_id": ver.id,
        "version_code": ver.version_code,
        "station": {"id": station.id, "code": station.code, "name": station.name, "platform_count": station.platform_count},
        "disclaimer": get_settings().PLANNING_DISCLAIMER,
        "entries": entries,
    }


@router.get("/versions/{version_id}/calendar")
def get_version_calendar(
    version_id: int,
    start_date: date | None = Query(default=None),
    days: int = Query(default=7, ge=1, le=31),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ver = _get_version_or_404(db, version_id)
    anchor = start_date or ver.effective_from or date.today()

    stations = {s.id: s for s in db.query(Station).all()}
    schedules = (
        db.query(TrainSchedule)
        .options(joinedload(TrainSchedule.train), joinedload(TrainSchedule.stops))
        .filter(TrainSchedule.version_id == version_id, TrainSchedule.is_active.is_(True))
        .all()
    )
    schedules.sort(key=lambda s: s.train.train_number)

    weekday_matrix: dict[str, list[dict[str, Any]]] = {d: [] for d in DAY_NAMES}
    for sched in schedules:
        stops = sorted(sched.stops, key=lambda s: s.stop_sequence)
        if not stops:
            continue
        origin = stations.get(stops[0].station_id)
        dest = stations.get(stops[-1].station_id)
        summary = {
            "train_schedule_id": sched.id,
            "train_number": sched.train.train_number,
            "train_name": sched.train.name,
            "service_type": sched.train.service_type,
            "origin_code": origin.code if origin else "?",
            "destination_code": dest.code if dest else "?",
            "origin_departure": stops[0].departure_time,
            "dest_arrival": stops[-1].arrival_time,
            "dest_day_offset": stops[-1].arrival_day_offset,
        }
        for day_idx in active_day_indices(sched.running_days_mask):
            weekday_matrix[DAY_NAMES[day_idx]].append(summary)

    calendar_days: list[dict[str, Any]] = []
    for offset in range(days):
        cur = anchor + timedelta(days=offset)
        wd_idx = cur.weekday()  # 0=Mon .. 6=Sun
        calendar_days.append(
            {
                "date": cur.isoformat(),
                "weekday": DAY_NAMES[wd_idx],
                "trains": weekday_matrix[DAY_NAMES[wd_idx]],
            }
        )

    return {
        "version_id": ver.id,
        "version_code": ver.version_code,
        "disclaimer": get_settings().PLANNING_DISCLAIMER,
        "weekday_matrix": weekday_matrix,
        "calendar_days": calendar_days,
    }


@router.get("/versions/{version_id}/validate", response_model=ValidationReport)
def validate_version(
    version_id: int,
    platform_buffer_minutes: int | None = Query(default=None, ge=0, le=60),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ValidationReport:
    ver = _get_version_or_404(db, version_id)
    return validate_timetable_version(db, ver, platform_buffer_minutes=platform_buffer_minutes)


@router.get("/versions/{version_id}/export/csv")
def export_csv(
    version_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    ver = _get_version_or_404(db, version_id)
    csv_text = export_version_to_csv(db, ver)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{ver.version_code}_timetable.csv"'},
    )


@router.get("/versions/{version_id}/export/pdf")
def export_pdf(
    version_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    ver = _get_version_or_404(db, version_id)
    pdf_bytes = export_version_to_pdf(db, ver)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{ver.version_code}_study_report.pdf"'},
    )


@router.post("/versions/{version_id}/import", response_model=BulkImportResult)
async def import_schedules(
    version_id: int,
    fmt: str = Form(..., pattern="^(csv|json)$"),
    dry_run: bool = Form(True),
    file: UploadFile = File(...),
    user: User = Depends(require_roles("admin", "planner")),
    db: Session = Depends(get_db),
) -> BulkImportResult:
    ver = _get_version_or_404(db, version_id)
    if ver.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bulk import is only allowed into 'draft' timetable versions.",
        )

    raw_bytes = await file.read()
    try:
        raw_text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must be UTF-8 encoded.",
        ) from err

    return bulk_import_schedules(db, ver, raw_text, fmt=fmt, dry_run=dry_run, actor=user)


@router.get("/sample-templates/{fmt}")
def download_sample_template(fmt: str) -> Response:
    template_map = {
        "csv": ("sample_timetable_import.csv", "text/csv"),
        "json": ("sample_timetable_import.json", "application/json"),
        "stations_csv": ("sample_stations_import.csv", "text/csv"),
        "trains_csv": ("sample_trains_import.csv", "text/csv"),
    }
    if fmt in template_map:
        fname, media = template_map[fmt]
        content = (SAMPLE_DIR / fname).read_text(encoding="utf-8")
        return Response(
            content=content,
            media_type=media,
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Supported templates: csv, json, stations_csv, trains_csv",
    )


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    version_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=100, ge=1, le=500),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AuditLogOut]:
    query = db.query(AuditLog)
    if version_id is not None:
        query = query.filter(AuditLog.version_id == version_id)
    logs = query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).all()
    return [AuditLogOut.model_validate(entry) for entry in logs]
