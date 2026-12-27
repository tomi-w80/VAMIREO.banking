import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { useHousehold } from "../../api/hooks";
import type { AccountList, HouseholdAccess, HouseholdPerson } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { Alert, Dialog, ErrorAlert, Loading } from "../../components/ui";
import { AccessSelect } from "./AccessSelect";
import { ExportCard } from "./ExportCard";
import { AccountGroups, TotalStat } from "./common";

/** Haushalt → Personen und Kontenfreigaben (B-R-02…08). */
export function HouseholdPage() {
  const { can } = useAuth();
  const q = useHousehold();
  const [viewing, setViewing] = useState<HouseholdPerson | null>(null);
  if (q.isLoading) return <Loading />;
  if (!q.data) return <ErrorAlert error={q.error} />;
  const { persons } = q.data;
  return (
    <>
      <div className="page-head">
        <h1>Personen und Kontenfreigaben</h1>
      </div>
      <p className="muted">
        <strong>Sehen:</strong> Kontostand, Umsätze und Belege. <strong>Bearbeiten:</strong> auch Buchungen,
        Kategorien und Belege. <strong>Verwalten:</strong> zusätzlich Kontodaten ändern, archivieren und
        löschen. Änderungen gelten sofort. Neue Personen und Rollen legt die Systemadministration unter sys
        an.
      </p>
      {persons.map((p) => (
        <PersonCard
          key={p.id}
          person={p}
          data={q.data}
          onView={can("accounts.all") && !p.is_self ? () => setViewing(p) : undefined}
        />
      ))}
      {can("accounts.all") && <ExportCard />}
      <Dialog
        open={viewing !== null}
        title={`Was sieht ${viewing?.name ?? ""}?`}
        onClose={() => setViewing(null)}
        footer={
          <button className="btn" onClick={() => setViewing(null)}>
            Schließen
          </button>
        }
      >
        {viewing && <PersonView person={viewing} />}
      </Dialog>
    </>
  );
}

function PersonCard({
  person,
  data,
  onView,
}: {
  person: HouseholdPerson;
  data: HouseholdAccess;
  onView?: () => void;
}) {
  const [message, setMessage] = useState<string | null>(null);
  const headingId = `person-${person.id}`;
  return (
    <section className="card" aria-labelledby={headingId}>
      <div className="row space-between">
        <h2 id={headingId}>
          {person.name}
          {person.is_self && " (Sie)"}
        </h2>
        {onView && (
          <button className="btn small" onClick={onView}>
            Was sieht {person.name}?
          </button>
        )}
      </div>
      {!person.active && (
        <Alert kind="warn">Das Benutzerkonto ist gesperrt. Freigaben wirken derzeit nicht.</Alert>
      )}
      {person.active && !person.max_level && (
        <Alert kind="warn">
          Diese Person hat keine Rolle für Konten mehr. Freigaben wirken derzeit nicht.
        </Alert>
      )}
      <div aria-live="polite">{message && <Alert kind="ok">{message}</Alert>}</div>
      {person.all_accounts ? (
        <p>Sieht und verwaltet alle Konten, auch künftige.</p>
      ) : data.accounts.length === 0 ? (
        <p className="muted">
          Es gibt noch keine Konten, die Sie freigeben können. <Link to="/konten">Zur Kontenliste</Link>
        </p>
      ) : (
        <ul className="plain access-list">
          {data.accounts.map((a) => (
            <li key={a.id}>
              <span>
                {a.name} {a.group_name && <span className="muted">· {a.group_name}</span>}{" "}
                {a.archived && <span className="badge warn">Archiviert</span>}
              </span>
              <AccessSelect
                accountId={a.id}
                accountName={a.name}
                person={person}
                level={
                  data.grants.find((g) => g.account_id === a.id && g.user_id === person.id)?.level ?? null
                }
                onSaved={setMessage}
              />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

/** „Was sieht …?“ (B-R-08): dieselbe Liste, die die Person selbst erhält. */
function PersonView({ person }: { person: HouseholdPerson }) {
  const q = useQuery({
    queryKey: ["household", "view", person.id],
    queryFn: () => api.get<AccountList>(`/household/persons/${person.id}/accounts`),
  });
  if (q.isLoading) return <Loading />;
  if (!q.data) return <ErrorAlert error={q.error} />;
  if (q.data.accounts.length === 0) return <p>{person.name} sieht derzeit kein Konto.</p>;
  return (
    <>
      <TotalStat total={q.data.total} counted={q.data.counted} />
      <AccountGroups accounts={q.data.accounts} linked={false} />
    </>
  );
}
