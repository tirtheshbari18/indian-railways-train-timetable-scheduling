import React, { useState } from "react";
import { Plus, Trash2, X } from "lucide-react";
import { api, ApiError } from "../api";
import type { ScheduleStop, Station, Train, TrainSchedule } from "../types";
import { DAY_LABELS, validateScheduleClient } from "../utils/timeUtils";

interface Props {
  versionId: number;
  stations: Station[];
  trains: Train[];
  initialSchedule?: TrainSchedule | null;
  onClose: () => void;
  onSaved: () => void;
}

export const ScheduleEditorModal: React.FC<Props> = ({
  versionId,
  stations,
  trains,
  initialSchedule,
  onClose,
  onSaved,
}) => {
  const [trainId, setTrainId] = useState<number>(initialSchedule?.train_id ?? trains[0]?.id ?? 0);
  const [mask, setMask] = useState<string>(initialSchedule?.running_days_mask ?? "1111111");
  const [isActive, setIsActive] = useState<boolean>(initialSchedule?.is_active ?? true);
  const [notes, setNotes] = useState<string>(initialSchedule?.notes ?? "");
  const [stops, setStops] = useState<ScheduleStop[]>(() => {
    if (initialSchedule && initialSchedule.stops.length >= 2) {
      return initialSchedule.stops.map((s) => ({ ...s }));
    }
    return [
      {
        stop_sequence: 1,
        station_id: stations[0]?.id ?? 0,
        arrival_time: null,
        arrival_day_offset: 0,
        departure_time: "08:00",
        departure_day_offset: 0,
        platform_number: "PF-1",
        min_halt_minutes: 5,
        is_technical_halt: false,
        distance_km: 0,
        remarks: "Origin",
      },
      {
        stop_sequence: 2,
        station_id: stations[1]?.id ?? stations[0]?.id ?? 0,
        arrival_time: "09:00",
        arrival_day_offset: 0,
        departure_time: null,
        departure_day_offset: 0,
        platform_number: "PF-1",
        min_halt_minutes: 5,
        is_technical_halt: false,
        distance_km: 78,
        remarks: "Destination",
      },
    ];
  });

  const [errors, setErrors] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);

  const toggleDay = (idx: number) => {
    const arr = mask.split("");
    arr[idx] = arr[idx] === "1" ? "0" : "1";
    const next = arr.join("");
    if (next !== "0000000") setMask(next);
  };

  const updateStop = (idx: number, patch: Partial<ScheduleStop>) => {
    setStops((prev) => prev.map((st, i) => (i === idx ? { ...st, ...patch } : st)));
  };

  const addStop = () => {
    setStops((prev) => {
      const nextSeq = prev.length + 1;
      const last = prev[prev.length - 1];
      return [
        ...prev,
        {
          stop_sequence: nextSeq,
          station_id: stations[Math.min(prev.length, stations.length - 1)]?.id ?? 0,
          arrival_time: "10:00",
          arrival_day_offset: last?.departure_day_offset ?? 0,
          departure_time: null,
          departure_day_offset: last?.departure_day_offset ?? 0,
          platform_number: "PF-1",
          min_halt_minutes: 2,
          is_technical_halt: false,
          distance_km: (last?.distance_km ?? 0) + 50,
          remarks: "",
        },
      ];
    });
  };

  const removeStop = (idx: number) => {
    if (stops.length <= 2) return;
    setStops((prev) =>
      prev.filter((_, i) => i !== idx).map((st, i) => ({ ...st, stop_sequence: i + 1 }))
    );
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const clientErrs = validateScheduleClient(stops);
    if (!trainId) clientErrs.unshift("Please select a study train.");
    if (clientErrs.length > 0) {
      setErrors(clientErrs);
      return;
    }

    setErrors([]);
    setSaving(true);
    try {
      await api.upsertSchedule(versionId, {
        train_id: trainId,
        running_days_mask: mask,
        is_active: isActive,
        notes: notes || null,
        stops: stops.map((s, idx) => ({
          stop_sequence: idx + 1,
          station_id: Number(s.station_id),
          section_id: s.section_id ?? null,
          arrival_time: s.arrival_time || null,
          arrival_day_offset: Number(s.arrival_day_offset) || 0,
          departure_time: s.departure_time || null,
          departure_day_offset: Number(s.departure_day_offset) || 0,
          platform_number: s.platform_number || null,
          min_halt_minutes: Number(s.min_halt_minutes) || 0,
          is_technical_halt: Boolean(s.is_technical_halt),
          distance_km: Number(s.distance_km) || 0,
          remarks: s.remarks || null,
        })),
      });
      onSaved();
    } catch (err) {
      setErrors([err instanceof ApiError ? err.message : "Failed to save schedule."]);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
      <div className="max-h-[92vh] w-full max-w-5xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl">
        <div className="mb-4 flex items-center justify-between border-b border-slate-200 pb-3">
          <div>
            <h2 className="text-lg font-bold text-slate-900">
              {initialSchedule ? `Edit Schedule — ${initialSchedule.train_number}` : "Add Train Schedule to Draft"}
            </h2>
            <p className="text-xs text-slate-500">
              Use Day Offset (+0, +1, +2) for schedules crossing midnight.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
            aria-label="Close modal"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Study Train</label>
              <select
                value={trainId}
                disabled={Boolean(initialSchedule)}
                onChange={(e) => setTrainId(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
              >
                {trains.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.train_number} — {t.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Running Days (Origin)</label>
              <div className="flex flex-wrap gap-1.5">
                {DAY_LABELS.map((lbl, idx) => {
                  const active = mask[idx] === "1";
                  return (
                    <button
                      key={lbl}
                      type="button"
                      onClick={() => toggleDay(idx)}
                      className={`rounded-md px-2.5 py-1 text-xs font-semibold transition ${
                        active
                          ? "bg-indigo-600 text-white"
                          : "border border-slate-300 bg-white text-slate-600 hover:bg-slate-50"
                      }`}
                    >
                      {lbl}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="flex items-end gap-4">
              <label className="inline-flex items-center gap-2 text-sm font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={isActive}
                  onChange={(e) => setIsActive(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-indigo-600"
                />
                Active in planning checks
              </label>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Schedule Notes</label>
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Planning assumption notes..."
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-200">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold text-slate-700">
                <tr>
                  <th className="px-2 py-2">#</th>
                  <th className="px-2 py-2">Station</th>
                  <th className="px-2 py-2">Arr (HH:MM)</th>
                  <th className="px-2 py-2">Arr Day+</th>
                  <th className="px-2 py-2">Dep (HH:MM)</th>
                  <th className="px-2 py-2">Dep Day+</th>
                  <th className="px-2 py-2">Platform</th>
                  <th className="px-2 py-2">Min Halt</th>
                  <th className="px-2 py-2">Km</th>
                  <th className="px-2 py-2">Remarks</th>
                  <th className="px-2 py-2"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {stops.map((st, idx) => (
                  <tr key={idx}>
                    <td className="px-2 py-1.5 font-semibold text-slate-600">{idx + 1}</td>
                    <td className="px-2 py-1.5">
                      <select
                        value={st.station_id}
                        onChange={(e) => updateStop(idx, { station_id: Number(e.target.value) })}
                        className="rounded border border-slate-300 px-1.5 py-1 text-xs"
                      >
                        {stations.map((stn) => (
                          <option key={stn.id} value={stn.id}>
                            {stn.code} — {stn.name}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-2 py-1.5">
                      <input
                        type="text"
                        value={st.arrival_time ?? ""}
                        onChange={(e) => updateStop(idx, { arrival_time: e.target.value || null })}
                        placeholder="HH:MM"
                        className="w-20 rounded border border-slate-300 px-1.5 py-1 text-xs"
                      />
                    </td>
                    <td className="px-2 py-1.5">
                      <input
                        type="number"
                        min={0}
                        max={14}
                        value={st.arrival_day_offset}
                        onChange={(e) => updateStop(idx, { arrival_day_offset: Number(e.target.value) })}
                        className="w-14 rounded border border-slate-300 px-1.5 py-1 text-xs"
                      />
                    </td>
                    <td className="px-2 py-1.5">
                      <input
                        type="text"
                        value={st.departure_time ?? ""}
                        onChange={(e) => updateStop(idx, { departure_time: e.target.value || null })}
                        placeholder="HH:MM"
                        className="w-20 rounded border border-slate-300 px-1.5 py-1 text-xs"
                      />
                    </td>
                    <td className="px-2 py-1.5">
                      <input
                        type="number"
                        min={0}
                        max={14}
                        value={st.departure_day_offset}
                        onChange={(e) => updateStop(idx, { departure_day_offset: Number(e.target.value) })}
                        className="w-14 rounded border border-slate-300 px-1.5 py-1 text-xs"
                      />
                    </td>
                    <td className="px-2 py-1.5">
                      <input
                        type="text"
                        value={st.platform_number ?? ""}
                        onChange={(e) => updateStop(idx, { platform_number: e.target.value || null })}
                        placeholder="PF-1"
                        className="w-16 rounded border border-slate-300 px-1.5 py-1 text-xs"
                      />
                    </td>
                    <td className="px-2 py-1.5">
                      <input
                        type="number"
                        min={0}
                        max={240}
                        value={st.min_halt_minutes}
                        onChange={(e) => updateStop(idx, { min_halt_minutes: Number(e.target.value) })}
                        className="w-14 rounded border border-slate-300 px-1.5 py-1 text-xs"
                      />
                    </td>
                    <td className="px-2 py-1.5">
                      <input
                        type="number"
                        step="0.1"
                        min={0}
                        value={st.distance_km}
                        onChange={(e) => updateStop(idx, { distance_km: Number(e.target.value) })}
                        className="w-16 rounded border border-slate-300 px-1.5 py-1 text-xs"
                      />
                    </td>
                    <td className="px-2 py-1.5">
                      <input
                        type="text"
                        value={st.remarks ?? ""}
                        onChange={(e) => updateStop(idx, { remarks: e.target.value })}
                        className="w-28 rounded border border-slate-300 px-1.5 py-1 text-xs"
                      />
                    </td>
                    <td className="px-2 py-1.5">
                      <button
                        type="button"
                        onClick={() => removeStop(idx)}
                        disabled={stops.length <= 2}
                        className="rounded p-1 text-rose-600 hover:bg-rose-50 disabled:opacity-30"
                        title="Remove stop"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <button
            type="button"
            onClick={addStop}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Plus className="h-3.5 w-3.5" /> Add Stop
          </button>

          {errors.length > 0 && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
              <p className="font-semibold">Please resolve the following validation issues:</p>
              <ul className="mt-1 list-disc pl-4">
                {errors.map((err, i) => (
                  <li key={i}>{err}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="flex justify-end gap-2 border-t border-slate-200 pt-3">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {saving ? "Saving..." : "Save Schedule"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
