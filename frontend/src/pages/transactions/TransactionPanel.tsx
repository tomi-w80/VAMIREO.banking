import { useQuery } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { Account, Transaction, TransactionPage } from "../../api/types";
import { Alert, ErrorAlert, Loading } from "../../components/ui";
import { TransactionDialog } from "./TransactionDialog";
import { TransactionList } from "./TransactionList";

/** Letzte Umsätze eines Kontos mit Erfassung und Import, auf der Seite des Kontos. */
export function TransactionPanel({ account }: { account: Account }) {
  const [open, setOpen] = useState<Transaction | "new" | null>(null);
  const [message, setMessage] = useState<ReactNode>(null);
  const q = useQuery({
    queryKey: ["transactions", "panel", account.id],
    queryFn: () => api.get<TransactionPage>(`/transactions?account_id=${account.id}&limit=10`),
  });
  const edit = account.level !== "view" && !account.archived_at;
  return (
    <section className="card" aria-labelledby="umsaetze-titel">
      <div className="page-head">
        <h2 id="umsaetze-titel">Umsätze</h2>
        {edit && (
          <div className="row">
            <button className="btn primary" onClick={() => setOpen("new")}>
              Buchung erfassen
            </button>
            <Link className="btn" to={`/import?konto=${account.id}`}>
              Auszug importieren
            </Link>
          </div>
        )}
      </div>
      <div aria-live="polite">{message && <Alert kind="ok">{message}</Alert>}</div>
      {q.isLoading ? (
        <Loading />
      ) : !q.data ? (
        <ErrorAlert error={q.error} />
      ) : q.data.total === 0 ? (
        <p className="muted">Noch keine Buchungen.</p>
      ) : (
        <>
          <TransactionList
            items={q.data.items}
            accounts={[account]}
            onOpen={setOpen}
            onAssigned={setMessage}
          />
          {q.data.total > q.data.items.length && (
            <p>
              <Link className="btn" to={`/umsaetze?konto=${account.id}`}>
                Alle {q.data.total} Umsätze anzeigen
              </Link>
            </p>
          )}
        </>
      )}
      {open && (
        <TransactionDialog
          transaction={open === "new" ? undefined : open}
          accounts={[account]}
          accountId={account.id}
          onClose={() => setOpen(null)}
          onSaved={setMessage}
        />
      )}
    </section>
  );
}
