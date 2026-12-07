export type Forecast =
  | {
      status: "ok";
      probability: number;
      p_0_15: number;
      p_15_30: number;
      raining_now: boolean;
      eta_minutes: number | null;
      peak_rate: number;
      intensity: "none" | "light" | "moderate" | "heavy";
      current_intensity: "none" | "light" | "moderate" | "heavy";
      radar_time: string;
      radar_age_minutes: number;
      source: string;
    }
  | { status: "outside_coverage"; radar_time: string; radar_age_minutes: number; source: string };

export type Place = { name: string; lat: number; lon: number };
export type Suggestion = { place_id: string; description: string; lat?: number; lon?: number };
export type Frame = { lead: number; time: string; url: string };
export type Frames = {
  bounds: [[number, number], [number, number]];
  radar_time: string;
  radar_age_minutes: number;
  source: string;
  has_rain: boolean;
  frames: Frame[];
};

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

async function get<T>(path: string, params: Record<string, string | number> = {}, signal?: AbortSignal): Promise<T> {
  const query = new URLSearchParams(Object.entries(params).map(([k, v]) => [k, String(v)]));
  const url = query.size ? `${path}?${query}` : path;
  let resp: Response;
  try {
    resp = await fetch(url, { signal });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") throw err;
    throw new ApiError(0, "אין חיבור לשרת. בדקו את החיבור לאינטרנט.");
  }
  if (!resp.ok) {
    const messages: Record<number, string> = {
      404: "לא מצאנו את המקום הזה.",
      422: "הקלט אינו תקין.",
      502: "חיפוש המקום נכשל. נסו שוב.",
      503: "השירות אינו זמין כרגע. נסו שוב בעוד רגע.",
    };
    throw new ApiError(resp.status, messages[resp.status] ?? "משהו השתבש.");
  }
  return resp.json();
}

export const getForecast = (lat: number, lon: number) => get<Forecast>("/api/forecast", { lat, lon });
export const getFrames = () => get<Frames>("/api/frames");
export const searchPlace = (q: string) => get<Place>("/api/geocode", { q });
export const placeById = (placeId: string) => get<Place>("/api/geocode", { place_id: placeId });
export const autocomplete = (q: string, signal?: AbortSignal) =>
  get<Suggestion[]>("/api/autocomplete", { q }, signal);

export function currentPosition(): Promise<{ lat: number; lon: number }> {
  return new Promise((resolve, reject) => {
    if (!("geolocation" in navigator)) {
      reject(new Error("הדפדפן הזה לא יכול לשתף מיקום."));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => resolve({ lat: pos.coords.latitude, lon: pos.coords.longitude }),
      (err) =>
        reject(
          new Error(
            err.code === err.PERMISSION_DENIED
              ? "ההרשאה למיקום נדחתה. אפשרו אותה בהגדרות הדפדפן, או הקלידו מקום."
              : "לא הצלחנו לקבל את המיקום. נסו שוב, או הקלידו מקום.",
          ),
        ),
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 },
    );
  });
}
