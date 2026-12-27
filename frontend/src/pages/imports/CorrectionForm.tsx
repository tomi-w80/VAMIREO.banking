import { useState, type FormEvent } from "react";
import type { ImportRow } from "../../api/types";
import { today } from "../../components/format";
import { moneyInput, parseMoney } from "../../components/money";
import { ErrorAlert, Field, fieldError } from "../../components/ui";

export interface Correction {
  booking_date: string;
  amount: string;
  counterparty_name: string;
  purpose: string;
}

/** Gelesene Angaben eines Umsatzes berichtigen (B-I-22). */
export function CorrectionForm({
  row: r,
  error,
  pending,
  onSubmit,
  onReset,
  onCancel,
}: {
  row: ImportRow;
  error: unknown;
  pending: boolean;
  onSubmit: (v: Correction) => void;
  onReset: () => void;
  onCancel: () => void;
}) {
  const [day, setDay] = useState(r.booking_date ?? "");
  const [amount, setAmount] = useState(r.amount ? moneyInput(r.amount) : "");
  const [name, setName] = useState(r.counterparty_name ?? "");
  const [purpose, setPurpose] = useState(r.purpose ?? "");
  const [problems, setProblems] = useState<{ day?: string; amount?: string }>({});
  function submit(e: FormEvent) {
    e.preventDefault();
    const value = parseMoney(amount);
    const wrong = {
      day: day ? undefined : "Bitte das Datum angeben",
      amount:
        value !== null && /[1-9]/.test(value)
          ? undefined
          : "Bitte einen Betrag wie −12,50 angeben, Ausgaben mit Minus",
    };
    setProblems(wrong);
    if (value !== null && !wrong.day && !wrong.amount)
      onSubmit({ booking_date: day, amount: value, counterparty_name: name, purpose });
  }
  return (
    <form className="correction" onSubmit={submit} noValidate aria-label={`Zeile ${r.position} berichtigen`}>
      <ErrorAlert error={error} />
      <div className="grid grid-2 tight">
        <Field
          label="Buchungstag"
          type="date"
          required
          autoFocus
          max={today()}
          value={day}
          error={problems.day ?? fieldError(error, "booking_date")}
          onChange={(e) => setDay(e.target.value)}
        />
        <Field
          label="Betrag in Euro"
          autoComplete="off"
          required
          value={amount}
          hint="Ausgaben mit Minus"
          error={problems.amount ?? fieldError(error, "amount")}
          onChange={(e) => setAmount(e.target.value)}
        />
      </div>
      <Field
        label="Gegenseite"
        maxLength={140}
        value={name}
        error={fieldError(error, "counterparty_name")}
        onChange={(e) => setName(e.target.value)}
      />
      <Field
        label="Verwendungszweck"
        maxLength={500}
        value={purpose}
        error={fieldError(error, "purpose")}
        onChange={(e) => setPurpose(e.target.value)}
      />
      <div className="row end">
        {r.original && (
          <button type="button" className="btn" disabled={pending} onClick={onReset}>
            Gelesene Werte wiederherstellen
          </button>
        )}
        <button type="button" className="btn" onClick={onCancel}>
          Abbrechen
        </button>
        <button className="btn primary" type="submit" disabled={pending}>
          Berichtigen
        </button>
      </div>
    </form>
  );
}
