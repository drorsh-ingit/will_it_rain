import { describe, expect, it } from "vitest";
import { parsePlace } from "./storage";

describe("parsePlace", () => {
  it("accepts a valid place", () => {
    expect(parsePlace('{"name":"ירושלים","lat":31.78,"lon":35.2}')).toEqual({ name: "ירושלים", lat: 31.78, lon: 35.2 });
  });
  it("rejects missing, malformed or out-of-range data", () => {
    expect(parsePlace(null)).toBeNull();
    expect(parsePlace("not json")).toBeNull();
    expect(parsePlace('{"name":"x","lat":"31","lon":35}')).toBeNull();
    expect(parsePlace('{"name":"x","lat":95,"lon":35}')).toBeNull();
    expect(parsePlace('{"lat":31,"lon":35}')).toBeNull();
    expect(parsePlace("null")).toBeNull();
  });
  it("caps the name length", () => {
    const p = parsePlace(JSON.stringify({ name: "א".repeat(500), lat: 1, lon: 1 }));
    expect(p?.name.length).toBe(200);
  });
});
