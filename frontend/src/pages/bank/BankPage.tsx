import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { BANK_DATA, useAccounts, useAction, useConnections } from "../../api/hooks";
import type { Bank, Connection, ConnectionAccount, SyncRun } from "../../api/types";
import { formatDateTime } from "../../components/format";
import { formatIban } from "../../components/money";
import {
  Alert,
  Dialog,
  ErrorAlert,
  Field,
  Loading,
  SelectField,
  fieldError,
  useConfirm,
} from "../../components/ui";
import { Money, typeLabel } from "../accounts/common";
import { SyncDialog, RunResults } from "./SyncDialog";
import { RUN_STATUS, TRIGGERS, offers } from "./bank";

/** Bankzugänge, Zuordnung der gemeldeten Konten und Verlauf der Abrufe (B-F-02 bis B-F-05). */
export function BankPage() {
  const q = useConnections();
  const [runs, setRuns] = useState<string[] | null>(null);
  const [dialog, setDialog] = useState<"new" | Connection | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const all = useAction(() => api.post<SyncRun[]>("/bank/sync"), [["bank"]]);
  if (q.isLoading) return <Loading />;
  if (!q.data) return <ErrorAlert error={q.error} />;
  const own = q.data.filter((c) => c.is_own);
  const others = q.data.filter((c) => !c.is_own);
  const start = async (c: Connection) => {
    setMessage(null);
    const run = c.open_run ? { id: c.open_run } : await api.post<SyncRun>(`/bank/connections/${c.id}/sync`);
    setRuns([run.id]);
  };
  return (
    <>
      <div className="page-head">
        <h1>Kontenabruf</h1>
        <div className="row">
          {own.some((c) => c.accounts.some((a) => a.state === "linked")) && (
            <button
              className="btn primary"
              disabled={all.isPending}
              onClick={() => all.mutate(undefined, { onSuccess: (r) => setRuns(r.map((x) => x.id)) })}
            >
              Alle abrufen
            </button>
          )}
          <button className="btn" onClick={() => setDialog("new")}>
            Zugang einrichten
          </button>
        </div>
      </div>
      <div aria-live="polite">{message && <Alert kind="ok">{message}</Alert>}</div>
      <ErrorAlert error={all.error} />
      {own.length === 0 && (
        <Alert>
          Sie haben noch keinen Bankzugang. Nach dem Einrichten zeigt die Bank alle Konten, die zu Ihrer
          Kennung gehören. Die Anwendung liest nur; sie kann keine Aufträge erteilen.
        </Alert>
      )}
      {own.map((c) => (
        <ConnectionCard key={c.id} c={c} onSync={() => start(c)} onEdit={() => setDialog(c)} />
      ))}
      {others.length > 0 && (
        <section className="card" aria-labelledby="andere">
          <h2 id="andere">Zugänge anderer Personen</h2>
          <ul className="plain import-list">
            {others.map((c) => (
              <li key={c.id}>
                <strong>{c.bank_name}</strong> von {c.owner_name} <StatusBadge c={c} />
                <div className="small muted">
                  {c.accounts.map((a) => a.account?.name).join(", ")} · letzter Abruf:{" "}
                  {formatDateTime(c.last_success_at)}
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}
      {own.length > 0 && <History />}
      {dialog === "new" && (
        <NewConnection
          onClose={() => setDialog(null)}
          onCreated={(c) => {
            setDialog(null);
            void start(c).catch(() => null);
          }}
        />
      )}
      {dialog && dialog !== "new" && (
        <EditConnection
          c={q.data.find((x) => x.id === dialog.id) ?? dialog}
          onClose={(text) => {
            setDialog(null);
            if (text) setMessage(text);
          }}
        />
      )}
      {runs && <SyncDialog runIds={runs} onClose={() => setRuns(null)} />}
    </>
  );
}

function StatusBadge({ c }: { c: Connection }) {
  return (
    <>
      {c.simulation && <span className="badge warn">Simulation</span>}{" "}
      {c.status === "halted" ? (
        <span className="badge err">Angehalten</span>
      ) : c.approval_needed ? (
        <span className="badge warn">Freigabe nötig</span>
      ) : (
        c.status === "new" && <span className="badge">Noch nicht abgerufen</span>
      )}
    </>
  );
}

function ConnectionCard({
  c,
  onSync,
  onEdit,
}: {
  c: Connection;
  onSync: () => Promise<void>;
  onEdit: () => void;
}) {
  const sync = useAction(onSync, []);
  const shown = c.accounts.filter((a) => a.state !== "ignored" && !(a.missing && a.state === "open"));
  const ignored = c.accounts.filter((a) => a.state === "ignored");
  return (
    <section className="card" aria-labelledby={`zugang-${c.id}`}>
      <div className="page-head">
        <div>
          <h2 id={`zugang-${c.id}`}>
            {c.name} <StatusBadge c={c} />
          </h2>
          <p className="small muted">
            {c.bank_name} · {c.login_label}: {c.login_masked} · letzter Abruf:{" "}
            {formatDateTime(c.last_success_at)}
            <br />
            {c.tan_method && `Freigabe: ${c.tan_method}${c.tan_medium ? ` (${c.tan_medium})` : ""} · `}
            {c.pin_saved ? "PIN gespeichert" : "PIN wird bei jedem Abruf erfragt"}
            {c.schedule.length > 0 && ` · automatisch um ${c.schedule.join(", ")} Uhr`}
          </p>
        </div>
        <div className="row">
          <button
            className="btn primary"
            disabled={sync.isPending}
            onClick={() => sync.mutate(undefined)}
            aria-label={`${c.name}: ${c.open_run ? "Abruf öffnen" : "Abrufen"}`}
          >
            {c.open_run ? "Abruf öffnen" : "Abrufen"}
          </button>
          <button className="btn" onClick={onEdit} aria-label={`${c.name}: Einstellungen`}>
            Einstellungen
          </button>
        </div>
      </div>
      <ErrorAlert error={sync.error} />
      {c.halt_message && <Alert kind="error">{c.halt_message}</Alert>}
      {c.approval_needed && c.status !== "halted" && (
        <Alert kind="warn">
          Die Bank verlangt eine Freigabe. Der automatische Abruf ruht, bis Sie selbst „Abrufen“ wählen.
        </Alert>
      )}
      {shown.length > 0 && (
        <ul className="plain import-list">
          {shown.map((a) => (
            <ReportedAccount key={a.id} c={c} a={a} />
          ))}
        </ul>
      )}
      {ignored.length > 0 && (
        <details>
          <summary>Nicht verwendete Konten ({ignored.length})</summary>
          <ul className="plain import-list">
            {ignored.map((a) => (
              <ReportedAccount key={a.id} c={c} a={a} />
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}

/** Ein von der Bank gemeldetes Konto und die Entscheidung dazu (B-F-02, B-F-03). */
function ReportedAccount({ c, a }: { c: Connection; a: ConnectionAccount }) {
  const accounts = useAccounts().data?.accounts ?? [];
  const { confirm, element } = useConfirm();
  const [target, setTarget] = useState("");
  const decide = useAction(
    (body: { action: "create" | "link" | "ignore" | "reset"; account_id?: string }) =>
      api.post(`/bank/connections/${c.id}/accounts/${a.id}`, body),
    BANK_DATA,
  );
  const label = a.product ?? typeLabel(a.type);
  const candidates = accounts.filter(
    (x) =>
      x.level === "manage" &&
      !x.archived_at &&
      !x.bank.online &&
      x.simulated === c.simulation &&
      (!x.iban || !a.iban || x.iban === a.iban),
  );
  const chosen = target || a.suggestion?.id || "";
  const usable = a.can_transactions || a.can_balance;
  return (
    <li>
      {element}
      <div>
        <strong>{label}</strong> <span className="badge">{typeLabel(a.type)}</span>{" "}
        <span className="badge">{offers(a)}</span>{" "}
        {a.missing && <span className="badge warn">Von der Bank nicht mehr gemeldet</span>}
      </div>
      <div className="small muted">
        {[a.iban && formatIban(a.iban), a.holder].filter(Boolean).join(" · ")}
      </div>
      <ErrorAlert error={decide.error} />
      {a.state === "linked" ? (
        <div className="row">
          <span>
            {a.account ? (
              <>
                Verbunden mit <Link to={`/konten/${a.account.id}`}>{a.account.name}</Link>
              </>
            ) : (
              "Verbunden, für Sie nicht sichtbar"
            )}
            , letzter Abruf: {formatDateTime(a.last_success_at)}
          </span>
          <button
            className="btn small"
            aria-label={`${label}: Verbindung lösen`}
            disabled={decide.isPending}
            onClick={async () => {
              if (
                await confirm(
                  `Verbindung von „${label}“ lösen? Das Konto und alle Buchungen bleiben als Offline-Konto erhalten. Vorgemerkte Umsätze entfallen.`,
                )
              )
                decide.mutate({ action: "reset" });
            }}
          >
            Verbindung lösen
          </button>
        </div>
      ) : a.state === "ignored" ? (
        <button
          className="btn small"
          aria-label={`${label} doch verwenden`}
          disabled={decide.isPending}
          onClick={() => decide.mutate({ action: "reset" })}
        >
          Doch verwenden
        </button>
      ) : (
        <>
          {!usable && (
            <p className="small">
              Die Bank bietet hier keinen Abruf an. Angelegt wird ein Konto, das Sie von Hand oder per Import
              führen.
            </p>
          )}
          <div className="row decide">
            <button
              className={`btn small${chosen ? "" : " primary"}`}
              aria-label={`${label}: Neues Konto anlegen`}
              disabled={decide.isPending}
              onClick={() => decide.mutate({ action: "create" })}
            >
              Neues Konto anlegen
            </button>
            {candidates.length > 0 && (
              <>
                <select
                  aria-label={`${label}: vorhandenes Konto`}
                  value={chosen}
                  onChange={(e) => setTarget(e.target.value)}
                >
                  <option value="">Vorhandenes Konto …</option>
                  {candidates.map((x) => (
                    <option key={x.id} value={x.id}>
                      {x.name}
                    </option>
                  ))}
                </select>
                <button
                  className={`btn small${chosen ? " primary" : ""}`}
                  aria-label={`${label}: Verbinden`}
                  disabled={!chosen || decide.isPending}
                  onClick={() => decide.mutate({ action: "link", account_id: chosen })}
                >
                  Verbinden
                </button>
              </>
            )}
            <button
              className="btn small"
              aria-label={`${label}: Nicht verwenden`}
              disabled={decide.isPending}
              onClick={() => decide.mutate({ action: "ignore" })}
            >
              Nicht verwenden
            </button>
          </div>
        </>
      )}
    </li>
  );
}

function NewConnection({ onClose, onCreated }: { onClose: () => void; onCreated: (c: Connection) => void }) {
  const banks = useQuery({ queryKey: ["bank", "banks"], queryFn: () => api.get<Bank[]>("/bank/banks") });
  const [bankId, setBankId] = useState("");
  const [login, setLogin] = useState("");
  const [customer, setCustomer] = useState("");
  const [name, setName] = useState("");
  const create = useAction((v: object) => api.post<Connection>("/bank/connections", v), [["bank"]]);
  const bank = banks.data?.find((b) => b.id === bankId);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    create.mutate(
      { bank_id: bankId, login, customer: customer.trim() || null, name: name.trim() || null },
      { onSuccess: onCreated },
    );
  };
  return (
    <Dialog
      open
      title="Bankzugang einrichten"
      onClose={onClose}
      footer={
        <>
          <button className="btn" type="button" onClick={onClose}>
            Abbrechen
          </button>
          <button
            className="btn primary"
            type="submit"
            form="zugang-neu"
            disabled={!bank?.ready || !login || create.isPending}
          >
            Weiter zur Anmeldung
          </button>
        </>
      }
    >
      <form id="zugang-neu" onSubmit={submit} autoComplete="off">
        <ErrorAlert error={banks.error ?? create.error} />
        <SelectField
          label="Bank"
          value={bankId}
          required
          onChange={setBankId}
          error={fieldError(create.error, "bank_id")}
          options={[
            { value: "", label: "Bitte wählen" },
            ...(banks.data ?? []).map((b) => ({ value: b.id, label: `${b.name} (${b.blz})` })),
          ]}
        />
        {bank?.simulation && <Alert kind="warn">{bank.hint}</Alert>}
        {bank && !bank.simulation && bank.hint && <p className="small muted">{bank.hint}</p>}
        {bank && !bank.ready && (
          <Alert kind="warn">
            Für echte Banken fehlt noch die FinTS-Produktnummer. Die Systemadministration trägt sie unter sys
            → Banking ein.
          </Alert>
        )}
        <Field
          label={bank?.login_label ?? "Anmeldename"}
          value={login}
          required
          maxLength={60}
          autoComplete="off"
          error={fieldError(create.error, "login")}
          onChange={(e) => setLogin(e.target.value)}
          hint="Wird verschlüsselt gespeichert. Nach der PIN fragt die Anwendung im nächsten Schritt."
        />
        <Field
          label="Bezeichnung (optional)"
          value={name}
          maxLength={100}
          onChange={(e) => setName(e.target.value)}
          placeholder={bank?.name}
        />
        <details>
          <summary>Abweichende Kunden-ID</summary>
          <Field
            label="Kunden-ID"
            value={customer}
            maxLength={60}
            autoComplete="off"
            onChange={(e) => setCustomer(e.target.value)}
            hint="Nur ausfüllen, wenn Ihre Bank zusätzlich zum Anmeldenamen eine Kunden-ID nennt."
          />
        </details>
      </form>
    </Dialog>
  );
}

function EditConnection({ c, onClose }: { c: Connection; onClose: (message?: string) => void }) {
  const { confirm, element } = useConfirm();
  const [name, setName] = useState(c.name);
  const [login, setLogin] = useState("");
  const [times, setTimes] = useState(c.schedule);
  const [reset, setReset] = useState(false);
  const save = useAction((v: object) => api.put(`/bank/connections/${c.id}`, v), [["bank"]]);
  const forget = useAction(() => api.del(`/bank/connections/${c.id}/pin`), [["bank"]]);
  const remove = useAction(() => api.del(`/bank/connections/${c.id}?version=${c.version}`), BANK_DATA);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    save.mutate(
      {
        version: c.version,
        name,
        login: login.trim() || null,
        schedule: times.filter(Boolean),
        reset_method: reset,
      },
      { onSuccess: () => onClose("Der Zugang wurde gespeichert.") },
    );
  };
  return (
    <>
      {element}
      <Dialog
        open
        title={`Zugang „${c.name}“`}
        onClose={() => onClose()}
        footer={
          <>
            <button className="btn" type="button" onClick={() => onClose()}>
              Abbrechen
            </button>
            <button className="btn primary" type="submit" form="zugang" disabled={save.isPending}>
              Speichern
            </button>
          </>
        }
      >
        <form id="zugang" onSubmit={submit} autoComplete="off">
          <ErrorAlert error={save.error ?? forget.error ?? remove.error} />
          <Field
            label="Bezeichnung"
            value={name}
            required
            maxLength={100}
            onChange={(e) => setName(e.target.value)}
          />
          <Field
            label={`${c.login_label} ändern`}
            value={login}
            maxLength={60}
            autoComplete="off"
            onChange={(e) => setLogin(e.target.value)}
            hint={`Gespeichert: ${c.login_masked}. Leer lassen, um ihn beizubehalten.`}
          />
          <fieldset>
            <legend>Automatischer Abruf</legend>
            {c.pin_saved ? (
              <>
                {times.map((t, i) => (
                  <div className="row" key={i}>
                    <Field
                      label={`Uhrzeit ${i + 1}`}
                      type="time"
                      required
                      value={t}
                      onChange={(e) => setTimes(times.map((x, j) => (j === i ? e.target.value : x)))}
                    />
                    <button
                      type="button"
                      className="btn small"
                      aria-label={`Uhrzeit ${i + 1} entfernen`}
                      onClick={() => setTimes(times.filter((_, j) => j !== i))}
                    >
                      Entfernen
                    </button>
                  </div>
                ))}
                {times.length < 4 && (
                  <button type="button" className="btn small" onClick={() => setTimes([...times, "07:10"])}>
                    Uhrzeit hinzufügen
                  </button>
                )}
                <p className="hint">
                  Verlangt die Bank dabei eine Freigabe, hält die Anwendung den Abruf an und benachrichtigt
                  Sie. Je nach Bank kann trotzdem schon eine Anfrage auf Ihrem Smartphone erscheinen; Sie
                  können sie dort ablehnen.
                </p>
              </>
            ) : (
              <p className="hint">
                Braucht eine gespeicherte PIN. Wählen Sie beim nächsten Abruf „PIN verschlüsselt speichern“.
              </p>
            )}
          </fieldset>
          {c.tan_method && (
            <label className="check">
              <input type="checkbox" checked={reset} onChange={(e) => setReset(e.target.checked)} />
              <span>Freigabeverfahren und Gerät beim nächsten Abruf neu wählen</span>
            </label>
          )}
          <div className="row">
            {c.pin_saved && (
              <button
                type="button"
                className="btn"
                disabled={forget.isPending}
                onClick={async () => {
                  if (await confirm("Gespeicherte PIN löschen? Der automatische Abruf endet damit."))
                    forget.mutate(undefined, { onSuccess: () => onClose("Die PIN wurde gelöscht.") });
                }}
              >
                Gespeicherte PIN löschen
              </button>
            )}
            <button
              type="button"
              className="btn danger"
              disabled={remove.isPending}
              onClick={async () => {
                if (
                  await confirm(
                    `Zugang „${c.name}“ löschen? Kennung und PIN werden entfernt. Konten und Buchungen bleiben als Offline-Konten erhalten.`,
                  )
                )
                  remove.mutate(undefined, { onSuccess: () => onClose("Der Zugang wurde gelöscht.") });
              }}
            >
              Zugang löschen
            </button>
          </div>
        </form>
      </Dialog>
    </>
  );
}

/** Verlauf mit Zeit, Ergebnis, neuen Buchungen und Saldo je Konto (B-F-05). */
function History() {
  const [open, setOpen] = useState(false);
  const q = useQuery({
    queryKey: ["bank", "runs"],
    queryFn: () => api.get<SyncRun[]>("/bank/runs"),
    enabled: open,
  });
  return (
    <section className="card" aria-label="Verlauf">
      <button className="btn" aria-expanded={open} onClick={() => setOpen(!open)}>
        Verlauf der Abrufe {open ? "ausblenden" : "anzeigen"}
      </button>
      {open && q.isLoading && <Loading />}
      {open && <ErrorAlert error={q.error} />}
      {open && q.data && (
        <ul className="plain import-list">
          {q.data.length === 0 && <li className="muted">Noch keine Abrufe.</li>}
          {q.data.map((r) => (
            <li key={r.id}>
              <strong>{formatDateTime(r.created_at)}</strong> · {r.connection_name} · {TRIGGERS[r.trigger]}{" "}
              <span className={`badge ${RUN_STATUS[r.status].kind}`}>{RUN_STATUS[r.status].label}</span>
              {r.message && <div className="small">{r.message}</div>}
              <RunResults run={r} />
              {r.results.some((x) => x.balance) && (
                <div className="small muted">
                  Saldo der Bank:{" "}
                  {r.results
                    .filter((x) => x.balance)
                    .map((x, i) => (
                      <span key={i}>
                        {i > 0 && ", "}
                        {x.label} <Money value={x.balance!} />
                      </span>
                    ))}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
