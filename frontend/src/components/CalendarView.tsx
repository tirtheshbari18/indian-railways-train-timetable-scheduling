import React, { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { CalendarResponse } from "../types";
import { DAY_LABELS } from "../utils/timeUtils";

interface Props {
  versionId: number;
}

export const CalendarView: React.FC<Props> = ({ versionId }) => {
  const [startDate, setStartDate] = useState<string>("2026-02-02");
  const [days, setDays] = useState<number>(14);
  const [data, setData] = useState<CalendarResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!versionId) return;
    let active = true;
    setLoading(true);
    setError(null);
    api
      .getCalendar(versionId, startDate, days)
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err) => {
        if (active) setError(err instanceof ApiError ? err.message : "Failed to load calendar.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [versionId, startDate, days]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div>
          <h2 className="text-base font-bold text-slate-900">Weekly & Date-Range Study Calendar</h2>
          <p className="text-xs text-slate-500">
            Origin departures by weekday and projected date range based on running-day masks.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
          />
          <select
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
          >
            <option value={7}>7 Days</option>
            <option value={14}>14 Days</option>
            <option value={28}>28 Days</option>
          </select>
        </div>
      </div>

      {loading && <div className="rounded-xl bg-white p-6 text-sm text-slate-500">Loading calendar projection...</div>}
      {error && <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">{error}</div>}

      {!loading && !error && data && (
        <>
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <h3 className="mb-3 text-sm font-semibold text-slate-800">Weekly Running-Day Matrix</h3>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-7">
              {DAY_LABELS.map((day) => {
                const list = data.weekday_matrix[day] || [];
                return (
                  <div key={day} className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                    <div className="mb-2 flex items-center justify-between border-b border-slate-200 pb-1">
                      <span className="text-xs font-bold text-slate-800">{day}</span>
                      <span className="rounded bg-indigo-100 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-700">
                        {list.length}
                      </span>
                    </div>
                    <div className="space-y-1.5">
                      {list.length === 0 ? (
                        <div className="text-[11px] text-slate-400">No departures</div>
                      ) : (
                        list.map((tr) => (
                          <div key={tr.train_schedule_id} className="rounded border border-slate-200 bg-white p-1.5 text-[11px]">
                            <div className="font-bold text-slate-900">{tr.train_number}</div>
                            <div className="text-slate-600">
                              {tr.origin_code} → {tr.destination_code}
                            </div>
                            <div className="font-mono text-[10px] text-slate-500">
                              {tr.origin_departure || "—"} – {tr.dest_arrival || "—"}
                              {tr.dest_day_offset > 0 ? ` (+${tr.dest_day_offset}d)` : ""}
                            </div>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <h3 className="mb-3 text-sm font-semibold text-slate-800">Projected Date Grid ({days} Days)</h3>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 md:grid-cols-4 lg:grid-cols-7">
              {data.calendar_days.map((d) => (
                <div key={d.date} className="rounded-lg border border-slate-200 p-2.5">
                  <div className="mb-1.5 flex items-center justify-between text-xs">
                    <span className="font-semibold text-slate-800">{d.date}</span>
                    <span className="text-slate-500">{d.weekday}</span>
                  </div>
                  <div className="space-y-1">
                    {d.trains.map((tr) => (
                      <div key={tr.train_schedule_id} className="rounded bg-slate-100 px-2 py-1 text-[11px]">
                        <span className="font-semibold text-slate-900">{tr.train_number}</span>{" "}
                        <span className="font-mono text-slate-600">{tr.origin_departure}</span>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
};
