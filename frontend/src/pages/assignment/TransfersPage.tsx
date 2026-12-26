import { useState } from "react";
import { api } from "../../api/client";
import { BOOKING_DATA, useAccounts, useAction, useTransfers } from "../../api/hooks";
import type { Account, Transaction, TransferSide } from "../../api/types";
import { formatDate } from "../../components/format";
import { Alert, ErrorAlert, Loading } from "../../components/ui";
import { Money } from "../accounts/common";
import { TransactionDialog } from "../transactions/TransactionDialog";
import { titleOf } from "../transactions/TransactionList";

/** Vorgeschlagene Umbuchungen bestätigen und erwartete Gegenbuchungen verfolgen (B-U-02, B-U-03). */
export function TransfersPage() {
  const accounts = useAccounts();
  const q = useTransfers();
  const [open, setOpen] = useState<Transaction | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const change = useAction((v: () => Promise<unknown>) => v(), BOOKING_DATA);
  if (q.isLoading || accounts.isLoading) return <Loading />;
  if (!q.data || !accounts.data) return <ErrorAlert error={q.error ?? accounts.error} />;
  const all = accounts.data.accounts;
  const { proposals, waiting } = q.data;
  const name = (id: string) => all.find((a) => a.id === id)?.name ?? "Konto";
  const run = (action: () => Promise<unknown>, text: string) => {
    setMessage(null);
    change.mutate(action, { onSuccess: () => setMessage(text) });
  };
  return (
    <>
      <div className="page-head">
        <h1>Umbuchungen</h1>
      </div>
      <p className="muted">
        Eine Umbuchung verschiebt Geld zwischen eigenen Konten und zählt deshalb weder als Einnahme noch als
        Ausgabe.
      </p>
      <div aria-live="polite">{message && <Alert kind="ok">{message}</Alert>}</div>
      <ErrorAlert error={change.error} />
      <section className="card" aria-labelledby="vorschlaege">
        <h2 id="vorschlaege">Vorschläge</h2>
        {proposals.length === 0 ? (
          <p className="muted">Keine offenen Vorschläge.</p>
        ) : (
          <ul className="plain transfer-list">
            {proposals.map((p) => {
              const pair = { part_id: p.out.part_id, other_part_id: p.into.part_id };
              const about = `${titleOf(p.out.transaction)}, ${name(p.out.transaction.account_id)} an ${name(p.into.transaction.account_id)}`;
              return (
                <li key={`${pair.part_id}-${pair.other_part_id}`}>
                  <Side side={p.out} accounts={all} onOpen={setOpen} />
                  <Side side={p.into} accounts={all} onOpen={setOpen} />
                  <p className="small muted">{p.reason}</p>
                  <div className="row">
                    <button
                      className="btn primary small"
                      aria-label={`Verknüpfen: ${about}`}
                      disabled={change.isPending}
                      onClick={() =>
                        run(() => api.post("/transfers/link", pair), "Die Buchungen sind verknüpft.")
                      }
                    >
                      Verknüpfen
                    </button>
                    <button
                      className="btn small"
                      aria-label={`Keine Umbuchung: ${about}`}
                      disabled={change.isPending}
                      onClick={() =>
                        run(() => api.post("/transfers/reject", pair), "Der Vorschlag erscheint nicht mehr.")
                      }
                    >
                      Keine Umbuchung
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </section>
      <section className="card" aria-labelledby="erwartet">
        <h2 id="erwartet">Gegenbuchung erwartet</h2>
        {waiting.length === 0 ? (
          <p className="muted">Zu allen Umbuchungen gibt es beide Buchungen.</p>
        ) : (
          <>
            <p className="muted">
              Die Verknüpfung entsteht von selbst, sobald die Gegenbuchung importiert oder erfasst ist.
            </p>
            <ul className="plain transfer-list">
              {waiting.map((w) => {
                const about = `${titleOf(w.side.transaction)}, ${name(w.account_id)}`;
                return (
                  <li key={w.transfer_id}>
                    <Side side={w.side} accounts={all} onOpen={setOpen} />
                    <p className="small">
                      Fehlt auf: <strong>{name(w.account_id)}</strong>
                    </p>
                    <div className="row">
                      {w.can_create && (
                        <button
                          className="btn small"
                          aria-label={`Gegenbuchung anlegen: ${about}`}
                          disabled={change.isPending}
                          onClick={() =>
                            run(
                              () => api.post(`/transfers/${w.transfer_id}/counter`),
                              `Die Gegenbuchung auf ${name(w.account_id)} wurde angelegt.`,
                            )
                          }
                        >
                          Gegenbuchung anlegen
                        </button>
                      )}
                      <button
                        className="btn small"
                        aria-label={`Keine Umbuchung: ${about}`}
                        disabled={change.isPending}
                        onClick={() =>
                          run(() => api.del(`/transfers/${w.transfer_id}`), "Die Umbuchung ist aufgehoben.")
                        }
                      >
                        Keine Umbuchung
                      </button>
                    </div>
                  </li>
                );
              })}
            </ul>
          </>
        )}
      </section>
      {open && (
        <TransactionDialog
          transaction={open}
          accounts={all}
          onClose={() => setOpen(null)}
          onSaved={setMessage}
        />
      )}
    </>
  );
}

function Side({
  side,
  accounts,
  onOpen,
}: {
  side: TransferSide;
  accounts: Account[];
  onOpen: (t: Transaction) => void;
}) {
  const t = side.transaction;
  const account = accounts.find((a) => a.id === t.account_id);
  const title = titleOf(t);
  return (
    <button
      type="button"
      className={`tx-row transfer-side acc-${account?.color ?? "grau"}`}
      onClick={() => onOpen(t)}
    >
      <span className="tx-date">{formatDate(t.booking_date)}</span>
      <span className="tx-main">
        <strong>{account?.name}</strong>
        <span>{title}</span>
        {t.purpose && t.purpose !== title && <span className="tx-purpose">{t.purpose}</span>}
      </span>
      <span className="tx-amount">
        <Money value={side.part_amount} />
        {side.part_amount !== t.amount && <span className="small muted">Teilbetrag</span>}
      </span>
    </button>
  );
}
