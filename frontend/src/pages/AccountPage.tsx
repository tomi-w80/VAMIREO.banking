import { useQuery } from "@tanstack/react-query";
import { useRef, useState, type FormEvent } from "react";
import { api } from "../api/client";
import { useAction } from "../api/hooks";
import type { NotificationPreference } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Avatar } from "../components/shell/Topbar";
import { useTheme } from "../components/shell/theme";
import { Alert, ErrorAlert, Field } from "../components/ui";
import { PasswordForm, RecoveryCodes } from "./LoginPage";

export function AccountPage() {
  const { me } = useAuth();
  if (!me) return null;
  const u = me.user;

  return (
    <>
      <div className="page-head">
        <h1>Benutzereinstellungen</h1>
      </div>
      <section className="card">
        <h2>Profil</h2>
        <dl className="facts">
          <dt>Name</dt>
          <dd>{u.display_name}</dd>
          <dt>Benutzername</dt>
          <dd>{u.username}</dd>
          <dt>E-Mail</dt>
          <dd>{u.email ?? "–"}</dd>
          <dt>Kontotyp</dt>
          <dd>{u.account_type === "ldap" ? "AD-Konto (Active Directory)" : "Lokales Konto"}</dd>
        </dl>
        {u.account_type === "ldap" && (
          <p className="muted" style={{ marginTop: 12 }}>
            Name und E-Mail-Adresse werden aus dem Verzeichnisdienst übernommen.
          </p>
        )}
      </section>

      <div className="grid grid-2">
        <AvatarCard />
        <ThemeCard />
      </div>

      {u.account_type === "local" && (
        <section className="card">
          <h2>Passwort ändern</h2>
          <PasswordForm onDone={() => undefined} />
        </section>
      )}

      <NotificationCard hasMail={Boolean(u.email)} />
      <SecondFactorCard />
    </>
  );
}

/** E-Mail zusätzlich zur Glocke, je Art wählbar (TA-K04, B-N-01). */
function NotificationCard({ hasMail }: { hasMail: boolean }) {
  const q = useQuery({
    queryKey: ["notification-preferences"],
    queryFn: () => api.get<NotificationPreference[]>("/notifications/preferences"),
  });
  const save = useAction(
    (v: { type: string; email: boolean }) =>
      api.put(`/notifications/preferences/${v.type}`, { email: v.email }),
    [["notification-preferences"]],
  );
  if (q.data?.length === 0) return null;
  return (
    <section className="card" aria-labelledby="benachrichtigungen">
      <h2 id="benachrichtigungen">Benachrichtigungen per E-Mail</h2>
      <p className="muted">
        In der Glocke erscheinen Hinweise immer. E-Mails enthalten keine Kontonummern, Beträge oder Namen.
      </p>
      {!hasMail && <Alert>Für Sie ist keine E-Mail-Adresse hinterlegt.</Alert>}
      <ErrorAlert error={q.error ?? save.error} />
      {q.data?.map((p) => (
        <label className="check" key={p.type}>
          <input
            type="checkbox"
            checked={p.email}
            disabled={!hasMail || save.isPending}
            onChange={(e) => save.mutate({ type: p.type, email: e.target.checked })}
          />
          <span>{p.label}</span>
        </label>
      ))}
    </section>
  );
}

/** Zwei-Faktor ist für alle Pflicht und nicht abschaltbar (B-X-02); erneuern lassen sich nur die Ersatzcodes. */
function SecondFactorCard() {
  const [code, setCode] = useState("");
  const [codes, setCodes] = useState<string[] | null>(null);
  const renew = useAction(
    (value: string) => api.post<{ recovery_codes: string[] }>("/auth/mfa/recovery-codes", { code: value }),
    [],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const r = await renew.mutateAsync(code).catch(() => null);
    setCode("");
    if (r) setCodes(r.recovery_codes);
  }
  return (
    <section className="card">
      <h2>Zwei-Faktor-Anmeldung</h2>
      <p>
        <span className="badge ok">Aktiv</span>
      </p>
      <p className="muted">
        Gilt für alle Personen bei jeder Anmeldung. Für ein neues Smartphone setzt die Systemadministration
        sie zurück; danach richten Sie sie bei der nächsten Anmeldung neu ein.
      </p>
      {codes ? (
        <RecoveryCodes codes={codes} onDone={() => setCodes(null)} />
      ) : (
        <form onSubmit={submit}>
          <h3>Neue Wiederherstellungscodes</h3>
          <p className="muted">Die bisherigen Codes werden damit ungültig.</p>
          <ErrorAlert error={renew.error} />
          <Field
            label="Code aus der App"
            inputMode="numeric"
            autoComplete="one-time-code"
            value={code}
            onChange={(e) => setCode(e.target.value)}
          />
          <button className="btn" type="submit" disabled={code.length < 6 || renew.isPending}>
            Codes erzeugen
          </button>
        </form>
      )}
    </section>
  );
}

function AvatarCard() {
  const { me, refresh } = useAuth();
  const input = useRef<HTMLInputElement>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const upload = useAction(async (file: File) => {
    const body = new FormData();
    body.append("file", file);
    return api.put("/auth/me/avatar", body);
  }, []);
  const remove = useAction(() => api.del("/auth/me/avatar"), []);
  const hasAvatar = Boolean(me?.workspace?.avatar_url);
  return (
    <section className="card" aria-labelledby="profilbild">
      <h2 id="profilbild">Profilbild</h2>
      <p className="muted">
        Freiwillig. Das Bild erscheint in Ihrer Kopfzeile. PNG, JPG oder WEBP, höchstens 1 MB.
      </p>
      {msg && <Alert kind="ok">{msg}</Alert>}
      <ErrorAlert error={upload.error ?? remove.error} />
      <div className="row avatar-row">
        <Avatar size={72} />
        <input
          ref={input}
          id="avatar-file"
          type="file"
          className="sr-only"
          accept="image/png,image/jpeg,image/webp"
          tabIndex={-1}
          aria-labelledby="profilbild"
          onChange={async (e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (
              file &&
              (await upload.mutateAsync(file).then(
                () => true,
                () => false,
              ))
            ) {
              setMsg("Das Profilbild wurde gespeichert.");
              await refresh();
            }
          }}
        />
        <button
          className="btn"
          type="button"
          onClick={() => input.current?.click()}
          disabled={upload.isPending}
        >
          {hasAvatar ? "Anderes Bild wählen" : "Bild hochladen"}
        </button>
        {hasAvatar && (
          <button
            className="btn"
            type="button"
            disabled={remove.isPending}
            onClick={async () => {
              if (
                await remove.mutateAsync(undefined).then(
                  () => true,
                  () => false,
                )
              ) {
                setMsg("Das Profilbild wurde entfernt.");
                await refresh();
              }
            }}
          >
            Bild entfernen
          </button>
        )}
      </div>
    </section>
  );
}

function ThemeCard() {
  const [theme, setTheme] = useTheme();
  return (
    <section className="card" aria-labelledby="darstellung">
      <h2 id="darstellung">Darstellung</h2>
      <fieldset className="choice">
        <legend className="sr-only">Farbschema</legend>
        <label>
          <input type="radio" name="theme" checked={theme === "light"} onChange={() => setTheme("light")} />{" "}
          Hell
        </label>
        <label>
          <input type="radio" name="theme" checked={theme === "dark"} onChange={() => setTheme("dark")} />{" "}
          Dunkel
        </label>
        <label>
          <input type="radio" name="theme" checked={theme === "system"} onChange={() => setTheme("system")} />{" "}
          Wie das Gerät
        </label>
      </fieldset>
      <p className="muted">Kopfzeile und Seitennavigation bleiben im VAMIREO-Design.</p>
    </section>
  );
}
