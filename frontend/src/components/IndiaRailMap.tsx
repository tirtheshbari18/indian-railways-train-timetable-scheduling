import React, { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { Maximize2, Minimize2, Search } from "lucide-react";
import type { Section, Station, TrainSchedule } from "../types";

interface Props {
  stations: Station[];
  sections: Section[];
  schedules?: TrainSchedule[];
}

type RailwayOverlay = "standard" | "maxspeed" | "electrification" | "gauge" | "signals";

const ZONE_COLORS: Record<string, string> = {
  CR: "#dc2626",
  WR: "#2563eb",
  NR: "#059669",
  SR: "#d97706",
  ER: "#7c3aed",
  SER: "#0891b2",
  SCR: "#db2777",
  "WEST-STUDY": "#f59e0b",
  "CENTRAL-STUDY": "#ea580c",
};

export const IndiaRailMap: React.FC<Props> = ({ stations, sections, schedules = [] }) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const overlayRef = useRef<L.TileLayer | null>(null);
  const markersLayerRef = useRef<L.LayerGroup | null>(null);

  const [overlay, setOverlay] = useState<RailwayOverlay>("standard");
  const [showStations, setShowStations] = useState(true);
  const [showTracks, setShowTracks] = useState(true);
  const [fullscreen, setFullscreen] = useState(false);
  const [mapQuery, setMapQuery] = useState("");
  const [highlightTrain, setHighlightTrain] = useState("");
  const [statusNote, setStatusNote] = useState<string | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: [22.5, 79.0],
      zoom: 5,
      zoomControl: true,
    });

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18,
      attribution: "&copy; OpenStreetMap contributors",
    }).addTo(map);

    const railLayer = L.tileLayer(`https://tiles.openrailwaymap.org/${overlay}/{z}/{x}/{y}.png`, {
      maxZoom: 18,
      opacity: 0.85,
      attribution: "Railway layer: &copy; OpenRailwayMap (CC-BY-SA)",
    }).addTo(map);

    const markers = L.layerGroup().addTo(map);
    mapRef.current = map;
    overlayRef.current = railLayer;
    markersLayerRef.current = markers;

    return () => {
      map.remove();
      mapRef.current = null;
      overlayRef.current = null;
      markersLayerRef.current = null;
    };
  }, []);

  useEffect(() => {
    setTimeout(() => mapRef.current?.invalidateSize(), 150);
  }, [fullscreen]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (overlayRef.current) {
      map.removeLayer(overlayRef.current);
    }
    const nextLayer = L.tileLayer(`https://tiles.openrailwaymap.org/${overlay}/{z}/{x}/{y}.png`, {
      maxZoom: 18,
      opacity: 0.85,
      attribution: "Railway layer: &copy; OpenRailwayMap (CC-BY-SA)",
    }).addTo(map);
    overlayRef.current = nextLayer;
  }, [overlay]);

  useEffect(() => {
    const map = mapRef.current;
    const group = markersLayerRef.current;
    if (!map || !group) return;

    group.clearLayers();
    const stnById = new Map<number, Station>();
    const boundsPoints: L.LatLngExpression[] = [];

    for (const s of stations) {
      stnById.set(s.id, s);
    }

    if (showTracks) {
      for (const sec of sections) {
        const a = stnById.get(sec.from_station_id);
        const b = stnById.get(sec.to_station_id);
        if (a?.latitude != null && a?.longitude != null && b?.latitude != null && b?.longitude != null) {
          L.polyline(
            [
              [a.latitude, a.longitude],
              [b.latitude, b.longitude],
            ],
            {
              color: sec.track_type === "single" ? "#dc2626" : "#2563eb",
              weight: 3,
              dashArray: sec.track_type === "single" ? "6 4" : undefined,
            }
          )
            .bindPopup(
              `<div style="font-size:12px;">
                <strong>${sec.code}</strong> (${sec.track_type})<br/>
                ${sec.name}<br/>
                Railway Distance: ${sec.distance_km} km | Max Speed: ${sec.max_planning_speed_kmph} km/h
              </div>`
            )
            .addTo(group);
        }
      }
    }

    if (highlightTrain) {
      const sc = schedules.find((s) => s.train_number === highlightTrain);
      if (sc) {
        const routePts: L.LatLngExpression[] = [];
        for (const st of [...sc.stops].sort((a, b) => a.stop_sequence - b.stop_sequence)) {
          const stn = stnById.get(st.station_id);
          if (stn?.latitude != null && stn?.longitude != null) {
            routePts.push([stn.latitude, stn.longitude]);
          }
        }
        if (routePts.length >= 2) {
          L.polyline(routePts, { color: "#16a34a", weight: 5, opacity: 0.9 })
            .bindPopup(`<strong>Train ${sc.train_number}</strong> — ${sc.train_name}`)
            .addTo(group);
        }
      }
    }

    if (showStations) {
      for (const stn of stations) {
        if (stn.latitude != null && stn.longitude != null) {
          const pt: L.LatLngExpression = [stn.latitude, stn.longitude];
          boundsPoints.push(pt);
          const color = ZONE_COLORS[stn.zone_label] || "#4f46e5";
          L.circleMarker(pt, {
            radius: stn.station_type === "junction" ? 8 : 6,
            color: "#0f172a",
            weight: 2,
            fillColor: color,
            fillOpacity: 0.9,
          })
            .bindPopup(
              `<div style="font-size:12px;">
                <strong>${stn.code}</strong> — ${stn.name}<br/>
                Zone: <strong>${stn.zone_label}</strong> | Platforms: <strong>${stn.platform_count}</strong><br/>
                Gauge: ${stn.track_gauge || "BG_1676"} | Electrification: ${stn.electrification_status || "unknown"}<br/>
                Provenance: <code>${stn.provenance}</code>
              </div>`
            )
            .addTo(group);
        }
      }
    }

    if (boundsPoints.length >= 2 && !highlightTrain) {
      map.fitBounds(L.latLngBounds(boundsPoints), { padding: [40, 40], maxZoom: 8 });
    }
  }, [stations, sections, schedules, showStations, showTracks, highlightTrain]);

  const handleFindStation = (e: React.FormEvent) => {
    e.preventDefault();
    setStatusNote(null);
    const q = mapQuery.trim().toLowerCase();
    if (!q) return;
    const match = stations.find(
      (s) => s.code.toLowerCase() === q || s.name.toLowerCase().includes(q)
    );
    if (!match) {
      setStatusNote(`Station '${mapQuery}' not found in loaded stations.`);
      return;
    }
    if (match.latitude == null || match.longitude == null) {
      setStatusNote(`Station ${match.code} exists (${match.name}), but has no coordinates.`);
      return;
    }
    mapRef.current?.setView([match.latitude, match.longitude], 11);
    setStatusNote(`Focused on ${match.code} — ${match.name}`);
  };

  return (
    <div
      className={`rounded-xl border border-slate-200 bg-white p-4 shadow-sm ${
        fullscreen ? "fixed inset-4 z-50 flex flex-col" : ""
      }`}
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-slate-800">
            India Railway Network Map (OpenStreetMap + OpenRailwayMap)
          </h3>
          <p className="text-xs text-slate-500">
            Uses real OpenStreetMap &amp; OpenRailwayMap infrastructure layers (tracks, signals, speed, electrification, gauge).
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-1.5 text-xs">
          {(
            [
              ["standard", "Tracks & Yards"],
              ["maxspeed", "Max Speed"],
              ["electrification", "Electrification"],
              ["gauge", "Gauge"],
              ["signals", "Signals"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setOverlay(key)}
              className={`rounded-lg px-2.5 py-1 font-medium transition ${
                overlay === key
                  ? "bg-indigo-600 text-white"
                  : "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              {label}
            </button>
          ))}
          <button
            type="button"
            onClick={() => setFullscreen((f) => !f)}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-50"
            title="Toggle Fullscreen"
          >
            {fullscreen ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
          </button>
        </div>
      </div>

      <div className="mb-3 flex flex-wrap items-center justify-between gap-2 text-xs">
        <form onSubmit={handleFindStation} className="flex items-center gap-1.5">
          <input
            type="text"
            value={mapQuery}
            onChange={(e) => setMapQuery(e.target.value)}
            placeholder="Find station code or name..."
            className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1 rounded-lg bg-slate-800 px-2.5 py-1 font-medium text-white hover:bg-slate-700"
          >
            <Search className="h-3 w-3" /> Locate
          </button>
        </form>

        <div className="flex flex-wrap items-center gap-3">
          {schedules.length > 0 && (
            <select
              value={highlightTrain}
              onChange={(e) => setHighlightTrain(e.target.value)}
              className="rounded-lg border border-slate-300 px-2 py-1 text-xs"
            >
              <option value="">Highlight Train Route...</option>
              {schedules.map((sc) => (
                <option key={sc.id} value={sc.train_number}>
                  {sc.train_number} — {sc.train_name}
                </option>
              ))}
            </select>
          )}
          <label className="inline-flex items-center gap-1">
            <input type="checkbox" checked={showStations} onChange={(e) => setShowStations(e.target.checked)} />
            Stations
          </label>
          <label className="inline-flex items-center gap-1">
            <input type="checkbox" checked={showTracks} onChange={(e) => setShowTracks(e.target.checked)} />
            Corridor Sections
          </label>
        </div>
      </div>

      {statusNote && <div className="mb-2 text-xs font-medium text-indigo-700">{statusNote}</div>}

      <div
        ref={containerRef}
        className={`w-full overflow-hidden rounded-lg border border-slate-200 z-10 ${
          fullscreen ? "flex-1 min-h-[420px]" : "h-[380px]"
        }`}
      />

      <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500">
        <span>
          Legend: <strong className="text-amber-700">Amber</strong> = Synthetic Demo Stations |{" "}
          <strong className="text-indigo-700">Indigo/Zone</strong> = Loaded Stations |{" "}
          <strong className="text-rose-600">Dashed Red</strong> = Single-Line |{" "}
          <strong className="text-emerald-600">Green</strong> = Highlighted Train Route
        </span>
        <span>OpenStreetMap (ODbL) &amp; OpenRailwayMap (CC-BY-SA)</span>
      </div>
    </div>
  );
};
