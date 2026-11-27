import React, { useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  Database,
  Edit3,
  FileUp,
  GitCompare,
  Globe2,
  LayoutDashboard,
  LogOut,
  Menu,
  Plus,
  Search,
  ShieldCheck,
  TrainFront,
  Trash2,
  X,
} from "lucide-react";
import { api, ApiError } from "./api";
import { CalendarView } from "./components/CalendarView";
import { ImportExportView } from "./components/ImportExportView";
import { IndiaRailMap } from "./components/IndiaRailMap";
import { NetworkMasterView } from "./components/NetworkMasterView";
import { ScheduleEditorModal } from "./components/ScheduleEditorModal";
import { SearchAndRoutesView } from "./components/SearchAndRoutesView";
import { StationBoardView } from "./components/StationBoardView";
import { StringlineChart } from "./components/StringlineChart";
import { ValidationView } from "./components/ValidationView";
import { VersionCompareView } from "./components/VersionCompareView";
import { ZonesOperationsView } from "./components/ZonesOperationsView";
import type { Section, Station, TimetableVersion, Train, TrainSchedule, User, ValidationReport } from "./types";
import { formatDayTime, formatRunningDays } from "./utils/timeUtils";

type NavPage =
  | "dashboard"
  | "search"
  | "trains"
  | "stations"
  | "calendar"
  | "validation"
  | "versions"
  | "zones_ops"
  | "import_export"
  | "master";

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loginErr, setLoginErr] = useState<string | null>(null);

  const [page, setPage] = useState<NavPage>("dashboard");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const [stations, setStations] = useState<Station[]>([]);
  const [sections, setSections] = useState<Section[]>([]);
  const [trains, setTrains] = useState<Train[]>([]);
  const [versions, setVersions] = useState<TimetableVersion[]>([]);
  const [selectedVersionId, setSelectedVersionId] = useState<number>(0);
  const [schedules, setSchedules] = useState<TrainSchedule[]>([]);
  const [validation, setValidation] = useState<ValidationReport | null>(null);

  const [dataLoading, setDataLoading] = useState(false);
  const [dataErr, setDataErr] = useState<string | null>(null);
  const [searchTrain, setSearchTrain] = useState("");

  const [editorOpen, setEditorOpen] = useState(false);
  const [editingSchedule, setEditingSchedule] = useState<TrainSchedule | null>(null);

  useEffect(() => {
    const token = localStorage.getItem("railplan_token");
    if (!token) {
      setAuthLoading(false);
      return;
    }
    api
      .me()
      .then((u) => setUser(u))
      .catch(() => localStorage.removeItem("railplan_token"))
      .finally(() => setAuthLoading(false));
  }, []);

  const loadMasterAndVersions = async () => {
    setDataLoading(true);
    setDataErr(null);
    try {
      const [stns, secs, trs, vers] = await Promise.all([
        api.listStations(),
        api.listSections(),
        api.listTrains(),
        api.listVersions(),
      ]);
      setStations(stns);
      setSections(secs);
      setTrains(trs);
      setVersions(vers);
      if (vers.length > 0 && (!selectedVersionId || !vers.some((v) => v.id === selectedVersionId))) {
        const draft = vers.find((v) => v.status === "draft");
        setSelectedVersionId(draft ? draft.id : vers[0].id);
      }
    } catch (err) {
      setDataErr(err instanceof ApiError ? err.message : "Failed to load workspace data.");
    } finally {
      setDataLoading(false);
    }
  };

  const loadVersionDetails = async (versionId: number) => {
    if (!versionId) return;
    try {
      const [scheds, val] = await Promise.all([
        api.listSchedules(versionId),
        api.validateVersion(versionId),
      ]);
      setSchedules(scheds);
      setValidation(val);
    } catch (err) {
      setDataErr(err instanceof ApiError ? err.message : "Failed to load timetable schedules.");
    }
  };

  useEffect(() => {
    if (user) {
      loadMasterAndVersions();
    }
  }, [user]);

  useEffect(() => {
    if (user && selectedVersionId) {
      loadVersionDetails(selectedVersionId);
    }
  }, [user, selectedVersionId]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginErr(null);
    try {
      const res = await api.login(email, password);
      localStorage.setItem("railplan_token", res.access_token);
      setUser(res.user);
    } catch (err) {
      setLoginErr(err instanceof ApiError ? err.message : "Sign-in failed.");
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("railplan_token");
    setUser(null);
    setSchedules([]);
    setVersions([]);
  };

  const selectedVersion = useMemo(
    () => versions.find((v) => v.id === selectedVersionId) ?? null,
    [versions, selectedVersionId]
  );

  const canEditSelectedDraft =
    Boolean(user && (user.role === "admin" || user.role === "planner") && selectedVersion?.status === "draft");

  const filteredSchedules = useMemo(() => {
    const q = searchTrain.trim().toLowerCase();
    if (!q) return schedules;
    return schedules.filter(
      (s) => s.train_number.toLowerCase().includes(q) || s.train_name.toLowerCase().includes(q)
    );
  }, [schedules, searchTrain]);

  const handleDeleteSchedule = async (schedId: number) => {
    if (!selectedVersion) return;
    try {
      await api.deleteSchedule(selectedVersion.id, schedId);
      await loadVersionDetails(selectedVersion.id);
    } catch (err) {
      setDataErr(err instanceof ApiError ? err.message : "Delete failed.");
    }
  };

  if (authLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-100 text-sm text-slate-600">
        Initializing RailPlan Studio...
      </div>
    );
  }

  if (!user) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-slate-900 px-4 py-8">
        <div className="w-full max-w-md rounded-2xl border border-slate-700 bg-white p-7 shadow-2xl">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-600 text-white">
              <TrainFront className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900">RailPlan Studio</h1>
              <p className="text-xs text-slate-500">Timetable Planning & Analysis Platform</p>
            </div>
          </div>

          <div className="mt-4 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900">
            <strong>Study & Planning Environment:</strong> Uses clearly labelled synthetic demo data. All checks are
            non-operational planning checks, not certified movement authorities.
          </div>

          <form onSubmit={handleLogin} className="mt-5 space-y-4">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="planner@railplan.demo"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Password</label>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>
            {loginErr && (
              <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                {loginErr}
              </div>
            )}
            <button
              type="submit"
              className="w-full rounded-lg bg-indigo-600 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              Sign In
            </button>
          </form>

          <div className="mt-5 border-t border-slate-200 pt-4">
            <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              Local Demo Accounts (Fill Credentials)
            </p>
            <div className="grid grid-cols-3 gap-2 text-xs">
              <button
                type="button"
                onClick={() => {
                  setEmail("admin@railplan.demo");
                  setPassword("Admin@123");
                }}
                className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-1.5 font-medium text-slate-700 hover:bg-slate-100"
              >
                Admin
              </button>
              <button
                type="button"
                onClick={() => {
                  setEmail("planner@railplan.demo");
                  setPassword("Planner@123");
                }}
                className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-1.5 font-medium text-slate-700 hover:bg-slate-100"
              >
                Planner
              </button>
              <button
                type="button"
                onClick={() => {
                  setEmail("reviewer@railplan.demo");
                  setPassword("Reviewer@123");
                }}
                className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-1.5 font-medium text-slate-700 hover:bg-slate-100"
              >
                Reviewer
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  const navItems: Array<{ id: NavPage; label: string; icon: React.ReactNode }> = [
    { id: "dashboard", label: "Overview, Graph & Map", icon: <LayoutDashboard className="h-4 w-4" /> },
    { id: "search", label: "Search & Live Status", icon: <Search className="h-4 w-4" /> },
    { id: "trains", label: "Train Schedules", icon: <TrainFront className="h-4 w-4" /> },
    { id: "stations", label: "Station Board", icon: <Database className="h-4 w-4" /> },
    { id: "calendar", label: "Calendar & Days", icon: <Calendar className="h-4 w-4" /> },
    { id: "validation", label: "Planning Checks", icon: <ShieldCheck className="h-4 w-4" /> },
    { id: "versions", label: "Versions & Compare", icon: <GitCompare className="h-4 w-4" /> },
    { id: "zones_ops", label: "Zones, Ops & Coverage", icon: <Globe2 className="h-4 w-4" /> },
    { id: "import_export", label: "Import & Exports", icon: <FileUp className="h-4 w-4" /> },
    { id: "master", label: "Network Master", icon: <Database className="h-4 w-4" /> },
  ];

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 lg:flex">
      {/* Sidebar */}
      <aside
        className={`no-print fixed inset-y-0 left-0 z-40 w-64 transform bg-slate-900 text-slate-100 transition-transform lg:static lg:translate-x-0 ${
          mobileMenuOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white">
              <TrainFront className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold leading-tight">RailPlan Studio</div>
              <div className="text-[10px] text-slate-400">Study & Planning Suite</div>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            className="rounded p-1 text-slate-400 lg:hidden"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="space-y-1 p-3">
          {navItems.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                setPage(item.id);
                setMobileMenuOpen(false);
              }}
              className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-xs font-medium transition ${
                page === item.id ? "bg-indigo-600 text-white" : "text-slate-300 hover:bg-slate-800"
              }`}
            >
              {item.icon}
              {item.label}
            </button>
          ))}
        </nav>

        <div className="absolute inset-x-0 bottom-0 border-t border-slate-800 p-4">
          <div className="text-xs font-semibold text-white">{user.full_name}</div>
          <div className="text-[11px] uppercase tracking-wider text-indigo-300">Role: {user.role}</div>
          <button
            type="button"
            onClick={handleLogout}
            className="mt-3 inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-slate-700 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
          >
            <LogOut className="h-3.5 w-3.5" /> Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1">
        {/* Top Bar */}
        <header className="no-print sticky top-0 z-30 border-b border-slate-200 bg-white px-4 py-3 sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileMenuOpen(true)}
                className="rounded-lg border border-slate-200 p-2 text-slate-600 lg:hidden"
                aria-label="Open navigation"
              >
                <Menu className="h-4 w-4" />
              </button>
              <div>
                <div className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                  Active Timetable Version
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <select
                    value={selectedVersionId}
                    onChange={(e) => setSelectedVersionId(Number(e.target.value))}
                    className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-sm font-semibold text-slate-900"
                  >
                    {versions.map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.version_code} ({v.status.toUpperCase()})
                      </option>
                    ))}
                  </select>
                  {selectedVersion && (
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold uppercase ${
                        selectedVersion.status === "published"
                          ? "bg-emerald-100 text-emerald-800"
                          : selectedVersion.status === "in_review"
                            ? "bg-amber-100 text-amber-800"
                            : "bg-indigo-100 text-indigo-800"
                      }`}
                    >
                      {selectedVersion.status}
                    </span>
                  )}
                </div>
              </div>
            </div>

            {validation && (
              <button
                type="button"
                onClick={() => setPage("validation")}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold ${
                  validation.error_count > 0
                    ? "bg-rose-50 text-rose-700 ring-1 ring-rose-200"
                    : validation.warning_count > 0
                      ? "bg-amber-50 text-amber-800 ring-1 ring-amber-200"
                      : "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200"
                }`}
              >
                {validation.error_count > 0 || validation.warning_count > 0 ? (
                  <AlertTriangle className="h-3.5 w-3.5" />
                ) : (
                  <CheckCircle2 className="h-3.5 w-3.5" />
                )}
                Planning Check: {validation.error_count} Err / {validation.warning_count} Warn
              </button>
            )}
          </div>

          <div className="mt-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-1.5 text-[11px] font-medium text-amber-900">
            PLANNING CHECKS ONLY — Synthetic/user-entered planning study data. Not a certified railway operating plan or movement authority.
          </div>
        </header>

        <main className="mx-auto max-w-7xl p-4 sm:p-6">
          {dataErr && (
            <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
              {dataErr}
            </div>
          )}

          {dataLoading ? (
            <div className="rounded-xl bg-white p-8 text-center text-sm text-slate-500">Loading study data...</div>
          ) : (
            <>
              {page === "dashboard" && (
                <div className="space-y-6">
                  <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
                    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                      <div className="text-xs font-semibold uppercase text-slate-500">Stations</div>
                      <div className="mt-1 text-2xl font-bold text-slate-900">{stations.length}</div>
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                      <div className="text-xs font-semibold uppercase text-slate-500">Defined Sections</div>
                      <div className="mt-1 text-2xl font-bold text-slate-900">{sections.length}</div>
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                      <div className="text-xs font-semibold uppercase text-slate-500">Trains in Version</div>
                      <div className="mt-1 text-2xl font-bold text-indigo-600">{schedules.length}</div>
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                      <div className="text-xs font-semibold uppercase text-slate-500">Planning Findings</div>
                      <div className="mt-1 text-2xl font-bold text-amber-600">
                        {(validation?.error_count ?? 0) + (validation?.warning_count ?? 0)}
                      </div>
                    </div>
                  </div>

                  <StringlineChart stations={stations} schedules={schedules} />

                  <IndiaRailMap stations={stations} sections={sections} schedules={schedules} />

                  <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                    <div className="mb-3 flex items-center justify-between">
                      <h3 className="text-sm font-bold text-slate-900">
                        Active Schedules Summary — {selectedVersion?.version_code}
                      </h3>
                      <button
                        type="button"
                        onClick={() => setPage("trains")}
                        className="text-xs font-semibold text-indigo-600 hover:underline"
                      >
                        Open Full Train Tables →
                      </button>
                    </div>
                    <div className="overflow-x-auto">
                      <table className="min-w-full divide-y divide-slate-200 text-xs">
                        <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                          <tr>
                            <th className="px-3 py-2">Train</th>
                            <th className="px-3 py-2">Type</th>
                            <th className="px-3 py-2">Origin → Dest</th>
                            <th className="px-3 py-2">Dep → Arr</th>
                            <th className="px-3 py-2">Stops</th>
                            <th className="px-3 py-2">Running Days</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {schedules.map((sc) => {
                            const first = sc.stops[0];
                            const last = sc.stops[sc.stops.length - 1];
                            return (
                              <tr key={sc.id}>
                                <td className="px-3 py-2 font-semibold text-slate-900">
                                  {sc.train_number} — {sc.train_name}
                                </td>
                                <td className="px-3 py-2 capitalize">{sc.service_type.replace("_", " ")}</td>
                                <td className="px-3 py-2">
                                  {first?.station_code} → {last?.station_code}
                                </td>
                                <td className="px-3 py-2 font-mono">
                                  {formatDayTime(first?.departure_time, first?.departure_day_offset ?? 0)} →{" "}
                                  {formatDayTime(last?.arrival_time, last?.arrival_day_offset ?? 0)}
                                </td>
                                <td className="px-3 py-2">{sc.stops.length}</td>
                                <td className="px-3 py-2">{formatRunningDays(sc.running_days_mask)}</td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  </div>
                </div>
              )}

              {page === "trains" && (
                <div className="space-y-4">
                  <div className="no-print flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                    <div>
                      <h2 className="text-base font-bold text-slate-900">Train-Wise Timetables</h2>
                      <p className="text-xs text-slate-500">
                        {canEditSelectedDraft
                          ? "Editing unlocked (Draft version)."
                          : "Read-only mode (requires Draft version + Admin/Planner role to edit)."}
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <input
                        type="text"
                        value={searchTrain}
                        onChange={(e) => setSearchTrain(e.target.value)}
                        placeholder="Filter train no / name..."
                        className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                      />
                      {canEditSelectedDraft && (
                        <button
                          type="button"
                          onClick={() => {
                            setEditingSchedule(null);
                            setEditorOpen(true);
                          }}
                          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                        >
                          <Plus className="h-3.5 w-3.5" /> Add Train Schedule
                        </button>
                      )}
                    </div>
                  </div>

                  {filteredSchedules.length === 0 ? (
                    <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
                      No matching train schedules found in this version.
                    </div>
                  ) : (
                    filteredSchedules.map((sc) => (
                      <div key={sc.id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                        <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
                          <div>
                            <div className="flex items-center gap-2">
                              <span className="text-base font-bold text-slate-900">{sc.train_number}</span>
                              <span className="text-sm font-semibold text-slate-700">{sc.train_name}</span>
                              <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-semibold uppercase text-slate-600">
                                {sc.service_type}
                              </span>
                            </div>
                            <div className="text-xs text-slate-500">
                              Days: {formatRunningDays(sc.running_days_mask)} {sc.notes ? `• ${sc.notes}` : ""}
                            </div>
                          </div>
                          {canEditSelectedDraft && (
                            <div className="no-print flex gap-2">
                              <button
                                type="button"
                                onClick={() => {
                                  setEditingSchedule(sc);
                                  setEditorOpen(true);
                                }}
                                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                              >
                                <Edit3 className="h-3.5 w-3.5" /> Edit
                              </button>
                              <button
                                type="button"
                                onClick={() => handleDeleteSchedule(sc.id)}
                                className="inline-flex items-center gap-1 rounded-lg border border-rose-200 px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-50"
                              >
                                <Trash2 className="h-3.5 w-3.5" /> Remove
                              </button>
                            </div>
                          )}
                        </div>

                        <div className="overflow-x-auto">
                          <table className="min-w-full divide-y divide-slate-200 text-xs">
                            <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                              <tr>
                                <th className="px-3 py-2">#</th>
                                <th className="px-3 py-2">Station</th>
                                <th className="px-3 py-2">Arrival</th>
                                <th className="px-3 py-2">Departure</th>
                                <th className="px-3 py-2">Halt</th>
                                <th className="px-3 py-2">Sec Run</th>
                                <th className="px-3 py-2">Platform</th>
                                <th className="px-3 py-2">Km</th>
                                <th className="px-3 py-2">Remarks</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100">
                              {sc.stops.map((st) => (
                                <tr key={st.stop_sequence}>
                                  <td className="px-3 py-2 font-semibold text-slate-500">{st.stop_sequence}</td>
                                  <td className="px-3 py-2 font-semibold text-slate-900">
                                    {st.station_code} <span className="font-normal text-slate-500">({st.station_name})</span>
                                  </td>
                                  <td className="px-3 py-2 font-mono">{formatDayTime(st.arrival_time, st.arrival_day_offset)}</td>
                                  <td className="px-3 py-2 font-mono">{formatDayTime(st.departure_time, st.departure_day_offset)}</td>
                                  <td className="px-3 py-2">{st.halt_minutes !== null && st.halt_minutes !== undefined ? `${st.halt_minutes}m` : "—"}</td>
                                  <td className="px-3 py-2">{st.section_run_minutes !== null && st.section_run_minutes !== undefined ? `${st.section_run_minutes}m` : "—"}</td>
                                  <td className="px-3 py-2 font-medium">{st.platform_number || "—"}</td>
                                  <td className="px-3 py-2">{st.distance_km.toFixed(1)}</td>
                                  <td className="px-3 py-2 text-slate-500">{st.remarks || "—"}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              )}

              {page === "search" && <SearchAndRoutesView versionId={selectedVersionId} stations={stations} />}
              {page === "stations" && <StationBoardView versionId={selectedVersionId} stations={stations} />}
              {page === "calendar" && <CalendarView versionId={selectedVersionId} />}
              {page === "validation" && <ValidationView versionId={selectedVersionId} />}
              {page === "versions" && (
                <VersionCompareView
                  versions={versions}
                  selectedVersion={selectedVersion}
                  currentUser={user}
                  onRefreshVersions={loadMasterAndVersions}
                />
              )}
              {page === "zones_ops" && (
                <ZonesOperationsView versionId={selectedVersionId} stations={stations} currentUser={user} />
              )}
              {page === "import_export" && (
                <ImportExportView
                  version={selectedVersion}
                  currentUser={user}
                  onImported={() => loadVersionDetails(selectedVersionId)}
                />
              )}
              {page === "master" && (
                <NetworkMasterView
                  stations={stations}
                  sections={sections}
                  trains={trains}
                  currentUser={user}
                  onRefreshMaster={loadMasterAndVersions}
                />
              )}
            </>
          )}
        </main>
      </div>

      {editorOpen && selectedVersion && (
        <ScheduleEditorModal
          versionId={selectedVersion.id}
          stations={stations}
          trains={trains}
          initialSchedule={editingSchedule}
          onClose={() => setEditorOpen(false)}
          onSaved={() => {
            setEditorOpen(false);
            loadVersionDetails(selectedVersion.id);
          }}
        />
      )}
    </div>
  );
}

export default App;
