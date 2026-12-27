import { useQuery } from "@tanstack/react-query";
import { useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { BOOKING_DATA, useAccounts, useAction, useCategories } from "../../api/hooks";
import type { Account, Transaction } from "../../api/types";
import { CategoryField } from "../../components/CategorySelect";
import { categoryName } from "../../components/categories";
import { formatDate, today } from "../../components/format";
import { formatIban, formatMoney, moneyInput, parseMoney } from "../../components/money";
import { TagField } from "../../components/TagField";
import { Dialog, ErrorAlert, Field, SelectField, fieldError } from "../../components/ui";
import { CollectiveForm } from "./CollectiveForm";
import { PartsEditor } from "./PartsEditor";
import { Receipts } from "./Receipts";
import { CorrectedValues } from "./CorrectedValues";
import { canEdit, titleOf } from "./TransactionList";
import { changed, openRest, toBody, toDraft, type PartDraft } from "./parts";

/**
 * Angaben und Zuordnung speichern sich über zwei Aufrufe. Die Zuordnung folgt mit der Version, die der erste
 * liefert; schlägt sie fehl, lässt sich der Vorgang mit derselben Schaltfläche fortsetzen.
 */
function useSaveBooking(t: Transaction | undefined) {
  const [drafts, setDrafts] = useState<PartDraft[]>(
    () => t?.parts.map((p) => toDraft(p, t.amount.startsWith("-"))) ?? [],
  );
  const version = useRef(t?.version);
  const save = useAction(async (v: { path: string; body: object; total: string }) => {
    if (!t) return api.post<Transaction>("/transactions", v.body);
    const saved = await api.put<Transaction>(v.path, { ...v.body, version: version.current });
    version.current = saved.version;
    if (changed(t.parts, drafts, t.amount.startsWith("-"))) {
      const parts = toBody(v.total, drafts);
      version.current = (
        await api.put<Transaction>(`/transactions/${t.id}/parts`, { version: saved.version, parts })
      ).version;
    }
    return saved;
  }, BOOKING_DATA);
  const complete = (total: string) => drafts.length < 2 || openRest(total, drafts) === "0.00";
  /** Belege speichern sich sofort und erhöhen dabei die Version der Buchung. */
  const saved = (next: Transaction) => {
    version.current = next.version;
  };
  return { drafts, setDrafts, save, complete, saved };
}

/** Buchung ansehen, erfassen oder ändern. `transaction` fehlt beim Erfassen. */
export function TransactionDialog({
  transaction: initial,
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
  // Mit den Belegen, die im geöffneten Dialog dazugekommen sind
  const [transaction, setTransaction] = useState(initial);
  const [collecting, setCollecting] = useState(false);
  const done = (message: string) => {
    onSaved(message);
    onClose();
  };
  const account = accounts.find((a) => a.id === transaction?.account_id);
  const editable = canEdit(account);
  const title = transaction ? titleOf(transaction) : "Buchung erfassen";
  if (transaction && collecting)
    return (
      <Dialog open title="Sammelbuchung" onClose={onClose}>
        <CollectiveForm
          transaction={transaction}
          version={transaction.version}
          onBack={() => setCollecting(false)}
          onDone={done}
        />
      </Dialog>
    );
  const onCollect = editable && canCollect(transaction) ? () => setCollecting(true) : undefined;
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
          onReceipts={setTransaction}
          onCollect={onCollect}
        />
      ) : editable ? (
        <OwnForm
          transaction={transaction}
          onClose={onClose}
          onDone={done}
          onReceipts={setTransaction}
          onCollect={onCollect}
        />
      ) : (
        <>
          <Receipts transaction={transaction} editable={false} onChanged={setTransaction} />
          <div className="row end">
            <button className="btn" onClick={onClose}>
              Schließen
            </button>
          </div>
        </>
      )}
    </Dialog>
  );
}

/** Aufgeteilte, vorgemerkte und schon verknüpfte Buchungen lassen sich nicht als Sammelbuchung führen (B-U-09). */
const canCollect = (t: Transaction | undefined) =>
  t !== undefined && !t.pending && t.parts.length === 1 && t.parts[0]!.transfer?.status !== "linked";

function ManualForm({
  transaction: t,
  accounts,
  accountId,
  onClose,
  onDone,
  onReceipts,
  onCollect,
}: {
  transaction?: Transaction;
  accounts: Account[];
  accountId?: string;
  onClose: () => void;
  onDone: (message: string) => void;
  onReceipts: (t: Transaction) => void;
  onCollect?: () => void;
}) {
  const [account, setAccount] = useState(t?.account_id ?? accountId ?? accounts[0]?.id ?? "");
  const [kind, setKind] = useState<"out" | "in" | "transfer">(t && !t.amount.startsWith("-") ? "in" : "out");
  const out = kind !== "in";
  const [target, setTarget] = useState("");
  const [create, setCreate] = useState(true);
  const [category, setCategory] = useState("");
  const [amount, setAmount] = useState(t ? moneyInput(t.amount.replace("-", "")) : "");
  const [day, setDay] = useState(t?.booking_date ?? today());
  const [name, setName] = useState(t?.counterparty_name ?? "");
  const [purpose, setPurpose] = useState(t?.purpose ?? "");
  const [note, setNote] = useState(t?.note ?? "");
  const [tags, setTags] = useState(t?.tags ?? []);
  const [amountError, setAmountError] = useState<string>();
  const suggestions = useQuery({
    queryKey: ["transactions", "suggestions", account],
    queryFn: () =>
      api.get<{ counterparty_name: string; purpose: string | null }[]>(`/accounts/${account}/suggestions`),
    enabled: Boolean(account),
  });
  const { drafts, setDrafts, save, complete, saved } = useSaveBooking(t);
  const everywhere = useAccounts().data?.accounts ?? accounts;
  const targets = everywhere.filter((a) => canEdit(a) && a.id !== account);
  const remove = useAction(() => api.del(`/transactions/${t!.id}?version=${t!.version}`), BOOKING_DATA);
  const [asking, setAsking] = useState(false);

  const opening = accounts.find((a) => a.id === account)?.opening_date;
  function submit(e: FormEvent) {
    e.preventDefault();
    const value = parseMoney(amount);
    const valid = value !== null && !value.startsWith("-") && /[1-9]/.test(value);
    setAmountError(valid ? undefined : "Bitte einen Betrag wie 12,50 angeben, ohne Vorzeichen");
    const other = targets.some((a) => a.id === target) ? target : (targets[0]?.id ?? "");
    if (!valid || (t && !complete(out ? `-${value}` : value))) return;
    const body = {
      booking_date: day,
      amount: out ? `-${value}` : value,
      counterparty_name: name,
      purpose,
      note,
      tags,
    };
    const assignment =
      kind === "transfer" ? { transfer: { account_id: other, create } } : { category_id: category || null };
    const full = t ? body : { ...body, account_id: account, ...assignment };
    save.mutate(
      { path: `/transactions/${t?.id}`, body: full, total: body.amount },
      {
        onSuccess: () => onDone(t ? "Die Buchung wurde geändert." : "Die Buchung wurde erfasst."),
      },
    );
  }
  return (
    <form onSubmit={submit} noValidate>
      <ErrorAlert error={save.error ?? remove.error} />
      <div className="segmented tx-direction" role="group" aria-label="Art der Buchung">
        <button type="button" aria-pressed={kind === "out"} onClick={() => setKind("out")}>
          Ausgabe
        </button>
        <button type="button" aria-pressed={kind === "in"} onClick={() => setKind("in")}>
          Einnahme
        </button>
        {!t && targets.length > 0 && (
          <button type="button" aria-pressed={kind === "transfer"} onClick={() => setKind("transfer")}>
            Umbuchung
          </button>
        )}
      </div>
      <div className="grid grid-2 tight">
        <Field
          label="Betrag in Euro"
          inputMode="decimal"
          autoComplete="off"
          autoFocus
          required
          value={amount}
          readOnly={drafts.length > 1}
          hint={drafts.length > 1 ? "Zum Ändern zuerst die Aufteilung aufheben und speichern" : undefined}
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
          label={kind === "transfer" ? "Von Konto" : "Konto"}
          value={account}
          onChange={setAccount}
          options={accounts.map((a) => ({ value: a.id, label: a.name }))}
        />
      )}
      {kind === "transfer" && targets.length > 0 && (
        <>
          <SelectField
            label="Auf Konto"
            value={targets.some((a) => a.id === target) ? target : targets[0]!.id}
            onChange={setTarget}
            options={targets.map((a) => ({ value: a.id, label: a.name }))}
          />
          <label className="check">
            <input type="checkbox" checked={create} onChange={(e) => setCreate(e.target.checked)} />
            <span>Gegenbuchung anlegen, falls es dort noch keine gibt</span>
          </label>
        </>
      )}
      {!t && kind !== "transfer" && (
        <CategoryField
          value={category}
          onChange={setCategory}
          empty="Automatisch nach Regeln"
          error={fieldError(save.error, "category_id")}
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
      <TagField value={tags} onChange={setTags} />
      {t && (
        <>
          <PartsEditor
            transaction={t}
            total={signed(amount, out) ?? t.amount}
            drafts={drafts}
            onChange={setDrafts}
            onCollect={onCollect}
          />
          <Receipts
            transaction={t}
            editable
            disabled={save.isPending || remove.isPending}
            onChanged={(next) => {
              saved(next);
              onReceipts(next);
            }}
          />
        </>
      )}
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
        <button
          className="btn primary"
          type="submit"
          disabled={save.isPending || Boolean(t && !complete(t.amount))}
        >
          Speichern
        </button>
      </div>
    </form>
  );
}

/** Betrag mit Vorzeichen; null, solange die Eingabe unlesbar ist. */
function signed(amount: string, out: boolean): string | null {
  const value = parseMoney(amount);
  return value && !value.startsWith("-") ? (out ? `-${value}` : value) : null;
}

function Facts({ t, account }: { t: Transaction; account?: Account }) {
  const m = t.manual_data;
  const categories = useCategories().data?.categories ?? [];
  const assigned = t.parts.map((p) =>
    [
      t.parts.length > 1 && formatMoney(p.amount),
      p.transfer && `Umbuchung mit ${p.transfer.account_name}`,
      categoryName(categories, p.category_id),
      p.note,
    ]
      .filter(Boolean)
      .join(" · "),
  );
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
    ["Gläubiger-ID", t.creditor_id],
    ["Referenz", t.end_to_end_id ?? t.bank_reference],
    ["Notiz", account && canEdit(account) ? null : t.note],
    ["Schlagwörter", account && canEdit(account) ? null : t.tags.join(", ")],
    ["Zuordnung", account && canEdit(account) ? null : assigned.filter(Boolean).join("; ")],
    [
      "Von Hand erfasst",
      m && [formatDate(m.booking_date), m.counterparty_name, m.purpose].filter(Boolean).join(" · "),
    ],
    ["In der Vorschau berichtigt", t.corrected && <CorrectedValues values={t.corrected} />],
    ["Status", t.pending && "Vorgemerkt: noch nicht gebucht, zählt nicht zum Kontostand"],
    ["Quelle", t.source === "bank" && "Bankabruf"],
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
  onReceipts,
  onCollect,
}: {
  transaction: Transaction;
  onClose: () => void;
  onDone: (message: string) => void;
  onReceipts: (t: Transaction) => void;
  onCollect?: () => void;
}) {
  const [name, setName] = useState(t.display_name ?? "");
  const [note, setNote] = useState(t.note ?? "");
  const [tags, setTags] = useState(t.tags);
  const { drafts, setDrafts, save, complete, saved } = useSaveBooking(t);
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate(
          { path: `/transactions/${t.id}/own`, body: { display_name: name, note, tags }, total: t.amount },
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
      <TagField value={tags} onChange={setTags} />
      <PartsEditor
        transaction={t}
        total={t.amount}
        drafts={drafts}
        onChange={setDrafts}
        onCollect={onCollect}
      />
      <Receipts
        transaction={t}
        editable
        disabled={save.isPending}
        onChanged={(next) => {
          saved(next);
          onReceipts(next);
        }}
      />
      <div className="row end">
        <button type="button" className="btn" onClick={onClose}>
          Abbrechen
        </button>
        <button className="btn primary" type="submit" disabled={save.isPending || !complete(t.amount)}>
          Speichern
        </button>
      </div>
    </form>
  );
}
