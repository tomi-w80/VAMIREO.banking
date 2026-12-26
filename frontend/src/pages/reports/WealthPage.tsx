import type { Wealth } from "../../api/types";
import { useReport } from "../../api/hooks";
import { formatDate } from "../../components/format";
import { formatMoney } from "../../components/money";
import { Alert } from "../../components/ui";
import { Money } from "../accounts/common";
import { LineChart } from "./charts";
import { ExportLinks, Included, ReportBody, ReportFilter, periodText, useReportFilter } from "./common";

const shortDay = (day: string) => `${day.slice(8, 10)}.${day.slice(5, 7)}.`;
const num = (v: string | null) => (v === null ? null : Number(v));

/** Verlauf von Kontoständen und Gesamtsaldo; ungesicherte Zeiträume sind gekennzeichnet (B-A-03). */
export function WealthPage() {
  const f = useReportFilter("12monate");
  const q = useReport<Wealth>(`/reports/wealth?${f.query}`);
  return (
    <>
      <div className="page-head">
        <h1>Vermögensverlauf</h1>
        <ExportLinks path="/reports/wealth/export" query={f.query} />
      </div>
      <ReportFilter f={f} />
      <ReportBody q={q}>{(r) => <Result r={r} />}</ReportBody>
    </>
  );
}

function Result({ r }: { r: Wealth }) {
  // Der erste Punkt ist der Beginn des Zeitraums; sein Monat steht schon beim Monatsende
  const month = (day: string) => `${day.slice(5, 7)}/${day.slice(2, 4)}`;
  const labels = r.points.map((p, i) => {
    if (r.unit === "day") return shortDay(p.day);
    const next = r.points[i + 1];
    return next && month(next.day) === month(p.day) ? "" : month(p.day);
  });
  const last = r.points.at(-1);
  const name = (id: string) => r.accounts.find((a) => a.id === id)?.name ?? "";
  const uncertain = r.points.some((p) => p.uncertain.length > 0);
  if (r.accounts.length === 0) return <Included accounts={r.accounts} />;
  if (!last) return <p>In diesem Zeitraum gibt es noch keine Daten.</p>;
  return (
    <>
      <section className="card" aria-labelledby="gesamt">
        <h2 id="gesamt">Gesamtsaldo {periodText(r)}</h2>
        {last.total !== null && (
          <p>
            <strong>
              <Money value={last.total} />
            </strong>{" "}
            am {formatDate(last.day)}
          </p>
        )}
        <LineChart
          label="Gesamtsaldo"
          labels={labels}
          values={r.points.map((p) => num(p.total))}
          uncertain={r.points.map((p) => p.uncertain.length > 0)}
          tip={(i) => {
            const p = r.points[i]!;
            return (
              <>
                <strong>{formatDate(p.day)}</strong>
                <br />
                {p.total === null ? "Keine Daten" : formatMoney(p.total)}
                {p.uncertain.length > 0 && (
                  <>
                    <br />
                    Nicht gesichert: {p.uncertain.map(name).join(", ")}
                  </>
                )}
              </>
            );
          }}
        />
        {uncertain && (
          <Alert>
            <span className="chart-key dashed" />
            Gestrichelt: Für mindestens ein Konto fehlen in diesem Abschnitt gesicherte Daten, etwa weil ein
            Auszug noch nicht importiert ist. Welche Konten es sind, steht in der Tabelle.
          </Alert>
        )}
        <Included accounts={r.accounts} />
        <details>
          <summary>Werte als Tabelle</summary>
          <div className="table-wrap" tabIndex={0} role="region" aria-label="Gesamtsaldo als Tabelle">
            <table>
              <thead>
                <tr>
                  <th scope="col">Tag</th>
                  <th scope="col" className="num">
                    Gesamtsaldo
                  </th>
                  <th scope="col">Nicht gesichert</th>
                </tr>
              </thead>
              <tbody>
                {r.points.map((p) => (
                  <tr key={p.day}>
                    <th scope="row">{formatDate(p.day)}</th>
                    <td className="num">{p.total === null ? "–" : <Money value={p.total} />}</td>
                    <td>{p.uncertain.map(name).join(", ") || "–"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      </section>
      <section className="card" aria-labelledby="einzeln">
        <h2 id="einzeln">Je Konto</h2>
        <ul className="plain series-grid">
          {r.series.map((s) => {
            const end = s.values.at(-1);
            return (
              <li key={s.account_id}>
                <h3 className="h4">{name(s.account_id)}</h3>
                {end != null ? <Money value={end} /> : <span className="muted">Keine Daten</span>}
                <LineChart
                  label={name(s.account_id)}
                  height={150}
                  labels={labels}
                  values={s.values.map(num)}
                  uncertain={r.points.map((p) => p.uncertain.includes(s.account_id))}
                  tip={(i) => {
                    const v = s.values[i];
                    return (
                      <>
                        <strong>{formatDate(r.points[i]!.day)}</strong>
                        <br />
                        {v == null ? "Keine Daten" : formatMoney(v)}
                      </>
                    );
                  }}
                />
              </li>
            );
          })}
        </ul>
      </section>
    </>
  );
}
