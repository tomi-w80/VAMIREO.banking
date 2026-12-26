import type { Account, Category, Rule, RuleData, Transaction } from "../../api/types";
import { categoryName } from "../../components/categories";
import { formatIban, formatMoney } from "../../components/money";

export const EMPTY_RULE: RuleData = {
  name: "",
  is_active: true,
  counterparty: null,
  iban: null,
  creditor_id: null,
  text: null,
  amount_min: null,
  amount_max: null,
  account_id: null,
  direction: null,
  category_id: null,
  display_name: null,
  transfer_account_id: null,
  transfer_create: false,
};

/** Vorschlag aus einer Buchung (B-C-07): die sicherste Kennung und die bereits gewählte Zuordnung. */
export function ruleFrom(t: Transaction): RuleData {
  const part = t.parts.length === 1 ? t.parts[0] : undefined;
  const name = t.display_name ?? t.counterparty_name ?? t.purpose ?? t.booking_text ?? "";
  // Semikolon trennt in Regeln Alternativen und darf aus der Buchung nicht übernommen werden
  const plain = (v: string | null) => v?.replace(/;/g, " ").replace(/\s+/g, " ").trim().slice(0, 300) || null;
  return {
    ...EMPTY_RULE,
    name: name.slice(0, 100),
    creditor_id: t.creditor_id,
    counterparty: t.creditor_id ? null : plain(t.counterparty_name),
    text: t.creditor_id || t.counterparty_name ? null : plain(t.purpose ?? t.booking_text),
    direction: t.amount.startsWith("-") ? "out" : "in",
    category_id: part?.category_id ?? null,
    display_name: t.display_name,
    transfer_account_id: part?.transfer?.account_id ?? null,
  };
}

const quoted = (v: string) =>
  v
    .split(";")
    .map((x) => x.trim())
    .filter(Boolean)
    .map((x) => `„${x}“`)
    .join(" oder ");

/** Bedingungen und Wirkung in Worten. */
export function describe(r: RuleData | Rule, accounts: Account[], categories: Category[]) {
  const account = (id: string) =>
    `„${accounts.find((a) => a.id === id)?.name ?? "nicht mehr freigegebenes Konto"}“`;
  const when = [
    r.direction && (r.direction === "out" ? "Ausgabe" : "Einnahme"),
    r.counterparty && `Gegenseite enthält ${quoted(r.counterparty)}`,
    r.text && `Text enthält ${quoted(r.text)}`,
    r.iban && `IBAN ${formatIban(r.iban)}`,
    r.creditor_id && `Gläubiger-ID ${r.creditor_id}`,
    r.amount_min && r.amount_max && r.amount_min === r.amount_max
      ? `Betrag genau ${formatMoney(r.amount_min)}`
      : [
          r.amount_min && `ab ${formatMoney(r.amount_min)}`,
          r.amount_max && `bis ${formatMoney(r.amount_max)}`,
        ]
          .filter(Boolean)
          .join(" "),
    r.account_id && `Konto ${account(r.account_id)}`,
  ].filter(Boolean);
  const then = [
    r.category_id && `Kategorie ${categoryName(categories, r.category_id) ?? ""}`,
    r.transfer_account_id &&
      `Umbuchung mit ${account(r.transfer_account_id)}${r.transfer_create ? ", Gegenbuchung anlegen" : ""}`,
    r.display_name && `Name „${r.display_name}“`,
  ].filter(Boolean);
  return { when: when.join(", "), then: then.join(", ") };
}
