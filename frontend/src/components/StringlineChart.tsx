import React from "react";
import type { Station, TrainSchedule } from "../types";
import { toJourneyMinutes } from "../utils/timeUtils";

interface Props {
  stations: Station[];
  schedules: TrainSchedule[];
}

const COLORS = ["#2563eb", "#059669", "#d97706", "#7c3aed", "#dc2626", "#0891b2"];

export const StringlineChart: React.FC<Props> = ({ stations, schedules }) => {
  if (stations.length === 0 || schedules.length === 0) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-6 text-center text-sm text-slate-500">
        Select a version with stations and active train schedules to render the planning time-distance graph.
      </div>
    );
  }

  const orderedStations = [...stations].sort((a, b) => a.km_from_origin - b.km_from_origin);
  const maxKm = Math.max(...orderedStations.map((s) => s.km_from_origin), 100);

  let maxMinutes = 1440;
  for (const sc of schedules) {
    for (const st of sc.stops) {
      const a = toJourneyMinutes(st.arrival_time, st.arrival_day_offset);
      const d = toJourneyMinutes(st.departure_time, st.departure_day_offset);
      if (a !== null && a > maxMinutes) maxMinutes = a;
      if (d !== null && d > maxMinutes) maxMinutes = d;
    }
  }
  const maxHours = Math.min(48, Math.max(24, Math.ceil(maxMinutes / 60 / 6) * 6));
  const chartMaxMin = maxHours * 60;

  const width = 920;
  const height = 340;
  const padLeft = 110;
  const padRight = 24;
  const padTop = 24;
  const padBottom = 38;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  const stationKmMap = new Map(orderedStations.map((s) => [s.id, s.km_from_origin]));
  const xForMin = (m: number) => padLeft + (m / chartMaxMin) * plotW;
  const yForKm = (km: number) => padTop + (km / maxKm) * plotH;

  const hourTicks: number[] = [];
  for (let h = 0; h <= maxHours; h += 3) {
    hourTicks.push(h);
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-slate-800">
            Time-Distance Planning Graph (Stringline Study View)
          </h3>
          <p className="text-xs text-slate-500">
            Plots journey time (including +1d overnight extension) vs corridor km. Study aid only.
          </p>
        </div>
        <div className="flex flex-wrap gap-3 text-xs">
          {schedules.map((sc, idx) => (
            <span key={sc.id} className="inline-flex items-center gap-1.5 font-medium text-slate-700">
              <span
                className="inline-block h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: COLORS[idx % COLORS.length] }}
              />
              {sc.train_number}
            </span>
          ))}
        </div>
      </div>

      <div className="overflow-x-auto">
        <svg viewBox={`0 0 ${width} ${height}`} className="w-full min-w-[680px]">
          {/* Horizontal station lines */}
          {orderedStations.map((stn) => {
            const y = yForKm(stn.km_from_origin);
            return (
              <g key={stn.id}>
                <line x1={padLeft} y1={y} x2={width - padRight} y2={y} stroke="#e2e8f0" strokeWidth="1" />
                <text x={padLeft - 8} y={y + 4} textAnchor="end" className="fill-slate-600 text-[10px] font-medium">
                  {stn.code} ({stn.km_from_origin}km)
                </text>
              </g>
            );
          })}

          {/* Vertical hour grid */}
          {hourTicks.map((h) => {
            const x = xForMin(h * 60);
            const isMidnight = h === 24;
            return (
              <g key={h}>
                <line
                  x1={x}
                  y1={padTop}
                  x2={x}
                  y2={height - padBottom}
                  stroke={isMidnight ? "#f59e0b" : "#f1f5f9"}
                  strokeDasharray={isMidnight ? "4 3" : undefined}
                  strokeWidth={isMidnight ? "1.5" : "1"}
                />
                <text
                  x={x}
                  y={height - 14}
                  textAnchor="middle"
                  className={`text-[10px] ${isMidnight ? "fill-amber-700 font-semibold" : "fill-slate-500"}`}
                >
                  {String(h % 24).padStart(2, "0")}:00{h >= 24 ? " (+1d)" : ""}
                </text>
              </g>
            );
          })}

          {/* Train path lines */}
          {schedules.map((sc, idx) => {
            const color = COLORS[idx % COLORS.length];
            const pts: Array<{ x: number; y: number }> = [];
            const sortedStops = [...sc.stops].sort((a, b) => a.stop_sequence - b.stop_sequence);
            for (const st of sortedStops) {
              const km = stationKmMap.get(st.station_id) ?? st.distance_km;
              const arr = toJourneyMinutes(st.arrival_time, st.arrival_day_offset);
              const dep = toJourneyMinutes(st.departure_time, st.departure_day_offset);
              if (arr !== null) pts.push({ x: xForMin(arr), y: yForKm(km) });
              if (dep !== null && dep !== arr) pts.push({ x: xForMin(dep), y: yForKm(km) });
            }
            if (pts.length < 2) return null;
            const pathD = pts.map((p, i) => `${i === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(" ");
            return (
              <g key={sc.id}>
                <path d={pathD} fill="none" stroke={color} strokeWidth="2.2" strokeLinejoin="round" />
                {pts.map((p, i) => (
                  <circle key={i} cx={p.x} cy={p.y} r="3" fill={color} />
                ))}
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
};
