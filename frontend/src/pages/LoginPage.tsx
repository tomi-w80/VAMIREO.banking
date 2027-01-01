import { useEffect, useRef, useState, type FormEvent } from "react";
import { NO_AUTO_WINDOWS_LOGIN, api, windowsLogin } from "../api/client";
import type { Me } from "../api/types";
import { passkeyLogin, passkeysUsable } from "../auth/passkey";
import { useAuth } from "../auth/AuthContext";
import { Logo } from "../components/Logo";
import { Alert, ErrorAlert, Field } from "../components/ui";

export function AuthFrame({ title, children }: { title: string; children: React.ReactNode }) {
  const { branding } = useAuth();
  return (
    <div className="auth-page">
      <main className="auth-card">
        <Logo />
        <h1>{title}</h1>
        {children}
        <p className="auth-foot">
          {branding?.product_name} {branding?.version}
        </p>
      </main>
    </div>
  );
}

export function LoginPage() {
  const { setMe, notice, branding } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [windowsBusy, setWindowsBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [passkeyBusy, setPasskeyBusy] = useState(false);
  const autoTried = useRef(false);

  async function tryWindows() {
    setWindowsBusy(true);
    setError(null);
    try {
      sessionStorage.removeItem(NO_AUTO_WINDOWS_LOGIN);
      setMe(await windowsLogin<Me>());
    } catch (err) {
      setError(err);
    } finally {
      setWindowsBusy(false);
    }
  }

  async function tryPasskey() {
    setPasskeyBusy(true);
    setError(null);
    try {
      setMe(await passkeyLogin());
    } catch (err) {
      setError(err);
    } finally {
      setPasskeyBusy(false);
    }
  }

  useEffect(() => {
    if (autoTried.current || !branding?.windows_login_auto) return;
    autoTried.current = true;
    if (sessionStorage.getItem(NO_AUTO_WINDOWS_LOGIN)) return;
    // Automatischer Versuch: still scheitern, die Passwortanmeldung bleibt einfach stehen.
    windowsLogin<Me>().then(setMe, () => undefined);
  }, [branding?.windows_login_auto, setMe]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      setMe(await api.post<Me>("/auth/login", { username, password }));
    } catch (err) {
      setError(err);
      setPassword("");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthFrame title="Anmelden">
      {notice && !error && <Alert kind="warn">{notice}</Alert>}
      <ErrorAlert error={error} />
      {passkeysUsable(branding?.passkey_host) && (
        <div className="windows-login">
          <button
            className="btn primary"
            type="button"
            disabled={passkeyBusy || busy}
            onClick={() => void tryPasskey()}
          >
            {passkeyBusy ? "Bitte am Gerät bestätigen …" : "Mit Fingerabdruck anmelden"}
          </button>
          <span className="hint">
            Auch mit Gesicht oder Gerätesperre. Einmal vorher in den Benutzereinstellungen einrichten.
          </span>
          <p className="or-divider" aria-hidden="true">
            oder
          </p>
        </div>
      )}
      {branding?.windows_login && (
        <div className="windows-login">
          <button
            className="btn primary"
            type="button"
            disabled={windowsBusy || busy}
            onClick={() => void tryWindows()}
          >
            {windowsBusy ? "Windows-Anmeldung läuft …" : "Mit Windows-Anmeldung anmelden"}
          </button>
          <span className="hint">
            Auf Rechnern und Terminalservern der Domäne ohne erneute Passworteingabe.
          </span>
          <p className="or-divider" aria-hidden="true">
            oder
          </p>
        </div>
      )}
      <form onSubmit={submit} noValidate>
        <Field
          label="Benutzername"
          name="username"
          autoComplete="username"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          required
        />
        <Field
          label="Passwort"
          name="password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />
        <button className="btn primary" type="submit" disabled={busy || !username || !password}>
          {busy ? "Anmeldung läuft …" : "Anmelden"}
        </button>
      </form>
    </AuthFrame>
  );
}

export function MfaVerifyPage() {
  const { setMe, logout } = useAuth();
  const [code, setCode] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      setMe(await api.post<Me>("/auth/mfa/verify", { code }));
    } catch (err) {
      setError(err);
      setCode("");
    } finally {
      setBusy(false);
    }
  }
  return (
    <AuthFrame title="Zwei-Faktor-Anmeldung">
      <p>
        Geben Sie den sechsstelligen Code aus Ihrer Authenticator-App ein. Alternativ können Sie einen
        Wiederherstellungscode verwenden.
      </p>
      <ErrorAlert error={error} />
      <form onSubmit={submit}>
        <Field
          label="Code"
          name="code"
          inputMode="numeric"
          autoComplete="one-time-code"
          value={code}
          onChange={(e) => setCode(e.target.value)}
          autoFocus
          required
        />
        <div className="row">
          <button className="btn primary" type="submit" disabled={busy || code.length < 6}>
            Bestätigen
          </button>
          <button className="btn" type="button" onClick={() => void logout()}>
            Abbrechen
          </button>
        </div>
      </form>
    </AuthFrame>
  );
}

/** Wiederherstellungscodes, die nur einmal angezeigt werden (TA-P02). */
export function RecoveryCodes({ codes, onDone }: { codes: string[]; onDone: () => void }) {
  return (
    <div className="stack">
      <p>
        <strong>Wiederherstellungscodes:</strong> Bewahren Sie diese Codes sicher auf. Jeder Code kann einmal
        verwendet werden, falls Ihr Gerät nicht verfügbar ist. Sie werden nur jetzt angezeigt.
      </p>
      <ul className="codes">
        {codes.map((c) => (
          <li key={c}>{c}</li>
        ))}
      </ul>
      <button className="btn primary" type="button" onClick={onDone}>
        Codes gesichert – weiter
      </button>
    </div>
  );
}

export function MfaSetup({ onDone }: { onDone: () => void }) {
  const [setup, setSetup] = useState<{ secret: string; qr_svg: string } | null>(null);
  const [codes, setCodes] = useState<string[] | null>(null);
  const [code, setCode] = useState("");
  const [error, setError] = useState<unknown>(null);

  async function start() {
    setError(null);
    try {
      setSetup(await api.post("/auth/mfa/setup"));
    } catch (err) {
      setError(err);
    }
  }
  async function enable(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const r = await api.post<{ recovery_codes: string[] }>("/auth/mfa/enable", { code });
      setCodes(r.recovery_codes);
    } catch (err) {
      setError(err);
    }
  }

  if (codes)
    return (
      <div className="stack">
        <Alert kind="ok">Die Zwei-Faktor-Anmeldung ist eingerichtet.</Alert>
        <RecoveryCodes codes={codes} onDone={onDone} />
      </div>
    );

  return (
    <div className="stack">
      <ErrorAlert error={error} />
      {!setup ? (
        <>
          <p>
            Zum Schutz Ihrer Finanzdaten ist die Zwei-Faktor-Anmeldung für alle Personen vorgeschrieben. Sie
            benötigen eine Authenticator-App auf dem Smartphone und geben bei der Anmeldung den Code ein.
            Danach können Sie in den Benutzereinstellungen auch die Anmeldung mit Fingerabdruck einrichten.
          </p>
          <button className="btn primary" onClick={() => void start()}>
            Einrichtung starten
          </button>
        </>
      ) : (
        <form onSubmit={enable}>
          <p>
            Scannen Sie den QR-Code mit Ihrer Authenticator-App und geben Sie anschließend den angezeigten
            Code ein.
          </p>
          <div className="qr" aria-hidden="true" dangerouslySetInnerHTML={{ __html: setup.qr_svg }} />
          <p className="muted">
            Manuelle Eingabe: <code>{setup.secret}</code>
          </p>
          <Field
            label="Code aus der App"
            inputMode="numeric"
            autoComplete="one-time-code"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            required
          />
          <button className="btn primary" type="submit" disabled={code.length < 6}>
            Aktivieren
          </button>
        </form>
      )}
    </div>
  );
}

export function MfaSetupPage() {
  const { refresh, logout } = useAuth();
  return (
    <AuthFrame title="Zwei-Faktor-Anmeldung einrichten">
      <MfaSetup onDone={() => void refresh()} />
      <p>
        <button className="btn link" onClick={() => void logout()}>
          Abmelden
        </button>
      </p>
    </AuthFrame>
  );
}

export function PasswordForm({ onDone }: { onDone: () => void }) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [repeat, setRepeat] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [ok, setOk] = useState(false);
  const mismatch = repeat.length > 0 && next !== repeat;
  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api.post("/auth/password", { current_password: current, new_password: next });
      setOk(true);
      setCurrent("");
      setNext("");
      setRepeat("");
      onDone();
    } catch (err) {
      setError(err);
    }
  }
  return (
    <form onSubmit={submit}>
      {ok && <Alert kind="ok">Ihr Passwort wurde geändert.</Alert>}
      <ErrorAlert error={error} />
      <Field
        label="Aktuelles Passwort"
        type="password"
        autoComplete="current-password"
        value={current}
        onChange={(e) => setCurrent(e.target.value)}
        required
      />
      <Field
        label="Neues Passwort"
        type="password"
        autoComplete="new-password"
        hint="Mindestens 12 Zeichen; nicht den Benutzernamen enthalten."
        value={next}
        onChange={(e) => setNext(e.target.value)}
        required
      />
      <Field
        label="Neues Passwort wiederholen"
        type="password"
        autoComplete="new-password"
        value={repeat}
        error={mismatch ? "Die Passwörter stimmen nicht überein." : undefined}
        onChange={(e) => setRepeat(e.target.value)}
        required
      />
      <button className="btn primary" type="submit" disabled={!current || !next || next !== repeat}>
        Passwort ändern
      </button>
    </form>
  );
}

export function PasswordChangePage() {
  const { refresh, logout } = useAuth();
  return (
    <AuthFrame title="Passwort ändern">
      <p>Bitte vergeben Sie ein neues Passwort, bevor Sie fortfahren.</p>
      <PasswordForm onDone={() => void refresh()} />
      <p>
        <button className="btn link" onClick={() => void logout()}>
          Abmelden
        </button>
      </p>
    </AuthFrame>
  );
}
