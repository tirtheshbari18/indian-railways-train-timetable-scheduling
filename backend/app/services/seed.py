from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.network import Section, Station
from app.models.railway_info import RailwayDistance, StationPlatform
from app.models.timetable import ScheduleStop, TimetableVersion, Train, TrainSchedule
from app.models.user import User
from app.services.audit import record_audit
from app.services.ir_reference import ensure_ir_reference_data


def seed_demo_data(db: Session) -> None:
    """
    Populate clearly labelled synthetic study/demo data if the database is empty.
    Never represents official Indian Railways operating data or live train schedules.
    """
    ensure_ir_reference_data(db)
    if db.query(User).count() > 0:
        return

    admin = User(
        email="admin@railplan.demo",
        full_name="Arjun Mehta (Demo Admin)",
        role="admin",
        hashed_password=hash_password("Admin@123"),
        is_active=True,
    )
    planner = User(
        email="planner@railplan.demo",
        full_name="Priya Nair (Demo Timetable Planner)",
        role="planner",
        hashed_password=hash_password("Planner@123"),
        is_active=True,
    )
    reviewer = User(
        email="reviewer@railplan.demo",
        full_name="Vikram Rao (Demo Reviewer)",
        role="reviewer",
        hashed_password=hash_password("Reviewer@123"),
        is_active=True,
    )
    db.add_all([admin, planner, reviewer])
    db.flush()

    # Synthetic western-central study corridor (explicitly tagged SYNTHETIC_DEMO_DATA)
    station_specs = [
        ("SIM-A", "Anandpur Junction (Demo)", "WEST-STUDY", 0.0, 6, 5, 19.12, 72.88),
        ("SIM-B", "Bharati Nagar (Demo)", "WEST-STUDY", 78.0, 3, 2, 19.65, 73.52),
        ("SIM-C", "Chitrakoot Yard (Demo)", "WEST-STUDY", 154.0, 4, 3, 20.18, 74.45),
        ("SIM-D", "Devgarh Road (Demo)", "CENTRAL-STUDY", 238.0, 2, 2, 20.72, 75.68),
        ("SIM-E", "Ekta Terminal (Demo)", "CENTRAL-STUDY", 322.0, 5, 5, 21.14, 79.08),
    ]
    stations: dict[str, Station] = {}
    for code, name, zone, km, pfs, min_halt, lat, lon in station_specs:
        stn = Station(
            code=code,
            name=name,
            zone_label=zone,
            km_from_origin=km,
            platform_count=pfs,
            default_min_halt_minutes=min_halt,
            latitude=lat,
            longitude=lon,
            notes="Synthetic study station for timetable planning demonstration.",
            provenance="SYNTHETIC_DEMO_DATA",
        )
        db.add(stn)
        stations[code] = stn
    db.flush()

    section_specs = [
        ("SEC-AB", "Anandpur - Bharati Nagar Double Line", "SIM-A", "SIM-B", 78.0, "double", 130.0, 36, 8),
        ("SEC-BC", "Bharati Nagar - Chitrakoot Double Line", "SIM-B", "SIM-C", 76.0, "double", 130.0, 35, 8),
        ("SEC-CD", "Chitrakoot - Devgarh Single Line Study", "SIM-C", "SIM-D", 84.0, "single", 100.0, 50, 10),
        ("SEC-DE", "Devgarh - Ekta Double Line", "SIM-D", "SIM-E", 84.0, "double", 120.0, 42, 8),
    ]
    for code, name, frm, to, dist, ttype, max_spd, min_run, headway in section_specs:
        db.add(
            Section(
                code=code,
                name=name,
                from_station_id=stations[frm].id,
                to_station_id=stations[to].id,
                distance_km=dist,
                track_type=ttype,
                max_planning_speed_kmph=max_spd,
                min_running_minutes=min_run,
                headway_minutes=headway,
                notes="Synthetic study corridor section.",
                provenance="SYNTHETIC_DEMO_DATA",
            )
        )
    db.flush()

    train_specs = [
        ("90101", "Corridor Superfast Study (Up)", "superfast", "1111111", "LHB-22-Study"),
        ("90102", "Corridor Superfast Study (Down)", "superfast", "1111111", "LHB-22-Study"),
        ("90205", "Overnight Mail Study (Up)", "express", "1010101", "ICF-18-Study"),
        ("90310", "Regional Passenger Study (Down)", "passenger", "1111100", "MEMU-12-Study"),
    ]
    trains: dict[str, Train] = {}
    for tno, tname, stype, mask, rake in train_specs:
        tr = Train(
            train_number=tno,
            name=tname,
            service_type=stype,
            running_days_mask=mask,
            default_rake_type=rake,
            notes="Synthetic study train. Not a real Indian Railways train.",
            provenance="SYNTHETIC_DEMO_DATA",
        )
        db.add(tr)
        trains[tno] = tr
    db.flush()

    v1 = TimetableVersion(
        version_code="TT-2026-BASE",
        title="Baseline Corridor Study Timetable (Synthetic)",
        description="Published baseline study timetable with clean headway and overnight margins.",
        status="published",
        effective_from=date(2026, 1, 1),
        effective_to=date(2026, 12, 31),
        created_by_id=admin.id,
        reviewed_by_id=reviewer.id,
        review_notes="Baseline study snapshot verified for planning exercises.",
    )
    db.add(v1)
    db.flush()

    def add_sched(version_obj: TimetableVersion, tno: str, mask: str, stops_data: list, notes: str = "") -> None:
        sc = TrainSchedule(
            version_id=version_obj.id,
            train_id=trains[tno].id,
            running_days_mask=mask,
            is_active=True,
            notes=notes,
        )
        db.add(sc)
        db.flush()
        for seq, stn_code, arr, arr_d, dep, dep_d, pf, min_h, km, rem in stops_data:
            db.add(
                ScheduleStop(
                    train_schedule_id=sc.id,
                    stop_sequence=seq,
                    station_id=stations[stn_code].id,
                    arrival_time=arr,
                    arrival_day_offset=arr_d,
                    departure_time=dep,
                    departure_day_offset=dep_d,
                    platform_number=pf,
                    min_halt_minutes=min_h,
                    is_technical_halt=False,
                    distance_km=km,
                    remarks=rem,
                )
            )

    # Baseline clean timetable
    add_sched(
        v1,
        "90101",
        "1111111",
        [
            (1, "SIM-A", None, 0, "06:00", 0, "PF-1", 5, 0.0, "Origin"),
            (2, "SIM-B", "06:45", 0, "06:50", 0, "PF-1", 2, 78.0, "Scheduled halt"),
            (3, "SIM-C", "07:35", 0, "07:40", 0, "PF-1", 3, 154.0, "Before single-line"),
            (4, "SIM-D", "08:38", 0, "08:42", 0, "PF-1", 2, 238.0, "Crosses single-line"),
            (5, "SIM-E", "09:30", 0, None, 0, "PF-2", 5, 322.0, "Destination"),
        ],
        "Morning fast corridor run",
    )
    add_sched(
        v1,
        "90102",
        "1111111",
        [
            (1, "SIM-E", None, 0, "14:00", 0, "PF-1", 5, 0.0, "Origin"),
            (2, "SIM-D", "14:48", 0, "14:52", 0, "PF-2", 2, 84.0, "Scheduled halt"),
            (3, "SIM-C", "15:50", 0, "15:55", 0, "PF-2", 3, 168.0, "Scheduled halt"),
            (4, "SIM-B", "16:40", 0, "16:44", 0, "PF-2", 2, 244.0, "Scheduled halt"),
            (5, "SIM-A", "17:30", 0, None, 0, "PF-2", 5, 322.0, "Destination"),
        ],
        "Afternoon return run",
    )
    add_sched(
        v1,
        "90205",
        "1010101",  # Mon, Wed, Fri, Sun overnight
        [
            (1, "SIM-A", None, 0, "22:30", 0, "PF-3", 5, 0.0, "Overnight departure"),
            (2, "SIM-B", "23:25", 0, "23:30", 0, "PF-1", 2, 78.0, "Late night halt"),
            (3, "SIM-C", "00:20", 1, "00:25", 1, "PF-3", 3, 154.0, "Crosses midnight (+1d)"),
            (4, "SIM-D", "01:25", 1, "01:30", 1, "PF-1", 2, 238.0, "Single-line night run"),
            (5, "SIM-E", "02:30", 1, None, 0, "PF-3", 5, 322.0, "Early morning arrival"),
        ],
        "Overnight study run crossing midnight",
    )

    # Draft v2 with intentional planning conflicts & timing changes for comparison/validation demo
    v2 = TimetableVersion(
        version_code="TT-2026-DRAFT-V2",
        title="Proposed Peak-Hour Expansion Draft (With Planning Warnings)",
        description="Working draft adding Regional Passenger 90310 and shifting 90101; demonstrates planning checks.",
        status="draft",
        base_version_id=v1.id,
        effective_from=date(2026, 2, 1),
        effective_to=date(2026, 12, 31),
        created_by_id=planner.id,
    )
    db.add(v2)
    db.flush()

    add_sched(
        v2,
        "90101",
        "1111111",
        [
            (1, "SIM-A", None, 0, "06:10", 0, "PF-1", 5, 0.0, "Shifted +10m"),
            (2, "SIM-B", "06:55", 0, "07:00", 0, "PF-1", 2, 78.0, "Shifted +10m"),
            (3, "SIM-C", "07:45", 0, "07:50", 0, "PF-1", 3, 154.0, "Shifted +10m"),
            (4, "SIM-D", "08:48", 0, "08:52", 0, "PF-1", 2, 238.0, "Shifted +10m"),
            (5, "SIM-E", "09:40", 0, None, 0, "PF-2", 5, 322.0, "Shifted +10m"),
        ],
        "Shifted 10 minutes later than baseline",
    )
    add_sched(
        v2,
        "90102",
        "1111111",
        [
            (1, "SIM-E", None, 0, "14:00", 0, "PF-1", 5, 0.0, "Origin"),
            (2, "SIM-D", "14:48", 0, "14:52", 0, "PF-2", 2, 84.0, "Scheduled halt"),
            (3, "SIM-C", "15:50", 0, "15:55", 0, "PF-2", 3, 168.0, "Scheduled halt"),
            (4, "SIM-B", "16:40", 0, "16:44", 0, "PF-2", 2, 244.0, "Scheduled halt"),
            (5, "SIM-A", "17:30", 0, None, 0, "PF-2", 5, 322.0, "Destination"),
        ],
        "Unchanged from baseline",
    )
    add_sched(
        v2,
        "90205",
        "1010101",
        [
            (1, "SIM-A", None, 0, "22:30", 0, "PF-3", 5, 0.0, "Overnight departure"),
            (2, "SIM-B", "23:25", 0, "23:30", 0, "PF-1", 2, 78.0, "Late night halt"),
            (3, "SIM-C", "00:20", 1, "00:25", 1, "PF-3", 3, 154.0, "Crosses midnight (+1d)"),
            (4, "SIM-D", "01:25", 1, "01:30", 1, "PF-1", 2, 238.0, "Single-line night run"),
            (5, "SIM-E", "02:30", 1, None, 0, "PF-3", 5, 322.0, "Early morning arrival"),
        ],
        "Overnight run",
    )
    # 90310 deliberately enters single-line SEC-CD overlapping 90101 & shares PF-1 at SIM-D around 08:48!
    add_sched(
        v2,
        "90310",
        "1111100",  # Mon-Fri
        [
            (1, "SIM-E", None, 0, "07:20", 0, "PF-2", 5, 0.0, "Morning commuter"),
            (2, "SIM-D", "08:30", 0, "08:49", 0, "PF-1", 2, 84.0, "Platform overlap with 90101 on PF-1"),
            (3, "SIM-C", "09:50", 0, "09:51", 0, "PF-2", 3, 168.0, "1m halt triggers min-halt warning"),
            (4, "SIM-B", "10:45", 0, "10:49", 0, "PF-2", 2, 244.0, "Scheduled halt"),
            (5, "SIM-A", "11:45", 0, None, 0, "PF-4", 5, 322.0, "Destination"),
        ],
        "Added in draft; demonstrates single-line section overlap, platform overlap, and min-halt check.",
    )

    record_audit(
        db,
        actor=admin,
        action="create",
        entity_type="timetable_version",
        entity_id=str(v1.id),
        version_id=v1.id,
        summary="Seeded baseline synthetic study timetable TT-2026-BASE",
    )
    record_audit(
        db,
        actor=planner,
        action="clone",
        entity_type="timetable_version",
        entity_id=str(v2.id),
        version_id=v2.id,
        summary="Created draft TT-2026-DRAFT-V2 from TT-2026-BASE with proposed Train 90310",
    )

    for frm_code, to_code, dist_km in [
        ("SIM-A", "SIM-B", 78.0),
        ("SIM-B", "SIM-C", 76.0),
        ("SIM-C", "SIM-D", 84.0),
        ("SIM-D", "SIM-E", 84.0),
    ]:
        db.add(
            RailwayDistance(
                from_station_id=stations[frm_code].id,
                to_station_id=stations[to_code].id,
                line_identifier="STUDY-MAIN-LINE",
                distance_km=dist_km,
                is_route_reversal=False,
                source_name="SYNTHETIC_DEMO_DATA",
                last_verified_at=datetime.now(UTC),
            )
        )

    for stn_obj in stations.values():
        for pf_idx in range(1, min(stn_obj.platform_count, 3) + 1):
            db.add(
                StationPlatform(
                    station_id=stn_obj.id,
                    platform_label=f"PF-{pf_idx}",
                    platform_type="main",
                    electrified=True,
                    verification_status="user_entered",
                    provenance="SYNTHETIC_DEMO_DATA",
                )
            )
    db.commit()
