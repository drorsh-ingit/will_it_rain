import L from "leaflet";
import { useEffect, useRef } from "react";
import type { Frames } from "../api";

const ISRAEL_CENTRE: L.LatLngTuple = [31.9, 34.95];

type Props = {
  frames: Frames | null;
  index: number;
  point: { lat: number; lon: number } | null;
  onPick: (lat: number, lon: number) => void;
};

export default function MapView({ frames, index, point, onPick }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const overlay = useRef<L.ImageOverlay | null>(null);
  const marker = useRef<L.CircleMarker | null>(null);
  const pick = useRef(onPick);
  pick.current = onPick;
  const pointRef = useRef<Props["point"]>(null);
  const pointSetAt = useRef(0);

  useEffect(() => {
    if (!container.current) return;
    const m = L.map(container.current, { center: ISRAEL_CENTRE, zoom: 8, minZoom: 6, maxZoom: 13 });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> · מכ"ם: השירות המטאורולוגי',
    }).addTo(m);
    m.on("click", (e) => pick.current(e.latlng.lat, e.latlng.lng));
    map.current = m;
    // The container changes size when the forecast card appears or the phone rotates; Leaflet caches its
    // size, so tell it, and keep a freshly chosen place centred while the layout settles.
    const observer = new ResizeObserver(() => {
      m.invalidateSize({ pan: false });
      const p = pointRef.current;
      if (p && Date.now() - pointSetAt.current < 3000) m.setView([p.lat, p.lon], m.getZoom(), { animate: false });
    });
    observer.observe(container.current);
    return () => {
      observer.disconnect();
      m.remove();
      map.current = null;
      overlay.current = null;
      marker.current = null;
    };
  }, []);

  useEffect(() => {
    const m = map.current;
    const frame = frames?.frames[Math.min(index, (frames?.frames.length ?? 1) - 1)];
    if (!m || !frames || !frame) return;
    if (!overlay.current) {
      overlay.current = L.imageOverlay(frame.url, frames.bounds, { opacity: 0.75 }).addTo(m);
    } else {
      overlay.current.setBounds(L.latLngBounds(frames.bounds));
      overlay.current.setUrl(frame.url);
    }
  }, [frames, index]);

  useEffect(() => {
    const m = map.current;
    if (!m) return;
    marker.current?.remove();
    marker.current = null;
    pointRef.current = point;
    pointSetAt.current = Date.now();
    if (!point) return;
    marker.current = L.circleMarker([point.lat, point.lon], {
      radius: 8, color: "#ffffff", weight: 2, fillColor: "#4cc2ff", fillOpacity: 1,
    }).addTo(m);
    m.invalidateSize({ pan: false });
    m.setView([point.lat, point.lon], Math.max(m.getZoom(), 10), { animate: false });
  }, [point]);

  return <div ref={container} dir="ltr" className="h-full w-full" aria-label='מפת מכ"ם גשם' />;
}
