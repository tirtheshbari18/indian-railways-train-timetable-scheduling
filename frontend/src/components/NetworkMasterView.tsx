import React, { useEffect, useState } from "react";
import { Download, Upload } from "lucide-react";
import { api, ApiError } from "../api";
import type {
  MasterBulkImportResult,
  Section,
  ServiceType,
  Station,
  StationDetail,
  Train,
  User,
  UserRole,
} from "../types";

interface Props {
  stations: Station[];
  sections: Section[];
  trains: Train[];
  currentUser: User;
  onRefreshMaster: () => void;
}

export const NetworkMasterView: React.FC<Props> = ({
  stations,
  sections,
  trains,
  currentUser,
  onRefreshMaster,
}) => {
  const [tab, setTab] = useState<"stations" | "sections" | "trains" | "users">("stations");
  const [users, setUsers] = useState<User[]>([]);
  const [msg, setMsg] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const canMutate = currentUser.role === "admin" || currentUser.role === "planner";

  // Station form
  const [stnCode, setStnCode] = useState("");
  const [stnName, setStnName] = useState("");
  const [stnKm, setStnKm] = useState("0");
  const [stnPf, setStnPf] = useState("2");
  const [stnHalt, setStnHalt] = useState("2");
  const [stnLat, setStnLat] = useState("");
  const [stnLon, setStnLon] = useState("");

  // Master bulk import
  const [bulkEntity, setBulkEntity] = useState<"stations" | "trains">("stations");
  const [bulkFmt, setBulkFmt] = useState<"csv" | "json">("csv");
  const [bulkProv, setBulkProv] = useState("USER_IMPORTED_DATASET");
  const [bulkFile, setBulkFile] = useState<File | null>(null);
  const [bulkResult, setBulkResult] = useState<MasterBulkImportResult | null>(null);
  const [selectedDetail, setSelectedDetail] = useState<StationDetail | null>(null);
  const [pfLabel, setPfLabel] = useState("PF-1");
  const [pfType, setPfType] = useState<"main" | "loop" | "terminal" | "suburban">("main");
  const [pfLength, setPfLength] = useState("650");
  const [pfStatus, setPfStatus] = useState<"verified" | "unverified" | "user_entered">("user_entered");

  // Section form
  const [secCode, setSecCode] = useState("");
  const [secName, setSecName] = useState("");
  const [secFrom, setSecFrom] = useState<number>(stations[0]?.id ?? 0);
  const [secTo, setSecTo] = useState<number>(stations[1]?.id ?? stations[0]?.id ?? 0);
  const [secDist, setSecDist] = useState("50");
  const [secTrack, setSecTrack] = useState<"single" | "double" | "multiple">("double");
  const [secSpeed, setSecSpeed] = useState("110");
  const [secMinRun, setSecMinRun] = useState("28");
  const [secHeadway, setSecHeadway] = useState("8");

  // Train form
  const [trNo, setTrNo] = useState("");
  const [trName, setTrName] = useState("");
  const [trType, setTrType] = useState<ServiceType>("express");
  const [trMask, setTrMask] = useState("1111111");

  // User form (Admin)
  const [uEmail, setUEmail] = useState("");
  const [uName, setUName] = useState("");
  const [uPass, setUPass] = useState("");
  const [uRole, setURole] = useState<UserRole>("reviewer");

  useEffect(() => {
    if (currentUser.role === "admin") {
      api.listUsers().then(setUsers).catch(() => {});
    }
  }, [currentUser.role]);

  const submitStation = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      await api.createStation({
        code: stnCode.trim().toUpperCase(),
        name: stnName.trim(),
        zone_label: "STUDY-CORRIDOR",
        km_from_origin: Number(stnKm),
        platform_count: Number(stnPf),
        default_min_halt_minutes: Number(stnHalt),
        latitude: stnLat.trim() ? Number(stnLat) : null,
        longitude: stnLon.trim() ? Number(stnLon) : null,
        provenance: "USER_ENTERED_STUDY_DATA",
      });
      setStnCode("");
      setStnName("");
      setStnLat("");
      setStnLon("");
      setMsg({ type: "ok", text: "Station created." });
      onRefreshMaster();
    } catch (err) {
      setMsg({ type: "err", text: err instanceof ApiError ? err.message : "Failed to create station." });
    }
  };

  const runMasterBulkImport = async (dryRun: boolean) => {
    if (!bulkFile) return;
    setMsg(null);
    try {
      const res = await api.importMasterEntities(bulkEntity, bulkFmt, dryRun, bulkProv, bulkFile);
      setBulkResult(res);
      if (!dryRun && res.errors.length === 0) {
        setMsg({
          type: "ok",
          text: `Imported ${res.entity_type}: ${res.created_count} created, ${res.updated_count} updated.`,
        });
        onRefreshMaster();
      }
    } catch (err) {
      setMsg({ type: "err", text: err instanceof ApiError ? err.message : "Master bulk import failed." });
    }
  };

  const submitSection = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      await api.createSection({
        code: secCode.trim().toUpperCase(),
        name: secName.trim(),
        from_station_id: Number(secFrom),
        to_station_id: Number(secTo),
        distance_km: Number(secDist),
        track_type: secTrack,
        max_planning_speed_kmph: Number(secSpeed),
        min_running_minutes: Number(secMinRun),
        headway_minutes: Number(secHeadway),
        provenance: "USER_ENTERED_STUDY_DATA",
      });
      setSecCode("");
      setSecName("");
      setMsg({ type: "ok", text: "Section created." });
      onRefreshMaster();
    } catch (err) {
      setMsg({ type: "err", text: err instanceof ApiError ? err.message : "Failed to create section." });
    }
  };

  const submitTrain = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      await api.createTrain({
        train_number: trNo.trim().toUpperCase(),
        name: trName.trim(),
        service_type: trType,
        running_days_mask: trMask,
        provenance: "USER_ENTERED_STUDY_DATA",
      });
      setTrNo("");
      setTrName("");
      setMsg({ type: "ok", text: "Study train created." });
      onRefreshMaster();
    } catch (err) {
      setMsg({ type: "err", text: err instanceof ApiError ? err.message : "Failed to create train." });
    }
  };

  const submitUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      await api.createUser({
        email: uEmail.trim(),
        full_name: uName.trim(),
        password: uPass,
        role: uRole,
      });
      setUEmail("");
      setUName("");
      setUPass("");
      setMsg({ type: "ok", text: "User account created." });
      setUsers(await api.listUsers());
    } catch (err) {
      setMsg({ type: "err", text: err instanceof ApiError ? err.message : "Failed to create user." });
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {(["stations", "sections", "trains"] as const).map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className={`rounded-lg px-4 py-2 text-xs font-semibold capitalize ${
              tab === t ? "bg-indigo-600 text-white" : "border border-slate-300 bg-white text-slate-700"
            }`}
          >
            {t}
          </button>
        ))}
        {currentUser.role === "admin" && (
          <button
            type="button"
            onClick={() => setTab("users")}
            className={`rounded-lg px-4 py-2 text-xs font-semibold ${
              tab === "users" ? "bg-indigo-600 text-white" : "border border-slate-300 bg-white text-slate-700"
            }`}
          >
            Users & Roles (Admin)
          </button>
        )}
      </div>

      {msg && (
        <div
          className={`rounded-xl border p-3 text-sm font-medium ${
            msg.type === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-rose-200 bg-rose-50 text-rose-800"
          }`}
        >
          {msg.text}
        </div>
      )}

      {canMutate && (tab === "stations" || tab === "trains") && (
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-slate-900">
                Bulk Import Official / Licensed Station or Train Dataset (CSV / JSON)
              </h3>
              <p className="text-xs text-slate-500">
                Load your own verified station master (with platform counts &amp; lat/lon) or train master (e.g. from data.gov.in or CRIS/RailTel). Every imported record stores its provenance tag.
              </p>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => api.downloadFile("/sample-templates/stations_csv", "sample_stations_import.csv")}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <Download className="h-3.5 w-3.5" /> Stations CSV Template
              </button>
              <button
                type="button"
                onClick={() => api.downloadFile("/sample-templates/trains_csv", "sample_trains_import.csv")}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <Download className="h-3.5 w-3.5" /> Trains CSV Template
              </button>
            </div>
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-2.5">
            <select
              value={bulkEntity}
              onChange={(e) => setBulkEntity(e.target.value as "stations" | "trains")}
              className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium"
            >
              <option value="stations">Stations Master</option>
              <option value="trains">Trains Master</option>
            </select>
            <select
              value={bulkFmt}
              onChange={(e) => setBulkFmt(e.target.value as "csv" | "json")}
              className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium"
            >
              <option value="csv">CSV</option>
              <option value="json">JSON</option>
            </select>
            <input
              type="text"
              value={bulkProv}
              onChange={(e) => setBulkProv(e.target.value)}
              placeholder="Data provenance tag"
              title="Source provenance tag"
              className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <input
              type="file"
              accept={bulkFmt === "csv" ? ".csv,text/csv" : ".json,application/json"}
              onChange={(e) => setBulkFile(e.target.files?.[0] || null)}
              className="text-xs text-slate-700 file:mr-2 file:rounded-lg file:border-0 file:bg-slate-100 file:px-2.5 file:py-1 file:font-semibold"
            />
            <button
              type="button"
              disabled={!bulkFile}
              onClick={() => runMasterBulkImport(true)}
              className="inline-flex items-center gap-1 rounded-lg border border-indigo-600 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-50 disabled:opacity-40"
            >
              <Upload className="h-3.5 w-3.5" /> Dry-Run
            </button>
            <button
              type="button"
              disabled={!bulkFile}
              onClick={() => runMasterBulkImport(false)}
              className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-40"
            >
              <Upload className="h-3.5 w-3.5" /> Commit Import
            </button>
          </div>
          {bulkResult && (
            <div className="mt-3 rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs">
              <strong>{bulkResult.dry_run ? "Dry-Run" : "Imported"} ({bulkResult.entity_type}):</strong>{" "}
              {bulkResult.created_count} created, {bulkResult.updated_count} updated.
              {bulkResult.warnings.map((w, i) => (
                <div key={i} className="text-emerald-700">{w}</div>
              ))}
              {bulkResult.errors.length > 0 && (
                <ul className="mt-1 list-disc pl-4 text-rose-700">
                  {bulkResult.errors.map((err, i) => (
                    <li key={i}>{err}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      )}

      {tab === "stations" && (
        <div className="space-y-4">
          {canMutate && (
            <form onSubmit={submitStation} className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-8">
              <input required value={stnCode} onChange={(e) => setStnCode(e.target.value)} placeholder="Code (SIM-F)" className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
              <input required value={stnName} onChange={(e) => setStnName(e.target.value)} placeholder="Station Name" className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm sm:col-span-2" />
              <input type="number" step="0.1" value={stnKm} onChange={(e) => setStnKm(e.target.value)} placeholder="Km" title="Km from origin" className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
              <input type="number" min={1} value={stnPf} onChange={(e) => setStnPf(e.target.value)} placeholder="Platforms" title="Platform count" className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
              <input type="number" min={0} value={stnHalt} onChange={(e) => setStnHalt(e.target.value)} placeholder="Min Halt" title="Default min halt (min)" className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
              <div className="flex gap-1">
                <input type="number" step="0.0001" value={stnLat} onChange={(e) => setStnLat(e.target.value)} placeholder="Lat" title="Latitude (optional)" className="w-1/2 rounded-lg border border-slate-300 px-2 py-1.5 text-xs" />
                <input type="number" step="0.0001" value={stnLon} onChange={(e) => setStnLon(e.target.value)} placeholder="Lon" title="Longitude (optional)" className="w-1/2 rounded-lg border border-slate-300 px-2 py-1.5 text-xs" />
              </div>
              <button type="submit" className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700">
                Add Station
              </button>
            </form>
          )}
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                <tr>
                  <th className="px-4 py-2.5">Code</th>
                  <th className="px-4 py-2.5">Name</th>
                  <th className="px-4 py-2.5">Corridor Km</th>
                  <th className="px-4 py-2.5">Platforms</th>
                  <th className="px-4 py-2.5">Min Halt</th>
                  <th className="px-4 py-2.5">Coordinates</th>
                  <th className="px-4 py-2.5">Provenance</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {stations.map((s) => (
                  <tr
                    key={s.id}
                    onClick={() => api.getStationDetail(s.id).then(setSelectedDetail).catch(() => {})}
                    className="cursor-pointer hover:bg-indigo-50/60"
                    title="Click to view or manage station platform inventory"
                  >
                    <td className="px-4 py-2.5 font-bold text-indigo-700 underline decoration-dotted">{s.code}</td>
                    <td className="px-4 py-2.5 text-slate-800">{s.name}</td>
                    <td className="px-4 py-2.5">{s.km_from_origin} km</td>
                    <td className="px-4 py-2.5">{s.platform_count}</td>
                    <td className="px-4 py-2.5">{s.default_min_halt_minutes} min</td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-slate-500">
                      {s.latitude != null && s.longitude != null ? `${s.latitude.toFixed(2)}, ${s.longitude.toFixed(2)}` : "—"}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-slate-500">{s.provenance}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {selectedDetail && (
            <div className="rounded-xl border border-indigo-200 bg-white p-4 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
                <div>
                  <h4 className="text-sm font-bold text-slate-900">
                    Platform Management — {selectedDetail.code} ({selectedDetail.name})
                  </h4>
                  <p className="text-xs text-slate-500">
                    Infrastructure Platform Count: <strong>{selectedDetail.platform_count}</strong> | Gauge:{" "}
                    {selectedDetail.track_gauge} | Electrification: {selectedDetail.electrification_status} | Live
                    Confirmed Platforms: <strong>Not Available (No Live Feed)</strong>
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setSelectedDetail(null)}
                  className="text-xs font-semibold text-slate-500 hover:text-slate-800"
                >
                  Close
                </button>
              </div>

              {canMutate && (
                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    try {
                      await api.upsertStationPlatform(selectedDetail.id, {
                        platform_label: pfLabel,
                        platform_type: pfType,
                        length_meters: pfLength ? Number(pfLength) : null,
                        electrified: true,
                        verification_status: pfStatus,
                        provenance: "USER_ENTERED_PLATFORM",
                      });
                      setSelectedDetail(await api.getStationDetail(selectedDetail.id));
                      setMsg({ type: "ok", text: `Saved platform ${pfLabel} for ${selectedDetail.code}.` });
                    } catch (err) {
                      setMsg({
                        type: "err",
                        text: err instanceof ApiError ? err.message : "Failed to save platform.",
                      });
                    }
                  }}
                  className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-5"
                >
                  <input value={pfLabel} onChange={(e) => setPfLabel(e.target.value)} placeholder="PF-1" className="rounded border border-slate-300 px-2.5 py-1 text-xs" />
                  <select value={pfType} onChange={(e) => setPfType(e.target.value as "main" | "loop" | "terminal" | "suburban")} className="rounded border border-slate-300 px-2 py-1 text-xs">
                    <option value="main">Main</option>
                    <option value="loop">Loop</option>
                    <option value="terminal">Terminal</option>
                    <option value="suburban">Suburban</option>
                  </select>
                  <input type="number" value={pfLength} onChange={(e) => setPfLength(e.target.value)} placeholder="Length (m)" className="rounded border border-slate-300 px-2 py-1 text-xs" />
                  <select value={pfStatus} onChange={(e) => setPfStatus(e.target.value as "verified" | "unverified" | "user_entered")} className="rounded border border-slate-300 px-2 py-1 text-xs">
                    <option value="user_entered">User Entered</option>
                    <option value="verified">Verified</option>
                    <option value="unverified">Unverified</option>
                  </select>
                  <button type="submit" className="rounded bg-indigo-600 px-3 py-1 text-xs font-semibold text-white">
                    Save Platform
                  </button>
                </form>
              )}

              <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-3">
                {selectedDetail.platforms.length === 0 ? (
                  <div className="text-xs text-slate-500">No verified platform inventory records yet.</div>
                ) : (
                  selectedDetail.platforms.map((p) => (
                    <div key={p.id} className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs">
                      <div className="flex items-center justify-between font-bold text-slate-900">
                        <span>{p.platform_label}</span>
                        <span className="rounded bg-white px-1.5 py-0.5 text-[10px] uppercase text-slate-600">
                          {p.verification_status}
                        </span>
                      </div>
                      <div className="mt-1 text-slate-600">
                        Type: {p.platform_type} {p.length_meters ? `• ${p.length_meters}m` : ""}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {tab === "sections" && (
        <div className="space-y-4">
          {canMutate && (
            <form onSubmit={submitSection} className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-4">
              <input required value={secCode} onChange={(e) => setSecCode(e.target.value)} placeholder="Code (SEC-EF)" className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
              <input required value={secName} onChange={(e) => setSecName(e.target.value)} placeholder="Section Name" className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
              <select value={secFrom} onChange={(e) => setSecFrom(Number(e.target.value))} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm">
                {stations.map((s) => (
                  <option key={s.id} value={s.id}>From: {s.code}</option>
                ))}
              </select>
              <select value={secTo} onChange={(e) => setSecTo(Number(e.target.value))} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm">
                {stations.map((s) => (
                  <option key={s.id} value={s.id}>To: {s.code}</option>
                ))}
              </select>
              <input type="number" step="0.1" value={secDist} onChange={(e) => setSecDist(e.target.value)} placeholder="Dist km" className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
              <select value={secTrack} onChange={(e) => setSecTrack(e.target.value as "single" | "double" | "multiple")} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm">
                <option value="double">Double Line</option>
                <option value="single">Single Line</option>
                <option value="multiple">Multiple Line</option>
              </select>
              <div className="flex gap-2">
                <input type="number" value={secSpeed} onChange={(e) => setSecSpeed(e.target.value)} title="Max planning km/h" className="w-1/3 rounded-lg border border-slate-300 px-2 py-1.5 text-sm" />
                <input type="number" value={secMinRun} onChange={(e) => setSecMinRun(e.target.value)} title="Min runtime (min)" className="w-1/3 rounded-lg border border-slate-300 px-2 py-1.5 text-sm" />
                <input type="number" value={secHeadway} onChange={(e) => setSecHeadway(e.target.value)} title="Headway (min)" className="w-1/3 rounded-lg border border-slate-300 px-2 py-1.5 text-sm" />
              </div>
              <button type="submit" className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700">
                Add Section
              </button>
            </form>
          )}
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                <tr>
                  <th className="px-4 py-2.5">Code</th>
                  <th className="px-4 py-2.5">Name</th>
                  <th className="px-4 py-2.5">Endpoints</th>
                  <th className="px-4 py-2.5">Track</th>
                  <th className="px-4 py-2.5">Distance</th>
                  <th className="px-4 py-2.5">Max Speed</th>
                  <th className="px-4 py-2.5">Min Run / Headway</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {sections.map((sec) => (
                  <tr key={sec.id}>
                    <td className="px-4 py-2.5 font-bold text-slate-900">{sec.code}</td>
                    <td className="px-4 py-2.5 text-slate-800">{sec.name}</td>
                    <td className="px-4 py-2.5">{sec.from_station?.code} ↔ {sec.to_station?.code}</td>
                    <td className="px-4 py-2.5 capitalize">{sec.track_type}</td>
                    <td className="px-4 py-2.5">{sec.distance_km} km</td>
                    <td className="px-4 py-2.5">{sec.max_planning_speed_kmph} km/h</td>
                    <td className="px-4 py-2.5">{sec.min_running_minutes}m / {sec.headway_minutes}m</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "trains" && (
        <div className="space-y-4">
          {canMutate && (
            <form onSubmit={submitTrain} className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-6">
              <input required value={trNo} onChange={(e) => setTrNo(e.target.value)} placeholder="Train No (90601)" className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
              <input required value={trName} onChange={(e) => setTrName(e.target.value)} placeholder="Study Train Name" className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm sm:col-span-2" />
              <select value={trType} onChange={(e) => setTrType(e.target.value as ServiceType)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm">
                <option value="express">Express</option>
                <option value="superfast">Superfast</option>
                <option value="passenger">Passenger</option>
                <option value="freight_study">Freight Study</option>
                <option value="emu">EMU</option>
              </select>
              <input required pattern="[01]{7}" value={trMask} onChange={(e) => setTrMask(e.target.value)} placeholder="1111111" title="7-bit Mon-Sun mask (0/1)" className="rounded-lg border border-slate-300 px-3 py-1.5 font-mono text-sm" />
              <button type="submit" className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700">
                Add Train
              </button>
            </form>
          )}
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                <tr>
                  <th className="px-4 py-2.5">Train No</th>
                  <th className="px-4 py-2.5">Name</th>
                  <th className="px-4 py-2.5">Type</th>
                  <th className="px-4 py-2.5">Default Mask</th>
                  <th className="px-4 py-2.5">Provenance</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {trains.map((t) => (
                  <tr key={t.id}>
                    <td className="px-4 py-2.5 font-bold text-slate-900">{t.train_number}</td>
                    <td className="px-4 py-2.5 text-slate-800">{t.name}</td>
                    <td className="px-4 py-2.5 capitalize">{t.service_type.replace("_", " ")}</td>
                    <td className="px-4 py-2.5 font-mono">{t.running_days_mask}</td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-slate-500">{t.provenance}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "users" && currentUser.role === "admin" && (
        <div className="space-y-4">
          <form onSubmit={submitUser} className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-5">
            <input required type="email" value={uEmail} onChange={(e) => setUEmail(e.target.value)} placeholder="Email" className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            <input required value={uName} onChange={(e) => setUName(e.target.value)} placeholder="Full Name" className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            <input required type="password" value={uPass} onChange={(e) => setUPass(e.target.value)} placeholder="Password (6+ chars)" className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            <select value={uRole} onChange={(e) => setURole(e.target.value as UserRole)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm">
              <option value="planner">Planner</option>
              <option value="reviewer">Reviewer</option>
              <option value="admin">Admin</option>
            </select>
            <button type="submit" className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700">
              Create User
            </button>
          </form>
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                <tr>
                  <th className="px-4 py-2.5">Name</th>
                  <th className="px-4 py-2.5">Email</th>
                  <th className="px-4 py-2.5">Role</th>
                  <th className="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="px-4 py-2.5 font-semibold text-slate-900">{u.full_name}</td>
                    <td className="px-4 py-2.5 text-slate-700">{u.email}</td>
                    <td className="px-4 py-2.5 uppercase font-semibold">{u.role}</td>
                    <td className="px-4 py-2.5">{u.is_active ? "Active" : "Disabled"}</td>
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
