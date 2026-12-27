import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import { Link, Navigate, useSearchParams } from "react-router-dom";
import { API, api } from "../../api/client";
import { BOOKING_DATA, useAccounts, useAction, useTags } from "../../api/hooks";
import type { Transaction, TransactionPage } from "../../api/types";
import { AccountPicker } from "../../components/AccountPicker";
import { CategoryField } from "../../components/CategorySelect";
import { moneyInput, parseMoney } from "../../components/money";
import { TagField } from "../../components/TagField";
import { Alert, ErrorAlert, Field, Loading, SelectField } from "../../components/ui";
import { Money } from "../accounts/common";
import { TransactionDialog } from "./TransactionDialog";
import { TransactionList, canEdit } from "./TransactionList";

const PAGE = 50;
/** Name in der Adresszeile → Name in der Schnittstelle */
const FILTERS = {
  konto: "account_id",
  von: "date_from",
  bis: "date_to",
  art: "direction",
  suche: "q",
  kategorie: "category",
  genau: "exact",
  umbuchung: "transfer",
  vorgemerkt: "pending",
  ab: "amount_min",
  hoechstens: "amount_max",
  schlagwort: "tag",
  beleg: "receipt",
} as const;

/** Betragsfilter: übernimmt nur lesbare Beträge ohne Vorzeichen. */
function AmountFilter({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
}) {
  const [text, setText] = useState(value ? moneyInput(value) : "");
  const [error, setError] = useState<string>();
  const apply = () => {
    const parsed = text.trim() ? parseMoney(text) : "";
    const ok = parsed !== null && !parsed.startsWith("-");
    setError(ok ? undefined : "Betrag wie 12,50");
    if (ok && parsed !== value) onChange(parsed);
  };
  return (
    <Field
      label={label}
      inputMode="decimal"
      autoComplete="off"
      value={text}
      error={error}
      onChange={(e) => setText(e.target.value)}
      onBlur={apply}
      onKeyDown={(e) => e.key === "Enter" && apply()}
    />
  );
}

/** Umsätze aller sichtbaren Konten; mit `unassigned` nur Buchungen ohne Kategorie und Umbuchung (B-C-08). */
export function TransactionsPage({ unassigned = false }: { unassigned?: boolean }) {
  const accounts = useAccounts();
  const [params, setParams] = useSearchParams();
  const [open, setOpen] = useState<Transaction | "new" | null>(null);
  const [message, setMessage] = useState<ReactNode>(null);
  const [selected, setSelected] = useState<Set<string> | null>(null);
  const [bulk, setBulk] = useState("");
  const [bulkTags, setBulkTags] = useState<string[]>([]);
  const tags = useTags().data ?? [];
  const [resets, setResets] = useState(0);
  const [term, setTerm] = useState(params.get("suche") ?? "");
  const page = Math.max(1, Number(params.get("seite")) || 1);

  const set = (key: keyof typeof FILTERS | "seite", value: string) => {
    setParams(
      (old) => {
        const next = new URLSearchParams(old);
        if (value) next.set(key, value);
        else next.delete(key);
        // „Nur Hauptkategorie“ stammt aus einer Auswertung und gilt nur für die dort gewählte Kategorie
        if (key === "kategorie") next.delete("genau");
        if (key !== "seite") next.delete("seite");
        return next;
      },
      { replace: key !== "seite" },
    );
    // Markiert bleibt nur, was auch zu sehen ist
    setSelected((old) => old && new Set());
  };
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
    if (!v) continue;
    if (own === "konto") v.split(",").forEach((id) => id && query.append(server, id));
    else query.set(server, v);
  }
  if (unassigned) query.set("category", "none");
  // Der Export enthält alle gefundenen Umsätze, nicht nur diese Seite
  const exportQuery = new URLSearchParams(query);
  exportQuery.delete("limit");
  exportQuery.delete("offset");
  const categorize = useAction(
    (ids: string[]) =>
      api.post<{ changed: number; skipped: number }>("/transactions/categorize", { ids, category_id: bulk }),
    BOOKING_DATA,
  );
  const label = useAction(
    (v: { ids: string[]; add?: string[]; remove?: string[] }) =>
      api.post<{ changed: number }>("/transactions/tag", v),
    BOOKING_DATA,
  );
  const tagSelection = (how: "add" | "remove") =>
    label.mutate(
      { ids: [...(selected ?? [])], [how]: bulkTags },
      {
        onSuccess: (r) => {
          setSelected(new Set());
          setBulkTags([]);
          setMessage(
            `Schlagwörter bei ${r.changed === 1 ? "1 Buchung" : `${r.changed} Buchungen`} ${how === "add" ? "ergänzt" : "entfernt"}.`,
          );
        },
      },
    );
  const q = useQuery({
    queryKey: ["transactions", "list", query.toString()],
    queryFn: () => api.get<TransactionPage>(`/transactions?${query}`),
    placeholderData: keepPreviousData,
  });
  // Nach dem Zuordnen kann die letzte Seite leer sein
  const last = Math.max(1, Math.ceil((q.data?.total ?? 0) / PAGE));
  const beyond = q.data !== undefined && !q.isPlaceholderData && page > last;
  if (beyond) {
    const next = new URLSearchParams(params);
    next.set("seite", String(last));
    return <Navigate replace to={{ search: next.toString() }} />;
  }
  if (accounts.isLoading) return <Loading />;
  if (!accounts.data) return <ErrorAlert error={accounts.error} />;
  const all = accounts.data.accounts;
  const filtered = Object.keys(FILTERS).some((k) => params.get(k));
  const markable = q.data?.items.filter((t) => canEdit(all.find((a) => a.id === t.account_id))) ?? [];
  const pages = Math.ceil((q.data?.total ?? 0) / PAGE);
  return (
    <>
      <div className="page-head">
        <h1>{unassigned ? "Nicht zugeordnet" : "Umsätze"}</h1>
        {all.some(canEdit) && (
          <div className="row">
            {!unassigned && (
              <button className="btn primary" onClick={() => setOpen("new")}>
                Buchung erfassen
              </button>
            )}
            <button
              className="btn"
              aria-pressed={selected !== null}
              onClick={() => setSelected(selected ? null : new Set())}
            >
              {selected ? "Auswahl beenden" : "Mehrere auswählen"}
            </button>
          </div>
        )}
      </div>
      <div aria-live="polite">{message && <Alert kind="ok">{message}</Alert>}</div>
      {unassigned && (
        <p className="muted">
          Buchungen ohne Kategorie, die keine Umbuchung sind. Mit <Link to="/regeln">Regeln</Link> ordnet die
          Anwendung wiederkehrende Umsätze selbst zu.
        </p>
      )}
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
          <AccountPicker
            accounts={all}
            value={(params.get("konto") ?? "").split(",").filter(Boolean)}
            onChange={(ids) => set("konto", ids.join(","))}
            empty="Alle Konten"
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
          {!unassigned && (
            <>
              <CategoryField
                value={params.get("kategorie") ?? ""}
                onChange={(v) => set("kategorie", v)}
                empty="Alle"
                extra={[
                  { value: "none", label: "Nicht zugeordnet" },
                  { value: "transfer", label: "Umbuchung ohne Kategorie" },
                ]}
                hint={params.get("genau") ? "Ohne Unterkategorien" : undefined}
              />
              <SelectField
                label="Umbuchungen"
                value={params.get("umbuchung") ?? ""}
                onChange={(v) => set("umbuchung", v)}
                options={[
                  { value: "", label: "Alle" },
                  { value: "yes", label: "Nur Umbuchungen" },
                  { value: "no", label: "Ohne Umbuchungen" },
                ]}
              />
              <SelectField
                label="Status"
                value={params.get("vorgemerkt") ?? ""}
                onChange={(v) => set("vorgemerkt", v)}
                options={[
                  { value: "", label: "Alle" },
                  { value: "false", label: "Gebucht" },
                  { value: "true", label: "Vorgemerkt" },
                ]}
              />
            </>
          )}
          {(tags.length > 0 || params.get("schlagwort")) && (
            <SelectField
              label="Schlagwort"
              value={params.get("schlagwort") ?? ""}
              onChange={(v) => set("schlagwort", v)}
              options={[
                { value: "", label: "Alle" },
                ...[...new Set([...tags.map((t) => t.name), params.get("schlagwort") ?? ""])]
                  .filter(Boolean)
                  .map((name) => ({ value: name, label: name })),
              ]}
            />
          )}
          {!unassigned && (
            <SelectField
              label="Belege"
              value={params.get("beleg") ?? ""}
              onChange={(v) => set("beleg", v)}
              options={[
                { value: "", label: "Alle" },
                { value: "true", label: "Mit Beleg" },
                { value: "false", label: "Ohne Beleg" },
              ]}
            />
          )}
          <AmountFilter
            key={`ab-${resets}`}
            label="Betrag ab"
            value={params.get("ab") ?? ""}
            onChange={(v) => set("ab", v)}
          />
          <AmountFilter
            key={`bis-${resets}`}
            label="Betrag bis"
            value={params.get("hoechstens") ?? ""}
            onChange={(v) => set("hoechstens", v)}
          />
        </div>
        {filtered && (
          <button
            className="btn small"
            onClick={() => {
              setTerm("");
              setResets(resets + 1);
              setSelected((old) => old && new Set());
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
          <p className="muted">
            {filtered
              ? "Keine Umsätze gefunden."
              : unassigned
                ? "Alle Umsätze sind zugeordnet."
                : "Noch keine Umsätze."}
          </p>
        ) : (
          <>
            <p className="tx-summary" role="status">
              {q.data.total === 1 ? "1 Umsatz" : `${q.data.total} Umsätze`} · Eingänge{" "}
              <Money value={q.data.sum_in} /> · Ausgänge <Money value={q.data.sum_out} />
              {q.data.neutral > 0 &&
                ` · ${q.data.neutral === 1 ? "1 Umbuchung" : `${q.data.neutral} Umbuchungen`} nicht mitgezählt`}
            </p>
            {selected && (
              <form
                className="tx-bulk"
                aria-label="Auswahl zuordnen"
                onSubmit={(e) => {
                  e.preventDefault();
                  categorize.mutate([...selected], {
                    onSuccess: (r) => {
                      setSelected(new Set());
                      setMessage(
                        `${r.changed === 1 ? "1 Buchung" : `${r.changed} Buchungen`} zugeordnet.` +
                          (r.skipped ? ` ${r.skipped} aufgeteilte blieben unverändert.` : ""),
                      );
                    },
                  });
                }}
              >
                <ErrorAlert error={categorize.error ?? label.error} />
                <label className="check">
                  <input
                    type="checkbox"
                    checked={markable.length > 0 && markable.every((t) => selected.has(t.id))}
                    onChange={(e) => setSelected(new Set(e.target.checked ? markable.map((t) => t.id) : []))}
                  />
                  <span>Alle auf dieser Seite</span>
                </label>
                <CategoryField
                  label="Kategorie für die Auswahl"
                  value={bulk}
                  onChange={setBulk}
                  empty="Bitte wählen"
                />
                <button
                  className="btn primary"
                  type="submit"
                  disabled={!bulk || selected.size === 0 || categorize.isPending}
                >
                  {selected.size === 1 ? "1 Buchung zuordnen" : `${selected.size} Buchungen zuordnen`}
                </button>
                <div className="tx-bulk-tags">
                  <TagField label="Schlagwörter für die Auswahl" value={bulkTags} onChange={setBulkTags} />
                  <div className="row">
                    {(["add", "remove"] as const).map((how) => (
                      <button
                        key={how}
                        type="button"
                        className="btn"
                        disabled={bulkTags.length === 0 || selected.size === 0 || label.isPending}
                        onClick={() => tagSelection(how)}
                      >
                        {how === "add" ? "Schlagwörter ergänzen" : "Schlagwörter entfernen"}
                      </button>
                    ))}
                  </div>
                </div>
              </form>
            )}
            <p>
              <a className="btn small" href={`${API}/transactions/export?${exportQuery}`}>
                Als CSV speichern
              </a>
            </p>
            <TransactionList
              items={q.data.items}
              accounts={all}
              showAccount
              selected={selected ?? undefined}
              onSelect={(id, on) =>
                setSelected((old) => {
                  const next = new Set(old);
                  if (on) next.add(id);
                  else next.delete(id);
                  return next;
                })
              }
              onOpen={setOpen}
              onAssigned={setMessage}
            />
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
