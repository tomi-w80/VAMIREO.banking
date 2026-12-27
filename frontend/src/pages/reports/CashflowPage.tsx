import { useReport } from "../../api/hooks";
import type { Cashflow, Flow } from "../../api/types";
import { formatMoney } from "../../components/money";
import { Alert, SelectField } from "../../components/ui";
import { Money } from "../accounts/common";
import { ColumnChart } from "./charts";
import {
  ExportLinks,
  Included,
  MoneyLink,
  ReportBody,
  ReportFilter,
  periodText,
  useReportFilter,
} from "./common";
import { change, listLink, monthName, monthShort } from "./period";
import { Link } from "react-router-dom";

/** Einnahmen und Ausgaben je Monat oder Jahr mit Vergleich zum Vorzeitraum (B-A-01). */
export function CashflowPage() {
  const f = useReportFilter("jahr");
  const unit = f.params.get("einheit") ?? "";
  if (unit === "month" || unit === "year") f.query.set("unit", unit);
  const q = useReport<Cashflow>(`/reports/cashflow?${f.query}`);
  return (
    <>
      <div className="page-head">
        <h1>Einnahmen und Ausgaben</h1>
        <ExportLinks path="/reports/cashflow/export" query={f.query} />
      </div>
      <ReportFilter f={f}>
        <SelectField
          label="Darstellung"
          value={unit}
          onChange={(v) => f.set({ einheit: v })}
          options={[
            { value: "", label: "Automatisch" },
            { value: "month", label: "Je Monat" },
            { value: "year", label: "Je Jahr" },
          ]}
        />
      </ReportFilter>
      <ReportBody q={q}>{(r) => <Result r={r} />}</ReportBody>
    </>
  );
}

function Result({ r }: { r: Cashflow }) {
  const link = (p: Flow, direction: "in" | "out") =>
    listLink({ accounts: r.accounts, from: p.date_from, to: p.date_to, direction });
  const name = (p: Flow) => (r.unit === "year" ? p.date_from.slice(0, 4) : monthName(p.date_from));
  const { current, previous, incomplete } = r.comparison;
  const missing = r.accounts.filter((a) => incomplete.includes(a.id)).map((a) => a.name);
  if (r.accounts.length === 0) return <Included accounts={r.accounts} />;
  return (
    <>
      <section className="card" aria-labelledby="summe">
        <h2 id="summe">{periodText(r)}</h2>
        <div className="stat-grid">
          <div className="stat">
            <span className="stat-label">Einnahmen</span>
            <span className="stat-value">
              <MoneyLink
                value={r.total.income}
                to={link(r.total, "in")}
                label={`Einnahmen: ${formatMoney(r.total.income)}, Umsätze anzeigen`}
              />
            </span>
          </div>
          <div className="stat">
            <span className="stat-label">Ausgaben</span>
            <span className="stat-value">
              <MoneyLink
                value={r.total.expense}
                to={link(r.total, "out")}
                label={`Ausgaben: ${formatMoney(r.total.expense)}, Umsätze anzeigen`}
              />
            </span>
          </div>
          <div className="stat">
            <span className="stat-label">Differenz</span>
            <span className="stat-value">
              <Money value={r.total.balance} />
            </span>
          </div>
        </div>
        <Included accounts={r.accounts} />
        <p className="small muted">
          Umbuchungen zwischen diesen Konten und vorgemerkte Umsätze zählen nicht mit.
          {r.unassigned > 0 && (
            <>
              {" "}
              <Link
                to={listLink({ accounts: r.accounts, from: r.date_from, to: r.date_to, category: "none" })}
              >
                {r.unassigned === 1 ? "1 Buchung" : `${r.unassigned} Buchungen`} ohne Kategorie
              </Link>
            </>
          )}
        </p>
      </section>
      <section className="card" aria-labelledby="verlauf">
        <h2 id="verlauf">{r.unit === "year" ? "Je Jahr" : "Je Monat"}</h2>
        <ColumnChart
          label="Einnahmen und Ausgaben"
          labels={r.periods.map((p) =>
            r.unit === "year" ? p.date_from.slice(0, 4) : monthShort(p.date_from),
          )}
          series={[
            { name: "Einnahmen", values: r.periods.map((p) => Number(p.income)) },
            { name: "Ausgaben", values: r.periods.map((p) => -Number(p.expense)) },
          ]}
          tip={(i) => {
            const p = r.periods[i]!;
            return (
              <>
                <strong>{name(p)}</strong>
                <br />
                Einnahmen {formatMoney(p.income)}
                <br />
                Ausgaben {formatMoney(p.expense)}
              </>
            );
          }}
        />
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Beträge als Tabelle">
          <table>
            <thead>
              <tr>
                <th scope="col">{r.unit === "year" ? "Jahr" : "Monat"}</th>
                <th scope="col" className="num">
                  Einnahmen
                </th>
                <th scope="col" className="num">
                  Ausgaben
                </th>
                <th scope="col" className="num">
                  Differenz
                </th>
              </tr>
            </thead>
            <tbody>
              {r.periods.map((p) => (
                <tr key={p.date_from}>
                  <th scope="row">{name(p)}</th>
                  <td className="num">
                    <MoneyLink
                      value={p.income}
                      to={link(p, "in")}
                      label={`Einnahmen ${name(p)}: ${formatMoney(p.income)}`}
                    />
                  </td>
                  <td className="num">
                    <MoneyLink
                      value={p.expense}
                      to={link(p, "out")}
                      label={`Ausgaben ${name(p)}: ${formatMoney(p.expense)}`}
                    />
                  </td>
                  <td className="num">
                    <Money value={p.balance} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="card" aria-labelledby="vergleich">
        <h2 id="vergleich">Vergleich zum Vorzeitraum</h2>
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Vergleich als Tabelle">
          <table>
            <thead>
              <tr>
                <th scope="col">Zeitraum</th>
                <th scope="col" className="num">
                  Einnahmen
                </th>
                <th scope="col" className="num">
                  Ausgaben
                </th>
              </tr>
            </thead>
            <tbody>
              {[current, previous].map((p) => (
                <tr key={p.date_from}>
                  <th scope="row">{periodText(p)}</th>
                  <td className="num">
                    <Money value={p.income} />
                  </td>
                  <td className="num">
                    <Money value={p.expense} />
                  </td>
                </tr>
              ))}
              <tr>
                <th scope="row">Veränderung</th>
                <td className="num">{change(current.income, previous.income) || "–"}</td>
                <td className="num">{change(current.expense, previous.expense) || "–"}</td>
              </tr>
            </tbody>
          </table>
        </div>
        {missing.length > 0 && (
          <Alert>
            Im Vorzeitraum fehlen Daten, weil sie erst später beginnen: {missing.join(", ")}. Der Vergleich
            ist deshalb unvollständig.
          </Alert>
        )}
      </section>
    </>
  );
}
