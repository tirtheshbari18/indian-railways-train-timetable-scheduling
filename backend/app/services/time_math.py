
DAY_MINUTES = 1440
WEEK_MINUTES = 7 * DAY_MINUTES
DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def parse_hhmm(time_str: str) -> int:
    parts = time_str.split(":")
    if len(parts) != 2:
        raise ValueError(f"Invalid HH:MM time: {time_str}")
    hours, minutes = int(parts[0]), int(parts[1])
    if not (0 <= hours <= 23 and 0 <= minutes <= 59):
        raise ValueError(f"Time out of range: {time_str}")
    return hours * 60 + minutes


def to_journey_minutes(time_str: str | None, day_offset: int) -> int | None:
    if time_str is None:
        return None
    return day_offset * DAY_MINUTES + parse_hhmm(time_str)


def format_day_time(time_str: str | None, day_offset: int) -> str:
    if time_str is None:
        return "—"
    return f"{time_str} (+{day_offset}d)" if day_offset > 0 else time_str


def active_day_indices(running_days_mask: str) -> list[int]:
    return [idx for idx, ch in enumerate(running_days_mask) if ch == "1"]


def format_running_days(running_days_mask: str) -> str:
    if running_days_mask == "1111111":
        return "Daily"
    days = [DAY_NAMES[i] for i in active_day_indices(running_days_mask)]
    return ", ".join(days) if days else "None"


def expand_weekly_intervals(
    start_journey_min: int,
    end_journey_min: int,
    running_days_mask: str,
) -> list[tuple[int, int, int]]:
    """
    Expand a journey-relative interval [start_journey_min, end_journey_min] across all active
    weekdays in a cyclic 7-day (10080-minute) planning week.

    Returns tuples of (start_day_idx_of_event, wrapped_start_min, wrapped_end_min).
    Intervals crossing Sunday 23:59 -> Monday 00:00 are split cleanly at WEEK_MINUTES
    so overnight week-boundary overlaps are always caught.
    """
    if end_journey_min < start_journey_min:
        return []

    duration = end_journey_min - start_journey_min
    if duration >= WEEK_MINUTES:
        # Spans an entire week or more; covers every day.
        return [(d, 0, WEEK_MINUTES) for d in active_day_indices(running_days_mask)]

    segments: list[tuple[int, int, int]] = []
    for origin_day in active_day_indices(running_days_mask):
        abs_start = origin_day * DAY_MINUTES + start_journey_min

        norm_start = abs_start % WEEK_MINUTES
        norm_end = norm_start + duration
        event_day = (norm_start // DAY_MINUTES) % 7

        if norm_end <= WEEK_MINUTES:
            segments.append((event_day, norm_start, norm_end))
        else:
            segments.append((event_day, norm_start, WEEK_MINUTES))
            overflow = norm_end - WEEK_MINUTES
            segments.append(((event_day + (WEEK_MINUTES - norm_start) // DAY_MINUTES) % 7, 0, overflow))
    return segments


def intervals_overlap(a_start: int, a_end: int, b_start: int, b_end: int, buffer_minutes: int = 0) -> bool:
    """Return True if [a_start, a_end] and [b_start, b_end] overlap or lie closer than buffer_minutes."""
    return (a_start < b_end + buffer_minutes) and (b_start < a_end + buffer_minutes)


def cyclic_distance_or_overlap(
    a_segments: list[tuple[int, int, int]],
    b_segments: list[tuple[int, int, int]],
    buffer_minutes: int = 0,
) -> int | None:
    """
    Check if any weekly segment from A overlaps any weekly segment from B within buffer_minutes.
    Returns the earliest day index (0..6) of overlap if found, else None.
    """
    for day_a, a_s, a_e in a_segments:
        for _day_b, b_s, b_e in b_segments:
            if intervals_overlap(a_s, a_e, b_s, b_e, buffer_minutes=buffer_minutes):
                return day_a
            # Handle buffer wrap-around across WEEK_MINUTES boundary
            if buffer_minutes > 0:
                if intervals_overlap(a_s, a_e, b_s - WEEK_MINUTES, b_e - WEEK_MINUTES, buffer_minutes):
                    return day_a
                if intervals_overlap(a_s - WEEK_MINUTES, a_e - WEEK_MINUTES, b_s, b_e, buffer_minutes):
                    return day_a
    return None
