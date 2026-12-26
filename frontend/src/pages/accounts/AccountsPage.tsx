import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { useAccounts } from "../../api/hooks";
import { useAuth } from "../../auth/AuthContext";
import { Alert, ErrorAlert, Loading } from "../../components/ui";
import { AccountGroups, TotalStat } from "./common";

export function AccountsPage() {
  const { can } = useAuth();
  const { state } = useLocation() as { state: { message?: string } | null };
  const q = useAccounts();
  const [archived, setArchived] = useState(false);
  if (q.isLoading) return <Loading />;
  if (!q.data) return <ErrorAlert error={q.error} />;
  const active = q.data.accounts.filter((a) => !a.archived_at);
  const old = q.data.accounts.filter((a) => a.archived_at);
  return (
    <>
      <div className="page-head">
        <h1>Konten</h1>
        {can("accounts.create") && (
          <Link className="btn primary" to="/konten/neu">
            Konto anlegen
          </Link>
        )}
      </div>
      {state?.message && <Alert kind="ok">{state.message}</Alert>}
      {active.length > 0 ? (
        <section className="card" aria-label="Aktive Konten">
          <TotalStat total={q.data.total} counted={q.data.counted} />
          <AccountGroups accounts={active} />
        </section>
      ) : (
        <Alert>
          {can("accounts.create")
            ? "Noch keine Konten. Legen Sie das erste Konto an; den Anfangssaldo entnehmen Sie dem letzten Kontoauszug."
            : "Für Sie ist noch kein Konto freigegeben. Eine Person mit der Rolle Eltern kann das ändern."}
        </Alert>
      )}
      {old.length > 0 && (
        <section className="card">
          <button className="btn" aria-expanded={archived} onClick={() => setArchived(!archived)}>
            Archivierte Konten ({old.length}) {archived ? "ausblenden" : "anzeigen"}
          </button>
          {archived && <AccountGroups accounts={old} />}
        </section>
      )}
    </>
  );
}
