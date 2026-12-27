import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../../api/client";
import { useAccounts, useAction, useHousehold } from "../../api/hooks";
import type { Account } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { formatIban } from "../../components/money";
import { Alert, ErrorAlert, Loading, useConfirm } from "../../components/ui";
import { TransactionPanel } from "../transactions/TransactionPanel";
import { AccessSelect } from "./AccessSelect";
import { AccountForm } from "./AccountForm";
import { AlertCard } from "./AlertCard";
import { CashCount } from "./CashCount";
import { InboxCard } from "./InboxCard";
import { BankBadges, LEVEL_LABELS, Money, balanceOrigin, typeLabel } from "./common";
import { AccountBankInfo } from "../bank/AccountBankInfo";

const REFRESH = [["accounts"], ["household"], ["reports"]];

const deletionScope = (n: number) =>
  n === 0
    ? "Das Konto, seine Dateien und alle Freigaben werden"
    : `Das Konto mit ${n === 1 ? "1 Buchung" : `${n} Buchungen`}, seinen Dateien und allen Freigaben wird`;

function useGroups(): string[] {
  const names = useAccounts().data?.accounts.map((a) => a.group_name) ?? [];
  return [...new Set(names.filter((g): g is string => Boolean(g)))];
}

export function NewAccountPage() {
  const navigate = useNavigate();
  const groups = useGroups();
  const create = useAction((v: object) => api.post<Account>("/accounts", v), REFRESH);
  return (
    <>
      <div className="page-head">
        <h1>Konto anlegen</h1>
      </div>
      <p className="muted">
        Das Konto sehen zunächst nur Sie und Personen, die alle Konten verwalten. Weitere Personen geben Sie
        danach frei.
      </p>
      <AccountForm
        groups={groups}
        error={create.error}
        pending={create.isPending}
        submitLabel="Konto anlegen"
        onSubmit={(v) => create.mutate(v, { onSuccess: (a) => navigate(`/konten/${a.id}`) })}
      />
    </>
  );
}

export function AccountDetailPage() {
  const { id = "" } = useParams();
  const { can } = useAuth();
  const navigate = useNavigate();
  const groups = useGroups();
  const { confirm, element } = useConfirm();
  const [message, setMessage] = useState<string | null>(null);
  const [settings, setSettings] = useState(false);
  const q = useQuery({ queryKey: ["accounts", id], queryFn: () => api.get<Account>(`/accounts/${id}`) });
  const update = useAction((v: object) => api.put<Account>(`/accounts/${id}`, v), REFRESH);
  const archive = useAction(
    (v: { version: number; to: "archive" | "restore" }) =>
      api.post(`/accounts/${id}/${v.to}`, { version: v.version }),
    REFRESH,
  );
  // Nach dem Löschen nur die Listen neu laden: Das Konto selbst gibt es nicht mehr.
  const remove = useAction(
    (version: number) => api.del(`/accounts/${id}?version=${version}`),
    [["household"], ["reports"]],
  );
  if (q.isLoading) return <Loading />;
  const a = q.data;
  if (!a)
    return (
      <>
        <ErrorAlert error={q.error} />
        <Link to="/konten">Zur Kontenliste</Link>
      </>
    );
  const manage = a.level === "manage";
  return (
    <>
      {element}
      <div className="page-head">
        <div>
          <h1>{a.name}</h1>
          <p className="muted">
            {typeLabel(a.type)}
            {a.bank_name && ` · ${a.bank_name}`} · Ihre Stufe: {LEVEL_LABELS[a.level]}
          </p>
        </div>
        <div className="row">
          <BankBadges account={a} />
          {a.archived_at && <span className="badge warn">Archiviert</span>}
        </div>
      </div>
      {message && <Alert kind="ok">{message}</Alert>}
      <section className="card" aria-label="Kontostand">
        <div className="stat total">
          <div className="stat-label">Kontostand</div>
          <div className="stat-value">
            <Money value={a.balance} />
          </div>
          <div className="small muted">{balanceOrigin(a)}</div>
        </div>
        {a.type === "bargeld" && a.level !== "view" && !a.archived_at && (
          <CashCount account={a} onSaved={setMessage} />
        )}
        <AccountBankInfo account={a} />
        {!manage && (
          <dl className="facts">
            {a.holder && (
              <>
                <dt>Inhaber</dt>
                <dd>{a.holder}</dd>
              </>
            )}
            {a.iban && (
              <>
                <dt>IBAN</dt>
                <dd>{formatIban(a.iban)}</dd>
              </>
            )}
            {a.card_last4 && (
              <>
                <dt>Karte</dt>
                <dd>•••• {a.card_last4}</dd>
              </>
            )}
          </dl>
        )}
      </section>
      <TransactionPanel account={a} />
      {!a.archived_at && <AlertCard accountId={a.id} />}
      {manage && (
        <p>
          <button className="btn" aria-expanded={settings} onClick={() => setSettings(!settings)}>
            {settings ? "Einstellungen ausblenden" : "Kontodaten, Freigaben und Importordner"}
          </button>
        </p>
      )}
      {manage && settings && (
        <>
          <AccountForm
            key={a.version}
            account={a}
            groups={groups}
            error={update.error}
            pending={update.isPending}
            submitLabel="Speichern"
            onChange={() => setMessage(null)}
            onSubmit={(v) =>
              update.mutate({ ...v, version: a.version }, { onSuccess: () => setMessage("Gespeichert.") })
            }
          />
          {can("accounts.share") && <AccessCard account={a} />}
          {!a.archived_at && <InboxCard accountId={a.id} />}
          <section className="card">
            <h2>{a.archived_at ? "Wiederherstellen oder löschen" : "Archivieren"}</h2>
            <p className="muted">
              {a.archived_at
                ? "Das Konto ist archiviert. Alle Angaben und Freigaben sind erhalten."
                : "Ein archiviertes Konto zählt nicht mehr zum Gesamtsaldo. Alle Angaben bleiben erhalten."}
            </p>
            <ErrorAlert error={archive.error ?? remove.error} />
            <div className="row">
              <button
                className="btn"
                disabled={archive.isPending}
                onClick={() =>
                  archive.mutate(
                    { version: a.version, to: a.archived_at ? "restore" : "archive" },
                    {
                      onSuccess: () =>
                        setMessage(
                          a.archived_at ? "Das Konto ist wieder aktiv." : "Das Konto ist archiviert.",
                        ),
                    },
                  )
                }
              >
                {a.archived_at ? "Wiederherstellen" : "Archivieren"}
              </button>
              {a.archived_at && (
                <button
                  className="btn danger"
                  disabled={remove.isPending}
                  onClick={async () => {
                    const ok = await confirm(
                      `„${a.name}“ endgültig löschen? ${deletionScope(a.transactions)} für alle Personen entfernt. Das lässt sich nicht rückgängig machen.`,
                    );
                    if (ok)
                      remove.mutate(a.version, {
                        onSuccess: () =>
                          navigate("/konten", {
                            replace: true,
                            state: { message: `„${a.name}“ wurde endgültig gelöscht.` },
                          }),
                      });
                  }}
                >
                  Endgültig löschen
                </button>
              )}
            </div>
          </section>
        </>
      )}
    </>
  );
}

function AccessCard({ account }: { account: Account }) {
  const q = useHousehold();
  const [message, setMessage] = useState<string | null>(null);
  if (!q.data) return <ErrorAlert error={q.error} />;
  const { persons, grants } = q.data;
  return (
    <section className="card">
      <h2>Wer sieht dieses Konto?</h2>
      <div aria-live="polite">{message && <Alert kind="ok">{message}</Alert>}</div>
      <ul className="plain access-list">
        {persons.map((p) => (
          <li key={p.id}>
            <span>
              {p.name}
              {p.is_self && " (Sie)"}
            </span>
            <AccessSelect
              accountId={account.id}
              accountName={account.name}
              person={p}
              level={grants.find((g) => g.account_id === account.id && g.user_id === p.id)?.level ?? null}
              onSaved={setMessage}
            />
          </li>
        ))}
      </ul>
    </section>
  );
}
