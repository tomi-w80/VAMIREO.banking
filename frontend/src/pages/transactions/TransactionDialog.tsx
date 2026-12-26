import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { BOOKING_DATA, useAction } from "../../api/hooks";
import type { Account, Transaction } from "../../api/types";
import { formatDate, today } from "../../components/format";
import { formatIban, formatMoney, moneyInput, parseMoney } from "../../components/money";
import { Dialog, ErrorAlert, Field, SelectField, fieldError } from "../../components/ui";
import { titleOf } from "./TransactionList";

const canEdit = (a: Account | undefined) => Boolean(a && a.level !== "view" && !a.archived_at);

/** Buchung ansehen, erfassen oder ändern. `transaction` fehlt beim Erfassen. */
export function TransactionDialog({
  transaction,
  accounts,
  accountId,
  onClose,
  onSaved,
}: {
  transaction?: Transaction;
  accounts: Account[];
  accountId?: string;
  onClose: () => void;
  onSaved: (message: string) => void;
}) {
  const done = (message: string) => {
    onSaved(message);
    onClose();
  };
  const account = accounts.find((a) => a.id === transaction?.account_id);
  const editable = canEdit(account);
  const title = transaction ? titleOf(transaction) : "Buchung erfassen";
  return (
    <Dialog open title={title} onClose={onClose}>
      {transaction && !(editable && transaction.source === "manual") && (
        <Facts t={transaction} account={account} />
      )}
      {!transaction || (editable && transaction.source === "manual") ? (
        <ManualForm
          transaction={transaction}
          accounts={accounts.filter(canEdit)}
          accountId={accountId}
          onClose={onClose}
          onDone={done}
        />
      ) : editable ? (
        <OwnForm transaction={transaction} onClose={onClose} onDone={done} />
      ) : (
        <div className="row end">
          <button className="btn" onClick={onClose}>
            Schließen
          </button>
        </div>
      )}
    </Dialog>
  );
}

function ManualForm({
  transaction: t,
  accounts,
  accountId,
  onClose,
  onDone,
}: {
  transaction?: Transaction;
  accounts: Account[];
  accountId?: string;
  onClose: () => void;
  onDone: (message: string) => void;
}) {
  const [account, setAccount] = useState(t?.account_id ?? accountId ?? accounts[0]?.id ?? "");
  const [out, setOut] = useState(t ? t.amount.startsWith("-") : true);
  const [amount, setAmount] = useState(t ? moneyInput(t.amount.replace("-", "")) : "");
  const [day, setDay] = useState(t?.booking_date ?? today());
  const [name, setName] = useState(t?.counterparty_name ?? "");
  const [purpose, setPurpose] = useState(t?.purpose ?? "");
  const [note, setNote] = useState(t?.note ?? "");
  const [amountError, setAmountError] = useState<string>();
  const suggestions = useQuery({
    queryKey: ["transactions", "suggestions", account],
    queryFn: () =>
      api.get<{ counterparty_name: string; purpose: string | null }[]>(`/accounts/${account}/suggestions`),
    enabled: Boolean(account),
  });
  const save = useAction(
    (v: object) => (t ? api.put(`/transactions/${t.id}`, v) : api.post("/transactions", v)),
    BOOKING_DATA,
  );
  const remove = useAction(() => api.del(`/transactions/${t!.id}?version=${t!.version}`), BOOKING_DATA);
  const [asking, setAsking] = useState(false);

  const opening = accounts.find((a) => a.id === account)?.opening_date;
  function submit(e: FormEvent) {
    e.preventDefault();
    const value = parseMoney(amount);
    const valid = value !== null && !value.startsWith("-") && /[1-9]/.test(value);
    setAmountError(valid ? undefined : "Bitte einen Betrag wie 12,50 angeben, ohne Vorzeichen");
    if (!valid) return;
    const body = {
      booking_date: day,
      amount: out ? `-${value}` : value,
      counterparty_name: name,
      purpose,
      note,
    };
    save.mutate(t ? { ...body, version: t.version } : { ...body, account_id: account }, {
      onSuccess: () => onDone(t ? "Die Buchung wurde geändert." : "Die Buchung wurde erfasst."),
    });
  }
  return (
    <form onSubmit={submit} noValidate>
      <ErrorAlert error={save.error ?? remove.error} />
      <div className="segmented tx-direction" role="group" aria-label="Art der Buchung">
        <button type="button" aria-pressed={out} onClick={() => setOut(true)}>
          Ausgabe
        </button>
        <button type="button" aria-pressed={!out} onClick={() => setOut(false)}>
          Einnahme
        </button>
      </div>
      <div className="grid grid-2 tight">
        <Field
          label="Betrag in Euro"
          inputMode="decimal"
          autoComplete="off"
          autoFocus
          required
          value={amount}
          error={amountError ?? fieldError(save.error, "amount")}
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
          hint={
            opening && day && day <= opening
              ? `Im Anfangssaldo vom ${formatDate(opening)} enthalten, ändert den Kontostand nicht`
              : undefined
          }
        />
      </div>
      {!t && !accountId && (
        <SelectField
          label="Konto"
          value={account}
          onChange={setAccount}
          options={accounts.map((a) => ({ value: a.id, label: a.name }))}
        />
      )}
      <Field
        label={out ? "An wen" : "Von wem"}
        maxLength={140}
        list="gegenseiten"
        autoComplete="off"
        value={name}
        error={fieldError(save.error, "counterparty_name")}
        onChange={(e) => {
          setName(e.target.value);
          const known = suggestions.data?.find((s) => s.counterparty_name === e.target.value);
          if (known?.purpose && !purpose) setPurpose(known.purpose);
        }}
      />
      <datalist id="gegenseiten">
        {suggestions.data?.map((s) => (
          <option key={s.counterparty_name} value={s.counterparty_name} />
        ))}
      </datalist>
      <Field
        label="Wofür"
        maxLength={500}
        value={purpose}
        error={fieldError(save.error, "purpose") ?? fieldError(save.error, "_")}
        onChange={(e) => setPurpose(e.target.value)}
      />
      <Field label="Notiz" maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} />
      <div className="row end">
        {t &&
          (asking ? (
            <button
              type="button"
              className="btn danger"
              disabled={remove.isPending}
              onClick={() =>
                remove.mutate(undefined, { onSuccess: () => onDone("Die Buchung wurde gelöscht.") })
              }
            >
              Wirklich löschen
            </button>
          ) : (
            <button type="button" className="btn danger" onClick={() => setAsking(true)}>
              Löschen
            </button>
          ))}
        <button type="button" className="btn" onClick={onClose}>
          Abbrechen
        </button>
        <button className="btn primary" type="submit" disabled={save.isPending}>
          Speichern
        </button>
      </div>
    </form>
  );
}

function Facts({ t, account }: { t: Transaction; account?: Account }) {
  const m = t.manual_data;
  const rows: [string, React.ReactNode][] = [
    ["Betrag", formatMoney(t.amount)],
    ["Originalbetrag", t.original_amount],
    ["Konto", account?.name],
    ["Buchungstag", formatDate(t.booking_date)],
    ["Wertstellung", t.value_date && t.value_date !== t.booking_date ? formatDate(t.value_date) : null],
    ["Gegenseite", t.counterparty_name],
    ["IBAN", t.counterparty_iban && formatIban(t.counterparty_iban)],
    ["Verwendungszweck", t.purpose],
    ["Buchungstext", t.booking_text !== t.purpose ? t.booking_text : null],
    ["Karte", t.card_last4 && `•••• ${t.card_last4}`],
    ["Mandatsreferenz", t.mandate_reference],
    ["Referenz", t.end_to_end_id ?? t.bank_reference],
    ["Notiz", account && canEdit(account) ? null : t.note],
    [
      "Von Hand erfasst",
      m && [formatDate(m.booking_date), m.counterparty_name, m.purpose].filter(Boolean).join(" · "),
    ],
    ["Herkunft", t.import_id && <Link to={`/import/${t.import_id}`}>Importierte Datei ansehen</Link>],
  ];
  return (
    <dl className="facts tx-facts">
      {rows
        .filter(([, v]) => v)
        .map(([k, v]) => (
          <div key={k}>
            <dt>{k}</dt>
            <dd>{v}</dd>
          </div>
        ))}
    </dl>
  );
}

function OwnForm({
  transaction: t,
  onClose,
  onDone,
}: {
  transaction: Transaction;
  onClose: () => void;
  onDone: (message: string) => void;
}) {
  const [name, setName] = useState(t.display_name ?? "");
  const [note, setNote] = useState(t.note ?? "");
  const save = useAction((v: object) => api.put(`/transactions/${t.id}/own`, v), BOOKING_DATA);
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate(
          { display_name: name, note, version: t.version },
          { onSuccess: () => onDone("Ihre Angaben wurden gespeichert.") },
        );
      }}
    >
      <ErrorAlert error={save.error} />
      <Field
        label="Eigener Name"
        maxLength={140}
        value={name}
        onChange={(e) => setName(e.target.value)}
        hint="Ersetzt in der Liste den Namen der Bank. Die Originaldaten bleiben unverändert."
      />
      <Field label="Notiz" maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} />
      <div className="row end">
        <button type="button" className="btn" onClick={onClose}>
          Abbrechen
        </button>
        <button className="btn primary" type="submit" disabled={save.isPending}>
          Speichern
        </button>
      </div>
    </form>
  );
}
