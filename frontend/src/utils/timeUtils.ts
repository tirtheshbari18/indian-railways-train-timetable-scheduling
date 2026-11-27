export const DAY_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"] as const;

export function formatTime12h(timeStr: string | null | undefined): string {
  if (!timeStr) return "—";
  const parsed = parseHHMM(timeStr);
  if (parsed === null) return timeStr;
  const h24 = Math.floor(parsed / 60);
  const m = parsed % 60;
  const period = h24 >= 12 ? "PM" : "AM";
  const h12 = h24 % 12 === 0 ? 12 : h24 % 12;
  return `${String(h12).padStart(2, "0")}:${String(m).padStart(2, "0")} ${period}`;
}

export function formatDayTime(timeStr: string | null | undefined, dayOffset: number, use12h = true): string {
  if (!timeStr) return "—";
  const base = use12h ? formatTime12h(timeStr) : timeStr;
  return dayOffset > 0 ? `${base} (+${dayOffset}d)` : base;
}

export function formatRunningDays(mask: string): string {
  if (mask === "1111111") return "Daily";
  const active = DAY_LABELS.filter((_, idx) => mask[idx] === "1");
  return active.length > 0 ? active.join(", ") : "None";
}

export function parseHHMM(timeStr: string | null | undefined): number | null {
  if (!timeStr) return null;
  const parts = timeStr.split(":");
  if (parts.length !== 2) return null;
  const h = Number(parts[0]);
  const m = Number(parts[1]);
  if (!Number.isInteger(h) || !Number.isInteger(m) || h < 0 || h > 23 || m < 0 || m > 59) return null;
  return h * 60 + m;
}

export function toJourneyMinutes(timeStr: string | null | undefined, dayOffset: number): number | null {
  const base = parseHHMM(timeStr);
  if (base === null) return null;
  return dayOffset * 1440 + base;
}

export function validateScheduleClient(
  stops: Array<{
    stop_sequence: number;
    station_id: number;
    arrival_time: string | null;
    arrival_day_offset: number;
    departure_time: string | null;
    departure_day_offset: number;
    distance_km: number;
  }>
): string[] {
  const errors: string[] = [];
  if (stops.length < 2) {
    errors.push("A schedule must include at least 2 stops.");
    return errors;
  }

  let prevDep: number | null = null;
  let prevKm = -1;

  for (let i = 0; i < stops.length; i++) {
    const st = stops[i];
    const isFirst = i === 0;
    const isLast = i === stops.length - 1;
    const arr = toJourneyMinutes(st.arrival_time, st.arrival_day_offset);
    const dep = toJourneyMinutes(st.departure_time, st.departure_day_offset);

    if (isFirst && dep === null) {
      errors.push(`Stop ${st.stop_sequence}: origin must have a departure time.`);
    }
    if (isLast && arr === null) {
      errors.push(`Stop ${st.stop_sequence}: destination must have an arrival time.`);
    }
    if (!isFirst && !isLast && (arr === null || dep === null)) {
      errors.push(`Stop ${st.stop_sequence}: intermediate stop requires both arrival and departure.`);
    }
    if (arr !== null && dep !== null && dep < arr) {
      errors.push(`Stop ${st.stop_sequence}: departure cannot be earlier than arrival.`);
    }
    if (prevDep !== null && arr !== null && arr <= prevDep) {
      errors.push(`Stop ${st.stop_sequence}: arrival must be strictly after previous departure.`);
    }
    if (st.distance_km < prevKm) {
      errors.push(`Stop ${st.stop_sequence}: cumulative distance cannot decrease.`);
    }
    if (i > 0 && st.station_id === stops[i - 1].station_id) {
      errors.push(`Stop ${st.stop_sequence}: consecutive duplicate station is not allowed.`);
    }
    prevDep = dep;
    prevKm = st.distance_km;
  }
  return errors;
}
