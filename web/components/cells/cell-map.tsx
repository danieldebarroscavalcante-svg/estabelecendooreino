"use client";

import "leaflet/dist/leaflet.css";

import type { CircleMarker, Map as LeafletMap } from "leaflet";
import { useEffect, useRef, useState } from "react";

export type MapPoint = { id: string; latitude: number; longitude: number; label: string };

// Guaianases, where the temple is. Used when no point is known yet.
const DEFAULT_CENTER: [number, number] = [-23.541, -46.408];
const ACCENT = "#F26B1D";

/**
 * OpenStreetMap map (no key, no tracking). Shows the groups as circles; in picker mode, a click
 * moves the pin. Leaflet touches `window`, so it loads only in the browser.
 */
export function CellMap({
  points = [],
  onSelect,
  picker,
  className = "h-80",
}: {
  points?: MapPoint[];
  onSelect?: (id: string) => void;
  picker?: { value: { latitude: number; longitude: number } | null; onChange: (value: { latitude: number; longitude: number }) => void };
  className?: string;
}) {
  const box = useRef<HTMLDivElement>(null);
  const map = useRef<LeafletMap | null>(null);
  const layers = useRef<CircleMarker[]>([]);
  const pin = useRef<CircleMarker | null>(null);
  const handlers = useRef({ onSelect, onChange: picker?.onChange });
  const [ready, setReady] = useState(false);

  useEffect(() => {
    handlers.current = { onSelect, onChange: picker?.onChange };
  }, [onSelect, picker?.onChange]);

  useEffect(() => {
    let cancelled = false;
    import("leaflet").then((L) => {
      if (cancelled || !box.current || map.current) return;
      const m = L.map(box.current, { scrollWheelZoom: false, attributionControl: true }).setView(DEFAULT_CENTER, 13);
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      }).addTo(m);
      m.on("click", (e) => handlers.current.onChange?.({ latitude: e.latlng.lat, longitude: e.latlng.lng }));
      map.current = m;
      setReady(true);
      setTimeout(() => m.invalidateSize(), 50);
    });
    return () => {
      cancelled = true;
      map.current?.remove();
      map.current = null;
      setReady(false);
    };
  }, []);

  useEffect(() => {
    let alive = true;
    import("leaflet").then((L) => {
      const m = map.current;
      if (!alive || !m) return;
      layers.current.forEach((l) => l.remove());
      layers.current = points.map((p) =>
        L.circleMarker([p.latitude, p.longitude], { radius: 11, color: "#ffffff", weight: 3, fillColor: ACCENT, fillOpacity: 1 })
          .addTo(m)
          .bindTooltip(p.label, { direction: "top", offset: [0, -10] })
          .on("click", () => handlers.current.onSelect?.(p.id)),
      );
      if (points.length === 1) m.setView([points[0].latitude, points[0].longitude], 14);
      else if (points.length > 1) m.fitBounds(L.latLngBounds(points.map((p) => [p.latitude, p.longitude])), { padding: [32, 32], maxZoom: 15 });
    });
    return () => {
      alive = false;
    };
  }, [points, ready]);

  useEffect(() => {
    let alive = true;
    const value = picker?.value;
    import("leaflet").then((L) => {
      const m = map.current;
      if (!alive || !m) return;
      pin.current?.remove();
      pin.current = null;
      if (value) {
        pin.current = L.circleMarker([value.latitude, value.longitude], { radius: 12, color: "#ffffff", weight: 3, fillColor: ACCENT, fillOpacity: 1 }).addTo(m);
        m.setView([value.latitude, value.longitude], Math.max(m.getZoom(), 16));
      }
    });
    return () => {
      alive = false;
    };
  }, [picker?.value, ready]);

  return <div ref={box} className={`relative z-0 w-full overflow-hidden rounded-card bg-fill ${className}`} role="region" aria-label="Mapa" />;
}
