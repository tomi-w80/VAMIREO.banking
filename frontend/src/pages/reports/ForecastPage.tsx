import { useState } from "react";
import { api } from "../../api/client";
import { useAction, useReport } from "../../api/hooks";
import type { Forecast, Recurring } from "../../api/types";
import { formatDate } from "../../components/format";
import { formatMoney, isNegative } from "../../components/money";
import { ErrorAlert, SelectField } from "../../components/ui";
import { Money } from "../accounts/common";
import { LineChart } from "./charts";
import { AccountFilter, Included, ReportBody, useReportFilter } from "./common";

const INTERVALS: Record<Recurring["interval"], string> = {
  weekly: "wöchentlich",
  monthly: "monatlich",
  quarterly: "vierteljährlich",
  halfyearly: "halbjährlich",
  yearly: "jährlich",
};

/** Wiederkehrende Zahlungen und daraus die voraussichtliche Entwicklung (B-A-07). */
export function ForecastPage() {
  const f = useReportFilter("monat");
  const wanted = f.params.get("wochen") ?? "";
  const weeks = ["4", "8", "13", "26"].includes(wanted) ? wanted : "8";
  const query = new URLSearchParams({ weeks });
  for (const id of f.accounts) query.append("account_id", id);
  const q = useReport<Forecast>(`/forecast?${query}`);
  return (
    <>
      <div className="page-head">
        <h1>Vorschau</h1>
      </div>
      <p className="muted">
        Die Vorschau rechnet nur mit wiederkehrenden Zahlungen, die die Anwendung in Ihren Buchungen erkennt.
        Alltägliche Einkäufe und einmalige Zahlungen sind nicht enthalten, der Kontostand kann also niedriger
        ausfallen.
      </p>
      <section className="card" aria-label="Filter">
        <div className="report-filter">
          <SelectField
            label="Zeitraum"
            value={weeks}
            onChange={(v) => f.set({ wochen: v })}
            options={[
              { value: "4", label: "4 Wochen" },
              { value: "8", label: "8 Wochen" },
              { value: "13", label: "3 Monate" },
              { value: "26", label: "6 Monate" },
            ]}
          />
          <AccountFilter f={f} />
        </div>
      </section>
      <ReportBody q={q}>{(r) => <Result r={r} />}</ReportBody>
    </>
  );
}

function Result({ r }: { r: Forecast }) {
  const name = (id: string) => r.accounts.find((a) => a.id === id)?.name ?? "";
  if (r.accounts.length === 0) return <Included accounts={r.accounts} />;
  return (
    <>
      <section className="card" aria-labelledby="stand">
        <h2 id="stand">Voraussichtlicher Gesamtsaldo</h2>
        <div className="stat-grid">
          {[
            { label: "Heute", value: r.start },
            { label: `Am ${formatDate(r.date_to)}`, value: r.end },
            { label: `Niedrigster Stand am ${formatDate(r.lowest.day)}`, value: r.lowest.total },
          ].map((s) => (
            <div className="stat" key={s.label}>
              <span className="stat-label">{s.label}</span>
              <span className="stat-value">
                <Money value={s.value} />
              </span>
            </div>
          ))}
        </div>
        <LineChart
          label="Voraussichtlicher Gesamtsaldo"
          labels={r.points.map((p) => `${p.day.slice(8, 10)}.${p.day.slice(5, 7)}.`)}
          values={r.points.map((p) => Number(p.total))}
          tip={(i) => {
            const p = r.points[i]!;
            return (
              <>
                <strong>{formatDate(p.day)}</strong>
                <br />
                {formatMoney(p.total)}
                {r.events
                  .filter((e) => e.day === p.day)
                  .map((e, n) => (
                    <span key={n}>
                      <br />
                      {e.name} {formatMoney(e.amount)}
                    </span>
                  ))}
              </>
            );
          }}
        />
        <Included accounts={r.accounts} />
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Voraussichtlicher Stand je Konto">
          <table>
            <thead>
              <tr>
                <th scope="col">Konto</th>
                <th scope="col" className="num">
                  Heute
                </th>
                <th scope="col" className="num">
                  Niedrigster Stand
                </th>
                <th scope="col" className="num">
                  Am {formatDate(r.date_to)}
                </th>
              </tr>
            </thead>
            <tbody>
              {r.by_account.map((a) => (
                <tr key={a.account_id}>
                  <th scope="row">{name(a.account_id)}</th>
                  <td className="num">
                    <Money value={a.balance} />
                  </td>
                  <td className="num">
                    <Money value={a.lowest} />
                    <div className="small muted">{formatDate(a.lowest_day)}</div>
                  </td>
                  <td className="num">
                    <Money value={a.end} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="card" aria-labelledby="erwartet">
        <h2 id="erwartet">Erwartete Zahlungen</h2>
        {r.events.length === 0 ? (
          <p className="muted">In diesem Zeitraum wird keine wiederkehrende Zahlung erwartet.</p>
        ) : (
          <div className="table-wrap" tabIndex={0} role="region" aria-label="Erwartete Zahlungen als Tabelle">
            <table>
              <thead>
                <tr>
                  <th scope="col">Tag</th>
                  <th scope="col">Zahlung</th>
                  <th scope="col">Konto</th>
                  <th scope="col" className="num">
                    Betrag
                  </th>
                </tr>
              </thead>
              <tbody>
                {r.events.map((e, n) => (
                  <tr key={n}>
                    <td>{formatDate(e.day)}</td>
                    <th scope="row">
                      {e.name} {e.neutral && <span className="badge">Umbuchung</span>}
                    </th>
                    <td>{name(e.account_id)}</td>
                    <td className="num">
                      <Money value={e.amount} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <section className="card" aria-labelledby="wiederkehrend">
        <h2 id="wiederkehrend">Wiederkehrende Zahlungen</h2>
        <p className="muted">
          Erkannt aus den Buchungen der letzten Zeit. Was nicht weiterläuft, können Sie aus Ihrer Vorschau
          herausnehmen.
        </p>
        {r.recurring.length === 0 ? (
          <p>
            Noch keine wiederkehrenden Zahlungen erkannt. Dafür braucht es mehrere gleichartige Buchungen.
          </p>
        ) : (
          <ul className="plain notice-list">
            {r.recurring.map((s) => (
              <li key={s.key}>
                <strong>
                  {s.name}
                  <br />
                  <span className="small muted">
                    {name(s.account_id)} · {INTERVALS[s.interval]} · zuletzt {formatDate(s.last_date)}
                    {!s.hidden &&
                      ` · nächste ${isNegative(s.amount) ? "Abbuchung" : "Gutschrift"} ${formatDate(s.next_date)}`}
                  </span>
                </strong>
                <Money value={s.amount} />
                <IncludeToggle recurring={s} />
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}

/** Zeigt die neue Auswahl sofort; schlägt das Speichern fehl, springt sie mit einer Meldung zurück. */
function IncludeToggle({ recurring: s }: { recurring: Recurring }) {
  const [on, setOn] = useState(!s.hidden);
  const save = useAction(
    (hidden: boolean) => api.put("/forecast/hidden", { key: s.key, hidden }),
    [["reports"]],
  );
  return (
    <>
      <label className="check">
        <input
          type="checkbox"
          checked={on}
          disabled={save.isPending}
          onChange={(e) => {
            const next = e.target.checked;
            setOn(next);
            save.mutate(!next, { onError: () => setOn(!next) });
          }}
        />
        <span>
          In der Vorschau<span className="sr-only">: {s.name}</span>
        </span>
      </label>
      <ErrorAlert error={save.error} />
    </>
  );
}
