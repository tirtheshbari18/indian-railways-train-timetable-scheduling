import React, { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { Station, StationBoardResponse } from "../types";
import { formatDayTime, formatRunningDays } from "../utils/timeUtils";

interface Props {
  versionId: number;
  stations: Station[];
}

export const StationBoardView: React.FC<Props> = ({ versionId, stations }) => {
  const [selectedStationId, setSelectedStationId] = useState<number>(stations[0]?.id ?? 0);
  const [board, setBoard] = useState<StationBoardResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedStationId && stations.length > 0) {
      setSelectedStationId(stations[0].id);
    }
  }, [stations, selectedStationId]);

  useEffect(() => {
    if (!versionId || !selectedStationId) return;
    let active = true;
    setLoading(true);
    setError(null);
    api
      .getStationBoard(versionId, selectedStationId)
      .then((res) => {
        if (active) setBoard(res);
      })
      .catch((err) => {
        if (active) setError(err instanceof ApiError ? err.message : "Failed to load station board.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [versionId, selectedStationId]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div>
          <h2 className="text-base font-bold text-slate-900">Station-Wise Study Timetable</h2>
          <p className="text-xs text-slate-500">
            View planned arrivals, departures, halts, and platform assignments at a selected station.
          </p>
        </div>
        <select
          value={selectedStationId}
          onChange={(e) => setSelectedStationId(Number(e.target.value))}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-800"
        >
          {stations.map((s) => (
            <option key={s.id} value={s.id}>
              {s.code} — {s.name} ({s.platform_count} PF)
            </option>
          ))}
        </select>
      </div>

      {loading && <div className="rounded-xl bg-white p-6 text-sm text-slate-500">Loading station board...</div>}
      {error && <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">{error}</div>}

      {!loading && !error && board && (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
          {board.entries.length === 0 ? (
            <div className="p-8 text-center text-sm text-slate-500">
              No active trains halt at {board.station.code} in version {board.version_code}.
            </div>
          ) : (
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-600">
                <tr>
                  <th className="px-4 py-3">Train</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Arrival</th>
                  <th className="px-4 py-3">Departure</th>
                  <th className="px-4 py-3">Halt</th>
                  <th className="px-4 py-3">Platform</th>
                  <th className="px-4 py-3">Running Days</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {board.entries.map((row) => (
                  <tr key={`${row.train_schedule_id}-${row.stop_sequence}`} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">{row.train_number}</div>
                      <div className="text-xs text-slate-500">{row.train_name}</div>
                    </td>
                    <td className="px-4 py-3 capitalize text-slate-700">{row.service_type.replace("_", " ")}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex rounded-full px-2 py-0.5 text-xs font-semibold capitalize ${
                          row.role_at_station === "origin"
                            ? "bg-emerald-50 text-emerald-700"
                            : row.role_at_station === "destination"
                              ? "bg-indigo-50 text-indigo-700"
                              : "bg-slate-100 text-slate-700"
                        }`}
                      >
                        {row.role_at_station}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-800">
                      {formatDayTime(row.arrival_time, row.arrival_day_offset)}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-800">
                      {formatDayTime(row.departure_time, row.departure_day_offset)}
                    </td>
                    <td className="px-4 py-3 text-slate-700">
                      {row.halt_minutes !== null ? `${row.halt_minutes} min` : "—"}
                    </td>
                    <td className="px-4 py-3 font-medium text-slate-800">{row.platform_number || "—"}</td>
                    <td className="px-4 py-3 text-xs text-slate-600">{formatRunningDays(row.running_days_mask)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  );
};
