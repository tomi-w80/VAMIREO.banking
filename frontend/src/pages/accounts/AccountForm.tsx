import { useState, type FormEvent } from "react";
import type { Account } from "../../api/types";
import { formatIban, moneyInput, parseMoney } from "../../components/money";
import { ErrorAlert, Field, SelectField, fieldError } from "../../components/ui";
import { ACCOUNT_TYPES } from "./common";

const COLORS = [
  ["blau", "Blau"],
  ["tuerkis", "Türkis"],
  ["gruen", "Grün"],
  ["gelb", "Gelb"],
  ["orange", "Orange"],
  ["rot", "Rot"],
  ["violett", "Violett"],
  ["grau", "Grau"],
].map(([value, label]) => ({ value: value!, label: label! }));

const today = () => new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Berlin" }).format(new Date());

/** Angaben eines Kontos (B-K-03), zum Anlegen und Ändern. */
export function AccountForm({
  account,
  groups,
  error,
  pending,
  submitLabel,
  onSubmit,
  onChange,
}: {
  account?: Account;
  groups: string[];
  error: unknown;
  pending: boolean;
  submitLabel: string;
  onSubmit: (values: Record<string, unknown>) => void;
  onChange?: () => void;
}) {
  const [f, setF] = useState({
    name: account?.name ?? "",
    type: account?.type ?? "girokonto",
    bank_name: account?.bank_name ?? "",
    holder: account?.holder ?? "",
    iban: account?.iban ? formatIban(account.iban) : "",
    card_last4: account?.card_last4 ?? "",
    opening_balance: account ? moneyInput(account.opening_balance) : "",
    opening_date: account?.opening_date ?? today(),
    group_name: account?.group_name ?? "",
    color: account?.color ?? "blau",
    include_in_total: account?.include_in_total ?? true,
  });
  const [amountError, setAmountError] = useState<string>();
  const set = (k: keyof typeof f, v: string | boolean) => {
    setF({ ...f, [k]: v });
    onChange?.();
  };
  const text = (
    k: "name" | "bank_name" | "holder" | "iban" | "card_last4" | "group_name" | "opening_date",
  ) => ({
    value: f[k],
    error: fieldError(error, k),
    onChange: (e: React.ChangeEvent<HTMLInputElement>) => set(k, e.target.value),
  });
  function submit(e: FormEvent) {
    e.preventDefault();
    const amount = parseMoney(f.opening_balance);
    setAmountError(amount === null ? "Bitte einen Betrag wie 1.234,56 oder -50,00 angeben" : undefined);
    if (amount !== null) onSubmit({ ...f, opening_balance: amount });
  }
  return (
    <form className="card" onSubmit={submit} noValidate>
      <ErrorAlert error={error} />
      <fieldset>
        <legend>Konto</legend>
        <div className="grid grid-2">
          <Field label="Bezeichnung" required maxLength={100} {...text("name")} hint="z. B. Haushaltskonto" />
          <SelectField
            label="Kontoart"
            value={f.type}
            options={ACCOUNT_TYPES}
            error={fieldError(error, "type")}
            onChange={(v) => set("type", v)}
          />
          <Field label="Bank" maxLength={100} {...text("bank_name")} />
          <Field label="Inhaber" maxLength={100} {...text("holder")} />
          <Field label="IBAN" maxLength={50} autoComplete="off" spellCheck={false} {...text("iban")} />
          {f.type === "kreditkarte" && (
            <Field
              label="Letzte vier Ziffern der Karte"
              maxLength={4}
              inputMode="numeric"
              autoComplete="off"
              {...text("card_last4")}
              hint="Die vollständige Kartennummer wird nicht gespeichert"
            />
          )}
        </div>
      </fieldset>
      <fieldset>
        <legend>Anfangssaldo</legend>
        <div className="grid grid-2">
          <Field
            label="Betrag in Euro"
            required
            inputMode="text"
            autoComplete="off"
            value={f.opening_balance}
            error={amountError ?? fieldError(error, "opening_balance")}
            onChange={(e) => {
              setAmountError(undefined);
              set("opening_balance", e.target.value);
            }}
            hint="Schulden mit Minus, z. B. -250,00 bei einer offenen Kreditkarte"
          />
          <Field
            label="Stand am Ende des Tages"
            type="date"
            required
            max={today()}
            {...text("opening_date")}
            hint="Spätere Buchungen werden ab dem Folgetag dazugerechnet"
          />
        </div>
      </fieldset>
      <fieldset>
        <legend>Darstellung</legend>
        <div className="grid grid-2">
          <Field
            label="Gruppe"
            maxLength={60}
            list="kontengruppen"
            {...text("group_name")}
            hint="z. B. Alltag, Sparen, Kinder"
          />
          <datalist id="kontengruppen">
            {groups.map((g) => (
              <option key={g} value={g} />
            ))}
          </datalist>
          <SelectField label="Farbe" value={f.color} options={COLORS} onChange={(v) => set("color", v)} />
        </div>
        <label className="check">
          <input
            type="checkbox"
            checked={f.include_in_total}
            onChange={(e) => set("include_in_total", e.target.checked)}
          />
          <span>Zählt zum Gesamtsaldo</span>
        </label>
      </fieldset>
      <button className="btn primary" type="submit" disabled={pending}>
        {submitLabel}
      </button>
    </form>
  );
}
