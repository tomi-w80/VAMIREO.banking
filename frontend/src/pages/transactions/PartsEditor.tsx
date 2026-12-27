import { Link } from "react-router-dom";
import { useAccounts } from "../../api/hooks";
import type { Transaction, TransactionPart } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { CategoryField } from "../../components/CategorySelect";
import { formatMoney, isNegative, moneyInput } from "../../components/money";
import { Field, SelectField } from "../../components/ui";
import { canEdit } from "./TransactionList";
import { newDraft, openRest, type PartDraft } from "./parts";

function origin(part: TransactionPart | undefined, draft: PartDraft): string | undefined {
  if (!part?.category_source || part.category_id !== draft.category) return undefined;
  if (part.category_source === "manual") return "Von Hand zugeordnet";
  return part.rule?.name ? `Zugeordnet durch die Regel „${part.rule.name}“` : "Zugeordnet durch eine Regel";
}

function transferHint(part: TransactionPart | undefined, draft: PartDraft): string | undefined {
  const t = part?.transfer;
  if (t && draft.transfer === t.account_id)
    return t.status === "linked"
      ? t.counter_created
        ? "Die Gegenbuchung hat die Anwendung angelegt. Ohne Umbuchung wird sie wieder gelöscht."
        : "Mit der Gegenbuchung verknüpft."
      : "Die Gegenbuchung wird noch erwartet.";
  if (draft.transfer) return "Eine passende vorhandene Buchung wird automatisch verknüpft.";
  return undefined;
}

/** Kategorie, Umbuchung und Aufteilung einer Buchung (B-C-01, B-C-04, B-U-02, B-U-08). */
export function PartsEditor({
  transaction: t,
  total,
  drafts,
  onChange,
  onCollect,
}: {
  transaction: Transaction;
  total: string;
  drafts: PartDraft[];
  onChange: (d: PartDraft[]) => void;
  /** Mit mehreren Gegenbuchungen verknüpfen; fehlt, wenn die Buchung sich dafür nicht eignet. */
  onCollect?: () => void;
}) {
  const { can } = useAuth();
  const accounts = useAccounts().data?.accounts ?? [];
  const split = drafts.length > 1;
  const rest = openRest(total, drafts);
  const set = (key: string, v: Partial<PartDraft>) =>
    onChange(drafts.map((d) => (d.key === key ? { ...d, ...v } : d)));

  const targets = (current: TransactionPart | undefined) => {
    const found = accounts
      .filter((a) => a.id !== t.account_id && canEdit(a))
      .map((a) => ({ value: a.id, label: a.name }));
    const own = current?.transfer;
    if (own && !found.some((o) => o.value === own.account_id))
      found.push({ value: own.account_id, label: own.account_name });
    return found;
  };

  return (
    <fieldset className="parts">
      <legend>Zuordnung</legend>
      {drafts.map((d, i) => {
        const part = t.parts.find((p) => p.id === d.id);
        const options = targets(part);
        const no = split ? ` ${i + 1}` : "";
        const fields = (
          <>
            {split && (
              <Field
                label={`Betrag${no}`}
                inputMode="decimal"
                autoComplete="off"
                value={d.amount}
                onChange={(e) => set(d.key, { amount: e.target.value })}
              />
            )}
            <CategoryField
              label={`Kategorie${no}`}
              value={d.category}
              hint={origin(part, d)}
              onChange={(category) => set(d.key, { category })}
            />
            {options.length > 0 && (
              <SelectField
                label={`Umbuchung mit${no}`}
                value={d.transfer}
                hint={transferHint(part, d)}
                onChange={(transfer) =>
                  set(d.key, {
                    transfer,
                    create: accounts.find((a) => a.id === transfer)?.type === "bargeld",
                  })
                }
                options={[{ value: "", label: "Keine Umbuchung" }, ...options]}
              />
            )}
            {(split || part?.note || d.note) && (
              <Field
                label={split ? `Notiz${no}` : "Notiz zur Zuordnung"}
                maxLength={500}
                value={d.note}
                onChange={(e) => set(d.key, { note: e.target.value })}
              />
            )}
          </>
        );
        return (
          <div key={d.key} className={split ? "part" : undefined}>
            <div className="grid grid-2 tight">{fields}</div>
            {d.transfer && d.transfer !== part?.transfer?.account_id && (
              <label className="check">
                <input
                  type="checkbox"
                  checked={d.create}
                  onChange={(e) => set(d.key, { create: e.target.checked })}
                />
                <span>Gegenbuchung anlegen, falls es dort noch keine gibt</span>
              </label>
            )}
            {split && (
              <button
                type="button"
                className="btn small"
                aria-label={`Teilbetrag ${i + 1} entfernen`}
                onClick={() => {
                  const left = drafts.filter((x) => x.key !== d.key);
                  onChange(left);
                }}
              >
                Entfernen
              </button>
            )}
          </div>
        );
      })}
      {split && (
        <p role="status" className={rest === "0.00" ? "muted" : "part-rest"}>
          {rest === null
            ? "Bitte Beträge wie 12,50 angeben."
            : rest === "0.00"
              ? "Der Betrag ist vollständig verteilt."
              : isNegative(rest)
                ? `${formatMoney(rest.slice(1))} zu viel verteilt.`
                : `Noch zu verteilen: ${formatMoney(rest)}`}
        </p>
      )}
      <div className="row">
        <button
          type="button"
          className="btn small"
          disabled={drafts.length >= 50}
          onClick={() => {
            const open = split && rest && rest !== "0.00" ? moneyInput(rest) : "";
            onChange([...drafts, newDraft(open)]);
          }}
        >
          {split ? "Weiterer Teilbetrag" : "Buchung aufteilen"}
        </button>
        {onCollect && !split && accounts.some((a) => a.id !== t.account_id && canEdit(a)) && (
          <button type="button" className="btn small" onClick={onCollect}>
            Mehrere Gegenbuchungen
          </button>
        )}
        {can("rules.manage") && <Link to={`/regeln?aus=${t.id}`}>Regel daraus erstellen</Link>}
      </div>
    </fieldset>
  );
}
