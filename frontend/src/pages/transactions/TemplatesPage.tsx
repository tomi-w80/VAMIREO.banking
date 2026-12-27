import { useState, type FormEvent } from "react";
import { api } from "../../api/client";
import { BOOKING_DATA, useAccounts, useAction, useCategories, useTemplates } from "../../api/hooks";
import type { Account, BookingTemplate, TemplateInterval } from "../../api/types";
import { CategoryField } from "../../components/CategorySelect";
import { TagField } from "../../components/TagField";
import { categoryName } from "../../components/categories";
import { formatDate, today } from "../../components/format";
import { moneyInput, parseMoney } from "../../components/money";
import { Alert, Dialog, ErrorAlert, Field, Loading, SelectField, fieldError } from "../../components/ui";
import { Money } from "../accounts/common";
import { canEdit } from "./TransactionList";

const INTERVALS: Record<TemplateInterval, string> = {
  weekly: "Wöchentlich",
  biweekly: "Alle zwei Wochen",
  monthly: "Monatlich",
  quarterly: "Vierteljährlich",
  halfyearly: "Halbjährlich",
  yearly: "Jährlich",
};
const titleOf = (t: BookingTemplate) => t.counterparty_name ?? t.purpose ?? "Buchung";

/** Vorlagen für wiederkehrende manuelle Buchungen, z. B. Taschengeld in bar (B-I-33). */
export function TemplatesPage() {
  const accounts = useAccounts();
  const q = useTemplates();
  const [edit, setEdit] = useState<BookingTemplate | "new" | null>(null);
  const [book, setBook] = useState<BookingTemplate | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const change = useAction((v: () => Promise<unknown>) => v(), BOOKING_DATA);
  if (q.isLoading || accounts.isLoading) return <Loading />;
  if (!q.data || !accounts.data) return <ErrorAlert error={q.error ?? accounts.error} />;
  const all = accounts.data.accounts;
  const due = q.data.filter((t) => t.due);
  const others = q.data.filter((t) => !t.due);
  const list = (items: BookingTemplate[]) => (
    <ul className="plain rule-list">
      {items.map((t) => (
        <Item key={t.id} t={t} accounts={all}>
          {t.editable && (
            <div className="row">
              {t.due && (
                <>
                  <button
                    className="btn primary small"
                    aria-label={`${titleOf(t)} buchen`}
                    onClick={() => setBook(t)}
                  >
                    Buchen
                  </button>
                  <button
                    className="btn small"
                    aria-label={`${titleOf(t)}: Termin auslassen`}
                    disabled={change.isPending}
                    onClick={() => {
                      setMessage(null);
                      change.mutate(
                        () => api.post(`/booking-templates/${t.id}/skip`, { version: t.version }),
                        { onSuccess: () => setMessage(`Der Termin von „${titleOf(t)}“ ist ausgelassen.`) },
                      );
                    }}
                  >
                    Auslassen
                  </button>
                </>
              )}
              <button className="btn small" aria-label={`${titleOf(t)} ändern`} onClick={() => setEdit(t)}>
                Ändern
              </button>
            </div>
          )}
        </Item>
      ))}
    </ul>
  );
  return (
    <>
      <div className="page-head">
        <h1>Wiederkehrende Buchungen</h1>
        {all.some(canEdit) && (
          <button className="btn primary" onClick={() => setEdit("new")}>
            Vorlage anlegen
          </button>
        )}
      </div>
      <p className="muted">
        Für Zahlungen, die kein Kontoauszug liefert, zum Beispiel Taschengeld in bar. Zum Termin bucht die
        Anwendung selbst oder erinnert Sie daran.
      </p>
      <div aria-live="polite">{message && <Alert kind="ok">{message}</Alert>}</div>
      <ErrorAlert error={change.error} />
      {due.length > 0 && (
        <section className="card" aria-labelledby="faellig">
          <h2 id="faellig">Fällig</h2>
          {list(due)}
        </section>
      )}
      <section className="card" aria-labelledby="vorlagen">
        <h2 id="vorlagen">{due.length > 0 ? "Weitere Vorlagen" : "Vorlagen"}</h2>
        {others.length > 0 ? (
          list(others)
        ) : (
          <p className="muted">{due.length > 0 ? "Keine weiteren Vorlagen." : "Noch keine Vorlagen."}</p>
        )}
      </section>
      {edit && (
        <TemplateDialog
          key={edit === "new" ? "neu" : edit.id}
          template={edit === "new" ? undefined : edit}
          accounts={all.filter(canEdit)}
          onClose={() => setEdit(null)}
          onSaved={setMessage}
        />
      )}
      {book && <BookDialog template={book} onClose={() => setBook(null)} onSaved={setMessage} />}
    </>
  );
}

function Item({
  t,
  accounts,
  children,
}: {
  t: BookingTemplate;
  accounts: Account[];
  children: React.ReactNode;
}) {
  const categories = useCategories().data?.categories ?? [];
  const name = (id: string) => accounts.find((a) => a.id === id)?.name ?? "Konto";
  return (
    <li>
      <div className="rule-main">
        <strong>{titleOf(t)}</strong> · <Money value={t.amount} />{" "}
        {!t.is_active && <span className="badge warn">Pausiert</span>}
        {t.is_active && !t.next_date && <span className="badge">Beendet</span>}
        {t.is_active && t.automatic && <span className="badge ok">Bucht selbst</span>}
        <p className="small">
          {name(t.account_id)}
          {t.counter_account_id &&
            ` ${t.amount.startsWith("-") ? "an" : "von"} ${name(t.counter_account_id)} (Umbuchung)`}
          {" · "}
          {INTERVALS[t.interval]}
          {t.next_date && `, ${t.due ? "fällig seit" : "nächster Termin"} ${formatDate(t.next_date)}`}
          {t.end_date && `, bis ${formatDate(t.end_date)}`}
        </p>
        <p className="small muted">
          {[t.purpose !== titleOf(t) && t.purpose, categoryName(categories, t.category_id), ...t.tags]
            .filter(Boolean)
            .join(" · ")}
        </p>
      </div>
      {children}
    </li>
  );
}

function BookDialog({
  template: t,
  onClose,
  onSaved,
}: {
  template: BookingTemplate;
  onClose: () => void;
  onSaved: (message: string) => void;
}) {
  const out = t.amount.startsWith("-");
  const [amount, setAmount] = useState(moneyInput(t.amount.replace("-", "")));
  const [day, setDay] = useState(t.next_date ?? today());
  const [error, setError] = useState<string>();
  const save = useAction((v: object) => api.post(`/booking-templates/${t.id}/book`, v), BOOKING_DATA);
  function submit(e: FormEvent) {
    e.preventDefault();
    const value = parseMoney(amount);
    const valid = value !== null && !value.startsWith("-") && /[1-9]/.test(value);
    setError(valid ? undefined : "Bitte einen Betrag wie 12,50 angeben, ohne Vorzeichen");
    if (!valid) return;
    save.mutate(
      { version: t.version, amount: out ? `-${value}` : value, booking_date: day },
      {
        onSuccess: () => {
          onSaved(`„${titleOf(t)}“ ist gebucht.`);
          onClose();
        },
      },
    );
  }
  return (
    <Dialog open title={`„${titleOf(t)}“ buchen`} onClose={onClose}>
      <form onSubmit={submit} noValidate>
        <ErrorAlert error={save.error} />
        <div className="grid grid-2 tight">
          <Field
            label={`${out ? "Ausgabe" : "Einnahme"} in Euro`}
            inputMode="decimal"
            autoComplete="off"
            autoFocus
            required
            value={amount}
            error={error ?? fieldError(save.error, "amount")}
            onChange={(e) => setAmount(e.target.value)}
          />
          <Field
            label="Datum"
            type="date"
            required
            max={today()}
            value={day}
            error={fieldError(save.error, "booking_date")}
            onChange={(e) => setDay(e.target.value)}
          />
        </div>
        <div className="row end">
          <button type="button" className="btn" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" disabled={!day || save.isPending}>
            Buchen
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function TemplateDialog({
  template: t,
  accounts,
  onClose,
  onSaved,
}: {
  template?: BookingTemplate;
  accounts: Account[];
  onClose: () => void;
  onSaved: (message: string) => void;
}) {
  const [kind, setKind] = useState<"out" | "in" | "transfer">(
    t?.counter_account_id ? "transfer" : t && !t.amount.startsWith("-") ? "in" : "out",
  );
  // Eine Umbuchung steht im Formular immer als „von … auf …“
  const swapped = Boolean(t?.counter_account_id && !t.amount.startsWith("-"));
  const [f, setF] = useState({
    account: (swapped ? t?.counter_account_id : t?.account_id) ?? accounts[0]?.id ?? "",
    target: (swapped ? t?.account_id : t?.counter_account_id) ?? "",
    amount: t ? moneyInput(t.amount.replace("-", "")) : "",
    name: t?.counterparty_name ?? "",
    purpose: t?.purpose ?? "",
    note: t?.note ?? "",
    category: t?.category_id ?? "",
    interval: t?.interval ?? ("monthly" as TemplateInterval),
    next: t?.next_date ?? today(),
    end: t?.end_date ?? "",
    automatic: t?.automatic ?? false,
    active: t?.is_active ?? true,
  });
  const [tags, setTags] = useState(t?.tags ?? []);
  const [amountError, setAmountError] = useState<string>();
  const [asking, setAsking] = useState(false);
  const set = <K extends keyof typeof f>(k: K, v: (typeof f)[K]) => setF((old) => ({ ...old, [k]: v }));
  const save = useAction(
    (v: object) => (t ? api.put(`/booking-templates/${t.id}`, v) : api.post("/booking-templates", v)),
    BOOKING_DATA,
  );
  const remove = useAction(() => api.del(`/booking-templates/${t!.id}?version=${t!.version}`), BOOKING_DATA);
  const targets = accounts.filter((a) => a.id !== f.account);
  const target = targets.some((a) => a.id === f.target) ? f.target : (targets[0]?.id ?? "");
  const done = (message: string) => {
    onSaved(message);
    onClose();
  };
  function submit(e: FormEvent) {
    e.preventDefault();
    const value = parseMoney(f.amount);
    const valid = value !== null && !value.startsWith("-") && /[1-9]/.test(value);
    setAmountError(valid ? undefined : "Bitte einen Betrag wie 12,50 angeben, ohne Vorzeichen");
    if (!valid) return;
    const body = {
      account_id: f.account,
      counter_account_id: kind === "transfer" ? target : null,
      amount: kind === "in" ? value : `-${value}`,
      counterparty_name: f.name,
      purpose: f.purpose,
      note: f.note,
      tags,
      category_id: kind === "transfer" ? null : f.category || null,
      interval: f.interval,
      next_date: f.next,
      end_date: f.end || null,
      automatic: f.automatic,
      is_active: f.active,
    };
    save.mutate(t ? { ...body, version: t.version } : body, {
      onSuccess: () => done("Die Vorlage wurde gespeichert."),
    });
  }
  return (
    <Dialog open title={t ? "Vorlage ändern" : "Vorlage anlegen"} onClose={onClose}>
      <form onSubmit={submit} noValidate>
        <ErrorAlert error={save.error ?? remove.error} />
        <div className="segmented tx-direction" role="group" aria-label="Art der Buchung">
          {(
            [
              ["out", "Ausgabe"],
              ["in", "Einnahme"],
              ["transfer", "Umbuchung"],
            ] as const
          )
            .filter(([k]) => k !== "transfer" || targets.length > 0)
            .map(([k, label]) => (
              <button key={k} type="button" aria-pressed={kind === k} onClick={() => setKind(k)}>
                {label}
              </button>
            ))}
        </div>
        <Field
          label="Betrag in Euro"
          inputMode="decimal"
          autoComplete="off"
          autoFocus
          required
          value={f.amount}
          error={amountError ?? fieldError(save.error, "amount")}
          onChange={(e) => set("amount", e.target.value)}
        />
        <div className="grid grid-2 tight">
          <SelectField
            label={kind === "transfer" ? "Von Konto" : "Konto"}
            value={f.account}
            onChange={(v) => set("account", v)}
            options={accounts.map((a) => ({ value: a.id, label: a.name }))}
          />
          {kind === "transfer" ? (
            <SelectField
              label="Auf Konto"
              value={target}
              onChange={(v) => set("target", v)}
              hint="Die Gegenbuchung entsteht mit"
              options={targets.map((a) => ({ value: a.id, label: a.name }))}
            />
          ) : (
            <CategoryField
              value={f.category}
              onChange={(v) => set("category", v)}
              empty="Automatisch nach Regeln"
              error={fieldError(save.error, "category_id")}
            />
          )}
        </div>
        <Field
          label={kind === "in" ? "Von wem" : "An wen"}
          maxLength={140}
          value={f.name}
          error={fieldError(save.error, "counterparty_name")}
          onChange={(e) => set("name", e.target.value)}
        />
        <Field
          label="Wofür"
          maxLength={500}
          value={f.purpose}
          error={fieldError(save.error, "purpose") ?? fieldError(save.error, "_")}
          onChange={(e) => set("purpose", e.target.value)}
        />
        <Field label="Notiz" maxLength={500} value={f.note} onChange={(e) => set("note", e.target.value)} />
        <TagField value={tags} onChange={setTags} />
        <div className="grid grid-2 tight">
          <SelectField
            label="Wiederholung"
            value={f.interval}
            onChange={(v) => set("interval", v as TemplateInterval)}
            options={Object.entries(INTERVALS).map(([value, label]) => ({ value, label }))}
          />
          <Field
            label="Nächster Termin"
            type="date"
            required
            value={f.next}
            error={fieldError(save.error, "next_date")}
            onChange={(e) => set("next", e.target.value)}
          />
        </div>
        <Field
          label="Letzter Termin"
          type="date"
          min={f.next}
          value={f.end}
          hint="Leer: ohne Ende"
          error={fieldError(save.error, "end_date")}
          onChange={(e) => set("end", e.target.value)}
        />
        <label className="check">
          <input type="checkbox" checked={f.automatic} onChange={(e) => set("automatic", e.target.checked)} />
          <span>Zum Termin ohne Rückfrage buchen</span>
        </label>
        {t && (
          <label className="check">
            <input type="checkbox" checked={!f.active} onChange={(e) => set("active", !e.target.checked)} />
            <span>Pausieren</span>
          </label>
        )}
        <div className="row end">
          {t && (
            <button
              type="button"
              className="btn danger"
              disabled={remove.isPending}
              onClick={() =>
                asking
                  ? remove.mutate(undefined, { onSuccess: () => done("Die Vorlage wurde gelöscht.") })
                  : setAsking(true)
              }
            >
              {asking ? "Wirklich löschen" : "Löschen"}
            </button>
          )}
          <button type="button" className="btn" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" disabled={!f.next || save.isPending}>
            Speichern
          </button>
        </div>
      </form>
    </Dialog>
  );
}
