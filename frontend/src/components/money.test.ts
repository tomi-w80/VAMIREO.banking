import { describe, expect, it } from "vitest";
import { formatIban, formatMoney, fromCents, isNegative, moneyInput, parseMoney, toCents } from "./money";

const plain = (s: string) => s.replace(/\u00a0/g, " ");

describe("Beträge (B-K-06)", () => {
  it("rechnet beim Aufteilen in ganzen Cent", () => {
    for (const v of ["0.00", "-0.05", "0.30", "-1234.50", "999999999999.99"])
      expect(fromCents(toCents(v))).toBe(v);
    expect(fromCents(toCents("0.30") - toCents("0.10") - toCents("0.20"))).toBe("0.00");
  });
  it("wandelt deutsche Eingaben ohne Gleitkommazahlen um", () => {
    const cases: [string, string | null][] = [
      ["1.234,56", "1234.56"],
      ["-12,5", "-12.50"],
      ["−12,50 €", "-12.50"],
      ["12.50", "12.50"],
      ["1.234", "1234.00"], // Punkt mit drei Stellen ist ein Tausenderpunkt
      ["0,00", "0.00"],
      ["007", "7.00"],
      ["999999999999,99", "999999999999.99"],
      ["1,234", null],
      ["1.23,45", null],
      ["12,3,4", null],
      ["1e3", null],
      ["", null],
      ["abc", null],
    ];
    for (const [input, expected] of cases) expect(parseMoney(input), input).toBe(expected);
  });
  it("stellt auch große Beträge genau dar", () => {
    expect(plain(formatMoney("1234.5"))).toBe("1.234,50 €");
    expect(plain(formatMoney("999999999999.99"))).toBe("999.999.999.999,99 €");
  });
  it("erkennt negative Beträge", () => {
    expect(isNegative("-0.01")).toBe(true);
    expect(isNegative("-0.00")).toBe(false);
    expect(isNegative("5.00")).toBe(false);
  });
  it("übernimmt gespeicherte Werte unverändert in das Formular", () => {
    for (const v of ["-1234.50", "0.00", "12.05"]) expect(parseMoney(moneyInput(v))).toBe(v);
  });
  it("gliedert die IBAN", () => {
    expect(formatIban("DE89370400440532013000")).toBe("DE89 3704 0044 0532 0130 00");
  });
});
