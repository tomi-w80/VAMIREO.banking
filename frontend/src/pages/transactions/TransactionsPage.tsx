import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../../api/client";
import { useAccounts } from "../../api/hooks";
import type { Transaction, TransactionPage } from "../../api/types";
import { Alert, ErrorAlert, Field, Loading, SelectField } from "../../components/ui";
import { Money } from "../accounts/common";
import { TransactionDialog } from "./TransactionDialog";
import { TransactionList } from "./TransactionList";

const PAGE = 50;
/** Name in der Adresszeile → Name in der Schnittstelle */
const FILTERS = {
  konto: "account_id",
  von: "date_from",
  bis: "date_to",
  art: "direction",
  suche: "q",
} as const;

export function TransactionsPage() {
  const accounts = useAccounts();
  const [params, setParams] = useSearchParams();
  const [open, setOpen] = useState<Transaction | "new" | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [term, setTerm] = useState(params.get("suche") ?? "");
  const page = Math.max(1, Number(params.get("seite")) || 1);

  const set = (key: keyof typeof FILTERS | "seite", value: string) =>
    setParams(
      (old) => {
        const next = new URLSearchParams(old);
        if (value) next.set(key, value);
        else next.delete(key);
        if (key !== "seite") next.delete("seite");
        return next;
      },
      { replace: key !== "seite" },
    );
  // Suche erst nach einer kurzen Pause, nicht bei jedem Buchstaben
  useEffect(() => {
    if (term === (params.get("suche") ?? "")) return;
    const timer = setTimeout(() => set("suche", term), 300);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [term]);

  const query = new URLSearchParams({ limit: String(PAGE), offset: String((page - 1) * PAGE) });
  for (const [own, server] of Object.entries(FILTERS)) {
    const v = params.get(own);
    if (v) query.set(server, v);
  }
  const q = useQuery({
    queryKey: ["transactions", "list", query.toString()],
    queryFn: () => api.get<TransactionPage>(`/transactions?${query}`),
    placeholderData: keepPreviousData,
  });
  if (accounts.isLoading) return <Loading />;
  if (!accounts.data) return <ErrorAlert error={accounts.error} />;
  const all = accounts.data.accounts;
  const filtered = Object.keys(FILTERS).some((k) => params.get(k));
  const pages = Math.ceil((q.data?.total ?? 0) / PAGE);
  return (
    <>
      <div className="page-head">
        <h1>Umsätze</h1>
        {all.some((a) => a.level !== "view" && !a.archived_at) && (
          <button className="btn primary" onClick={() => setOpen("new")}>
            Buchung erfassen
          </button>
        )}
      </div>
      <div aria-live="polite">{message && <Alert kind="ok">{message}</Alert>}</div>
      <section className="card" aria-label="Filter">
        <div className="tx-filter">
          <Field
            label="Suche"
            type="search"
            maxLength={100}
            value={term}
            placeholder="Name, Text oder Betrag"
            onChange={(e) => setTerm(e.target.value)}
          />
          <SelectField
            label="Konto"
            value={params.get("konto") ?? ""}
            onChange={(v) => set("konto", v)}
            options={[
              { value: "", label: "Alle Konten" },
              ...all.map((a) => ({ value: a.id, label: a.name })),
            ]}
          />
          <SelectField
            label="Art"
            value={params.get("art") ?? ""}
            onChange={(v) => set("art", v)}
            options={[
              { value: "", label: "Alle" },
              { value: "in", label: "Eingänge" },
              { value: "out", label: "Ausgänge" },
            ]}
          />
          <Field
            label="Von"
            type="date"
            value={params.get("von") ?? ""}
            onChange={(e) => set("von", e.target.value)}
          />
          <Field
            label="Bis"
            type="date"
            value={params.get("bis") ?? ""}
            onChange={(e) => set("bis", e.target.value)}
          />
        </div>
        {filtered && (
          <button
            className="btn small"
            onClick={() => {
              setTerm("");
              setParams({}, { replace: true });
            }}
          >
            Filter zurücksetzen
          </button>
        )}
      </section>
      <section className="card" aria-label="Gefundene Umsätze">
        {q.isLoading ? (
          <Loading />
        ) : !q.data ? (
          <ErrorAlert error={q.error} />
        ) : q.data.total === 0 ? (
          <p className="muted">{filtered ? "Keine Umsätze gefunden." : "Noch keine Umsätze."}</p>
        ) : (
          <>
            <p className="tx-summary" role="status">
              {q.data.total === 1 ? "1 Umsatz" : `${q.data.total} Umsätze`} · Eingänge{" "}
              <Money value={q.data.sum_in} /> · Ausgänge <Money value={q.data.sum_out} />
            </p>
            <TransactionList items={q.data.items} accounts={all} onOpen={setOpen} />
            {pages > 1 && (
              <nav className="row pager" aria-label="Seiten">
                <button className="btn" disabled={page <= 1} onClick={() => set("seite", String(page - 1))}>
                  Zurück
                </button>
                <span>
                  Seite {page} von {pages}
                </span>
                <button
                  className="btn"
                  disabled={page >= pages}
                  onClick={() => set("seite", String(page + 1))}
                >
                  Weiter
                </button>
              </nav>
            )}
          </>
        )}
      </section>
      {open && (
        <TransactionDialog
          transaction={open === "new" ? undefined : open}
          accounts={all}
          onClose={() => setOpen(null)}
          onSaved={setMessage}
        />
      )}
    </>
  );
}
