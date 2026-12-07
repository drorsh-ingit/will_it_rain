export type Tone = "rain" | "maybe" | "dry";

type Intensity = "none" | "light" | "moderate" | "heavy";
type Summary = {
  current_intensity?: Intensity;
  probability: number;
  raining_now: boolean;
  eta_minutes: number | null;
  intensity: Intensity;
};

const STRENGTH: Record<Exclude<Intensity, "none">, string> = { light: "קלה", moderate: "בינונית", heavy: "חזקה" };

export function formatPercent(p: number): string {
  return `${Math.round(Math.min(Math.max(p, 0), 1) * 100)}%`;
}

export function tone(p: number): Tone {
  if (p >= 0.6) return "rain";
  if (p >= 0.25) return "maybe";
  return "dry";
}

export function headline(f: Summary): string {
  if (f.raining_now) return "עכשיו יורד גשם";
  if (f.probability >= 0.7) return "צפוי גשם";
  if (f.probability >= 0.4) return "יכול להיות שיירד גשם";
  if (f.probability >= 0.15) return "לא סביר שיירד גשם";
  return "לא צפוי גשם";
}

export function intensityText(f: Summary): string | null {
  return f.intensity === "none" ? null : `עוצמה צפויה: ${STRENGTH[f.intensity]}`;
}

const NOW: Record<Exclude<Intensity, "none">, string> = { light: "קל", moderate: "בינוני", heavy: "חזק" };

/** What is happening at the place right now. */
export function nowStatus(f: { raining_now: boolean; current_intensity: Intensity }): string {
  if (!f.raining_now || f.current_intensity === "none") return "עכשיו: לא יורד גשם";
  return `עכשיו: יורד גשם ${NOW[f.current_intensity]}`;
}

export function detail(f: Summary): string | null {
  if (f.raining_now || f.probability < 0.4 || f.eta_minutes === null) return null;
  return `צפוי להתחיל ${f.eta_minutes <= 1 ? "בכל רגע" : `בעוד כ-${f.eta_minutes} דקות`}.`;
}

export function frameLabel(lead: number): string {
  return lead === 0 ? "עכשיו" : `+${lead} דק׳`;
}

export function nextIndex(current: number, count: number): number {
  return count <= 0 ? 0 : (current + 1) % count;
}

export function clockTime(iso: string, timeZone = "Asia/Jerusalem"): string {
  return new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone }).format(new Date(iso));
}
