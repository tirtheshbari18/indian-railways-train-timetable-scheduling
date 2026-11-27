from app.models.network import Station
from app.models.timetable import ScheduleStop, TimetableVersion, Train, TrainSchedule
from app.services.time_math import (
    WEEK_MINUTES,
    cyclic_distance_or_overlap,
    expand_weekly_intervals,
    to_journey_minutes,
)
from app.services.validation import validate_timetable_version


def test_overnight_sunday_to_monday_wrap_overlap():
    """
    Train A departs Sunday (index 6) at 23:30 and reaches station at 01:00 (+1d, i.e., Monday 01:00).
    Train B occupies the same resource on Monday (index 0) from 00:45 to 01:15.
    Cyclic weekly expansion must detect the overlap on Monday morning.
    """
    a_start = to_journey_minutes("23:30", 0)
    a_end = to_journey_minutes("01:00", 1)
    assert a_start is not None and a_end is not None and a_end > a_start

    # Running only on Sunday: mask "0000001"
    a_segments = expand_weekly_intervals(a_start, a_end, "0000001")
    # Split across WEEK_MINUTES = 10080
    assert len(a_segments) == 2
    assert a_segments[0][2] == WEEK_MINUTES
    assert a_segments[1][1] == 0

    b_start = to_journey_minutes("00:45", 0)
    b_end = to_journey_minutes("01:15", 0)
    assert b_start is not None and b_end is not None
    # Running only on Monday: mask "1000000"
    b_segments = expand_weekly_intervals(b_start, b_end, "1000000")

    overlap_day = cyclic_distance_or_overlap(a_segments, b_segments, buffer_minutes=0)
    assert overlap_day is not None


def test_disjoint_weekdays_do_not_conflict():
    """
    Identical times on Mon/Wed/Fri vs Tue/Thu/Sat should not overlap when journey stays same day.
    """
    start = to_journey_minutes("10:00", 0)
    end = to_journey_minutes("11:00", 0)
    assert start is not None and end is not None
    mwf = expand_weekly_intervals(start, end, "1010100")
    tts = expand_weekly_intervals(start, end, "0101010")
    assert cyclic_distance_or_overlap(mwf, tts, buffer_minutes=10) is None


def test_overnight_shift_causes_next_day_conflict_only(db_session):
    """
    Train 1 runs Monday night (1000000) 23:00 -> Tuesday 01:30 (+1d) on single-line SEC-CD.
    Train 2 runs Tuesday morning (0100000) 01:10 -> 02:10 on SEC-CD in opposite direction.
    Validation must flag SINGLE_LINE_SECTION_OVERLAP even though masks '1000000' and '0100000' share no origin bit!
    """
    stations = {s.code: s for s in db_session.query(Station).all()}
    t1 = Train(train_number="99001", name="Night Study Up", service_type="express", running_days_mask="1000000")
    t2 = Train(train_number="99002", name="Early Study Down", service_type="express", running_days_mask="0100000")
    db_session.add_all([t1, t2])
    db_session.flush()

    ver = TimetableVersion(version_code="TT-OVERNIGHT-TEST", title="Overnight Test", status="draft")
    db_session.add(ver)
    db_session.flush()

    s1 = TrainSchedule(version_id=ver.id, train_id=t1.id, running_days_mask="1000000", is_active=True)
    s2 = TrainSchedule(version_id=ver.id, train_id=t2.id, running_days_mask="0100000", is_active=True)
    db_session.add_all([s1, s2])
    db_session.flush()

    # SIM-C -> SIM-D is single-line SEC-CD (84 km)
    db_session.add_all(
        [
            ScheduleStop(
                train_schedule_id=s1.id,
                stop_sequence=1,
                station_id=stations["SIM-C"].id,
                departure_time="23:00",
                departure_day_offset=0,
                platform_number="PF-1",
                distance_km=0.0,
            ),
            ScheduleStop(
                train_schedule_id=s1.id,
                stop_sequence=2,
                station_id=stations["SIM-D"].id,
                arrival_time="01:30",
                arrival_day_offset=1,
                platform_number="PF-1",
                distance_km=84.0,
            ),
            ScheduleStop(
                train_schedule_id=s2.id,
                stop_sequence=1,
                station_id=stations["SIM-D"].id,
                departure_time="01:10",
                departure_day_offset=0,
                platform_number="PF-2",
                distance_km=0.0,
            ),
            ScheduleStop(
                train_schedule_id=s2.id,
                stop_sequence=2,
                station_id=stations["SIM-C"].id,
                arrival_time="02:20",
                arrival_day_offset=0,
                platform_number="PF-2",
                distance_km=84.0,
            ),
        ]
    )
    db_session.commit()

    report = validate_timetable_version(db_session, ver)
    codes = {issue.code for issue in report.issues}
    assert "SINGLE_LINE_SECTION_OVERLAP" in codes
    assert "PLANNING CHECK ONLY" in report.disclaimer


def test_impossible_times_min_halt_and_speed_checks(db_session):
    stations = {s.code: s for s in db_session.query(Station).all()}
    tr = Train(train_number="99099", name="Invalid Timing Test", service_type="express", running_days_mask="1111111")
    db_session.add(tr)
    db_session.flush()

    ver = TimetableVersion(version_code="TT-INVALID-TEST", title="Invalid Rules Test", status="draft")
    db_session.add(ver)
    db_session.flush()

    sc = TrainSchedule(version_id=ver.id, train_id=tr.id, running_days_mask="1111111", is_active=True)
    db_session.add(sc)
    db_session.flush()

    # Stop 1->2: 10 min for 78 km (468 km/h -> exceeds 130 km/h and min_running_minutes 36)
    # Stop 2: arrival 06:10, departure 06:05 (DEPARTURE_BEFORE_ARRIVAL)
    # Stop 3: platform PF-99 (> platform_count)
    db_session.add_all(
        [
            ScheduleStop(
                train_schedule_id=sc.id,
                stop_sequence=1,
                station_id=stations["SIM-A"].id,
                departure_time="06:00",
                departure_day_offset=0,
                platform_number="PF-1",
                distance_km=0.0,
            ),
            ScheduleStop(
                train_schedule_id=sc.id,
                stop_sequence=2,
                station_id=stations["SIM-B"].id,
                arrival_time="06:10",
                arrival_day_offset=0,
                departure_time="06:05",
                departure_day_offset=0,
                platform_number="PF-1",
                distance_km=78.0,
            ),
            ScheduleStop(
                train_schedule_id=sc.id,
                stop_sequence=3,
                station_id=stations["SIM-C"].id,
                arrival_time="07:00",
                arrival_day_offset=0,
                platform_number="PF-99",
                distance_km=154.0,
            ),
        ]
    )
    db_session.commit()

    report = validate_timetable_version(db_session, ver)
    codes = {issue.code for issue in report.issues}
    assert not report.is_planning_valid
    assert "EXCEEDS_MAX_PLANNING_SPEED" in codes
    assert "BELOW_SECTION_MIN_RUNTIME" in codes
    assert "DEPARTURE_BEFORE_ARRIVAL" in codes
    assert "INVALID_PLATFORM_NUMBER" in codes
