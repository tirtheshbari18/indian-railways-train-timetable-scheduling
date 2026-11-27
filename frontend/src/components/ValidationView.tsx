import React, { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, RefreshCw, ShieldAlert } from "lucide-react";
import { api, ApiError } from "../api";
import type { ValidationReport } from "../types";

interface Props {
  versionId: number;
}

export const ValidationView: React.FC<Props> = ({ versionId }) => {
  const [bufferMin, setBufferMin] = useState<number>(5);
  const [report, setReport] = useState<ValidationReport | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const runValidation = async () => {
    if (!versionId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.validateVersion(versionId, bufferMin);
      setReport(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to run planning checks.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    runValidation();
  }, [versionId]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div>
          <h2 className="text-base font-bold text-slate-900">Planning Checks & Conflict Analysis</h2>
          <p className="text-xs text-slate-500">
            Detects impossible times, minimum-halt violations, section speed/runtime issues, and overlapping section/platform use across weekdays & midnight.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <label className="text-xs font-medium text-slate-600">
            Platform Clearance Buffer (min):
            <input
              type="number"
              min={0}
              max={60}
              value={bufferMin}
              onChange={(e) => setBufferMin(Number(e.target.value))}
              className="ml-2 w-16 rounded-lg border border-slate-300 px-2 py-1 text-sm"
            />
          </label>
          <button
            type="button"
            onClick={runValidation}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Run Checks
          </button>
        </div>
      </div>

      {error && <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">{error}</div>}

      {report && (
        <>
          <div className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs font-medium text-amber-900">
            {report.disclaimer}
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="text-xs font-semibold uppercase text-slate-500">Planning Rule Status</div>
              <div className="mt-1 flex items-center gap-2 text-lg font-bold">
                {report.is_planning_valid ? (
                  <>
                    <CheckCircle2 className="h-5 w-5 text-emerald-600" />
                    <span className="text-emerald-700">No Structural Errors</span>
                  </>
                ) : (
                  <>
                    <ShieldAlert className="h-5 w-5 text-rose-600" />
                    <span className="text-rose-700">Errors Detected</span>
                  </>
                )}
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="text-xs font-semibold uppercase text-slate-500">Errors</div>
              <div className="mt-1 text-2xl font-bold text-rose-600">{report.error_count}</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="text-xs font-semibold uppercase text-slate-500">Planning Warnings</div>
              <div className="mt-1 text-2xl font-bold text-amber-600">{report.warning_count}</div>
            </div>
          </div>

          {report.issues.length === 0 ? (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-6 text-center text-sm font-medium text-emerald-800">
              All user-entered schedules in {report.version_code} pass configured planning checks with 0 warnings.
            </div>
          ) : (
            <div className="space-y-2.5">
              {report.issues.map((issue, idx) => {
                const isErr = issue.severity === "error";
                return (
                  <div
                    key={idx}
                    className={`rounded-xl border p-4 shadow-sm ${
                      isErr ? "border-rose-200 bg-rose-50/70" : "border-amber-200 bg-amber-50/70"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        {isErr ? (
                          <ShieldAlert className="h-4 w-4 text-rose-600" />
                        ) : (
                          <AlertTriangle className="h-4 w-4 text-amber-600" />
                        )}
                        <span
                          className={`rounded px-2 py-0.5 text-[11px] font-bold uppercase ${
                            isErr ? "bg-rose-600 text-white" : "bg-amber-600 text-white"
                          }`}
                        >
                          {issue.severity}
                        </span>
                        <span className="font-mono text-xs font-semibold text-slate-800">{issue.code}</span>
                      </div>
                      <div className="flex flex-wrap gap-2 text-xs text-slate-600">
                        {issue.train_number && <span className="rounded bg-white px-2 py-0.5 font-medium">Train {issue.train_number}</span>}
                        {issue.other_train_number && <span className="rounded bg-white px-2 py-0.5 font-medium">vs {issue.other_train_number}</span>}
                        {issue.station_code && <span className="rounded bg-white px-2 py-0.5 font-medium">Stn {issue.station_code}</span>}
                        {issue.section_code && <span className="rounded bg-white px-2 py-0.5 font-medium">Sec {issue.section_code}</span>}
                        {issue.day_of_week && <span className="rounded bg-white px-2 py-0.5 font-medium">{issue.day_of_week}</span>}
                      </div>
                    </div>
                    <p className="mt-2 text-sm text-slate-800">{issue.message}</p>
                  </div>
                );
              })}
            </div>
          )}
        </>
      )}
    </div>
  );
};
