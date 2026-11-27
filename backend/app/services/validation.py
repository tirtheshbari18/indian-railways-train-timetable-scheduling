import re
from dataclasses import dataclass

from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.models.network import Section, Station
from app.models.timetable import ScheduleStop, TimetableVersion, TrainSchedule
from app.schemas.timetable import ValidationIssue, ValidationReport
from app.services.time_math import (
    DAY_NAMES,
    cyclic_distance_or_overlap,
    expand_weekly_intervals,
    to_journey_minutes,
)

ORIGIN_DWELL_BUFFER_MIN = 15
TERMINAL_DWELL_BUFFER_MIN = 15


@dataclass
class _PlatformOccupancy:
    schedule_id: int
    train_number: str
    station_id: int
    station_code: str
    platform_norm: str
    segments: list[tuple[int, int, int]]
    window_label: str


@dataclass
class _SectionOccupancy:
    schedule_id: int
    train_number: str
    section: Section
    direction: str  # "forward" (from->to) or "reverse" (to->from)
    dep_journey: int
    arr_journey: int
    running_days_mask: str
    segments: list[tuple[int, int, int]]
    window_label: str


def _normalize_platform(platform: str | None) -> str | None:
    if not platform:
        return None
    cleaned = platform.strip().upper()
    return cleaned or None


def _extract_platform_int(platform_norm: str) -> int | None:
    match = re.search(r"(\d+)$", platform_norm)
    if match:
        return int(match.group(1))
    return None


def _resolve_section(
    prev_stop: ScheduleStop,
    curr_stop: ScheduleStop,
    sections_by_id: dict[int, Section],
    sections_by_pair: dict[tuple[int, int], Section],
) -> tuple[Section | None, str]:
    if curr_stop.section_id and curr_stop.section_id in sections_by_id:
        sec = sections_by_id[curr_stop.section_id]
        if sec.from_station_id == prev_stop.station_id and sec.to_station_id == curr_stop.station_id:
            return sec, "forward"
        if sec.to_station_id == prev_stop.station_id and sec.from_station_id == curr_stop.station_id:
            return sec, "reverse"
        return sec, "forward"

    fwd = sections_by_pair.get((prev_stop.station_id, curr_stop.station_id))
    if fwd:
        return fwd, "forward"
    rev = sections_by_pair.get((curr_stop.station_id, prev_stop.station_id))
    if rev:
        return rev, "reverse"
    return None, "forward"


def validate_timetable_version(
    db: Session,
    version: TimetableVersion,
    platform_buffer_minutes: int | None = None,
) -> ValidationReport:
    settings = get_settings()
    buffer_min = (
        settings.DEFAULT_PLATFORM_BUFFER_MINUTES
        if platform_buffer_minutes is None
        else platform_buffer_minutes
    )

    stations: dict[int, Station] = {s.id: s for s in db.query(Station).all()}
    sections_list = db.query(Section).all()
    sections_by_id: dict[int, Section] = {s.id: s for s in sections_list}
    sections_by_pair: dict[tuple[int, int], Section] = {
        (s.from_station_id, s.to_station_id): s for s in sections_list
    }

    schedules: list[TrainSchedule] = (
        db.query(TrainSchedule)
        .options(joinedload(TrainSchedule.train), joinedload(TrainSchedule.stops))
        .filter(TrainSchedule.version_id == version.id, TrainSchedule.is_active.is_(True))
        .all()
    )

    issues: list[ValidationIssue] = []
    platform_occupancies: list[_PlatformOccupancy] = []
    section_occupancies: list[_SectionOccupancy] = []

    for sched in schedules:
        train_no = sched.train.train_number
        stops = sorted(sched.stops, key=lambda s: s.stop_sequence)

        if len(stops) < 2:
            issues.append(
                ValidationIssue(
                    severity="error",
                    category="structure",
                    code="TOO_FEW_STOPS",
                    message=f"Train {train_no} has fewer than 2 stops.",
                    train_schedule_id=sched.id,
                    train_number=train_no,
                )
            )
            continue

        prev_seq = 0
        prev_dep_abs: int | None = None
        prev_stop: ScheduleStop | None = None

        for idx, stop in enumerate(stops):
            station = stations.get(stop.station_id)
            stn_code = station.code if station else f"ID:{stop.station_id}"
            is_first = idx == 0
            is_last = idx == len(stops) - 1

            if stop.stop_sequence <= prev_seq:
                issues.append(
                    ValidationIssue(
                        severity="error",
                        category="structure",
                        code="NON_MONOTONIC_SEQUENCE",
                        message=f"Train {train_no} stop sequence {stop.stop_sequence} is not strictly increasing.",
                        train_schedule_id=sched.id,
                        train_number=train_no,
                        station_code=stn_code,
                    )
                )
            prev_seq = stop.stop_sequence

            arr_abs = to_journey_minutes(stop.arrival_time, stop.arrival_day_offset)
            dep_abs = to_journey_minutes(stop.departure_time, stop.departure_day_offset)

            if is_first and dep_abs is None:
                issues.append(
                    ValidationIssue(
                        severity="error",
                        category="structure",
                        code="MISSING_ORIGIN_DEPARTURE",
                        message=f"Train {train_no} origin stop {stn_code} must have a departure time.",
                        train_schedule_id=sched.id,
                        train_number=train_no,
                        station_code=stn_code,
                    )
                )
            if is_last and arr_abs is None:
                issues.append(
                    ValidationIssue(
                        severity="error",
                        category="structure",
                        code="MISSING_DEST_ARRIVAL",
                        message=f"Train {train_no} destination stop {stn_code} must have an arrival time.",
                        train_schedule_id=sched.id,
                        train_number=train_no,
                        station_code=stn_code,
                    )
                )
            if not is_first and not is_last and (arr_abs is None or dep_abs is None):
                issues.append(
                    ValidationIssue(
                        severity="error",
                        category="structure",
                        code="MISSING_INTERMEDIATE_TIME",
                        message=f"Train {train_no} intermediate stop {stn_code} must have both arrival and departure times.",
                        train_schedule_id=sched.id,
                        train_number=train_no,
                        station_code=stn_code,
                    )
                )

            # Impossible time: departure earlier than arrival at same station
            if arr_abs is not None and dep_abs is not None:
                if dep_abs < arr_abs:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            category="impossible_time",
                            code="DEPARTURE_BEFORE_ARRIVAL",
                            message=(
                                f"Train {train_no} at {stn_code}: departure ({stop.departure_time} +{stop.departure_day_offset}d) "
                                f"is earlier than arrival ({stop.arrival_time} +{stop.arrival_day_offset}d)."
                            ),
                            train_schedule_id=sched.id,
                            train_number=train_no,
                            station_code=stn_code,
                        )
                    )
                elif not is_first and not is_last and station is not None:
                    halt = dep_abs - arr_abs
                    required_halt = max(stop.min_halt_minutes, station.default_min_halt_minutes)
                    if halt < required_halt:
                        issues.append(
                            ValidationIssue(
                                severity="warning",
                                category="min_halt",
                                code="BELOW_MINIMUM_HALT",
                                message=(
                                    f"Train {train_no} at {stn_code}: planned halt is {halt} min, "
                                    f"below planning minimum of {required_halt} min."
                                ),
                                train_schedule_id=sched.id,
                                train_number=train_no,
                                station_code=stn_code,
                                details={"halt_minutes": halt, "required_minutes": required_halt},
                            )
                        )

            # Platform count sanity check
            pf_norm = _normalize_platform(stop.platform_number)
            if pf_norm and station is not None:
                pf_num = _extract_platform_int(pf_norm)
                if pf_num is not None and (pf_num < 1 or pf_num > station.platform_count):
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            category="platform_invalid",
                            code="INVALID_PLATFORM_NUMBER",
                            message=(
                                f"Train {train_no} at {stn_code}: assigned platform '{stop.platform_number}' "
                                f"exceeds configured platform count ({station.platform_count})."
                            ),
                            train_schedule_id=sched.id,
                            train_number=train_no,
                            station_code=stn_code,
                        )
                    )

                dwell_start: int | None = None
                dwell_end: int | None = None
                if arr_abs is not None and dep_abs is not None and dep_abs >= arr_abs:
                    dwell_start, dwell_end = arr_abs, dep_abs
                    window_label = f"{stop.arrival_time}(+{stop.arrival_day_offset}d)-{stop.departure_time}(+{stop.departure_day_offset}d)"
                elif is_first and dep_abs is not None:
                    dwell_start, dwell_end = dep_abs - ORIGIN_DWELL_BUFFER_MIN, dep_abs
                    window_label = f"origin placement up to {stop.departure_time}(+{stop.departure_day_offset}d)"
                elif is_last and arr_abs is not None:
                    dwell_start, dwell_end = arr_abs, arr_abs + TERMINAL_DWELL_BUFFER_MIN
                    window_label = f"termination from {stop.arrival_time}(+{stop.arrival_day_offset}d)"
                else:
                    window_label = ""

                if dwell_start is not None and dwell_end is not None:
                    segments = expand_weekly_intervals(dwell_start, dwell_end, sched.running_days_mask)
                    platform_occupancies.append(
                        _PlatformOccupancy(
                            schedule_id=sched.id,
                            train_number=train_no,
                            station_id=stop.station_id,
                            station_code=stn_code,
                            platform_norm=pf_norm,
                            segments=segments,
                            window_label=window_label,
                        )
                    )

            # Consecutive stop / section checks
            if prev_stop is not None:
                prev_stn = stations.get(prev_stop.station_id)
                prev_code = prev_stn.code if prev_stn else f"ID:{prev_stop.station_id}"

                if stop.station_id == prev_stop.station_id:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            category="structure",
                            code="CONSECUTIVE_DUPLICATE_STATION",
                            message=f"Train {train_no} repeats station {stn_code} consecutively.",
                            train_schedule_id=sched.id,
                            train_number=train_no,
                            station_code=stn_code,
                        )
                    )

                if stop.distance_km < prev_stop.distance_km:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            category="impossible_time",
                            code="DECREASING_DISTANCE",
                            message=(
                                f"Train {train_no}: cumulative distance at {stn_code} ({stop.distance_km} km) "
                                f"is less than previous stop {prev_code} ({prev_stop.distance_km} km)."
                            ),
                            train_schedule_id=sched.id,
                            train_number=train_no,
                            station_code=stn_code,
                        )
                    )

                if prev_dep_abs is not None and arr_abs is not None:
                    run_minutes = arr_abs - prev_dep_abs
                    if run_minutes <= 0:
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                category="impossible_time",
                                code="NEGATIVE_OR_ZERO_SECTION_TIME",
                                message=(
                                    f"Train {train_no}: travel from {prev_code} to {stn_code} takes {run_minutes} min "
                                    f"(arrival must be strictly after previous departure)."
                                ),
                                train_schedule_id=sched.id,
                                train_number=train_no,
                                station_code=stn_code,
                                details={"run_minutes": run_minutes},
                            )
                        )
                    else:
                        sec, direction = _resolve_section(prev_stop, stop, sections_by_id, sections_by_pair)
                        if sec is not None:
                            if run_minutes < sec.min_running_minutes:
                                issues.append(
                                    ValidationIssue(
                                        severity="warning",
                                        category="section_min_runtime",
                                        code="BELOW_SECTION_MIN_RUNTIME",
                                        message=(
                                            f"Train {train_no} on section {sec.code} ({prev_code}->{stn_code}): "
                                            f"planned {run_minutes} min is below minimum section time {sec.min_running_minutes} min."
                                        ),
                                        train_schedule_id=sched.id,
                                        train_number=train_no,
                                        section_code=sec.code,
                                        details={
                                            "run_minutes": run_minutes,
                                            "min_running_minutes": sec.min_running_minutes,
                                        },
                                    )
                                )
                            implied_speed = sec.distance_km / (run_minutes / 60.0)
                            if implied_speed > sec.max_planning_speed_kmph:
                                issues.append(
                                    ValidationIssue(
                                        severity="error",
                                        category="section_speed",
                                        code="EXCEEDS_MAX_PLANNING_SPEED",
                                        message=(
                                            f"Train {train_no} on section {sec.code} ({prev_code}->{stn_code}): "
                                            f"implied speed {implied_speed:.1f} km/h exceeds max planning speed "
                                            f"{sec.max_planning_speed_kmph:.1f} km/h."
                                        ),
                                        train_schedule_id=sched.id,
                                        train_number=train_no,
                                        section_code=sec.code,
                                        details={
                                            "implied_speed_kmph": round(implied_speed, 2),
                                            "max_planning_speed_kmph": sec.max_planning_speed_kmph,
                                        },
                                    )
                                )
                            sec_segments = expand_weekly_intervals(prev_dep_abs, arr_abs, sched.running_days_mask)
                            section_occupancies.append(
                                _SectionOccupancy(
                                    schedule_id=sched.id,
                                    train_number=train_no,
                                    section=sec,
                                    direction=direction,
                                    dep_journey=prev_dep_abs,
                                    arr_journey=arr_abs,
                                    running_days_mask=sched.running_days_mask,
                                    segments=sec_segments,
                                    window_label=(
                                        f"{prev_stop.departure_time}(+{prev_stop.departure_day_offset}d)"
                                        f" -> {stop.arrival_time}(+{stop.arrival_day_offset}d)"
                                    ),
                                )
                            )

            prev_dep_abs = dep_abs
            prev_stop = stop

    # Cross-train planning check 1: Platform occupancy overlaps
    for i in range(len(platform_occupancies)):
        a = platform_occupancies[i]
        for j in range(i + 1, len(platform_occupancies)):
            b = platform_occupancies[j]
            if a.schedule_id == b.schedule_id:
                continue
            if a.station_id != b.station_id or a.platform_norm != b.platform_norm:
                continue
            overlap_day = cyclic_distance_or_overlap(a.segments, b.segments, buffer_minutes=buffer_min)
            if overlap_day is not None:
                day_label = DAY_NAMES[overlap_day]
                issues.append(
                    ValidationIssue(
                        severity="warning",
                        category="platform_overlap",
                        code="PLATFORM_OCCUPANCY_OVERLAP",
                        message=(
                            f"Planning check warning at {a.station_code} platform {a.platform_norm} ({day_label}): "
                            f"Train {a.train_number} ({a.window_label}) overlaps/violates {buffer_min}m clearance "
                            f"with Train {b.train_number} ({b.window_label})."
                        ),
                        train_schedule_id=a.schedule_id,
                        train_number=a.train_number,
                        other_train_schedule_id=b.schedule_id,
                        other_train_number=b.train_number,
                        station_code=a.station_code,
                        day_of_week=day_label,
                        details={"platform": a.platform_norm, "buffer_minutes": buffer_min},
                    )
                )

    # Cross-train planning check 2: Section occupancy / headway overlaps
    for i in range(len(section_occupancies)):
        a = section_occupancies[i]
        for j in range(i + 1, len(section_occupancies)):
            b = section_occupancies[j]
            if a.schedule_id == b.schedule_id or a.section.id != b.section.id:
                continue

            sec = a.section
            headway = sec.headway_minutes

            if sec.track_type == "single":
                overlap_day = cyclic_distance_or_overlap(a.segments, b.segments, buffer_minutes=headway)
                if overlap_day is not None:
                    day_label = DAY_NAMES[overlap_day]
                    issues.append(
                        ValidationIssue(
                            severity="warning",
                            category="section_overlap",
                            code="SINGLE_LINE_SECTION_OVERLAP",
                            message=(
                                f"Planning check warning on single-line section {sec.code} ({day_label}): "
                                f"Train {a.train_number} ({a.direction}, {a.window_label}) overlaps within "
                                f"{headway}m headway with Train {b.train_number} ({b.direction}, {b.window_label})."
                            ),
                            train_schedule_id=a.schedule_id,
                            train_number=a.train_number,
                            other_train_schedule_id=b.schedule_id,
                            other_train_number=b.train_number,
                            section_code=sec.code,
                            day_of_week=day_label,
                            details={"track_type": sec.track_type, "headway_minutes": headway},
                        )
                    )
            else:
                # Double/multiple track: check same-direction headway and mid-section overtaking
                if a.direction != b.direction:
                    continue
                # Entry headway check: [dep, dep] with headway buffer
                a_entry = expand_weekly_intervals(a.dep_journey, a.dep_journey, a.running_days_mask)
                b_entry = expand_weekly_intervals(b.dep_journey, b.dep_journey, b.running_days_mask)
                entry_day = cyclic_distance_or_overlap(a_entry, b_entry, buffer_minutes=headway)

                a_exit = expand_weekly_intervals(a.arr_journey, a.arr_journey, a.running_days_mask)
                b_exit = expand_weekly_intervals(b.arr_journey, b.arr_journey, b.running_days_mask)
                exit_day = cyclic_distance_or_overlap(a_exit, b_exit, buffer_minutes=headway)

                # Overtake check: one train enters strictly earlier and exits strictly later than the other
                overtake_day = cyclic_distance_or_overlap(a.segments, b.segments, buffer_minutes=0)
                is_overtake = False
                if overtake_day is not None:
                    for _da, a_s, a_e in a.segments:
                        for _db, b_s, b_e in b.segments:
                            if (a_s < b_s and a_e > b_e) or (b_s < a_s and b_e > a_e):
                                is_overtake = True
                                break

                if entry_day is not None or exit_day is not None or is_overtake:
                    day_idx = entry_day if entry_day is not None else (exit_day if exit_day is not None else overtake_day)
                    day_label = DAY_NAMES[day_idx] if day_idx is not None else "Mon"
                    reason = "mid-section overtaking" if is_overtake else f"{headway}m directional headway"
                    issues.append(
                        ValidationIssue(
                            severity="warning",
                            category="section_overlap",
                            code="DOUBLE_LINE_HEADWAY_OR_OVERTAKE",
                            message=(
                                f"Planning check warning on {sec.track_type}-track section {sec.code} ({a.direction}, {day_label}): "
                                f"Train {a.train_number} ({a.window_label}) and Train {b.train_number} ({b.window_label}) "
                                f"trigger {reason} check."
                            ),
                            train_schedule_id=a.schedule_id,
                            train_number=a.train_number,
                            other_train_schedule_id=b.schedule_id,
                            other_train_number=b.train_number,
                            section_code=sec.code,
                            day_of_week=day_label,
                            details={"track_type": sec.track_type, "headway_minutes": headway, "overtake": is_overtake},
                        )
                    )

    error_count = sum(1 for item in issues if item.severity == "error")
    warning_count = sum(1 for item in issues if item.severity == "warning")

    return ValidationReport(
        version_id=version.id,
        version_code=version.version_code,
        is_planning_valid=error_count == 0,
        error_count=error_count,
        warning_count=warning_count,
        disclaimer=settings.PLANNING_DISCLAIMER,
        issues=issues,
    )
