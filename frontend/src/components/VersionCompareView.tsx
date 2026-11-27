import React, { useEffect, useState } from "react";
import { ArrowRightLeft, CopyPlus, GitCommitHorizontal } from "lucide-react";
import { api, ApiError } from "../api";
import type { AuditLog, TimetableVersion, User, VersionCompareReport, VersionStatus } from "../types";
import { formatRunningDays } from "../utils/timeUtils";

interface Props {
  versions: TimetableVersion[];
  selectedVersion: TimetableVersion | null;
  currentUser: User;
  onRefreshVersions: () => void;
}

export const VersionCompareView: React.FC<Props> = ({
  versions,
  selectedVersion,
  currentUser,
  onRefreshVersions,
}) => {
  const [baseId, setBaseId] = useState<number>(versions[1]?.id ?? versions[0]?.id ?? 0);
  const [targetId, setTargetId] = useState<number>(versions[0]?.id ?? 0);
  const [compareReport, setCompareReport] = useState<VersionCompareReport | null>(null);
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [loadingCmp, setLoadingCmp] = useState(false);

  const [newCode, setNewCode] = useState("");
  const [newTitle, setNewTitle] = useState("");
  const [cloneSourceId, setCloneSourceId] = useState<string>(selectedVersion ? String(selectedVersion.id) : "");
  const [reviewNotes, setReviewNotes] = useState("");
  const [actionMsg, setActionMsg] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  useEffect(() => {
    if (versions.length >= 2 && (!baseId || !targetId)) {
      setBaseId(versions[versions.length - 1].id);
      setTargetId(versions[0].id);
    }
  }, [versions]);

  useEffect(() => {
    api.listAuditLogs().then(setAuditLogs).catch(() => {});
  }, [versions]);

  const handleCompare = async () => {
    if (!baseId || !targetId) return;
    setLoadingCmp(true);
    try {
      const res = await api.compareVersions(baseId, targetId);
      setCompareReport(res);
    } catch (err) {
      setActionMsg({ type: "err", text: err instanceof ApiError ? err.message : "Compare failed." });
    } finally {
      setLoadingCmp(false);
    }
  };

  useEffect(() => {
    if (baseId && targetId) handleCompare();
  }, [baseId, targetId]);

  const handleCreateOrClone = async (e: React.FormEvent) => {
    e.preventDefault();
    setActionMsg(null);
    try {
      await api.createVersion({
        version_code: newCode.trim().toUpperCase(),
        title: newTitle.trim(),
        clone_from_version_id: cloneSourceId ? Number(cloneSourceId) : undefined,
      });
      setNewCode("");
      setNewTitle("");
      setActionMsg({ type: "ok", text: "New draft timetable version created." });
      onRefreshVersions();
    } catch (err) {
      setActionMsg({ type: "err", text: err instanceof ApiError ? err.message : "Failed to create version." });
    }
  };

  const handleStatusChange = async (status: VersionStatus) => {
    if (!selectedVersion) return;
    setActionMsg(null);
    try {
      await api.changeVersionStatus(selectedVersion.id, status, reviewNotes || undefined);
      setReviewNotes("");
      setActionMsg({ type: "ok", text: `Version ${selectedVersion.version_code} moved to '${status}'.` });
      onRefreshVersions();
    } catch (err) {
      setActionMsg({ type: "err", text: err instanceof ApiError ? err.message : "Status transition denied." });
    }
  };

  const canEdit = currentUser.role === "admin" || currentUser.role === "planner";
  const canReview = currentUser.role === "admin" || currentUser.role === "reviewer";

  return (
    <div className="space-y-6">
      {actionMsg && (
        <div
          className={`rounded-xl border p-3 text-sm font-medium ${
            actionMsg.type === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-rose-200 bg-rose-50 text-rose-800"
          }`}
        >
          {actionMsg.text}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Create / Clone Draft */}
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
            <CopyPlus className="h-4 w-4 text-indigo-600" /> Create or Clone Draft Version
          </h3>
          {!canEdit ? (
            <p className="text-xs text-slate-500">
              Your role ({currentUser.role}) is read/review-only and cannot create new timetable drafts.
            </p>
          ) : (
            <form onSubmit={handleCreateOrClone} className="space-y-3">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <input
                  type="text"
                  required
                  value={newCode}
                  onChange={(e) => setNewCode(e.target.value)}
                  placeholder="Code e.g. TT-2026-V3"
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <select
                  value={cloneSourceId}
                  onChange={(e) => setCloneSourceId(e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="">Blank Draft (No Clone)</option>
                  {versions.map((v) => (
                    <option key={v.id} value={v.id}>
                      Clone from {v.version_code}
                    </option>
                  ))}
                </select>
              </div>
              <input
                type="text"
                required
                value={newTitle}
                onChange={(e) => setNewTitle(e.target.value)}
                placeholder="Version title / study objective"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                Create Draft Version
              </button>
            </form>
          )}
        </div>

        {/* Workflow Governance */}
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
            <GitCommitHorizontal className="h-4 w-4 text-indigo-600" /> Review & Approval Workflow
          </h3>
          {selectedVersion ? (
            <div className="space-y-3">
              <div className="text-xs text-slate-600">
                Active Version: <strong className="text-slate-900">{selectedVersion.version_code}</strong> — Status:{" "}
                <span className="rounded bg-slate-100 px-2 py-0.5 font-semibold uppercase">{selectedVersion.status}</span>
              </div>
              <input
                type="text"
                value={reviewNotes}
                onChange={(e) => setReviewNotes(e.target.value)}
                placeholder="Optional review / approval notes..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <div className="flex flex-wrap gap-2">
                {selectedVersion.status === "draft" && canEdit && (
                  <button
                    type="button"
                    onClick={() => handleStatusChange("in_review")}
                    className="rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-700"
                  >
                    Submit for Review
                  </button>
                )}
                {selectedVersion.status === "in_review" && canReview && (
                  <>
                    <button
                      type="button"
                      onClick={() => handleStatusChange("published")}
                      className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                    >
                      Approve & Publish
                    </button>
                    <button
                      type="button"
                      onClick={() => handleStatusChange("draft")}
                      className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                    >
                      Return to Draft
                    </button>
                  </>
                )}
                {selectedVersion.status === "published" && currentUser.role === "admin" && (
                  <button
                    type="button"
                    onClick={() => handleStatusChange("archived")}
                    className="rounded-lg bg-slate-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                  >
                    Archive Version
                  </button>
                )}
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-500">Select a version to manage review workflow.</p>
          )}
        </div>
      </div>

      {/* Version Compare */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h3 className="flex items-center gap-2 text-base font-bold text-slate-900">
            <ArrowRightLeft className="h-4 w-4 text-indigo-600" /> Timetable Version Comparison
          </h3>
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <select
              value={baseId}
              onChange={(e) => setBaseId(Number(e.target.value))}
              className="rounded-lg border border-slate-300 px-3 py-1.5"
            >
              {versions.map((v) => (
                <option key={v.id} value={v.id}>
                  Base: {v.version_code}
                </option>
              ))}
            </select>
            <span className="text-slate-400">vs</span>
            <select
              value={targetId}
              onChange={(e) => setTargetId(Number(e.target.value))}
              className="rounded-lg border border-slate-300 px-3 py-1.5"
            >
              {versions.map((v) => (
                <option key={v.id} value={v.id}>
                  Target: {v.version_code}
                </option>
              ))}
            </select>
          </div>
        </div>

        {loadingCmp && <p className="text-sm text-slate-500">Comparing versions...</p>}

        {compareReport && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-lg bg-emerald-50 p-3 text-xs">
                <div className="text-emerald-700">Added Trains</div>
                <div className="text-xl font-bold text-emerald-900">{compareReport.added_trains}</div>
              </div>
              <div className="rounded-lg bg-rose-50 p-3 text-xs">
                <div className="text-rose-700">Removed Trains</div>
                <div className="text-xl font-bold text-rose-900">{compareReport.removed_trains}</div>
              </div>
              <div className="rounded-lg bg-amber-50 p-3 text-xs">
                <div className="text-amber-700">Modified Trains</div>
                <div className="text-xl font-bold text-amber-900">{compareReport.modified_trains}</div>
              </div>
              <div className="rounded-lg bg-slate-100 p-3 text-xs">
                <div className="text-slate-600">Unchanged Trains</div>
                <div className="text-xl font-bold text-slate-900">{compareReport.unchanged_trains}</div>
              </div>
            </div>

            <div className="space-y-3">
              {compareReport.train_diffs.map((td) => (
                <div key={td.train_number} className="rounded-lg border border-slate-200 p-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="font-semibold text-slate-900">
                      {td.train_number} — {td.train_name}
                    </div>
                    <div className="flex items-center gap-2 text-xs">
                      {td.from_running_days && td.to_running_days && td.from_running_days !== td.to_running_days && (
                        <span className="text-amber-700">
                          Days: {formatRunningDays(td.from_running_days)} → {formatRunningDays(td.to_running_days)}
                        </span>
                      )}
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-bold uppercase ${
                          td.change_type === "added"
                            ? "bg-emerald-100 text-emerald-800"
                            : td.change_type === "removed"
                              ? "bg-rose-100 text-rose-800"
                              : td.change_type === "modified"
                                ? "bg-amber-100 text-amber-800"
                                : "bg-slate-100 text-slate-600"
                        }`}
                      >
                        {td.change_type}
                      </span>
                    </div>
                  </div>
                  {td.change_type !== "unchanged" && (
                    <div className="mt-2 overflow-x-auto">
                      <table className="min-w-full text-xs">
                        <thead className="text-left text-slate-500">
                          <tr>
                            <th className="py-1 pr-3">Station</th>
                            <th className="py-1 pr-3">Change</th>
                            <th className="py-1 pr-3">Base Arr/Dep</th>
                            <th className="py-1 pr-3">Target Arr/Dep</th>
                            <th className="py-1 pr-3">Shift</th>
                            <th className="py-1">Platform</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {td.stop_diffs.map((sd, idx) => (
                            <tr key={idx}>
                              <td className="py-1 pr-3 font-medium">{sd.station_code}</td>
                              <td className="py-1 pr-3 capitalize">{sd.change_type}</td>
                              <td className="py-1 pr-3 font-mono">
                                {sd.from_arrival || "—"} / {sd.from_departure || "—"}
                              </td>
                              <td className="py-1 pr-3 font-mono">
                                {sd.to_arrival || "—"} / {sd.to_departure || "—"}
                              </td>
                              <td className="py-1 pr-3 font-mono text-amber-700">
                                {sd.arrival_shift_minutes ? `Arr ${sd.arrival_shift_minutes > 0 ? "+" : ""}${sd.arrival_shift_minutes}m ` : ""}
                                {sd.departure_shift_minutes ? `Dep ${sd.departure_shift_minutes > 0 ? "+" : ""}${sd.departure_shift_minutes}m` : ""}
                              </td>
                              <td className="py-1">
                                {sd.from_platform || "—"} → {sd.to_platform || "—"}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Audit History */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <h3 className="mb-3 text-sm font-bold text-slate-900">Change History (Audit Log)</h3>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-left font-semibold text-slate-600">
              <tr>
                <th className="px-3 py-2">Timestamp</th>
                <th className="px-3 py-2">Actor</th>
                <th className="px-3 py-2">Action</th>
                <th className="px-3 py-2">Summary</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {auditLogs.slice(0, 30).map((log) => (
                <tr key={log.id}>
                  <td className="whitespace-nowrap px-3 py-2 font-mono text-slate-500">
                    {new Date(log.created_at).toLocaleString()}
                  </td>
                  <td className="px-3 py-2 text-slate-700">{log.actor_email}</td>
                  <td className="px-3 py-2">
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-semibold uppercase text-slate-700">
                      {log.action}
                    </span>
                  </td>
                  <td className="px-3 py-2 text-slate-800">{log.summary}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
