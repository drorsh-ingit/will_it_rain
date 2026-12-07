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

  useEffect(() => {
    if (!container.current) return;
    const m = L.map(container.current, { center: ISRAEL_CENTRE, zoom: 8, minZoom: 6, maxZoom: 13 });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> · מכ"ם: השירות המטאורולוגי',
    }).addTo(m);
    m.on("click", (e) => pick.current(e.latlng.lat, e.latlng.lng));
    map.current = m;
    return () => {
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
    if (!point) return;
    marker.current = L.circleMarker([point.lat, point.lon], {
      radius: 8, color: "#ffffff", weight: 2, fillColor: "#4cc2ff", fillOpacity: 1,
    }).addTo(m);
    m.setView([point.lat, point.lon], Math.max(m.getZoom(), 10));
  }, [point]);

  return <div ref={container} dir="ltr" className="h-full w-full" aria-label='מפת מכ"ם גשם' />;
}
