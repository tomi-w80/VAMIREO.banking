import { useState, type FormEvent } from "react";
import { api } from "../../api/client";
import { useAction, useInbox } from "../../api/hooks";
import type { Inbox } from "../../api/types";
import { formatDateTime } from "../../components/format";
import { Alert, ErrorAlert, Field, fieldError } from "../../components/ui";

/** Überwachter Ordner: Auszüge auf dem Server ablegen statt hochladen (B-I-06). */
export function InboxCard({ accountId }: { accountId: string }) {
  const q = useInbox(accountId);
  if (!q.data) return <ErrorAlert error={q.error} />;
  return (
    <section className="card" aria-labelledby="importordner">
      <h2 id="importordner">Importordner</h2>
      <InboxForm key={q.data.folder ?? ""} accountId={accountId} inbox={q.data} />
    </section>
  );
}

function InboxForm({ accountId, inbox }: { accountId: string; inbox: Inbox }) {
  const [folder, setFolder] = useState(inbox.folder ?? "");
  const [automatic, setAutomatic] = useState(inbox.automatic);
  const changed = [["inbox", accountId]];
  const save = useAction((v: object) => api.put(`/accounts/${accountId}/inbox`, v), changed);
  const remove = useAction(() => api.del(`/accounts/${accountId}/inbox`), changed);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    save.mutate({ folder, automatic });
  };
  return (
    <form onSubmit={submit} noValidate>
      <p className="muted">
        Kontoauszüge aus diesem Unterordner des Servers liest die Anwendung von selbst ein, jede Minute.
        Danach liegen sie unter „eingelesen“, bei Problemen unter „fehler“. Den Hauptordner legt die
        Installation fest.
      </p>
      {!inbox.available && (
        <Alert kind="warn">
          Der Hauptordner ist auf dem Server nicht beschreibbar. Bitte wenden Sie sich an die
          Systemadministration.
        </Alert>
      )}
      {inbox.last_error && <Alert kind="warn">Letzte Meldung: {inbox.last_error}</Alert>}
      <ErrorAlert error={save.error ?? remove.error} />
      {save.isSuccess && !remove.isSuccess && <Alert kind="ok">Gespeichert.</Alert>}
      <Field
        label="Unterordner"
        maxLength={60}
        autoComplete="off"
        value={folder}
        hint="Zum Beispiel: easybank"
        error={fieldError(save.error, "folder")}
        onChange={(e) => {
          setFolder(e.target.value);
          save.reset();
        }}
      />
      <label className="check">
        <input
          type="checkbox"
          checked={automatic}
          onChange={(e) => {
            setAutomatic(e.target.checked);
            save.reset();
          }}
        />
        <span>
          Ohne Rückfrage übernehmen, wenn alle Zeilen lesbar sind und der Kontostand stimmt. Alle anderen
          Dateien warten auf Ihre Prüfung.
        </span>
      </label>
      {inbox.folder && (
        <p className="small muted">
          {inbox.last_file_at ? `Zuletzt eingelesen: ${formatDateTime(inbox.last_file_at)}. ` : ""}
          {inbox.set_by && `Eingelesen wird mit den Rechten von ${inbox.set_by}.`}
        </p>
      )}
      <div className="row">
        <button
          className="btn primary"
          type="submit"
          disabled={!folder.trim() || !inbox.available || save.isPending}
        >
          {inbox.folder ? "Speichern" : "Ordner überwachen"}
        </button>
        {inbox.folder && (
          <button
            type="button"
            className="btn"
            disabled={remove.isPending}
            onClick={() => remove.mutate(undefined)}
          >
            Nicht mehr überwachen
          </button>
        )}
      </div>
    </form>
  );
}
