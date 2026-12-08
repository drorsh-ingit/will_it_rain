import type { Place } from "../api";

const KEY = "will-it-rain:last-place";

/** Parse a stored place, rejecting anything malformed (storage is user-editable). */
export function parsePlace(raw: string | null): Place | null {
  if (!raw) return null;
  try {
    const v = JSON.parse(raw);
    if (
      v &&
      typeof v.name === "string" &&
      Number.isFinite(v.lat) &&
      Number.isFinite(v.lon) &&
      Math.abs(v.lat) <= 90 &&
      Math.abs(v.lon) <= 180
    ) {
      return { name: v.name.slice(0, 200), lat: v.lat, lon: v.lon };
    }
  } catch {
    /* fall through */
  }
  return null;
}

export function loadLastPlace(): Place | null {
  try {
    return parsePlace(localStorage.getItem(KEY));
  } catch {
    return null; // storage blocked (e.g. private mode)
  }
}

export function saveLastPlace(place: Place): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(place));
  } catch {
    /* storage blocked or full: remembering is best-effort */
  }
}
