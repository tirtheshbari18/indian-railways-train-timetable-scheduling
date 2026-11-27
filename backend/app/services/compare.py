
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.models.network import Station
from app.models.timetable import ScheduleStop, TimetableVersion, TrainSchedule
from app.schemas.timetable import (
    VersionCompareReport,
    VersionCompareStopDiff,
    VersionCompareTrainDiff,
)
from app.services.time_math import format_day_time, to_journey_minutes


def _stop_shift(
    old_time: str | None,
    old_day: int,
    new_time: str | None,
    new_day: int,
) -> int | None:
    old_m = to_journey_minutes(old_time, old_day)
    new_m = to_journey_minutes(new_time, new_day)
    if old_m is None or new_m is None:
        return None
    return new_m - old_m


def compare_versions(
    db: Session,
    base_version: TimetableVersion,
    target_version: TimetableVersion,
) -> VersionCompareReport:
    settings = get_settings()
    stations: dict[int, Station] = {s.id: s for s in db.query(Station).all()}

    base_schedules: dict[str, TrainSchedule] = {
        s.train.train_number: s
        for s in db.query(TrainSchedule)
        .options(joinedload(TrainSchedule.train), joinedload(TrainSchedule.stops))
        .filter(TrainSchedule.version_id == base_version.id)
        .all()
    }
    target_schedules: dict[str, TrainSchedule] = {
        s.train.train_number: s
        for s in db.query(TrainSchedule)
        .options(joinedload(TrainSchedule.train), joinedload(TrainSchedule.stops))
        .filter(TrainSchedule.version_id == target_version.id)
        .all()
    }

    all_train_numbers = sorted(set(base_schedules.keys()) | set(target_schedules.keys()))
    train_diffs: list[VersionCompareTrainDiff] = []

    added = removed = modified = unchanged = 0

    for train_no in all_train_numbers:
        b = base_schedules.get(train_no)
        t = target_schedules.get(train_no)

        if b is None and t is not None:
            added += 1
            stops = sorted(t.stops, key=lambda s: s.stop_sequence)
            stop_diffs = [
                VersionCompareStopDiff(
                    station_code=stations[s.station_id].code if s.station_id in stations else str(s.station_id),
                    station_name=stations[s.station_id].name if s.station_id in stations else "Unknown",
                    change_type="added",
                    to_arrival=format_day_time(s.arrival_time, s.arrival_day_offset),
                    to_departure=format_day_time(s.departure_time, s.departure_day_offset),
                    to_platform=s.platform_number,
                )
                for s in stops
            ]
            train_diffs.append(
                VersionCompareTrainDiff(
                    train_number=train_no,
                    train_name=t.train.name,
                    change_type="added",
                    to_running_days=t.running_days_mask,
                    stop_diffs=stop_diffs,
                )
            )
            continue

        if b is not None and t is None:
            removed += 1
            stops = sorted(b.stops, key=lambda s: s.stop_sequence)
            stop_diffs = [
                VersionCompareStopDiff(
                    station_code=stations[s.station_id].code if s.station_id in stations else str(s.station_id),
                    station_name=stations[s.station_id].name if s.station_id in stations else "Unknown",
                    change_type="removed",
                    from_arrival=format_day_time(s.arrival_time, s.arrival_day_offset),
                    from_departure=format_day_time(s.departure_time, s.departure_day_offset),
                    from_platform=s.platform_number,
                )
                for s in stops
            ]
            train_diffs.append(
                VersionCompareTrainDiff(
                    train_number=train_no,
                    train_name=b.train.name,
                    change_type="removed",
                    from_running_days=b.running_days_mask,
                    stop_diffs=stop_diffs,
                )
            )
            continue

        assert b is not None and t is not None
        b_stops: dict[int, ScheduleStop] = {s.station_id: s for s in b.stops}
        t_stops: dict[int, ScheduleStop] = {s.station_id: s for s in t.stops}

        ordered_station_ids: list[int] = []
        for s in sorted(t.stops, key=lambda x: x.stop_sequence):
            if s.station_id not in ordered_station_ids:
                ordered_station_ids.append(s.station_id)
        for s in sorted(b.stops, key=lambda x: x.stop_sequence):
            if s.station_id not in ordered_station_ids:
                ordered_station_ids.append(s.station_id)

        stop_diffs = []
        has_diff = b.running_days_mask != t.running_days_mask or b.is_active != t.is_active

        for stn_id in ordered_station_ids:
            bs = b_stops.get(stn_id)
            ts = t_stops.get(stn_id)
            stn = stations.get(stn_id)
            stn_code = stn.code if stn else str(stn_id)
            stn_name = stn.name if stn else "Unknown"

            if bs is None and ts is not None:
                has_diff = True
                stop_diffs.append(
                    VersionCompareStopDiff(
                        station_code=stn_code,
                        station_name=stn_name,
                        change_type="added",
                        to_arrival=format_day_time(ts.arrival_time, ts.arrival_day_offset),
                        to_departure=format_day_time(ts.departure_time, ts.departure_day_offset),
                        to_platform=ts.platform_number,
                    )
                )
            elif bs is not None and ts is None:
                has_diff = True
                stop_diffs.append(
                    VersionCompareStopDiff(
                        station_code=stn_code,
                        station_name=stn_name,
                        change_type="removed",
                        from_arrival=format_day_time(bs.arrival_time, bs.arrival_day_offset),
                        from_departure=format_day_time(bs.departure_time, bs.departure_day_offset),
                        from_platform=bs.platform_number,
                    )
                )
            elif bs is not None and ts is not None:
                arr_shift = _stop_shift(bs.arrival_time, bs.arrival_day_offset, ts.arrival_time, ts.arrival_day_offset)
                dep_shift = _stop_shift(bs.departure_time, bs.departure_day_offset, ts.departure_time, ts.departure_day_offset)
                changed = (
                    (arr_shift not in (None, 0))
                    or (dep_shift not in (None, 0))
                    or bs.platform_number != ts.platform_number
                    or bs.stop_sequence != ts.stop_sequence
                )
                if changed:
                    has_diff = True
                stop_diffs.append(
                    VersionCompareStopDiff(
                        station_code=stn_code,
                        station_name=stn_name,
                        change_type="modified" if changed else "unchanged",
                        from_arrival=format_day_time(bs.arrival_time, bs.arrival_day_offset),
                        to_arrival=format_day_time(ts.arrival_time, ts.arrival_day_offset),
                        from_departure=format_day_time(bs.departure_time, bs.departure_day_offset),
                        to_departure=format_day_time(ts.departure_time, ts.departure_day_offset),
                        arrival_shift_minutes=arr_shift,
                        departure_shift_minutes=dep_shift,
                        from_platform=bs.platform_number,
                        to_platform=ts.platform_number,
                    )
                )

        if has_diff:
            modified += 1
            change_type = "modified"
        else:
            unchanged += 1
            change_type = "unchanged"

        train_diffs.append(
            VersionCompareTrainDiff(
                train_number=train_no,
                train_name=t.train.name,
                change_type=change_type,
                from_running_days=b.running_days_mask,
                to_running_days=t.running_days_mask,
                stop_diffs=stop_diffs,
            )
        )

    return VersionCompareReport(
        base_version_id=base_version.id,
        base_version_code=base_version.version_code,
        target_version_id=target_version.id,
        target_version_code=target_version.version_code,
        disclaimer=settings.PLANNING_DISCLAIMER,
        added_trains=added,
        removed_trains=removed,
        modified_trains=modified,
        unchanged_trains=unchanged,
        train_diffs=train_diffs,
    )
