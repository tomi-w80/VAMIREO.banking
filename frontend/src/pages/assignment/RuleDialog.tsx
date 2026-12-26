import { useState, type FormEvent } from "react";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { Account, Direction, Rule, RuleData, RulePreview } from "../../api/types";
import { CategoryField } from "../../components/CategorySelect";
import { formatDate } from "../../components/format";
import { moneyInput, parseMoney } from "../../components/money";
import { Alert, Dialog, ErrorAlert, Field, SelectField, fieldError } from "../../components/ui";
import { Money } from "../accounts/common";
import { canEdit, titleOf } from "../transactions/TransactionList";

const bookings = (n: number) => (n === 1 ? "1 Buchung" : `${n} Buchungen`);

/** Regel anlegen oder ändern, mit Test an vorhandenen Buchungen vor dem Speichern (B-C-05). */
export function RuleDialog({
  rule,
  data,
  accounts,
  onClose,
  onSaved,
}: {
  rule?: Rule;
  data: RuleData;
  accounts: Account[];
  onClose: () => void;
  onSaved: (r: Rule) => void;
}) {
  const [f, setF] = useState(data);
  const [min, setMin] = useState(data.amount_min ? moneyInput(data.amount_min) : "");
  const [max, setMax] = useState(data.amount_max ? moneyInput(data.amount_max) : "");
  const [amountError, setAmountError] = useState<string>();
  const save = useAction(
    (v: object) => (rule ? api.put<Rule>(`/rules/${rule.id}`, v) : api.post<Rule>("/rules", v)),
    [["rules"]],
  );
  const test = useAction((v: object) => api.post<RulePreview>("/rules/preview", v), []);
  const set = (v: Partial<RuleData>) => {
    setF({ ...f, ...v });
    test.reset();
  };
  const text = (k: keyof RuleData) => ({
    value: (f[k] as string | null) ?? "",
    error: err(k),
    onChange: (e: React.ChangeEvent<HTMLInputElement>) => set({ [k]: e.target.value || null }),
  });
  const err = (k: string) => fieldError(save.error, k) ?? fieldError(test.error, `rule.${k}`);
  const general = fieldError(save.error, "_") ?? fieldError(test.error, "rule");

  /** Vollständige Regel oder null bei unlesbaren Beträgen. */
  function read(): RuleData | null {
    const amounts = [min, max].map((v) => (v.trim() ? parseMoney(v) : undefined));
    const bad = amounts.some((v) => v === null || v?.startsWith("-"));
    setAmountError(bad ? "Bitte Beträge wie 12,50 ohne Vorzeichen angeben" : undefined);
    return bad ? null : { ...f, amount_min: amounts[0] ?? null, amount_max: amounts[1] ?? null };
  }
  function submit(e: FormEvent) {
    e.preventDefault();
    test.reset();
    const body = read();
    if (body) save.mutate(rule ? { ...body, version: rule.version } : body, { onSuccess: onSaved });
  }
  const more = Boolean(
    data.iban || data.creditor_id || data.amount_min || data.amount_max || data.account_id,
  );
  const p = test.data;
  const targets = accounts.filter(
    (a) => (canEdit(a) || a.id === data.transfer_account_id) && a.id !== f.account_id,
  );
  return (
    <Dialog open title={rule ? "Regel ändern" : "Regel anlegen"} onClose={onClose}>
      <form onSubmit={submit} noValidate>
        {general ? <Alert kind="error">{general}.</Alert> : <ErrorAlert error={save.error ?? test.error} />}
        <Field
          label="Bezeichnung"
          required
          maxLength={100}
          {...text("name")}
          value={f.name}
          onChange={(e) => set({ name: e.target.value })}
        />
        <fieldset>
          <legend>Wenn alles zutrifft</legend>
          <Field
            label="Gegenseite enthält"
            maxLength={300}
            hint="Mehrere Möglichkeiten mit Semikolon trennen, zum Beispiel: Markt; Bäckerei"
            {...text("counterparty")}
          />
          <Field
            label="Text enthält"
            maxLength={300}
            hint="Sucht in Verwendungszweck und Buchungstext"
            {...text("text")}
          />
          <SelectField
            label="Art der Buchung"
            value={f.direction ?? ""}
            onChange={(v) => set({ direction: (v || null) as Direction | null })}
            options={[
              { value: "", label: "Ausgaben und Einnahmen" },
              { value: "out", label: "Nur Ausgaben" },
              { value: "in", label: "Nur Einnahmen" },
            ]}
          />
          <details open={more || Boolean(err("iban") ?? err("creditor_id") ?? amountError) || undefined}>
            <summary>Weitere Bedingungen</summary>
            <SelectField
              label="Nur auf Konto"
              value={f.account_id ?? ""}
              onChange={(v) => set({ account_id: v || null })}
              options={[
                { value: "", label: "Alle Konten" },
                ...accounts
                  .filter((a) => canEdit(a) || a.id === data.account_id)
                  .map((a) => ({ value: a.id, label: a.name })),
              ]}
            />
            <div className="grid grid-2 tight">
              <Field
                label="Betrag ab"
                inputMode="decimal"
                value={min}
                error={amountError ?? err("amount_min")}
                onChange={(e) => {
                  setMin(e.target.value);
                  test.reset();
                }}
              />
              <Field
                label="Betrag bis"
                inputMode="decimal"
                value={max}
                error={err("amount_max")}
                onChange={(e) => {
                  setMax(e.target.value);
                  test.reset();
                }}
              />
            </div>
            <Field label="IBAN der Gegenseite" maxLength={50} {...text("iban")} />
            <Field
              label="Gläubiger-ID"
              maxLength={50}
              hint="Steht bei Lastschriften in der Buchung"
              {...text("creditor_id")}
            />
          </details>
        </fieldset>
        <fieldset>
          <legend>Dann</legend>
          <CategoryField
            label="Kategorie zuordnen"
            value={f.category_id ?? ""}
            error={err("category_id")}
            onChange={(v) => set({ category_id: v || null })}
          />
          {targets.length > 0 && (
            <SelectField
              label="Als Umbuchung führen mit"
              value={f.transfer_account_id ?? ""}
              onChange={(v) =>
                set({
                  transfer_account_id: v || null,
                  transfer_create: accounts.find((a) => a.id === v)?.type === "bargeld",
                })
              }
              options={[
                { value: "", label: "Keine Umbuchung" },
                ...targets.map((a) => ({ value: a.id, label: a.name })),
              ]}
            />
          )}
          {f.transfer_account_id && (
            <label className="check">
              <input
                type="checkbox"
                checked={f.transfer_create}
                onChange={(e) => set({ transfer_create: e.target.checked })}
              />
              <span>Gegenbuchung anlegen. Sinnvoll für Konten ohne Auszug, etwa Bargeld</span>
            </label>
          )}
          <Field label="Eigenen Namen anzeigen" maxLength={140} {...text("display_name")} />
        </fieldset>
        <label className="check">
          <input
            type="checkbox"
            checked={f.is_active}
            onChange={(e) => set({ is_active: e.target.checked })}
          />
          <span>Regel ist eingeschaltet</span>
        </label>
        <div aria-live="polite">
          {p && (
            <Alert>
              <strong>
                Trifft auf {bookings(p.matching)} zu, {p.changing} davon würden sich ändern.
              </strong>
              {p.manual > 0 && <div>{bookings(p.manual)}: von Hand zugeordnet, bleibt unverändert.</div>}
              {p.earlier > 0 && <div>{bookings(p.earlier)}: Eine frühere Regel entscheidet.</div>}
              {p.samples.length > 0 && (
                <ul className="plain small rule-samples">
                  {p.samples.map((t) => (
                    <li key={t.id}>
                      {formatDate(t.booking_date)} · {titleOf(t)} · <Money value={t.amount} />
                    </li>
                  ))}
                </ul>
              )}
            </Alert>
          )}
        </div>
        <div className="row end">
          <button
            type="button"
            className="btn"
            disabled={test.isPending}
            onClick={() => {
              save.reset();
              const body = read();
              if (body)
                test.mutate({ rule: { ...body, name: body.name || "Test" }, rule_id: rule?.id ?? null });
            }}
          >
            Testen
          </button>
          <button type="button" className="btn" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" disabled={save.isPending}>
            Speichern
          </button>
        </div>
      </form>
    </Dialog>
  );
}
