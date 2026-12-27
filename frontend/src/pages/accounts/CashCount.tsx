import { useState, type FormEvent } from "react";
import { api } from "../../api/client";
import { BOOKING_DATA, useAction } from "../../api/hooks";
import type { Account, Transaction } from "../../api/types";
import { CategoryField } from "../../components/CategorySelect";
import { formatMoney, fromCents, parseMoney, toCents } from "../../components/money";
import { Dialog, ErrorAlert, Field } from "../../components/ui";
import { Money } from "./common";

/** Kassensturz: gezähltes Bargeld mit dem geführten Kontostand abgleichen (B-I-34). */
export function CashCount({ account: a, onSaved }: { account: Account; onSaved: (message: string) => void }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button className="btn" onClick={() => setOpen(true)}>
        Kassensturz
      </button>
      {open && <CashDialog account={a} onClose={() => setOpen(false)} onSaved={onSaved} />}
    </>
  );
}

function CashDialog({
  account: a,
  onClose,
  onSaved,
}: {
  account: Account;
  onClose: () => void;
  onSaved: (message: string) => void;
}) {
  const [counted, setCounted] = useState("");
  const [category, setCategory] = useState("");
  const [error, setError] = useState<string>();
  const save = useAction(
    (v: object) => api.post<Transaction | null>(`/accounts/${a.id}/cash-count`, v),
    BOOKING_DATA,
  );
  const value = counted.trim() ? parseMoney(counted) : null;
  const valid = value !== null && !value.startsWith("-");
  const difference = valid ? fromCents(toCents(value) - toCents(a.balance)) : null;
  function submit(e: FormEvent) {
    e.preventDefault();
    setError(valid ? undefined : "Bitte einen Betrag wie 12,50 angeben");
    if (!valid) return;
    save.mutate(
      { counted: value, expected: a.balance, category_id: category || null },
      {
        onSuccess: (t) => {
          onSaved(
            t
              ? `Kassensturz gespeichert. Die Differenz von ${formatMoney(t.amount)} ist gebucht.`
              : "Der Kassensturz stimmt mit dem Kontostand überein.",
          );
          onClose();
        },
      },
    );
  }
  return (
    <Dialog open title="Kassensturz" onClose={onClose}>
      <form onSubmit={submit} noValidate>
        <ErrorAlert error={save.error} />
        <p>
          Geführter Bestand: <Money value={a.balance} />
        </p>
        <Field
          label="Gezähltes Bargeld in Euro"
          inputMode="decimal"
          autoComplete="off"
          autoFocus
          required
          value={counted}
          error={error}
          onChange={(e) => setCounted(e.target.value)}
        />
        <p role="status">
          {difference === null
            ? "Eine Differenz wird mit dem heutigen Datum gebucht."
            : difference === "0.00"
              ? "Der Bestand stimmt."
              : `Differenz: ${formatMoney(difference)}`}
        </p>
        {difference !== null && difference !== "0.00" && (
          <CategoryField
            label="Kategorie der Differenz"
            value={category}
            onChange={setCategory}
            empty="Ohne Kategorie"
          />
        )}
        <div className="row end">
          <button type="button" className="btn" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" disabled={save.isPending}>
            Übernehmen
          </button>
        </div>
      </form>
    </Dialog>
  );
}
