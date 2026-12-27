import { useAccounts, useConnections, useReport, useTasks } from "../api/hooks";
import type { Cashflow } from "../api/types";
import { Link, Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { ADMIN_NAV } from "../components/shell/nav";
import { Alert, ErrorAlert, Loading } from "../components/ui";
import { today } from "../components/format";
import { AccountGroups, Money, TotalStat } from "./accounts/common";
import { bankTasks } from "./bank/bank";
import { listLink, monthName, resolvePeriod } from "./reports/period";

export function HomePage() {
  const { me, can } = useAuth();
  const { state } = useLocation() as { state: { chosen?: boolean } | null };
  if (!me) return null;
  const adminItems = ADMIN_NAV.filter((i) => !i.perm || can(i.perm));
  // TA-N03: Wer nur Verwaltungsrechte hat, landet nach der Anmeldung direkt im Systembereich. Wählt die Person
  // den Reiter „banking“ ausdrücklich, bleibt sie auf der Übersicht.
  if (!me.has_business_role && adminItems.length > 0 && !state?.chosen) {
    return <Navigate to={adminItems[0]!.to} replace />;
  }
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Willkommen, {me.user.first_name}</h1>
        </div>
      </div>

      {me.grants.length === 0 && (
        <Alert kind="info">
          Ihnen ist noch keine Rolle zugewiesen. Bitte wenden Sie sich an die Systemadministration. Bis dahin
          sehen Sie keine Konten.
        </Alert>
      )}

      {can("accounts.write") && <OpenTasks />}
      {can("accounts.read") && <MonthOverview />}
      {can("accounts.read") && <AccountsOverview />}

      <div className="grid grid-2">
        <section className="card" aria-labelledby="rollen">
          <h2 id="rollen">Ihre Rollen</h2>
          {me.grants.length === 0 ? (
            <p className="muted">Keine Rollen zugewiesen.</p>
          ) : (
            <ul>
              {me.grants.map((g) => (
                <li key={g.role_key}>
                  <strong>{g.role_name}</strong>
                </li>
              ))}
            </ul>
          )}
        </section>

        {adminItems.length > 0 && (
          <section className="card" aria-labelledby="admin">
            <h2 id="admin">Administration</h2>
            <ul>
              {adminItems.map((i) => (
                <li key={i.to}>
                  <Link to={i.to}>{i.label}</Link>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </>
  );
}

/** Offene Aufgaben (B-UI-03); ohne Aufgaben entfällt der Abschnitt. */
function OpenTasks() {
  const { can } = useAuth();
  const t = useTasks(true).data;
  const connections = useConnections(can("connections.manage")).data ?? [];
  if (!t) return null;
  const n = (count: number, one: string, many: string) => (count === 1 ? `1 ${one}` : `${count} ${many}`);
  const items = [
    ...bankTasks(connections).map((text) => ({ to: "/bankzugaenge", count: 1, text })),
    {
      to: "/import",
      count: t.imports,
      text: n(t.imports, "Kontoauszug", "Kontoauszüge") + " prüfen",
    },
    {
      to: "/buchungen/vorlagen",
      count: t.templates,
      text: n(t.templates, "wiederkehrende Buchung", "wiederkehrende Buchungen") + " fällig",
    },
    {
      to: "/nicht-zugeordnet",
      count: t.unassigned,
      text: n(t.unassigned, "Buchung", "Buchungen") + " ohne Kategorie",
    },
    {
      to: "/umbuchungen",
      count: t.proposals,
      text: n(t.proposals, "mögliche Umbuchung", "mögliche Umbuchungen") + " prüfen",
    },
    {
      to: "/umbuchungen",
      count: t.waiting,
      text: n(t.waiting, "Umbuchung wartet", "Umbuchungen warten") + " auf die Gegenbuchung",
    },
  ].filter((i) => i.count > 0);
  if (items.length === 0) return null;
  return (
    <section className="card" aria-labelledby="aufgaben">
      <h2 id="aufgaben">Offene Aufgaben</h2>
      <ul>
        {items.map((i) => (
          <li key={i.text}>
            <Link to={i.to}>{i.text}</Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** Einnahmen und Ausgaben des laufenden Monats; jede Zahl führt zu ihren Umsätzen (B-UI-03). */
function MonthOverview() {
  const { from, to } = resolvePeriod(new URLSearchParams(), "monat", today());
  const r = useReport<Cashflow>(`/reports/cashflow?date_from=${from}&date_to=${to}`).data;
  if (!r || r.accounts.length === 0) return null;
  const stats = [
    { label: "Einnahmen", value: r.total.income, direction: "in" as const },
    { label: "Ausgaben", value: r.total.expense, direction: "out" as const },
  ];
  return (
    <section className="card" aria-labelledby="monat">
      <h2 id="monat">{monthName(from)}</h2>
      <div className="stat-grid">
        {stats.map((s) => (
          <Link
            key={s.label}
            className="stat"
            to={listLink({ accounts: r.accounts, from, to, direction: s.direction })}
          >
            <span className="stat-label">{s.label}</span>
            <span className="stat-value">
              <Money value={s.value} />
            </span>
            <span className="sr-only">Umsätze anzeigen</span>
          </Link>
        ))}
      </div>
      <Link className="btn" to="/auswertungen/kategorien">
        Ausgaben nach Kategorien
      </Link>
    </section>
  );
}

function AccountsOverview() {
  const { can } = useAuth();
  const q = useAccounts();
  if (q.isLoading) return <Loading />;
  if (!q.data) return <ErrorAlert error={q.error} />;
  const active = q.data.accounts.filter((a) => !a.archived_at);
  return (
    <section className="card" aria-labelledby="konten">
      <h2 id="konten">Konten</h2>
      {active.length > 0 ? (
        <>
          <TotalStat total={q.data.total} counted={q.data.counted} />
          <AccountGroups accounts={active} />
        </>
      ) : (
        <p>
          {can("accounts.create") ? (
            <Link to="/konten/neu">Erstes Konto anlegen</Link>
          ) : (
            "Für Sie ist noch kein Konto freigegeben."
          )}
        </p>
      )}
    </section>
  );
}
