import { useEffect, useRef, useState } from "react";
import {
  autocomplete,
  currentPosition,
  getForecast,
  getFrames,
  placeById,
  searchPlace,
  type Forecast,
  type Frames,
  type Place,
  type Suggestion,
} from "../api";
import ForecastCard, { RadarStamp } from "../components/ForecastCard";
import MapView from "../components/MapView";
import { clockTime, frameLabel, nextIndex } from "../lib/forecast";
import { loadLastPlace, saveLastPlace } from "../lib/storage";

const PLAY_INTERVAL_MS = 450;
const REFRESH_MS = 60_000;

type Selected = { place: Place; forecast: Forecast };

export default function Home() {
  const [query, setQuery] = useState("");
  const [suggestions, setSuggestions] = useState<Suggestion[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Selected | null>(null);
  const [frames, setFrames] = useState<Frames | null>(null);
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(true);
  const skipSuggest = useRef(false);
  const selectedRef = useRef<Selected | null>(null);
  selectedRef.current = selected;
  const hasFrames = useRef(false);

  // Autocomplete
  useEffect(() => {
    const text = query.trim();
    if (skipSuggest.current || text.length < 3) {
      skipSuggest.current = false;
      setSuggestions([]);
      return;
    }
    const controller = new AbortController();
    const timer = setTimeout(() => {
      autocomplete(text, controller.signal)
        .then(setSuggestions)
        .catch((err) => err?.name !== "AbortError" && setSuggestions([]));
    }, 300);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query]);

  // Keep the radar and the chosen place's forecast current while the page stays open.
  useEffect(() => {
    let cancelled = false;
    const refresh = () => {
      getFrames()
        .then((data) => {
          if (cancelled) return;
          data.frames.forEach((f) => {
            new Image().src = f.url; // warm the cache so the animation is smooth
          });
          hasFrames.current = true;
          setFrames(data);
        })
        .catch((err) => !cancelled && !hasFrames.current && setError(err.message));
      const current = selectedRef.current;
      if (current) {
        getForecast(current.place.lat, current.place.lon)
          .then((forecast) => {
            if (!cancelled) setSelected((s) => (s && s.place === current.place ? { ...s, forecast } : s));
          })
          .catch(() => {
            /* keep showing the last forecast; the next refresh will retry */
          });
      }
    };
    refresh();
    const timer = setInterval(refresh, REFRESH_MS);
    // Phones pause timers in the background: catch up as soon as the page is visible again.
    const onVisible = () => document.visibilityState === "visible" && refresh();
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      cancelled = true;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, []);

  // Restore the last chosen place after a reload.
  useEffect(() => {
    const saved = loadLastPlace();
    if (!saved) return;
    skipSuggest.current = true;
    setQuery(saved.name);
    choose(async () => saved);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Animation runs by itself
  useEffect(() => {
    if (!playing || !frames) return;
    const timer = setInterval(() => setIndex((i) => nextIndex(i, frames.frames.length)), PLAY_INTERVAL_MS);
    return () => clearInterval(timer);
  }, [playing, frames]);

  async function choose(locate: () => Promise<Place>) {
    setBusy(true);
    setError(null);
    setSuggestions([]);
    try {
      const place = await locate();
      const forecast = await getForecast(place.lat, place.lon);
      setSelected({ place, forecast });
      saveLastPlace(place);
    } catch (err) {
      setError(err instanceof Error ? err.message : "משהו השתבש.");
    } finally {
      setBusy(false);
    }
  }

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const text = query.trim();
    if (text.length >= 2) choose(() => searchPlace(text));
  };

  const pick = (s: Suggestion) => {
    skipSuggest.current = true;
    setQuery(s.description);
    choose(async () =>
      s.lat !== undefined && s.lon !== undefined
        ? { name: s.description, lat: s.lat, lon: s.lon }
        : placeById(s.place_id),
    );
  };

  const useLocation = () =>
    choose(async () => ({ name: "המיקום שלך", ...(await currentPosition()) }));

  const count = frames?.frames.length ?? 0;
  const frame = frames?.frames[Math.min(index, count - 1)];

  return (
    <div className="flex h-full flex-col">
      <div className="px-4 pb-3">
        <form onSubmit={submit} className="relative">
          <label htmlFor="place" className="sr-only">
            איפה אתם?
          </label>
          <div className="flex gap-2">
            <input
              id="place"
              dir="auto"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="איפה אתם? רחוב ועיר, או כל מקום"
              autoComplete="off"
              enterKeyHint="search"
              className="min-w-0 flex-1 rounded-xl border border-line bg-deep px-4 py-3 text-base placeholder:text-mist/60 focus:border-rain focus:outline-none"
            />
            <button
              type="button"
              onClick={useLocation}
              disabled={busy}
              aria-label="השתמשו במיקום הנוכחי שלי"
              title="המיקום הנוכחי שלי"
              className="rounded-xl border border-line px-3.5 text-lg text-rain disabled:opacity-40"
            >
              📍
            </button>
            <button
              type="submit"
              disabled={busy || query.trim().length < 2}
              className="rounded-xl bg-rain px-4 py-3 text-base font-semibold text-night disabled:opacity-40"
            >
              {busy ? "…" : "בדיקה"}
            </button>
          </div>
          {suggestions.length > 0 && (
            <ul className="absolute z-[1100] mt-1 w-full overflow-hidden rounded-xl border border-line bg-panel shadow-xl">
              {suggestions.map((s) => (
                <li key={s.place_id}>
                  <button
                    type="button"
                    dir="auto"
                    onClick={() => pick(s)}
                    className="block w-full px-4 py-3 text-start text-sm hover:bg-line"
                  >
                    {s.description}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </form>

        {error && (
          <p role="alert" className="mt-2 rounded-xl border border-maybe/40 bg-maybe/10 px-3 py-2 text-sm text-maybe">
            {error}
          </p>
        )}

        {selected && (
          <section className="mt-3 rounded-2xl bg-panel p-3" aria-live="polite">
            <p dir="auto" className="mb-2 truncate text-xs text-mist">
              {selected.place.name}
            </p>
            <ForecastCard forecast={selected.forecast} />
          </section>
        )}
      </div>

      <div className="relative min-h-[240px] flex-1">
        <MapView
          frames={frames}
          index={index}
          point={selected?.place ?? null}
          onPick={(lat, lon) => choose(async () => ({ name: "המקום שנבחר במפה", lat, lon }))}
        />
        {frames && !frames.has_rain && (
          <p className="absolute top-3 left-1/2 z-[1000] -translate-x-1/2 rounded-full bg-panel px-4 py-1.5 text-xs whitespace-nowrap shadow-lg">
            אין גשם במכ"ם כרגע
          </p>
        )}
      </div>

      <div className="bg-deep px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => setPlaying((p) => !p)}
            disabled={!frames}
            className="h-10 shrink-0 rounded-full bg-rain px-4 text-sm font-bold text-night disabled:opacity-40"
          >
            {playing ? "■ עצירה" : "▶ המשך"}
          </button>
          <div className="min-w-0 flex-1">
            <div className="flex items-baseline justify-between text-sm">
              <span className="font-semibold">{frame ? frameLabel(frame.lead) : "טוענים מכ\"ם…"}</span>
              <span className="text-mist tabular-nums">{frame ? clockTime(frame.time) : ""}</span>
            </div>
            <input
              type="range"
              dir="ltr"
              min={0}
              max={Math.max(count - 1, 0)}
              step={1}
              value={Math.min(index, Math.max(count - 1, 0))}
              onChange={(e) => {
                setPlaying(false);
                setIndex(Number(e.target.value));
              }}
              disabled={!frames}
              aria-label="דקות קדימה"
              className="mt-1 w-full accent-rain"
            />
          </div>
        </div>
        <div className="mt-1 flex items-center justify-between gap-3">
          {frames ? <RadarStamp time={frames.radar_time} age={frames.radar_age_minutes} /> : <span />}
          <span className="shrink-0 text-xs text-mist">אפשר גם להקיש על המפה</span>
        </div>
      </div>
    </div>
  );
}
