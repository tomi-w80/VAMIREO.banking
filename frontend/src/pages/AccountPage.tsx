import { useQuery } from "@tanstack/react-query";
import { useRef, useState, type FormEvent } from "react";
import { api } from "../api/client";
import { useAction } from "../api/hooks";
import type { NotificationPreference } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { moneyInput, parseMoney } from "../components/money";
import { Avatar } from "../components/shell/Topbar";
import { useTheme } from "../components/shell/theme";
import { Alert, ErrorAlert, Field } from "../components/ui";
import { PasswordForm, RecoveryCodes } from "./LoginPage";
import { PasskeyCard } from "./PasskeyCard";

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
      <PasskeyCard />
      <SecondFactorCard />
    </>
  );
}

/** Hinweise in der Glocke und auf Wunsch per E-Mail, je Art einstellbar (TA-K04, B-N-01, B-N-02). */
function NotificationCard({ hasMail }: { hasMail: boolean }) {
  const q = useQuery({
    queryKey: ["notification-preferences"],
    queryFn: () => api.get<NotificationPreference[]>("/notifications/preferences"),
  });
  if (q.data?.length === 0) return null;
  return (
    <section className="card" aria-labelledby="benachrichtigungen">
      <h2 id="benachrichtigungen">Benachrichtigungen</h2>
      <p className="muted">
        Hinweise erscheinen in der Glocke, auf Wunsch auch per E-Mail. E-Mails enthalten keine Kontonummern,
        Beträge oder Namen. Kontostand und fällige Auszüge stellen Sie auf der Seite des Kontos ein.
      </p>
      {!hasMail && <Alert>Für Sie ist keine E-Mail-Adresse hinterlegt.</Alert>}
      <ErrorAlert error={q.error} />
      <ul className="plain notice-list">
        {q.data?.map((p) => (
          <PreferenceRow key={p.type} p={p} hasMail={hasMail} />
        ))}
      </ul>
    </section>
  );
}

function PreferenceRow({ p: saved, hasMail }: { p: NotificationPreference; hasMail: boolean }) {
  // Die neue Auswahl gilt in der Ansicht sofort; schlägt das Speichern fehl, springt sie mit einer Meldung zurück
  const [p, setP] = useState(saved);
  const [text, setText] = useState(p.amount ? moneyInput(p.amount) : "");
  const [error, setError] = useState<string>();
  const save = useAction(
    (v: Partial<NotificationPreference>) =>
      api.put(`/notifications/preferences/${p.type}`, {
        email: p.email,
        enabled: p.enabled,
        amount: p.amount,
        ...v,
      }),
    [["notification-preferences"]],
  );
  const change = (v: Partial<NotificationPreference>) => {
    setP({ ...p, ...v });
    save.mutate(v, { onError: () => setP(p) });
  };
  const applyAmount = () => {
    const amount = text.trim() ? parseMoney(text) : null;
    const ok = !text.trim() || (amount !== null && !amount.startsWith("-") && /[1-9]/.test(amount));
    setError(ok ? undefined : "Betrag über 0, zum Beispiel 500,00");
    if (ok && amount !== p.amount) change({ amount });
  };
  return (
    <li>
      <strong>{p.label}</strong>
      {p.type === "large_debit" && (
        <Field
          label="Ab Betrag in Euro"
          inputMode="decimal"
          autoComplete="off"
          value={text}
          error={error}
          hint="Leer: kein Hinweis"
          onChange={(e) => setText(e.target.value)}
          onBlur={applyAmount}
          onKeyDown={(e) => e.key === "Enter" && applyAmount()}
        />
      )}
      {p.optional && (
        <label className="check">
          <input
            type="checkbox"
            aria-label={`${p.label}: Glocke`}
            checked={p.enabled}
            disabled={save.isPending}
            onChange={(e) => change({ enabled: e.target.checked })}
          />
          <span>Glocke</span>
        </label>
      )}
      <label className="check">
        <input
          type="checkbox"
          aria-label={`${p.label}: E-Mail`}
          checked={p.email && p.enabled}
          disabled={!hasMail || !p.enabled || save.isPending}
          onChange={(e) => change({ email: e.target.checked })}
        />
        <span>E-Mail</span>
      </label>
      <ErrorAlert error={save.error} />
    </li>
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
        Gilt für alle Personen bei jeder Anmeldung mit Passwort. Für ein neues Smartphone setzt die
        Systemadministration sie zurück, dabei entfallen auch die Geräte für den Fingerabdruck; danach richten
        Sie sie bei der nächsten Anmeldung neu ein.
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
