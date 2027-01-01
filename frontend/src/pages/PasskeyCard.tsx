import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "../api/client";
import { useAction } from "../api/hooks";
import type { PasskeyList } from "../api/types";
import { addPasskey, deviceName, passkeysUsable } from "../auth/passkey";
import { formatDate, formatDateTime } from "../components/format";
import { Alert, ErrorAlert, Field, Loading, useConfirm } from "../components/ui";

const KEY = ["passkeys"];

/** Eigene Geräte für die Anmeldung mit Fingerabdruck, Gesicht oder Gerätesperre (B-X-08). */
export function PasskeyCard() {
  const q = useQuery({ queryKey: KEY, queryFn: () => api.get<PasskeyList>("/auth/passkeys") });
  const [message, setMessage] = useState<string | null>(null);
  const { confirm, element: dialog } = useConfirm();
  const remove = useAction((id: string) => api.del(`/auth/passkeys/${id}`), [KEY]);
  const d = q.data;

  async function drop(id: string, name: string) {
    setMessage(null);
    if (
      !(await confirm(
        `„${name}“ entfernen? Das Gerät wird abgemeldet und kann sich nicht mehr mit Fingerabdruck anmelden.`,
      ))
    )
      return;
    await remove.mutateAsync(id).then(
      () =>
        setMessage(
          `„${name}“ wurde entfernt. Löschen Sie den Passkey zusätzlich in den Einstellungen des Geräts.`,
        ),
      () => undefined,
    );
  }

  return (
    <section className="card" aria-labelledby="fingerabdruck">
      <h2 id="fingerabdruck">Anmeldung mit Fingerabdruck</h2>
      <p className="muted">
        Ersetzt auf eingerichteten Geräten Passwort und Code. Sie bestätigen mit Fingerabdruck, Gesicht oder
        Gerätesperre. Ihr Fingerabdruck verlässt das Gerät nicht.
      </p>
      {dialog}
      {message && <Alert kind="ok">{message}</Alert>}
      <ErrorAlert error={q.error ?? remove.error} />
      {q.isPending && <Loading />}
      {d && d.items.length > 0 && (
        <ul className="plain notice-list">
          {d.items.map((p) => (
            <li key={p.id}>
              <span className="passkey">
                <strong>{p.name}</strong>
                <span className="muted">
                  Eingerichtet am {formatDate(p.created_at)}
                  {p.last_used_at
                    ? `, zuletzt genutzt ${formatDateTime(p.last_used_at)}`
                    : ", noch nicht genutzt"}
                  {p.synced && ". Wird im Konto des Geräts gesichert (Google, Apple oder Passwortmanager)"}
                </span>
                {p.host !== d.host && (
                  <span className="badge warn">Gilt nur für die frühere Adresse {p.host}</span>
                )}
              </span>
              <button
                className="btn"
                type="button"
                aria-label={`${p.name} entfernen`}
                disabled={remove.isPending}
                onClick={() => void drop(p.id, p.name)}
              >
                Entfernen
              </button>
            </li>
          ))}
        </ul>
      )}
      {d && <AddDevice list={d} onAdded={(name) => setMessage(`„${name}“ ist eingerichtet.`)} />}
    </section>
  );
}

function AddDevice({ list, onAdded }: { list: PasskeyList; onAdded: (name: string) => void }) {
  const [name, setName] = useState(deviceName);
  const [code, setCode] = useState("");
  const add = useAction((v: { name: string; code: string }) => addPasskey(v.name, v.code), [KEY]);
  if (!list.allowed)
    return (
      <Alert>
        Mit Verwaltungsrechten nicht möglich: Die Verwaltung verlangt immer Passwort und Code. Nutzen Sie für
        den Alltag ein eigenes Benutzerkonto ohne diese Rechte.
      </Alert>
    );
  if (!list.host)
    return (
      <Alert>
        Noch nicht verfügbar: Die Systemadministration muss unter sys → Einstellungen die öffentliche
        HTTPS-Adresse der Anwendung eintragen, mit einem Namen statt einer IP-Adresse.
      </Alert>
    );
  if (!passkeysUsable(list.host))
    return (
      <Alert>
        {window.location.hostname === list.host
          ? "Dieser Browser unterstützt die Anmeldung mit Fingerabdruck nicht oder die Verbindung ist nicht sicher."
          : `Zum Einrichten öffnen Sie die Anwendung unter ${list.host}.`}
      </Alert>
    );

  async function submit(e: FormEvent) {
    e.preventDefault();
    const label = name.trim();
    const r = await add.mutateAsync({ name: label, code }).catch(() => null);
    setCode("");
    if (r) onAdded(r.name);
  }
  return (
    <form onSubmit={submit}>
      <h3>Dieses Gerät einrichten</h3>
      <ErrorAlert error={add.error} />
      <Field
        label="Bezeichnung des Geräts"
        value={name}
        maxLength={60}
        onChange={(e) => setName(e.target.value)}
        required
      />
      <Field
        label="Aktueller Code aus der App"
        inputMode="numeric"
        autoComplete="one-time-code"
        hint="Jeder Code gilt nur einmal. Warten Sie direkt nach der Anmeldung auf den nächsten."
        value={code}
        onChange={(e) => setCode(e.target.value)}
        required
      />
      <button
        className="btn primary"
        type="submit"
        disabled={code.length < 6 || !name.trim() || add.isPending}
      >
        {add.isPending ? "Bitte am Gerät bestätigen …" : "Fingerabdruck einrichten"}
      </button>
    </form>
  );
}
