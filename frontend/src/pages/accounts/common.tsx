import { Link } from "react-router-dom";
import type { Account, AccountLevel } from "../../api/types";
import { formatDate } from "../../components/format";
import { formatIban, formatMoney, isNegative } from "../../components/money";

export const ACCOUNT_TYPES: { value: string; label: string }[] = [
  { value: "girokonto", label: "Girokonto" },
  { value: "tagesgeld", label: "Tagesgeld / Sparkonto" },
  { value: "festgeld", label: "Festgeld" },
  { value: "kreditkarte", label: "Kreditkarte" },
  { value: "darlehen", label: "Darlehen" },
  { value: "bausparen", label: "Bausparen" },
  { value: "bargeld", label: "Bargeld" },
  { value: "sonstiges", label: "Sonstiges" },
];
/** Farben für Konten und Kategorien. */
export const COLORS = [
  ["blau", "Blau"],
  ["tuerkis", "Türkis"],
  ["gruen", "Grün"],
  ["gelb", "Gelb"],
  ["orange", "Orange"],
  ["rot", "Rot"],
  ["violett", "Violett"],
  ["grau", "Grau"],
].map(([value, label]) => ({ value: value!, label: label! }));
export const typeLabel = (t: string) => ACCOUNT_TYPES.find((x) => x.value === t)?.label ?? t;

export const LEVEL_LABELS: Record<AccountLevel, string> = {
  view: "Sehen",
  edit: "Bearbeiten",
  manage: "Verwalten",
};

export function Money({ value }: { value: string }) {
  return <span className={`money${isNegative(value) ? " negative" : ""}`}>{formatMoney(value)}</span>;
}

/** Kennung unter dem Kontonamen: Bank und IBAN bzw. die letzten vier Kartenstellen. */
function identification(a: Account): string {
  return [
    a.bank_name,
    a.iban && formatIban(a.iban),
    a.card_last4 && `Karte •••• ${a.card_last4}`,
    a.holder && `Inhaber: ${a.holder}`,
  ]
    .filter(Boolean)
    .join(" · ");
}

/** Herkunft des Saldos (B-UI-05). */
export const balanceOrigin = (a: Account) =>
  a.balance_source === "bank"
    ? `Von der Bank gemeldet, Stand ${formatDate(a.balance_date)}`
    : a.balance_source === "opening"
      ? `Anfangssaldo vom ${formatDate(a.balance_date)}`
      : `Berechnet, letzte Buchung vom ${formatDate(a.balance_date)}`;

/** Online oder offline (B-K-01), dazu Abweichung vom Saldo der Bank (B-K-06). */
export function BankBadges({ account: a }: { account: Account }) {
  return (
    <>
      {a.simulated && <span className="badge warn">Simulation</span>}
      <span className="badge">{a.bank.online ? "online" : "offline"}</span>
      {a.bank.difference !== null && Number(a.bank.difference) !== 0 && (
        <span className="badge warn">Saldo weicht ab</span>
      )}
    </>
  );
}

/** Konten nach Gruppen mit Saldo und dessen Herkunft (B-UI-03, B-UI-05). */
export function AccountGroups({ accounts, linked = true }: { accounts: Account[]; linked?: boolean }) {
  const groups = new Map<string, Account[]>();
  for (const a of accounts) {
    const key = a.group_name ?? "";
    groups.set(key, [...(groups.get(key) ?? []), a]);
  }
  return (
    <>
      {[...groups].map(([group, items]) => (
        <section key={group} className="account-group">
          {(group || groups.size > 1) && <h3>{group || "Ohne Gruppe"}</h3>}
          <ul className="plain">
            {items.map((a) => (
              <li key={a.id} className={`account-row acc-${a.color}`}>
                <div className="account-main">
                  <div>
                    {linked ? <Link to={`/konten/${a.id}`}>{a.name}</Link> : <strong>{a.name}</strong>}{" "}
                    <span className="badge">{typeLabel(a.type)}</span>
                    <BankBadges account={a} />
                    {a.archived_at && <span className="badge warn">Archiviert</span>}
                    {(!a.include_in_total || a.simulated) && !a.archived_at && (
                      <span className="badge">zählt nicht zum Gesamtsaldo</span>
                    )}
                  </div>
                  <div className="small muted">{identification(a)}</div>
                </div>
                <div className="account-balance">
                  <Money value={a.balance} />
                  <div className="small muted">{balanceOrigin(a)}</div>
                </div>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </>
  );
}

export function TotalStat({ total, counted }: { total: string; counted: number }) {
  return (
    <div className="stat total">
      <div className="stat-label">Gesamtsaldo</div>
      <div className="stat-value">
        <Money value={total} />
      </div>
      <div className="small muted">
        {counted === 1 ? "aus 1 Konto" : `aus ${counted} Konten`}, ohne archivierte und ausgenommene Konten
      </div>
    </div>
  );
}
