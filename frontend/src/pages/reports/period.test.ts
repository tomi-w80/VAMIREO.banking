import { describe, expect, it } from "vitest";
import { addMonths, axisTicks, change, listLink, monthName, resolvePeriod } from "./period";

const at = (q: string, today = "2026-01-15", fallback = "jahr") => {
  const { from, to } = resolvePeriod(new URLSearchParams(q), fallback, today);
  return [from, to];
};

describe("Zeiträume", () => {
  it("rechnet über Jahresgrenzen und Schaltjahre", () => {
    expect(at("zeitraum=vormonat")).toEqual(["2025-12-01", "2025-12-31"]);
    expect(at("zeitraum=12monate")).toEqual(["2025-02-01", "2026-01-31"]);
    expect(at("zeitraum=monat", "2028-02-10")).toEqual(["2028-02-01", "2028-02-29"]);
    expect(at("zeitraum=vorjahr")).toEqual(["2025-01-01", "2025-12-31"]);
    expect(addMonths("2026-01-01", -1)).toBe("2025-12-01");
    expect(monthName("2026-03-01")).toBe("März 2026");
  });
  it("übernimmt nur vollständige Tage aus der Adresse", () => {
    expect(at("zeitraum=frei&von=2025-03-04&bis=2025-04-05")).toEqual(["2025-03-04", "2025-04-05"]);
    expect(at("zeitraum=frei&von=x&bis=")).toEqual(["2026-01-01", "2026-01-15"]);
    expect(at("zeitraum=quatsch")).toEqual(["2026-01-01", "2026-12-31"]);
  });
});

describe("Diagramme", () => {
  it("schließt alle Werte und bei Balken die Null ein", () => {
    expect(axisTicks([0, 97], true)).toEqual([0, 25, 50, 75, 100]);
    const line = axisTicks([1010, 1090], false);
    expect(line[0]).toBeLessThanOrEqual(1010);
    expect(line[0]).toBeGreaterThan(900);
    expect(line.at(-1)).toBeGreaterThanOrEqual(1090);
    expect(axisTicks([], true)).toContain(0);
    expect(axisTicks([5, 5], false).length).toBeGreaterThan(1);
  });
  it("vergleicht Beträge unabhängig vom Vorzeichen", () => {
    expect(change("-150.00", "-100.00")).toBe("+50 %");
    expect(change("50.00", "100.00")).toBe("−50 %");
    expect(change("10.00", "0.00")).toBe("");
  });
});

it("verweist auf genau die gezählten Buchungen", () => {
  const link = listLink({
    accounts: [{ id: "a" }, { id: "b" }],
    from: "2026-01-01",
    to: "2026-01-31",
    direction: "out",
  });
  const q = new URLSearchParams(link.split("?")[1]);
  expect(Object.fromEntries(q)).toEqual({
    konto: "a,b",
    von: "2026-01-01",
    bis: "2026-01-31",
    vorgemerkt: "false",
    art: "out",
  });
});
