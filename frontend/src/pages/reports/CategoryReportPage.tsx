import type { CategoryReport, CategorySum } from "../../api/types";
import { useCategories, useReport } from "../../api/hooks";
import { CategoryIcon } from "../../components/CategorySelect";
import { formatMoney } from "../../components/money";
import { SelectField } from "../../components/ui";
import { Money } from "../accounts/common";
import {
  ExportLinks,
  Included,
  MoneyLink,
  ReportBody,
  ReportFilter,
  periodText,
  useReportFilter,
} from "./common";
import { change, listLink } from "./period";

/** Summen je Haupt- und Unterkategorie, aufklappbar bis zur einzelnen Buchung (B-A-02). */
export function CategoryReportPage() {
  const f = useReportFilter("monat");
  const direction = f.params.get("art") === "in" ? "in" : "out";
  f.query.set("direction", direction);
  const q = useReport<CategoryReport>(`/reports/categories?${f.query}`);
  return (
    <>
      <div className="page-head">
        <h1>Kategorien im Vergleich</h1>
        <ExportLinks path="/reports/categories/export" query={f.query} />
      </div>
      <ReportFilter f={f}>
        <SelectField
          label="Art"
          value={direction}
          onChange={(v) => f.set({ art: v })}
          options={[
            { value: "out", label: "Ausgaben" },
            { value: "in", label: "Einnahmen" },
          ]}
        />
      </ReportFilter>
      <ReportBody q={q}>{(r) => <Result r={r} />}</ReportBody>
    </>
  );
}

function Result({ r }: { r: CategoryReport }) {
  const all = useCategories().data?.categories ?? [];
  const max = Math.max(...r.rows.map((x) => Math.abs(Number(x.amount))), 0);
  const total = Math.abs(Number(r.total));
  const word = r.direction === "out" ? "Ausgaben" : "Einnahmen";

  /** Bei einer Kategorie sind Beträge der Gegenrichtung Erstattungen, ohne Kategorie nur Ein- oder Ausgänge. */
  const oppositeName = (key: string) => {
    if (key === "none" || key === "transfer") return r.direction === "out" ? "Eingänge" : "Ausgänge";
    return r.direction === "out" ? "Erstattungen" : "Rückzahlungen";
  };
  const line = (row: CategorySum) => {
    const value = Math.abs(Number(row.amount));
    const share = total
      ? `${((value / total) * 100).toLocaleString("de-DE", { maximumFractionDigits: 1 })} %`
      : "";
    const link = listLink({
      accounts: r.accounts,
      from: r.date_from,
      to: r.date_to,
      direction: r.direction,
      category: row.key,
      exact: row.exact,
    });
    const trend = change(row.amount, row.previous);
    const opposite = Number(row.opposite) !== 0;
    return (
      <div className="cat-line">
        <span>
          <CategoryIcon category={all.find((c) => c.id === row.key)} /> {row.name}
          {(trend || opposite) && (
            <span className="small muted">
              <br />
              {trend && `${trend} zum Vorzeitraum`}
              {trend && opposite && " · "}
              {opposite && `${oppositeName(row.key)} ${formatMoney(row.opposite)}`}
            </span>
          )}
        </span>
        <span className="bar-track" aria-hidden="true">
          {value > 0 && <span className="bar" style={{ width: `${(value / max) * 100}%` }} />}
        </span>
        <span className="num">
          <MoneyLink
            value={row.amount}
            to={link}
            label={`${row.name}: ${formatMoney(row.amount)}, Umsätze anzeigen`}
          />
        </span>
        <span className="num muted share">{share}</span>
      </div>
    );
  };
  return (
    <section className="card" aria-labelledby="summe">
      <h2 id="summe">
        {word} {periodText(r)}
      </h2>
      <p>
        Summe <Money value={r.total} />
        {change(r.total, r.previous_total) && ` · ${change(r.total, r.previous_total)} zum Vorzeitraum`}
      </p>
      <Included accounts={r.accounts} />
      <p className="small muted">
        Vorzeitraum: {periodText({ date_from: r.compare_from, date_to: r.compare_to })}. Umbuchungen zwischen
        diesen Konten und vorgemerkte Umsätze zählen nicht mit.
      </p>
      {r.rows.length === 0 ? (
        <p>Keine {word} in diesem Zeitraum.</p>
      ) : (
        <ul className="plain cat-report">
          {r.rows.map((row) => (
            <li key={row.key}>
              {line(row)}
              {row.children.length > 0 && (
                <details>
                  <summary>
                    Unterkategorien<span className="sr-only"> von {row.name}</span>
                  </summary>
                  <ul className="plain">
                    {row.children.map((c) => (
                      <li key={c.key}>{line(c)}</li>
                    ))}
                  </ul>
                </details>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
