import type { Connection, SyncResult, SyncRun } from "../../api/types";

export const OPEN: SyncRun["status"][] = ["queued", "running", "waiting"];
export const isOpen = (r: SyncRun) => OPEN.includes(r.status);

export const RUN_STATUS: Record<SyncRun["status"], { label: string; kind: "ok" | "warn" | "err" | "" }> = {
  queued: { label: "Wartet auf den Abrufdienst", kind: "" },
  running: { label: "Läuft", kind: "" },
  waiting: { label: "Wartet auf Sie", kind: "warn" },
  done: { label: "Erfolgreich", kind: "ok" },
  partial: { label: "Teilweise erfolgreich", kind: "warn" },
  failed: { label: "Fehlgeschlagen", kind: "err" },
  approval: { label: "Freigabe nötig", kind: "warn" },
  cancelled: { label: "Abgebrochen", kind: "" },
  expired: { label: "Zeit abgelaufen", kind: "warn" },
};

export const TRIGGERS: Record<SyncRun["trigger"], string> = {
  setup: "Einrichtung",
  manual: "von Hand",
  schedule: "automatisch",
};

const count = (n: number, one: string, many: string) => (n === 1 ? `1 ${one}` : `${n} ${many}`);

/** Ergebnis eines Kontos in Worten (B-F-05). */
export function resultText(r: SyncResult): string {
  if (r.status !== "ok") return r.message ?? "Nicht abgerufen.";
  const parts = [
    r.new > 0 ? count(r.new, "neue Buchung", "neue Buchungen") : r.merged === 0 && "keine neuen Buchungen",
    r.merged > 0 && `${r.merged} mit eigenen Buchungen zusammengeführt`,
    r.pending > 0 && `${r.pending} vorgemerkt`,
  ].filter(Boolean);
  return parts.join(", ");
}

/** Was die Bank für ein gemeldetes Konto anbietet (B-F-03). */
export const offers = (a: { can_balance: boolean; can_transactions: boolean }) =>
  a.can_transactions
    ? a.can_balance
      ? "Umsätze und Saldo"
      : "Umsätze"
    : a.can_balance
      ? "nur Saldo"
      : "nicht abrufbar";

/** Aufgaben aus den eigenen Zugängen für die Startseite (B-UI-03). */
export function bankTasks(connections: Connection[]): string[] {
  const own = connections.filter((c) => c.is_own);
  const open = own.reduce((n, c) => n + c.accounts.filter((a) => a.state === "open" && !a.missing).length, 0);
  return [
    ...own.filter((c) => c.status === "halted").map((c) => `${c.name}: Abruf angehalten`),
    ...own
      .filter((c) => c.approval_needed && c.status !== "halted")
      .map((c) => `${c.name}: Freigabe bei der Bank nötig`),
    ...(open ? [`${count(open, "gemeldetes Konto", "gemeldete Konten")} zuordnen`] : []),
  ];
}
