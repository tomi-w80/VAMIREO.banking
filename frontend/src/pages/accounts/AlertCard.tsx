import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { useAccountAlert, useAction } from "../../api/hooks";
import type { AccountAlert } from "../../api/types";
import { moneyInput, parseMoney } from "../../components/money";
import { Alert, ErrorAlert, Field, fieldError } from "../../components/ui";

/** Eigene Hinweise zu einem Konto (B-N-02, B-I-07). */
export function AlertCard({ accountId }: { accountId: string }) {
  const q = useAccountAlert(accountId);
  const [open, setOpen] = useState(false);
  if (!q.data) return <ErrorAlert error={q.error} />;
  const { balance_below, statement_days } = q.data;
  const active = [balance_below !== null && "Kontostand", statement_days !== null && "Auszug"].filter(
    Boolean,
  );
  return (
    <section className="card" aria-labelledby="hinweise">
      <details open={open} onToggle={(e) => setOpen(e.currentTarget.open)}>
        <summary>
          <strong id="hinweise">Meine Hinweise</strong>{" "}
          <span className="muted">{active.length ? `aktiv: ${active.join(", ")}` : "keine"}</span>
        </summary>
        {open && <AlertForm accountId={accountId} alert={q.data} />}
      </details>
    </section>
  );
}

function AlertForm({ accountId, alert }: { accountId: string; alert: AccountAlert }) {
  const [below, setBelow] = useState(alert.balance_below === null ? "" : moneyInput(alert.balance_below));
  const [days, setDays] = useState(alert.statement_days?.toString() ?? "");
  const [error, setError] = useState<string>();
  const save = useAction(
    (v: AccountAlert) => api.put(`/accounts/${accountId}/alert`, v),
    [["account-alert", accountId]],
  );
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const amount = below.trim() ? parseMoney(below) : null;
    const unclear = below.trim() !== "" && amount === null;
    setError(unclear ? "Betrag wie 200,00" : undefined);
    if (!unclear) save.mutate({ balance_below: amount, statement_days: days ? Number(days) : null });
  };
  return (
    <form onSubmit={submit}>
      <p className="muted">
        Diese Hinweise bekommen nur Sie. Ob sie auch per E-Mail kommen, legen Sie in den{" "}
        <Link to="/konto">Benutzereinstellungen</Link> fest.
      </p>
      <ErrorAlert error={save.error} />
      {save.isSuccess && <Alert kind="ok">Gespeichert.</Alert>}
      <Field
        label="Hinweis, wenn der Kontostand unter diesen Betrag fällt"
        inputMode="decimal"
        autoComplete="off"
        value={below}
        error={error ?? fieldError(save.error, "balance_below")}
        hint="Leer: kein Hinweis"
        onChange={(e) => {
          setBelow(e.target.value);
          save.reset();
        }}
      />
      <Field
        label="Hinweis, wenn so viele Tage kein Auszug importiert wurde"
        type="number"
        min={1}
        max={400}
        value={days}
        hint="Zum Beispiel 35 bei einem monatlichen Auszug. Leer: kein Hinweis"
        error={fieldError(save.error, "statement_days")}
        onChange={(e) => {
          setDays(e.target.value);
          save.reset();
        }}
      />
      <button className="btn primary" type="submit" disabled={save.isPending}>
        Hinweise speichern
      </button>
    </form>
  );
}
