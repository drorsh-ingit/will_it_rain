import { describe, expect, it } from "vitest";
import { clockTime, detail, nowStatus, formatPercent, frameLabel, headline, nextIndex, tone } from "./forecast";

const base = { probability: 0.5, raining_now: false, eta_minutes: null, intensity: "none" as const };

describe("formatPercent", () => {
  it("rounds and clamps", () => {
    expect(formatPercent(0.704)).toBe("70%");
    expect(formatPercent(0.015)).toBe("2%");
    expect(formatPercent(1.4)).toBe("100%");
    expect(formatPercent(-1)).toBe("0%");
  });
});

describe("tone", () => {
  it("maps probability to a colour tone", () => {
    expect(tone(0.9)).toBe("rain");
    expect(tone(0.6)).toBe("rain");
    expect(tone(0.3)).toBe("maybe");
    expect(tone(0.03)).toBe("dry");
  });
});

describe("headline", () => {
  it("says whether ongoing rain is expected to continue", () => {
    expect(headline({ ...base, raining_now: true, probability: 0.97, p_15_30: 0.8 })).toBe("צפוי שהגשם יימשך");
    expect(headline({ ...base, raining_now: true, probability: 0.97, p_15_30: 0.8, intensity: "moderate" })).toBe(
      "צפוי שהגשם יימשך בעוצמה בינונית",
    );
    expect(headline({ ...base, raining_now: true, probability: 0.97, p_15_30: 0.1 })).toBe("צפוי שהגשם יפסק");
  });
  it("grades by probability", () => {
    expect(headline({ ...base, probability: 0.85 })).toBe("צפוי גשם");
    expect(headline({ ...base, probability: 0.5 })).toBe("יכול להיות שיירד גשם");
    expect(headline({ ...base, probability: 0.85, intensity: "heavy" })).toBe("צפוי גשם חזק");
    expect(headline({ ...base, probability: 0.5, intensity: "light" })).toBe("יכול להיות שיירד גשם קל");
    expect(headline({ ...base, probability: 0.2, intensity: "light" })).toBe("לא סביר שיירד גשם");
    expect(headline({ ...base, probability: 0.2 })).toBe("לא סביר שיירד גשם");
    expect(headline({ ...base, probability: 0.03 })).toBe("לא צפוי גשם");
  });
});

describe("detail", () => {
  it("gives a start time when rain is on the way", () => {
    expect(detail({ ...base, probability: 0.8, eta_minutes: 12, intensity: "moderate" })).toBe(
      "צפוי להתחיל בעוד כ-12 דקות.",
    );
    expect(detail({ ...base, probability: 0.8, eta_minutes: 1, intensity: "light" })).toBe(
      "צפוי להתחיל בכל רגע.",
    );
  });
  it("stays quiet when rain is not expected", () => {
    expect(detail({ ...base, probability: 0.1, eta_minutes: 20 })).toBeNull();
    expect(detail({ ...base, probability: 0.8, eta_minutes: null })).toBeNull();
  });
  it("describes ongoing rain", () => {
    expect(detail({ ...base, raining_now: true, intensity: "heavy" })).toBeNull();
  });
});

describe("nowStatus", () => {
  it("says whether it is raining and how hard", () => {
    expect(nowStatus({ raining_now: false, current_intensity: "none" })).toBe("עכשיו: לא יורד גשם");
    expect(nowStatus({ raining_now: true, current_intensity: "light" })).toBe("עכשיו: יורד גשם קל");
    expect(nowStatus({ raining_now: true, current_intensity: "moderate" })).toBe("עכשיו: יורד גשם בינוני");
    expect(nowStatus({ raining_now: true, current_intensity: "heavy" })).toBe("עכשיו: יורד גשם חזק");
  });
});

describe("frame slider", () => {
  it("labels frames", () => {
    expect(frameLabel(0)).toBe("עכשיו");
    expect(frameLabel(7)).toBe("+7 דק׳");
  });
  it("wraps around when playing", () => {
    expect(nextIndex(0, 16)).toBe(1);
    expect(nextIndex(15, 16)).toBe(0);
    expect(nextIndex(3, 0)).toBe(0);
  });
});

describe("clockTime", () => {
  it("shows Israel time regardless of the device time zone", () => {
    expect(clockTime("2026-12-07T07:50:00+00:00")).toBe("09:50");
  });
});
