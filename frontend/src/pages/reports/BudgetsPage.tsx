import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../../api/client";
import { useAction, useCategories, useReport } from "../../api/hooks";
import type { Budget, BudgetList } from "../../api/types";
import { CategoryField, CategoryIcon } from "../../components/CategorySelect";
import { categoryName } from "../../components/categories";
import { today } from "../../components/format";
import { formatMoney, moneyInput, parseMoney } from "../../components/money";
import { Alert, Dialog, ErrorAlert, Field, fieldError } from "../../components/ui";
import { Money } from "../accounts/common";
import { ExportLinks, Included, ReportBody } from "./common";
import { addMonths, monthName } from "./period";

/** Budgets je Kategorie und Monat mit Stand (B-A-06). */
export function BudgetsPage() {
  const [params, setParams] = useSearchParams();
  const wanted = params.get("monat") ?? "";
  const month = /^\d{4}-(0[1-9]|1[0-2])$/.test(wanted) ? `${wanted}-01` : `${today().slice(0, 7)}-01`;
  const [edit, setEdit] = useState<Budget | "new" | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const q = useReport<BudgetList>(`/budgets?month=${month}`);
  const go = (n: number) => {
    setMessage(null);
    setParams({ monat: addMonths(month, n).slice(0, 7) }, { replace: true });
  };
  return (
    <>
      <div className="page-head">
        <h1>Budgets</h1>
        <div className="row">
          {q.data?.can_edit && (
            <button className="btn primary" onClick={() => setEdit("new")}>
              Budget anlegen
            </button>
          )}
          <ExportLinks path="/budgets/export" query={`month=${month}`} />
        </div>
      </div>
      <nav className="row month-nav" aria-label="Monat">
        <button className="btn" onClick={() => go(-1)}>
          Vorheriger Monat
        </button>
        <strong aria-live="polite">{monthName(month)}</strong>
        <button className="btn" onClick={() => go(1)}>
          Nächster Monat
        </button>
      </nav>
      <div aria-live="polite">{message && <Alert kind="ok">{message}</Alert>}</div>
      <ReportBody q={q}>{(r) => <Result r={r} onEdit={setEdit} />}</ReportBody>
      {edit && q.data && (
        <BudgetDialog
          key={edit === "new" ? "new" : edit.category_id}
          budget={edit === "new" ? undefined : edit}
          taken={q.data.items}
          month={month}
          onClose={() => setEdit(null)}
          onSaved={(text) => {
            setMessage(text);
            setEdit(null);
          }}
        />
      )}
    </>
  );
}

function Result({ r, onEdit }: { r: BudgetList; onEdit: (b: Budget) => void }) {
  const all = useCategories().data?.categories ?? [];
  return (
    <section className="card" aria-labelledby="stand">
      <h2 id="stand">Stand {monthName(r.month)}</h2>
      <p className="muted">
        {r.household
          ? "Diese Budgets gelten für den Haushalt. Alle Personen, die alle Konten verwalten, sehen sie."
          : "Diese Budgets sehen nur Sie."}
      </p>
      {r.items.length === 0 ? (
        <p>Für diesen Monat gibt es kein Budget.</p>
      ) : (
        <>
          <p>
            Ausgegeben <strong>{formatMoney(r.total_spent)}</strong> von{" "}
            <strong>{formatMoney(r.total)}</strong>
          </p>
          <ul className="plain budget-list">
            {r.items.map((b) => {
              const name = categoryName(all, b.category_id) ?? "Kategorie";
              const percent = (Number(b.spent) / Number(b.amount)) * 100;
              return (
                <li key={b.category_id}>
                  <div className="row space-between">
                    <span>
                      <CategoryIcon category={all.find((c) => c.id === b.category_id)} />{" "}
                      <strong>{name}</strong> {b.exceeded && <span className="badge err">Überschritten</span>}
                    </span>
                    {r.can_edit && (
                      <button
                        className="btn small"
                        onClick={() => onEdit(b)}
                        aria-label={`Budget ${name} ändern`}
                      >
                        Ändern
                      </button>
                    )}
                  </div>
                  <div
                    className={`meter${b.exceeded ? " over" : ""}`}
                    role="meter"
                    aria-label={name}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-valuenow={Math.min(100, Math.round(percent))}
                    aria-valuetext={`${formatMoney(b.spent)} von ${formatMoney(b.amount)}`}
                  >
                    <span style={{ width: `${Math.min(100, percent)}%` }} />
                  </div>
                  <div className="row space-between small">
                    <span>
                      {formatMoney(b.spent)} von {formatMoney(b.amount)}
                    </span>
                    <span>
                      {b.exceeded ? "Darüber " : "Übrig "}
                      <Money value={b.exceeded ? b.remaining.replace("-", "") : b.remaining} />
                    </span>
                  </div>
                </li>
              );
            })}
          </ul>
        </>
      )}
      <Included accounts={r.accounts} />
      <p className="small muted">
        Erstattungen in einer Kategorie werden abgezogen. Ein Budget für eine Hauptkategorie umfasst ihre
        Unterkategorien.
      </p>
    </section>
  );
}

function BudgetDialog({
  budget,
  taken,
  month,
  onClose,
  onSaved,
}: {
  budget?: Budget;
  taken: Budget[];
  month: string;
  onClose: () => void;
  onSaved: (message: string) => void;
}) {
  const all = useCategories().data?.categories ?? [];
  const [category, setCategory] = useState(budget?.category_id ?? "");
  const [text, setText] = useState(budget ? moneyInput(budget.amount) : "");
  const [error, setError] = useState<string>();
  const save = useAction(
    (amount: string | null) =>
      api.put("/budgets", { category_id: category, month, amount, expected: budget?.amount ?? null }),
    [["reports"], ["notifications"]],
  );
  const name = categoryName(all, category);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const amount = parseMoney(text);
    if (!amount || amount.startsWith("-") || !/[1-9]/.test(amount))
      return setError("Betrag über 0, zum Beispiel 250,00");
    setError(undefined);
    save.mutate(amount, { onSuccess: () => onSaved(`Budget für „${name}“ gespeichert.`) });
  };
  return (
    <Dialog open title={budget ? `Budget ${name ?? ""} ändern` : "Budget anlegen"} onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        {!budget && (
          <CategoryField
            value={category}
            onChange={setCategory}
            empty="Bitte wählen"
            only={(c) => c.direction !== "in" && !taken.some((b) => b.category_id === c.id)}
          />
        )}
        <Field
          label="Betrag je Monat in Euro"
          inputMode="decimal"
          autoComplete="off"
          value={text}
          error={error ?? fieldError(save.error, "amount")}
          hint={`Gilt ab ${monthName(month)} bis zur nächsten Änderung. Frühere Monate bleiben unverändert.`}
          onChange={(e) => setText(e.target.value)}
        />
        <div className="row end">
          {budget && (
            <button
              type="button"
              className="btn danger"
              disabled={save.isPending}
              onClick={() =>
                save.mutate(null, {
                  onSuccess: () => onSaved(`Das Budget für „${name}“ endet vor ${monthName(month)}.`),
                })
              }
            >
              Ab {monthName(month)} beenden
            </button>
          )}
          <button type="button" className="btn" onClick={onClose}>
            Abbrechen
          </button>
          <button type="submit" className="btn primary" disabled={!category || save.isPending}>
            Speichern
          </button>
        </div>
      </form>
    </Dialog>
  );
}
