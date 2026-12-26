import { describe, expect, it } from "vitest";
import type { Connection, ConnectionAccount, SyncResult } from "../../api/types";
import { bankTasks, offers, resultText } from "./bank";

const result = (v: Partial<SyncResult>): SyncResult => ({
  label: "Girokonto",
  status: "ok",
  message: null,
  messages: [],
  new: 0,
  merged: 0,
  known: 0,
  pending: 0,
  balance: null,
  balance_date: null,
  ...v,
});
const reported = (v: Partial<ConnectionAccount>) =>
  ({ state: "open", missing: false, ...v }) as ConnectionAccount;
const connection = (v: Partial<Connection>) =>
  ({
    name: "Bank",
    is_own: true,
    status: "active",
    approval_needed: false,
    accounts: [],
    ...v,
  }) as Connection;

describe("Ergebnis eines Abrufs (B-F-05)", () => {
  it("nennt neue, zusammengeführte und vorgemerkte Umsätze", () => {
    expect(resultText(result({ new: 1, merged: 2, pending: 3 }))).toBe(
      "1 neue Buchung, 2 mit eigenen Buchungen zusammengeführt, 3 vorgemerkt",
    );
    expect(resultText(result({ known: 5 }))).toBe("keine neuen Buchungen");
    expect(resultText(result({ pending: 1 }))).toBe("keine neuen Buchungen, 1 vorgemerkt");
  });
  it("zeigt bei Fehlern die Meldung", () => {
    expect(resultText(result({ status: "failed", message: "Nicht erreichbar." }))).toBe("Nicht erreichbar.");
  });
});

describe("Angebot der Bank (B-F-03)", () => {
  it("unterscheidet Umsätze, nur Saldo und nicht abrufbar", () => {
    expect(offers({ can_transactions: true, can_balance: true })).toBe("Umsätze und Saldo");
    expect(offers({ can_transactions: false, can_balance: true })).toBe("nur Saldo");
    expect(offers({ can_transactions: false, can_balance: false })).toBe("nicht abrufbar");
  });
});

describe("Aufgaben auf der Startseite (B-UI-03)", () => {
  it("nennt nur eigene Zugänge und nur offene Konten", () => {
    expect(
      bankTasks([
        connection({ name: "A", status: "halted", approval_needed: true }),
        connection({ name: "B", approval_needed: true }),
        connection({
          accounts: [reported({}), reported({ missing: true }), reported({ state: "ignored" })],
        }),
        connection({ name: "Fremd", is_own: false, status: "halted", accounts: [reported({})] }),
      ]),
    ).toEqual(["A: Abruf angehalten", "B: Freigabe bei der Bank nötig", "1 gemeldetes Konto zuordnen"]);
  });
});
