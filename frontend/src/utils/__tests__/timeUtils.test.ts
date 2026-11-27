import { describe, expect, it } from "vitest";
import { formatDayTime, formatRunningDays, formatTime12h, toJourneyMinutes, validateScheduleClient } from "../timeUtils";

describe("timeUtils overnight and weekday helpers", () => {
  it("formats 12-hour AM/PM and overnight +Nd times accurately", () => {
    expect(formatTime12h("17:00")).toBe("05:00 PM");
    expect(formatTime12h("00:25")).toBe("12:25 AM");
    expect(formatDayTime("01:15", 1, true)).toBe("01:15 AM (+1d)");
    expect(formatDayTime("01:15", 1, false)).toBe("01:15 (+1d)");
    expect(formatDayTime("22:30", 0, false)).toBe("22:30");
    expect(formatDayTime(null, 0)).toBe("—");
  });

  it("formats running day masks", () => {
    expect(formatRunningDays("1111111")).toBe("Daily");
    expect(formatRunningDays("1010100")).toBe("Mon, Wed, Fri");
  });

  it("computes journey minutes across midnight", () => {
    const depNight = toJourneyMinutes("23:30", 0);
    const arrMorning = toJourneyMinutes("01:15", 1);
    expect(depNight).toBe(1410);
    expect(arrMorning).toBe(1515);
    expect((arrMorning ?? 0) - (depNight ?? 0)).toBe(105);
  });

  it("validates overnight schedules and catches impossible times", () => {
    const validOvernight = validateScheduleClient([
      {
        stop_sequence: 1,
        station_id: 1,
        arrival_time: null,
        arrival_day_offset: 0,
        departure_time: "23:10",
        departure_day_offset: 0,
        distance_km: 0,
      },
      {
        stop_sequence: 2,
        station_id: 2,
        arrival_time: "01:05",
        arrival_day_offset: 1,
        departure_time: null,
        departure_day_offset: 1,
        distance_km: 78,
      },
    ]);
    expect(validOvernight).toEqual([]);

    const impossible = validateScheduleClient([
      {
        stop_sequence: 1,
        station_id: 1,
        arrival_time: null,
        arrival_day_offset: 0,
        departure_time: "23:10",
        departure_day_offset: 0,
        distance_km: 0,
      },
      {
        stop_sequence: 2,
        station_id: 2,
        arrival_time: "01:05",
        arrival_day_offset: 0, // forgot +1d!
        departure_time: null,
        departure_day_offset: 0,
        distance_km: 78,
      },
    ]);
    expect(impossible.length).toBeGreaterThan(0);
  });
});
