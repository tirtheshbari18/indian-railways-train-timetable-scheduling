import React, { useState } from "react";
import { Download, FileSpreadsheet, FileText, Printer, Upload } from "lucide-react";
import { api, ApiError } from "../api";
import type { BulkImportResult, TimetableVersion, User } from "../types";

interface Props {
  version: TimetableVersion | null;
  currentUser: User;
  onImported: () => void;
}

export const ImportExportView: React.FC<Props> = ({ version, currentUser, onImported }) => {
  const [fmt, setFmt] = useState<"csv" | "json">("csv");
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<BulkImportResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const canImport = (currentUser.role === "admin" || currentUser.role === "planner") && version?.status === "draft";

  const handleExport = async (type: "csv" | "pdf") => {
    if (!version) return;
    setError(null);
    try {
      const ext = type === "csv" ? "timetable.csv" : "study_report.pdf";
      await api.downloadFile(`/versions/${version.id}/export/${type}`, `${version.version_code}_${ext}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Export failed.");
    }
  };

  const handleImport = async (dryRun: boolean) => {
    if (!version || !file) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.importSchedules(version.id, fmt, dryRun, file);
      setResult(res);
      if (!dryRun && res.errors.length === 0) {
        onImported();
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Import failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      {error && <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">{error}</div>}

      {/* Exports & Printable Report */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-base font-bold text-slate-900">Exports & Printable Study Reports</h2>
        <p className="mt-1 text-xs text-slate-500">
          Download structured CSV timetables, server-generated PDF study booklets, or print the active schedule view.
        </p>

        <div className="mt-4 flex flex-wrap gap-3">
          <button
            type="button"
            disabled={!version}
            onClick={() => handleExport("csv")}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-50 disabled:opacity-40"
          >
            <FileSpreadsheet className="h-4 w-4 text-emerald-600" />
            Export CSV
          </button>

          <button
            type="button"
            disabled={!version}
            onClick={() => handleExport("pdf")}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-40"
          >
            <FileText className="h-4 w-4" />
            Export PDF Study Report
          </button>

          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-50"
          >
            <Printer className="h-4 w-4 text-slate-600" />
            Print Current View
          </button>
        </div>
      </div>

      {/* Bulk Import */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-bold text-slate-900">Bulk Schedule Import (CSV / JSON)</h2>
            <p className="mt-1 text-xs text-slate-500">
              Run a dry-run check first to validate station codes, HH:MM times, day offsets, and running-day masks before committing to a draft version.
            </p>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => api.downloadFile("/sample-templates/csv", "sample_timetable_import.csv")}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" /> Sample CSV
            </button>
            <button
              type="button"
              onClick={() => api.downloadFile("/sample-templates/json", "sample_timetable_import.json")}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" /> Sample JSON
            </button>
          </div>
        </div>

        {!canImport ? (
          <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
            Bulk import requires an Admin or Planner role AND an active version in <strong>draft</strong> status.
          </div>
        ) : (
          <div className="mt-4 space-y-4">
            <div className="flex flex-wrap items-center gap-3">
              <select
                value={fmt}
                onChange={(e) => setFmt(e.target.value as "csv" | "json")}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="csv">CSV Format</option>
                <option value="json">JSON Format</option>
              </select>

              <input
                type="file"
                accept={fmt === "csv" ? ".csv,text/csv" : ".json,application/json"}
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="text-sm text-slate-700 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-100 file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-slate-700"
              />
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={!file || busy}
                onClick={() => handleImport(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-600 bg-white px-4 py-2 text-xs font-semibold text-indigo-700 hover:bg-indigo-50 disabled:opacity-40"
              >
                <Upload className="h-3.5 w-3.5" /> Dry-Run Validate
              </button>
              <button
                type="button"
                disabled={!file || busy}
                onClick={() => handleImport(false)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-40"
              >
                <Upload className="h-3.5 w-3.5" /> Commit Import to {version?.version_code}
              </button>
            </div>
          </div>
        )}

        {result && (
          <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs">
            <div className="font-bold text-slate-900">
              {result.dry_run ? "Dry-Run Preview" : "Import Completed"} — Trains: {result.imported_trains} | Stops:{" "}
              {result.imported_stops}
            </div>
            {result.warnings.map((w, i) => (
              <div key={i} className="mt-1 text-emerald-700">
                {w}
              </div>
            ))}
            {result.errors.length > 0 && (
              <ul className="mt-2 list-disc space-y-1 pl-4 text-rose-700">
                {result.errors.map((err, i) => (
                  <li key={i}>{err}</li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
