import React, { useEffect, useState } from "react";
import { Radio, Search } from "lucide-react";
import { api, ApiError } from "../api";
import type { BetweenStationsResponse, LiveTrainStatus, Station, Train, TrainCategory } from "../types";
import { formatDayTime, formatRunningDays } from "../utils/timeUtils";

interface Props {
  versionId: number;
  stations: Station[];
}

export const SearchAndRoutesView: React.FC<Props> = ({ versionId, stations }) => {
  const [fromCode, setFromCode] = useState(stations[0]?.code ?? "SIM-A");
  const [toCode, setToCode] = useState(stations[stations.length - 1]?.code ?? "SIM-E");
  const [journeyDate, setJourneyDate] = useState("");
  const [includePassThrough, setIncludePassThrough] = useState(false);
  const [betweenRes, setBetweenRes] = useState<BetweenStationsResponse | null>(null);
  const [betweenErr, setBetweenErr] = useState<string | null>(null);

  const [trainQuery, setTrainQuery] = useState("");
  const [serviceFilter, setServiceFilter] = useState("");
  const [page, setPage] = useState(1);
  const [trainSearchRes, setTrainSearchRes] = useState<{ total: number; items: Train[] }>({ total: 0, items: [] });
  const [categories, setCategories] = useState<TrainCategory[]>([]);

  const [liveTrainNo, setLiveTrainNo] = useState("");
  const [liveStatus, setLiveStatus] = useState<LiveTrainStatus | null>(null);
  const [liveErr, setLiveErr] = useState<string | null>(null);

  useEffect(() => {
    api.listCategories().then(setCategories).catch(() => {});
  }, []);

  useEffect(() => {
    api
      .searchTrains({ q: trainQuery, service_type: serviceFilter || undefined, page, page_size: 15 })
      .then((res) => setTrainSearchRes({ total: res.total, items: res.items }))
      .catch(() => {});
  }, [trainQuery, serviceFilter, page]);

  const handleBetweenSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    setBetweenErr(null);
    try {
      const res = await api.betweenStations({
        from_code: fromCode,
        to_code: toCode,
        version_id: versionId || undefined,
        journey_date: journeyDate || undefined,
        include_pass_through: includePassThrough,
      });
      setBetweenRes(res);
    } catch (err) {
      setBetweenErr(err instanceof ApiError ? err.message : "Search failed.");
      setBetweenRes(null);
    }
  };

  const handleLiveCheck = async (tno: string) => {
    if (!tno.trim()) return;
    setLiveErr(null);
    setLiveTrainNo(tno);
    try {
      const res = await api.getLiveStatus(tno.trim());
      setLiveStatus(res);
    } catch (err) {
      setLiveErr(err instanceof ApiError ? err.message : "Live lookup failed.");
      setLiveStatus(null);
    }
  };

  return (
    <div className="space-y-6">
      {/* Trains Between Stations */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-base font-bold text-slate-900">Trains Between Stations Search</h2>
        <p className="mt-0.5 text-xs text-slate-500">
          Matches ordered route directionality, overnight weekday shifts, and stopping vs pass-through flags.
          Timings shown in 12-hour AM/PM format.
        </p>

        <form onSubmit={handleBetweenSearch} className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-5">
          <input
            type="text"
            required
            value={fromCode}
            onChange={(e) => setFromCode(e.target.value.toUpperCase())}
            placeholder="From Code (e.g. SIM-A)"
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium uppercase"
          />
          <input
            type="text"
            required
            value={toCode}
            onChange={(e) => setToCode(e.target.value.toUpperCase())}
            placeholder="To Code (e.g. SIM-E)"
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium uppercase"
          />
          <input
            type="date"
            value={journeyDate}
            onChange={(e) => setJourneyDate(e.target.value)}
            title="Optional journey date"
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <label className="inline-flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-700">
            <input
              type="checkbox"
              checked={includePassThrough}
              onChange={(e) => setIncludePassThrough(e.target.checked)}
            />
            Include pass-through
          </label>
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            <Search className="h-4 w-4" /> Find Trains
          </button>
        </form>

        {betweenErr && (
          <div className="mt-3 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
            {betweenErr}
          </div>
        )}

        {betweenRes && (
          <div className="mt-4 space-y-3">
            <div className="rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-700">
              <strong>{betweenRes.total_results}</strong> verified results in <strong>{betweenRes.version_code}</strong> —{" "}
              {betweenRes.notice}
            </div>
            {betweenRes.results.length > 0 && (
              <div className="overflow-x-auto rounded-lg border border-slate-200">
                <table className="min-w-full divide-y divide-slate-200 text-xs">
                  <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                    <tr>
                      <th className="px-3 py-2">Train</th>
                      <th className="px-3 py-2">Route</th>
                      <th className="px-3 py-2">Departure</th>
                      <th className="px-3 py-2">Arrival</th>
                      <th className="px-3 py-2">Dist / Dur</th>
                      <th className="px-3 py-2">Platforms</th>
                      <th className="px-3 py-2">Days</th>
                      <th className="px-3 py-2">Live</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {betweenRes.results.map((r) => (
                      <tr key={r.train_schedule_id}>
                        <td className="px-3 py-2">
                          <div className="font-bold text-slate-900">{r.train_number}</div>
                          <div className="text-slate-600">{r.train_name}</div>
                        </td>
                        <td className="px-3 py-2">
                          {r.origin_station_code} → {r.destination_station_code}
                          <div className="text-[11px] text-slate-500">{r.intermediate_stops_count} stops between</div>
                        </td>
                        <td className="px-3 py-2 font-mono">
                          {formatDayTime(r.from_departure_time, r.from_departure_day_offset, true)}
                        </td>
                        <td className="px-3 py-2 font-mono">
                          {formatDayTime(r.to_arrival_time, r.to_arrival_day_offset, true)}
                        </td>
                        <td className="px-3 py-2">
                          {r.segment_distance_km} km
                          {r.segment_duration_minutes != null && (
                            <div className="text-slate-500">
                              {Math.floor(r.segment_duration_minutes / 60)}h {r.segment_duration_minutes % 60}m
                            </div>
                          )}
                        </td>
                        <td className="px-3 py-2">
                          {r.from_platform || "Not Available"} → {r.to_platform || "Not Available"}
                          <div className="text-[10px] text-slate-500">({r.from_platform_status})</div>
                        </td>
                        <td className="px-3 py-2">{formatRunningDays(r.running_days_mask)}</td>
                        <td className="px-3 py-2">
                          <button
                            type="button"
                            onClick={() => handleLiveCheck(r.train_number)}
                            className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-50"
                          >
                            <Radio className="h-3 w-3 text-indigo-600" /> Status
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Live Status Adapter Panel */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-bold text-slate-900">Live Running Status Adapter (CRIS / NTES)</h3>
            <p className="text-xs text-slate-500">
              Separates verified live running feeds from scheduled timetables. Never simulates fake GPS movement.
            </p>
          </div>
          <div className="flex gap-2">
            <input
              type="text"
              value={liveTrainNo}
              onChange={(e) => setLiveTrainNo(e.target.value)}
              placeholder="Train number..."
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
            <button
              type="button"
              onClick={() => handleLiveCheck(liveTrainNo)}
              className="rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-700"
            >
              Check Live Feed
            </button>
          </div>
        </div>
        {liveErr && <div className="mt-3 text-xs text-rose-700">{liveErr}</div>}
        {liveStatus && (
          <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
            <div>
              <strong>{liveStatus.train_number}</strong> — {liveStatus.train_name} ({liveStatus.journey_date})
            </div>
            <div className="mt-1">
              Status: <strong>{liveStatus.running_status}</strong> | Provider:{" "}
              <code>{liveStatus.source_provider}</code> | Live Verified:{" "}
              <strong>{liveStatus.is_live_verified ? "Yes" : "No"}</strong>
            </div>
            <div className="mt-1">{liveStatus.notice}</div>
          </div>
        )}
      </div>

      {/* Paginated All Trains Directory + Categories */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-bold text-slate-900">
              Train Directory (Server-Paginated — {trainSearchRes.total} records in DB)
            </h3>
            <p className="text-xs text-slate-500">
              {categories.length} Indian Railways service categories registered (Express, Superfast, Rajdhani, Vande Bharat, EMU, MEMU, DEMU, Festival Specials, etc.).
            </p>
          </div>
          <div className="flex gap-2">
            <input
              type="text"
              value={trainQuery}
              onChange={(e) => {
                setPage(1);
                setTrainQuery(e.target.value);
              }}
              placeholder="Search number or name..."
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
            <select
              value={serviceFilter}
              onChange={(e) => {
                setPage(1);
                setServiceFilter(e.target.value);
              }}
              className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
            >
              <option value="">All Service Types</option>
              <option value="superfast">Superfast</option>
              <option value="express">Express</option>
              <option value="passenger">Passenger</option>
              <option value="emu">EMU</option>
              <option value="freight_study">Freight Study</option>
            </select>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-left font-semibold text-slate-600">
              <tr>
                <th className="px-3 py-2">Number</th>
                <th className="px-3 py-2">Name</th>
                <th className="px-3 py-2">Type</th>
                <th className="px-3 py-2">Frequency</th>
                <th className="px-3 py-2">Days</th>
                <th className="px-3 py-2">Provenance</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {trainSearchRes.items.map((t) => (
                <tr key={t.id}>
                  <td className="px-3 py-2 font-bold text-slate-900">{t.train_number}</td>
                  <td className="px-3 py-2 text-slate-800">{t.name}</td>
                  <td className="px-3 py-2 capitalize">{t.service_type.replace("_", " ")}</td>
                  <td className="px-3 py-2 capitalize">{t.frequency_type || "daily"}</td>
                  <td className="px-3 py-2">{formatRunningDays(t.running_days_mask)}</td>
                  <td className="px-3 py-2 font-mono text-[11px] text-slate-500">{t.provenance}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
