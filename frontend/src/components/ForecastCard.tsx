import type { ReactNode } from "react";
import type { Forecast } from "../api";
import { clockTime, detail, formatPercent, headline, nowStatus, tone } from "../lib/forecast";

const toneText = { rain: "text-rain", maybe: "text-maybe", dry: "text-dry" } as const;
const strengthChip = {
  none: "",
  light: "bg-rain/15 text-rain",
  moderate: "bg-maybe/15 text-maybe",
  heavy: "bg-red-400/20 text-red-300",
} as const;
const toneBar = { rain: "bg-rain", maybe: "bg-maybe", dry: "bg-dry" } as const;

function Window({ label, p }: { label: ReactNode; p: number }) {
  return (
    <div className="min-w-0 rounded-xl bg-deep p-2.5">
      <div className="flex items-baseline justify-between gap-2">
        <span className="text-xs whitespace-nowrap text-mist">{label}</span>
        <span className="text-sm font-semibold tabular-nums">{formatPercent(p)}</span>
      </div>
      <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-line">
        <div className={`h-full rounded-full ${toneBar[tone(p)]}`} style={{ width: formatPercent(p) }} />
      </div>
    </div>
  );
}

export function RadarStamp({ time, age }: { time: string; age: number }) {
  return (
    <p className="text-xs text-mist">
      תמונת מכ"ם מ-{clockTime(time)} (לפני {age} דק׳) · השירות המטאורולוגי
    </p>
  );
}

export default function ForecastCard({ forecast }: { forecast: Forecast }) {
  if (forecast.status === "outside_coverage") {
    return <p className="text-sm">המקום הזה מחוץ לטווח המכ"ם הישראלי, ולכן אין לו תחזית.</p>;
  }
  const extra = detail(forecast);
  const now = nowStatus(forecast);
  return (
    <>
    <p
      className={`mb-2 inline-block rounded-full px-3 py-1 text-sm font-semibold ${
        forecast.raining_now ? strengthChip[forecast.current_intensity] || strengthChip.light : "bg-dry/15 text-dry"
      }`}
    >
      {now}
    </p>
    <div className="flex items-center gap-4">
      <div className="shrink-0 text-center">
        <div className={`text-5xl leading-none font-bold tabular-nums ${toneText[tone(forecast.probability)]}`}>
          {formatPercent(forecast.probability)}
        </div>
        <div className="mt-1 text-[11px] text-mist">ב-30 הדקות הקרובות</div>
      </div>
      <div className="min-w-0 flex-1">
        <p className="font-semibold">{headline(forecast)}</p>
        {extra && <p className="mt-1 text-xs text-mist">{extra}</p>}
      </div>
    </div>
    <div className="mt-3 grid grid-cols-2 gap-2">
      <Window label="15 דק׳ קרובות" p={forecast.p_0_15} />
      {/* the range is isolated left-to-right so the bidi algorithm doesn't flip it to "30–15" */}
      <Window
        label={
          <>
            דקות <bdi dir="ltr">15–30</bdi>
          </>
        }
        p={forecast.p_15_30}
      />
    </div>
    </>
  );
}
