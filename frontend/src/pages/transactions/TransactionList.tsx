import type { Account, Transaction } from "../../api/types";
import { formatDate } from "../../components/format";
import { Money } from "../accounts/common";

/** Angezeigter Name: eigener Name, Gegenseite oder Text der Buchung. */
export const titleOf = (t: Transaction) =>
  t.display_name ?? t.counterparty_name ?? t.purpose ?? t.booking_text ?? "Buchung";

export function TransactionList({
  items,
  accounts,
  onOpen,
}: {
  items: Transaction[];
  /** Nur bei Umsätzen mehrerer Konten: Dann steht der Kontoname an jeder Buchung. */
  accounts?: Account[];
  onOpen: (t: Transaction) => void;
}) {
  return (
    <ul className="plain tx-list">
      {items.map((t) => {
        const title = titleOf(t);
        const account = accounts?.find((a) => a.id === t.account_id);
        return (
          <li key={t.id} className={account ? `acc-${account.color}` : undefined}>
            <button type="button" className="tx-row" onClick={() => onOpen(t)}>
              <span className="tx-date">{formatDate(t.booking_date)}</span>
              <span className="tx-main">
                <strong>{title}</strong>
                {t.purpose && t.purpose !== title && <span className="tx-purpose">{t.purpose}</span>}
                {t.note && <span className="tx-purpose">Notiz: {t.note}</span>}
                {account && <span className="small muted">{account.name}</span>}
              </span>
              <span className="tx-amount">
                <Money value={t.amount} />
                {t.source === "manual" && <span className="badge">manuell</span>}
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
