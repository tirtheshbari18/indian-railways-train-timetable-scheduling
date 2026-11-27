import React, { useEffect, useState } from "react";
import { Activity, Database, Globe2, Route } from "lucide-react";
import { api, ApiError } from "../api";
import type {
  DatasetCoverage,
  DataSource,
  OperationalEvent,
  RailwayDistance,
  RailwayZone,
  Station,
  User,
} from "../types";

interface Props {
  versionId: number;
  stations: Station[];
  currentUser: User;
}

export const ZonesOperationsView: React.FC<Props> = ({ versionId, stations, currentUser }) => {
  const [subTab, setSubTab] = useState<"zones" | "distances" | "operations" | "coverage">("zones");
  const [zones, setZones] = useState<RailwayZone[]>([]);
  const [distances, setDistances] = useState<RailwayDistance[]>([]);
  const [events, setEvents] = useState<OperationalEvent[]>([]);
  const [sources, setSources] = useState<DataSource[]>([]);
  const [coverage, setCoverage] = useState<DatasetCoverage | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const [fromStn, setFromStn] = useState<number>(stations[0]?.id ?? 0);
  const [toStn, setToStn] = useState<number>(stations[1]?.id ?? stations[0]?.id ?? 0);
  const [lineId, setLineId] = useState("MAIN-LINE");
  const [distKm, setDistKm] = useState("50");
  const [isReversal, setIsReversal] = useState(false);

  const loadAll = async () => {
    try {
      const [z, d, ev, src, cov] = await Promise.all([
        api.listZones(),
        api.listDistances(),
        api.listOperations(versionId || undefined),
        api.listDataSources(),
        api.getCoverage(),
      ]);
      setZones(z);
      setDistances(d);
      setEvents(ev);
      setSources(src);
      setCoverage(cov);
    } catch {
      // handled per action
    }
  };

  useEffect(() => {
    loadAll();
  }, [versionId]);

  const handleAnalyzeOps = async () => {
    if (!versionId) return;
    setMsg(null);
    try {
      const res = await api.analyzeOperations(versionId);
      setEvents(res);
      setMsg(`Analyzed ${res.length} timetable-derived operational possibilities.`);
    } catch (err) {
      setMsg(err instanceof ApiError ? err.message : "Failed to analyze operations.");
    }
  };

  const handleAddDistance = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      await api.createDistance({
        from_station_id: fromStn,
        to_station_id: toStn,
        line_identifier: lineId.trim() || "MAIN-LINE",
        distance_km: Number(distKm),
        is_route_reversal: isReversal,
        source_name: "USER_ENTERED_CHAINAGE",
      });
      setDistances(await api.listDistances());
      setMsg("Railway chainage distance recorded.");
    } catch (err) {
      setMsg(err instanceof ApiError ? err.message : "Failed to save distance.");
    }
  };

  const canEdit = currentUser.role === "admin" || currentUser.role === "planner";

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => setSubTab("zones")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold ${
            subTab === "zones" ? "bg-indigo-600 text-white" : "border border-slate-300 bg-white text-slate-700"
          }`}
        >
          <Globe2 className="h-3.5 w-3.5" /> IR Zones & Divisions ({zones.length})
        </button>
        <button
          type="button"
          onClick={() => setSubTab("distances")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold ${
            subTab === "distances" ? "bg-indigo-600 text-white" : "border border-slate-300 bg-white text-slate-700"
          }`}
        >
          <Route className="h-3.5 w-3.5" /> Railway Distances ({distances.length})
        </button>
        <button
          type="button"
          onClick={() => setSubTab("operations")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold ${
            subTab === "operations" ? "bg-indigo-600 text-white" : "border border-slate-300 bg-white text-slate-700"
          }`}
        >
          <Activity className="h-3.5 w-3.5" /> Crossings & Overtakes ({events.length})
        </button>
        <button
          type="button"
          onClick={() => setSubTab("coverage")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold ${
            subTab === "coverage" ? "bg-indigo-600 text-white" : "border border-slate-300 bg-white text-slate-700"
          }`}
        >
          <Database className="h-3.5 w-3.5" /> Data Coverage & Sources
        </button>
      </div>

      {msg && (
        <div className="rounded-xl border border-indigo-200 bg-indigo-50 p-3 text-xs font-medium text-indigo-900">
          {msg}
        </div>
      )}

      {subTab === "zones" && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {zones.map((z) => (
            <div key={z.id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="flex items-center justify-between">
                <span
                  className="inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-xs font-bold text-white"
                  style={{ backgroundColor: z.color_hex }}
                >
                  {z.code}
                </span>
                <span className="text-[11px] text-slate-500">HQ: {z.headquarters}</span>
              </div>
              <div className="mt-2 text-sm font-bold text-slate-900">{z.name}</div>
              <div className="mt-1 text-xs text-slate-600">
                Loaded DB Stations: <strong>{z.station_count}</strong> | Divisions: <strong>{z.divisions.length}</strong>
              </div>
              {z.divisions.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1">
                  {z.divisions.map((d) => (
                    <span key={d.id} className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-700">
                      {d.code} ({d.name})
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {subTab === "distances" && (
        <div className="space-y-4">
          {canEdit && (
            <form onSubmit={handleAddDistance} className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-6">
              <select value={fromStn} onChange={(e) => setFromStn(Number(e.target.value))} className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs">
                {stations.map((s) => (
                  <option key={s.id} value={s.id}>From: {s.code}</option>
                ))}
              </select>
              <select value={toStn} onChange={(e) => setToStn(Number(e.target.value))} className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs">
                {stations.map((s) => (
                  <option key={s.id} value={s.id}>To: {s.code}</option>
                ))}
              </select>
              <input value={lineId} onChange={(e) => setLineId(e.target.value)} placeholder="Line ID" className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs" />
              <input type="number" step="0.1" value={distKm} onChange={(e) => setDistKm(e.target.value)} placeholder="Km" className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs" />
              <label className="inline-flex items-center gap-1.5 text-xs text-slate-700">
                <input type="checkbox" checked={isReversal} onChange={(e) => setIsReversal(e.target.checked)} />
                Route Reversal
              </label>
              <button type="submit" className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white">
                Add Chainage
              </button>
            </form>
          )}
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                <tr>
                  <th className="px-4 py-2.5">From</th>
                  <th className="px-4 py-2.5">To</th>
                  <th className="px-4 py-2.5">Line</th>
                  <th className="px-4 py-2.5">Railway Distance</th>
                  <th className="px-4 py-2.5">Reversal</th>
                  <th className="px-4 py-2.5">Source</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {distances.map((d) => (
                  <tr key={d.id}>
                    <td className="px-4 py-2.5 font-semibold">{d.from_station_code} — {d.from_station_name}</td>
                    <td className="px-4 py-2.5 font-semibold">{d.to_station_code} — {d.to_station_name}</td>
                    <td className="px-4 py-2.5 font-mono">{d.line_identifier}</td>
                    <td className="px-4 py-2.5 font-bold">{d.distance_km} km</td>
                    <td className="px-4 py-2.5">{d.is_route_reversal ? "Yes" : "No"}</td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-slate-500">{d.source_name}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {subTab === "operations" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div>
              <h3 className="text-sm font-bold text-slate-900">Operational Events (Crossings, Overtaking & Meets)</h3>
              <p className="text-xs text-slate-500">
                Distinguishes timetable-derived possibilities from confirmed real-world operational events.
              </p>
            </div>
            <button
              type="button"
              onClick={handleAnalyzeOps}
              className="rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              Derive Timetable Possibilities
            </button>
          </div>
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                <tr>
                  <th className="px-4 py-2.5">Station</th>
                  <th className="px-4 py-2.5">Event</th>
                  <th className="px-4 py-2.5">Trains</th>
                  <th className="px-4 py-2.5">Scheduled Time</th>
                  <th className="px-4 py-2.5">Verification Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {events.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="px-4 py-6 text-center text-slate-500">
                      Click "Derive Timetable Possibilities" to inspect crossings/overtaking in this version.
                    </td>
                  </tr>
                ) : (
                  events.map((ev) => (
                    <tr key={ev.id}>
                      <td className="px-4 py-2.5 font-semibold">{ev.station_code || "—"}</td>
                      <td className="px-4 py-2.5 capitalize font-semibold">{ev.event_type.replace("_", " ")}</td>
                      <td className="px-4 py-2.5">
                        {ev.primary_train_number} {ev.secondary_train_number ? `↔ ${ev.secondary_train_number}` : ""}
                      </td>
                      <td className="px-4 py-2.5 font-mono">{ev.scheduled_time || "—"}</td>
                      <td className="px-4 py-2.5">
                        <span className="rounded bg-amber-100 px-2 py-0.5 text-[11px] font-semibold text-amber-800">
                          {ev.verification_status}
                        </span>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {subTab === "coverage" && coverage && (
        <div className="space-y-4">
          <div className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs font-medium text-amber-900">
            {coverage.coverage_notice}
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-5">
            {[
              ["Trains Imported", coverage.total_trains_imported],
              ["Stations Imported", coverage.total_stations_imported],
              ["Route Stops", coverage.total_route_stops_imported],
              ["Sections", coverage.total_railway_sections_imported],
              ["Verified Platforms", coverage.total_platforms_verified],
              ["Special Trains", coverage.total_special_trains_imported],
              ["IR Zones Loaded", coverage.total_zones_loaded],
              ["Missing Info Count", coverage.missing_information_count],
              ["Duplicates Count", coverage.duplicate_records_count],
              ["Dataset Version", coverage.dataset_version],
            ].map(([label, val]) => (
              <div key={String(label)} className="rounded-xl border border-slate-200 bg-white p-3 shadow-sm">
                <div className="text-[11px] font-semibold uppercase text-slate-500">{label}</div>
                <div className="mt-1 text-lg font-bold text-slate-900">{val}</div>
              </div>
            ))}
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                <tr>
                  <th className="px-4 py-2.5">Data Source</th>
                  <th className="px-4 py-2.5">Type</th>
                  <th className="px-4 py-2.5">Version</th>
                  <th className="px-4 py-2.5">License / Terms</th>
                  <th className="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {sources.map((src) => (
                  <tr key={src.id}>
                    <td className="px-4 py-2.5 font-semibold text-slate-900">
                      {src.name}
                      {src.coverage_notes && <div className="font-normal text-slate-500">{src.coverage_notes}</div>}
                    </td>
                    <td className="px-4 py-2.5 font-mono">{src.provider_type}</td>
                    <td className="px-4 py-2.5">{src.dataset_version}</td>
                    <td className="px-4 py-2.5">{src.license_info}</td>
                    <td className="px-4 py-2.5 uppercase font-semibold">{src.validation_status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
