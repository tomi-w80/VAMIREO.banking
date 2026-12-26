import type { TransactionPart } from "../../api/types";
import { fromCents, moneyInput, parseMoney, toCents } from "../../components/money";

/** Teilbetrag im Formular. Beträge zählen in Richtung der Buchung: Bei einer Ausgabe ist „420,00“ ein Abgang. */
export interface PartDraft {
  key: string;
  id?: string;
  amount: string;
  category: string;
  note: string;
  transfer: string;
  create: boolean;
}

let next = 0;
export const newDraft = (amount = ""): PartDraft => ({
  key: `neu-${++next}`,
  amount,
  category: "",
  note: "",
  transfer: "",
  create: false,
});

const flip = (value: string, out: boolean) => (out ? fromCents(-toCents(value)) : value);

export const toDraft = (p: TransactionPart, out: boolean): PartDraft => ({
  key: p.id,
  id: p.id,
  amount: moneyInput(flip(p.amount, out)),
  category: p.category_id ?? "",
  note: p.note ?? "",
  transfer: p.transfer?.account_id ?? "",
  create: false,
});

/** Noch nicht verteilter Betrag in Richtung der Buchung; null, solange eine Eingabe unlesbar ist. */
export function openRest(total: string, drafts: PartDraft[]): string | null {
  let rest = toCents(total);
  if (rest < 0n) rest = -rest;
  for (const d of drafts) {
    const value = d.amount.trim() ? parseMoney(d.amount) : "0.00";
    if (value === null) return null;
    rest -= toCents(value);
  }
  return fromCents(rest);
}

/** Daten für die Schnittstelle. Ein einzelner Teilbetrag trägt immer den ganzen Betrag der Buchung. */
export const toBody = (total: string, drafts: PartDraft[]) =>
  drafts.map((d) => ({
    id: d.id ?? null,
    amount: drafts.length === 1 ? total : flip(parseMoney(d.amount) ?? "0.00", total.startsWith("-")),
    category_id: d.category || null,
    note: d.note.trim() || null,
    transfer: d.transfer ? { account_id: d.transfer, create: d.create } : null,
  }));

/** Hat die Person an der Zuordnung etwas geändert? */
export const changed = (parts: TransactionPart[], drafts: PartDraft[], out: boolean) => {
  const plain = (d: PartDraft) => [
    d.id,
    drafts.length > 1 && d.amount,
    d.category,
    d.note.trim(),
    d.transfer,
    d.create,
  ];
  return (
    parts.length !== drafts.length ||
    JSON.stringify(parts.map((p) => plain(toDraft(p, out)))) !== JSON.stringify(drafts.map(plain))
  );
};
