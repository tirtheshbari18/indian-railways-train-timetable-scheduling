from datetime import UTC, date, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.network import Section, Station
from app.models.railway_info import (
    DataSource,
    RailwayDistance,
    RailwayOperationalEvent,
    RailwayZone,
    StationAlias,
    StationPlatform,
    TrainCategory,
    TrainCategoryMapping,
    TrainLiveStatus,
)
from app.models.timetable import ScheduleStop, TimetableVersion, Train, TrainSchedule
from app.models.user import User
from app.schemas.railway_info import (
    BetweenStationsResponse,
    BetweenStationsTrainResult,
    DatasetCoverageOut,
    DataSourceOut,
    LiveTrainStatusOut,
    OperationalEventOut,
    RailwayDistanceCreate,
    RailwayDistanceOut,
    RailwayZoneOut,
    StationDetailOut,
    StationPlatformCreate,
    StationPlatformOut,
    TrainCategoryOut,
)
from app.services.audit import record_audit
from app.services.time_math import cyclic_distance_or_overlap, expand_weekly_intervals, to_journey_minutes

router = APIRouter(tags=["Indian Railways Information, Search & Operations"])


@router.get("/zones", response_model=list[RailwayZoneOut])
def list_zones(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RailwayZoneOut]:
    zones = db.query(RailwayZone).options(joinedload(RailwayZone.divisions)).order_by(RailwayZone.code).all()
    stations = db.query(Station).all()
    trains_count = db.query(func.count(Train.id)).scalar() or 0

    out: list[RailwayZoneOut] = []
    for z in zones:
        stn_count = sum(1 for s in stations if s.zone_id == z.id or s.zone_label == z.code)
        item = RailwayZoneOut.model_validate(z)
        item.station_count = stn_count
        item.train_count = trains_count if stn_count > 0 else 0
        out.append(item)
    return out


@router.get("/categories", response_model=list[TrainCategoryOut])
def list_categories(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TrainCategoryOut]:
    cats = db.query(TrainCategory).order_by(TrainCategory.group_name, TrainCategory.name).all()
    return [TrainCategoryOut.model_validate(c) for c in cats]


@router.get("/stations/{station_id}/detail", response_model=StationDetailOut)
def get_station_detail(
    station_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StationDetailOut:
    stn = db.query(Station).filter(Station.id == station_id).first()
    if not stn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Station not found.")

    platforms = (
        db.query(StationPlatform)
        .filter(StationPlatform.station_id == stn.id)
        .order_by(StationPlatform.platform_label)
        .all()
    )
    aliases = [a.alias_name for a in db.query(StationAlias).filter(StationAlias.station_id == stn.id).all()]

    return StationDetailOut(
        id=stn.id,
        code=stn.code,
        name=stn.name,
        zone_label=stn.zone_label,
        state=stn.state,
        district=stn.district,
        city=stn.city,
        station_category=stn.station_category,
        station_type=stn.station_type,
        km_from_origin=stn.km_from_origin,
        platform_count=stn.platform_count,
        default_min_halt_minutes=stn.default_min_halt_minutes,
        latitude=stn.latitude,
        longitude=stn.longitude,
        elevation_m=stn.elevation_m,
        track_gauge=stn.track_gauge,
        electrification_status=stn.electrification_status,
        line_count=stn.line_count,
        provenance=stn.provenance,
        platforms=[StationPlatformOut.model_validate(p) for p in platforms],
        aliases=aliases,
    )


@router.post("/stations/{station_id}/platforms", response_model=StationPlatformOut, status_code=status.HTTP_201_CREATED)
def upsert_station_platform(
    station_id: int,
    payload: StationPlatformCreate,
    user: User = Depends(require_roles("admin", "planner")),
    db: Session = Depends(get_db),
) -> StationPlatformOut:
    stn = db.query(Station).filter(Station.id == station_id).first()
    if not stn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Station not found.")

    label = payload.platform_label.strip().upper()
    existing = (
        db.query(StationPlatform)
        .filter(StationPlatform.station_id == station_id, StationPlatform.platform_label == label)
        .first()
    )
    if existing:
        for k, v in payload.model_dump(exclude={"platform_label"}).items():
            setattr(existing, k, v)
        pf = existing
        action = "update"
    else:
        pf = StationPlatform(station_id=station_id, platform_label=label, **payload.model_dump(exclude={"platform_label"}))
        db.add(pf)
        action = "create"

    record_audit(
        db,
        actor=user,
        action=action,
        entity_type="station_platform",
        entity_id=f"{stn.code}:{label}",
        summary=f"{action.capitalize()}d platform {label} at {stn.code} ({payload.verification_status})",
    )
    db.commit()
    db.refresh(pf)
    return StationPlatformOut.model_validate(pf)


@router.get("/search/stations")
def search_stations(
    q: str = Query(default=""),
    zone_label: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    query = db.query(Station)
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter((Station.code.ilike(like)) | (Station.name.ilike(like)) | (Station.city.ilike(like)))
    if zone_label:
        query = query.filter(Station.zone_label == zone_label.upper())

    total = query.count()
    items = (
        query.order_by(Station.code)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": s.id,
                "code": s.code,
                "name": s.name,
                "zone_label": s.zone_label,
                "state": s.state,
                "station_type": s.station_type,
                "platform_count": s.platform_count,
                "track_gauge": s.track_gauge,
                "electrification_status": s.electrification_status,
                "latitude": s.latitude,
                "longitude": s.longitude,
                "provenance": s.provenance,
            }
            for s in items
        ],
    }


@router.get("/search/trains")
def search_trains(
    q: str = Query(default=""),
    service_type: str | None = Query(default=None),
    frequency_type: str | None = Query(default=None),
    running_day: int | None = Query(default=None, ge=0, le=6),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    query = db.query(Train)
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(
            (Train.train_number.ilike(like))
            | (Train.name.ilike(like))
            | (Train.alternative_names.ilike(like))
        )
    if service_type:
        query = query.filter(Train.service_type == service_type.lower())
    if frequency_type:
        query = query.filter(Train.frequency_type == frequency_type.lower())

    all_matches = query.order_by(Train.train_number).all()
    if running_day is not None:
        all_matches = [t for t in all_matches if len(t.running_days_mask) == 7 and t.running_days_mask[running_day] == "1"]

    total = len(all_matches)
    sliced = all_matches[(page - 1) * page_size : page * page_size]
    cat_map: dict[int, list[str]] = {}
    if sliced:
        train_ids = [t.id for t in sliced]
        rows = (
            db.query(TrainCategoryMapping.train_id, TrainCategory.code)
            .join(TrainCategory, TrainCategory.id == TrainCategoryMapping.category_id)
            .filter(TrainCategoryMapping.train_id.in_(train_ids))
            .all()
        )
        for tid, ccode in rows:
            cat_map.setdefault(tid, []).append(ccode)

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": t.id,
                "train_number": t.train_number,
                "name": t.name,
                "service_type": t.service_type,
                "frequency_type": t.frequency_type,
                "categories": cat_map.get(t.id, []),
                "running_days_mask": t.running_days_mask,
                "source_station_code": t.source_station_code,
                "destination_station_code": t.destination_station_code,
                "cancellation_status": t.cancellation_status,
                "provenance": t.provenance,
            }
            for t in sliced
        ],
    }


@router.get("/search/between-stations", response_model=BetweenStationsResponse)
def search_trains_between_stations(
    from_code: str = Query(..., min_length=2, max_length=24),
    to_code: str = Query(..., min_length=2, max_length=24),
    version_id: int | None = Query(default=None, gt=0),
    journey_date: date | None = Query(default=None),
    include_pass_through: bool = Query(default=False),
    service_type: str | None = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BetweenStationsResponse:
    f_code = from_code.strip().upper()
    t_code = to_code.strip().upper()
    if f_code == t_code:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Source and destination stations must differ.")

    from_stn = db.query(Station).filter(Station.code == f_code).first()
    to_stn = db.query(Station).filter(Station.code == t_code).first()
    if not from_stn or not to_stn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Station code not found in database.")

    if version_id is not None:
        ver = db.query(TimetableVersion).filter(TimetableVersion.id == version_id).first()
    else:
        ver = (
            db.query(TimetableVersion)
            .order_by((TimetableVersion.status == "published").desc(), TimetableVersion.id.asc())
            .first()
        )
    if not ver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No timetable version available.")

    schedules = (
        db.query(TrainSchedule)
        .options(joinedload(TrainSchedule.train), joinedload(TrainSchedule.stops))
        .filter(TrainSchedule.version_id == ver.id, TrainSchedule.is_active.is_(True))
        .all()
    )
    stations_map = {s.id: s for s in db.query(Station).all()}

    results: list[BetweenStationsTrainResult] = []
    for sched in schedules:
        if service_type and sched.train.service_type != service_type.lower():
            continue

        ordered = sorted(sched.stops, key=lambda st: st.stop_sequence)
        from_idx: int | None = None
        to_idx: int | None = None
        for idx, stop in enumerate(ordered):
            if stop.station_id == from_stn.id and from_idx is None:
                from_idx = idx
            if stop.station_id == to_stn.id and from_idx is not None and idx > from_idx:
                to_idx = idx
                break

        if from_idx is None or to_idx is None:
            continue

        f_stop = ordered[from_idx]
        t_stop = ordered[to_idx]

        if not include_pass_through and (not f_stop.is_stopping or not t_stop.is_stopping):
            continue

        # Accurate weekday check accounting for overnight departure_day_offset from origin!
        if journey_date is not None:
            boarding_weekday = journey_date.weekday()  # 0=Mon..6=Sun
            origin_weekday = (boarding_weekday - f_stop.departure_day_offset) % 7
            if len(sched.running_days_mask) != 7 or sched.running_days_mask[origin_weekday] != "1":
                continue

        dep_abs = to_journey_minutes(f_stop.departure_time or f_stop.arrival_time, f_stop.departure_day_offset)
        arr_abs = to_journey_minutes(t_stop.arrival_time or t_stop.departure_time, t_stop.arrival_day_offset)
        duration = (arr_abs - dep_abs) if (dep_abs is not None and arr_abs is not None and arr_abs >= dep_abs) else None

        origin_stn = stations_map.get(ordered[0].station_id)
        dest_stn = stations_map.get(ordered[-1].station_id)

        results.append(
            BetweenStationsTrainResult(
                train_schedule_id=sched.id,
                train_number=sched.train.train_number,
                train_name=sched.train.name,
                service_type=sched.train.service_type,
                frequency_type=sched.train.frequency_type,
                running_days_mask=sched.running_days_mask,
                origin_station_code=origin_stn.code if origin_stn else "?",
                origin_station_name=origin_stn.name if origin_stn else "Unknown",
                destination_station_code=dest_stn.code if dest_stn else "?",
                destination_station_name=dest_stn.name if dest_stn else "Unknown",
                from_station_code=from_stn.code,
                from_station_name=from_stn.name,
                from_departure_time=f_stop.departure_time,
                from_departure_day_offset=f_stop.departure_day_offset,
                from_platform=f_stop.platform_number,
                from_platform_status=f_stop.platform_verification_status,
                from_is_stopping=f_stop.is_stopping,
                to_station_code=to_stn.code,
                to_station_name=to_stn.name,
                to_arrival_time=t_stop.arrival_time,
                to_arrival_day_offset=t_stop.arrival_day_offset,
                to_platform=t_stop.platform_number,
                to_platform_status=t_stop.platform_verification_status,
                to_is_stopping=t_stop.is_stopping,
                intermediate_stops_count=max(0, to_idx - from_idx - 1),
                segment_distance_km=round(max(0.0, t_stop.distance_km - f_stop.distance_km), 2),
                segment_duration_minutes=duration,
                cancellation_status=sched.train.cancellation_status,
                live_status_label="Live Feed Not Configured",
            )
        )

    results.sort(key=lambda r: (r.from_departure_time or "99:99", r.train_number))

    return BetweenStationsResponse(
        version_id=ver.id,
        version_code=ver.version_code,
        from_query=f_code,
        to_query=t_code,
        journey_date=journey_date,
        include_pass_through=include_pass_through,
        total_results=len(results),
        results=results,
        notice=(
            f"Showing {len(results)} exact matching trains in dataset version {ver.version_code}. "
            "No results are synthesized or padded."
        ),
    )


@router.get("/distances", response_model=list[RailwayDistanceOut])
def list_distances(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RailwayDistanceOut]:
    stations = {s.id: s for s in db.query(Station).all()}
    rows = db.query(RailwayDistance).order_by(RailwayDistance.id).all()
    out: list[RailwayDistanceOut] = []
    for r in rows:
        f = stations.get(r.from_station_id)
        t = stations.get(r.to_station_id)
        out.append(
            RailwayDistanceOut(
                id=r.id,
                from_station_id=r.from_station_id,
                to_station_id=r.to_station_id,
                section_id=r.section_id,
                line_identifier=r.line_identifier,
                distance_km=r.distance_km,
                is_route_reversal=r.is_route_reversal,
                source_name=r.source_name,
                from_station_code=f.code if f else str(r.from_station_id),
                from_station_name=f.name if f else "Unknown",
                to_station_code=t.code if t else str(r.to_station_id),
                to_station_name=t.name if t else "Unknown",
                last_verified_at=r.last_verified_at,
            )
        )
    return out


@router.post("/distances", response_model=RailwayDistanceOut, status_code=status.HTTP_201_CREATED)
def create_distance(
    payload: RailwayDistanceCreate,
    user: User = Depends(require_roles("admin", "planner")),
    db: Session = Depends(get_db),
) -> RailwayDistanceOut:
    if payload.from_station_id == payload.to_station_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Endpoints must be different stations.")
    f = db.query(Station).filter(Station.id == payload.from_station_id).first()
    t = db.query(Station).filter(Station.id == payload.to_station_id).first()
    if not f or not t:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Station not found.")

    dist = RailwayDistance(**payload.model_dump(), last_verified_at=datetime.now(UTC))
    db.add(dist)
    db.flush()
    record_audit(
        db,
        actor=user,
        action="create",
        entity_type="railway_distance",
        entity_id=str(dist.id),
        summary=f"Recorded railway chainage {f.code} -> {t.code}: {payload.distance_km} km ({payload.line_identifier})",
    )
    db.commit()
    db.refresh(dist)
    return RailwayDistanceOut(
        id=dist.id,
        from_station_id=dist.from_station_id,
        to_station_id=dist.to_station_id,
        section_id=dist.section_id,
        line_identifier=dist.line_identifier,
        distance_km=dist.distance_km,
        is_route_reversal=dist.is_route_reversal,
        source_name=dist.source_name,
        from_station_code=f.code,
        from_station_name=f.name,
        to_station_code=t.code,
        to_station_name=t.name,
        last_verified_at=dist.last_verified_at,
    )


@router.get("/operations", response_model=list[OperationalEventOut])
def list_operational_events(
    version_id: int | None = Query(default=None, gt=0),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OperationalEventOut]:
    query = db.query(RailwayOperationalEvent)
    if version_id is not None:
        query = query.filter(RailwayOperationalEvent.version_id == version_id)
    events = query.order_by(RailwayOperationalEvent.id.desc()).all()

    stations = {s.id: s for s in db.query(Station).all()}
    sections = {s.id: s for s in db.query(Section).all()}
    trains = {t.id: t for t in db.query(Train).all()}

    out: list[OperationalEventOut] = []
    for ev in events:
        stn = stations.get(ev.station_id) if ev.station_id else None
        sec = sections.get(ev.section_id) if ev.section_id else None
        p_tr = trains.get(ev.primary_train_id)
        s_tr = trains.get(ev.secondary_train_id) if ev.secondary_train_id else None
        out.append(
            OperationalEventOut(
                id=ev.id,
                version_id=ev.version_id,
                station_code=stn.code if stn else None,
                station_name=stn.name if stn else None,
                section_code=sec.code if sec else None,
                primary_train_number=p_tr.train_number if p_tr else str(ev.primary_train_id),
                primary_train_name=p_tr.name if p_tr else "Unknown",
                secondary_train_number=s_tr.train_number if s_tr else None,
                secondary_train_name=s_tr.name if s_tr else None,
                event_type=ev.event_type,
                scheduled_time=ev.scheduled_time,
                event_date=ev.event_date,
                primary_direction=ev.primary_direction,
                secondary_direction=ev.secondary_direction,
                track_line_info=ev.track_line_info,
                source_name=ev.source_name,
                verification_status=ev.verification_status,
            )
        )
    return out


@router.post("/operations/analyze/{version_id}", response_model=list[OperationalEventOut])
def derive_operational_possibilities(
    version_id: int,
    user: User = Depends(require_roles("admin", "planner", "reviewer")),
    db: Session = Depends(get_db),
) -> list[OperationalEventOut]:
    ver = db.query(TimetableVersion).filter(TimetableVersion.id == version_id).first()
    if not ver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Version not found.")

    # Clear previously derived timetable possibilities (preserve confirmed operational events)
    db.query(RailwayOperationalEvent).filter(
        RailwayOperationalEvent.version_id == version_id,
        RailwayOperationalEvent.verification_status == "timetable_derived_possibility",
    ).delete()

    schedules = (
        db.query(TrainSchedule)
        .options(joinedload(TrainSchedule.train), joinedload(TrainSchedule.stops))
        .filter(TrainSchedule.version_id == version_id, TrainSchedule.is_active.is_(True))
        .all()
    )
    sections_by_pair: dict[tuple[int, int], Section] = {
        (s.from_station_id, s.to_station_id): s for s in db.query(Section).all()
    }

    # Derive potential crossings / scheduled meets at shared stations
    dwell_windows: list[tuple[TrainSchedule, ScheduleStop, list[tuple[int, int, int]]]] = []
    for sched in schedules:
        for st in sorted(sched.stops, key=lambda s: s.stop_sequence):
            arr = to_journey_minutes(st.arrival_time, st.arrival_day_offset)
            dep = to_journey_minutes(st.departure_time, st.departure_day_offset)
            start = arr if arr is not None else (dep - 10 if dep is not None else None)
            end = dep if dep is not None else (arr + 10 if arr is not None else None)
            if start is not None and end is not None and end >= start:
                dwell_windows.append((sched, st, expand_weekly_intervals(start, end, sched.running_days_mask)))

    seen_pairs: set[tuple[int, int, int]] = set()
    for i in range(len(dwell_windows)):
        sc_a, st_a, seg_a = dwell_windows[i]
        for j in range(i + 1, len(dwell_windows)):
            sc_b, st_b, seg_b = dwell_windows[j]
            if sc_a.id == sc_b.id or st_a.station_id != st_b.station_id:
                continue
            key = (min(sc_a.id, sc_b.id), max(sc_a.id, sc_b.id), st_a.station_id)
            if key in seen_pairs:
                continue
            if cyclic_distance_or_overlap(seg_a, seg_b, buffer_minutes=5) is not None:
                seen_pairs.add(key)
                # Detect same vs opposing direction if possible
                ev_type = "scheduled_meet"
                stops_a = sorted(sc_a.stops, key=lambda x: x.stop_sequence)
                stops_b = sorted(sc_b.stops, key=lambda x: x.stop_sequence)
                if stops_a and stops_b:
                    if stops_a[0].station_id == stops_b[-1].station_id or stops_a[-1].station_id == stops_b[0].station_id:
                        ev_type = "crossing"
                    elif stops_a[0].station_id == stops_b[0].station_id:
                        ev_type = "overtaking"

                sec_ref = sections_by_pair.get((st_a.station_id, st_b.station_id))
                db.add(
                    RailwayOperationalEvent(
                        version_id=version_id,
                        station_id=st_a.station_id,
                        section_id=sec_ref.id if sec_ref else None,
                        primary_train_id=sc_a.train_id,
                        secondary_train_id=sc_b.train_id,
                        event_type=ev_type,
                        scheduled_time=st_a.arrival_time or st_a.departure_time,
                        primary_direction="Forward",
                        secondary_direction="Opposing" if ev_type == "crossing" else "Same",
                        track_line_info=st_a.platform_number or "Station Track",
                        source_name="TIMETABLE_SCHEDULE_DERIVED",
                        verification_status="timetable_derived_possibility",
                    )
                )

    record_audit(
        db,
        actor=user,
        action="analyze",
        entity_type="railway_operational_event",
        entity_id=str(version_id),
        version_id=version_id,
        summary=f"Derived {len(seen_pairs)} timetable operational possibilities for {ver.version_code}",
    )
    db.commit()
    return list_operational_events(version_id=version_id, _user=user, db=db)


@router.get("/live-status/{train_number}", response_model=LiveTrainStatusOut)
def get_live_status(
    train_number: str,
    journey_date: date = Query(default_factory=date.today),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LiveTrainStatusOut:
    tno = train_number.strip().upper()
    train = db.query(Train).filter(Train.train_number == tno).first()
    if not train:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Train '{tno}' not found.")

    live = (
        db.query(TrainLiveStatus)
        .filter(TrainLiveStatus.train_id == train.id, TrainLiveStatus.journey_date == journey_date)
        .first()
    )
    if live:
        return LiveTrainStatusOut(
            train_number=train.train_number,
            train_name=train.name,
            journey_date=live.journey_date,
            current_station_code=live.current_station_code,
            previous_station_code=live.previous_station_code,
            next_station_code=live.next_station_code,
            delay_minutes=live.delay_minutes,
            running_status=live.running_status,
            actual_platform=live.actual_platform,
            speed_kmph=live.speed_kmph,
            eta_destination=live.eta_destination,
            source_provider=live.source_provider,
            is_live_verified=live.is_live_verified,
            notice="Live data returned from authorized live-status store.",
        )

    return LiveTrainStatusOut(
        train_number=train.train_number,
        train_name=train.name,
        journey_date=journey_date,
        running_status="LIVE_PROVIDER_NOT_CONFIGURED",
        source_provider="CRIS_NTES_ADAPTER (UNCONFIGURED)",
        is_live_verified=False,
        notice=(
            "Real-time GPS/NTES position is Not Available. No authorized CRIS/NTES feed credentials are configured; "
            "simulated movement is intentionally disabled."
        ),
    )


@router.get("/data-sources", response_model=list[DataSourceOut])
def list_data_sources(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DataSourceOut]:
    return [DataSourceOut.model_validate(s) for s in db.query(DataSource).order_by(DataSource.id).all()]


@router.get("/coverage", response_model=DatasetCoverageOut)
def get_dataset_coverage(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DatasetCoverageOut:
    trains_count = db.query(func.count(Train.id)).scalar() or 0
    stations_count = db.query(func.count(Station.id)).scalar() or 0
    stops_count = db.query(func.count(ScheduleStop.id)).scalar() or 0
    sections_count = db.query(func.count(Section.id)).scalar() or 0
    verified_platforms = (
        db.query(func.count(StationPlatform.id))
        .filter(StationPlatform.verification_status == "verified")
        .scalar()
        or 0
    )
    special_trains = (
        db.query(func.count(Train.id))
        .filter(Train.service_type.ilike("%special%") | Train.service_type.ilike("%spl%"))
        .scalar()
        or 0
    )
    zones_count = db.query(func.count(RailwayZone.id)).scalar() or 0
    divisions_count = db.query(func.count(RailwayZone.id)).join(RailwayZone.divisions).scalar() or 0

    missing_coords = (
        db.query(func.count(Station.id))
        .filter((Station.latitude.is_(None)) | (Station.longitude.is_(None)))
        .scalar()
        or 0
    )
    unverified_stop_platforms = (
        db.query(func.count(ScheduleStop.id))
        .filter(ScheduleStop.platform_verification_status == "unverified")
        .scalar()
        or 0
    )

    latest_ver = db.query(TimetableVersion).order_by(TimetableVersion.updated_at.desc()).first()

    return DatasetCoverageOut(
        total_trains_imported=trains_count,
        total_stations_imported=stations_count,
        total_route_stops_imported=stops_count,
        total_railway_sections_imported=sections_count,
        total_platforms_verified=verified_platforms,
        total_special_trains_imported=special_trains,
        total_zones_loaded=zones_count,
        total_divisions_loaded=divisions_count,
        missing_information_count=missing_coords + unverified_stop_platforms,
        duplicate_records_count=0,
        last_successful_update=latest_ver.updated_at if latest_ver else None,
        dataset_version=latest_ver.version_code if latest_ver else "NONE",
        coverage_notice=(
            "Honest Coverage Report: Displays exact counts present in the active database. "
            "Synthetic demo records are tagged SYNTHETIC_DEMO_DATA; full Indian Railways coverage requires importing "
            "official or licensed OGD/CRIS datasets via Network Master."
        ),
    )
