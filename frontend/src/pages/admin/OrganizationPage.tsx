import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { Organization } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { Logo } from "../../components/Logo";
import {
  Alert,
  ErrorAlert,
  Field,
  Loading,
  ReadOnlyScope,
  fieldError,
  useConfirm,
} from "../../components/ui";

/** sys → Organisation: Stammdaten des Haushalts und Logo (TA-O01–O05). */
export function OrganizationPage() {
  const { can } = useAuth();
  const [saved, setSaved] = useState(false);
  const org = useQuery({
    queryKey: ["organization"],
    queryFn: () => api.get<Organization>("/admin/organization"),
  });
  if (org.isLoading) return <Loading />;
  if (!org.data) return <ErrorAlert error={org.error} />;
  return (
    <>
      <div className="page-head">
        <h1>Organisation</h1>
      </div>
      <ReadOnlyScope editable={can("system.org.manage")}>
        <OrganizationForm key={org.data.version} org={org.data} saved={saved} setSaved={setSaved} />
        <LogoCard custom={org.data.logo_custom} />
      </ReadOnlyScope>
    </>
  );
}

type FormState = Omit<Organization, "version" | "logo_custom">;

function OrganizationForm({
  org,
  saved,
  setSaved,
}: {
  org: Organization;
  saved: boolean;
  setSaved: (v: boolean) => void;
}) {
  const { refresh } = useAuth();
  const { version, logo_custom: _logo, ...initial } = org;
  void _logo;
  const [f, setF] = useState<FormState>(initial);
  const save = useAction((body: object) => api.put("/admin/organization", body), [["organization"]]);
  const err = (k: string) => fieldError(save.error, k);
  const text = (k: keyof FormState) => ({
    value: (f[k] as string | null) ?? "",
    error: err(k),
    onChange: (e: React.ChangeEvent<HTMLInputElement>) => {
      setF({ ...f, [k]: e.target.value });
      setSaved(false);
    },
  });
  async function submit(e: FormEvent) {
    e.preventDefault();
    // Leere Felder werden als „nicht angegeben“ gespeichert
    const values = Object.fromEntries(
      Object.entries(f).map(([k, v]) => [k, typeof v === "string" && v.trim() === "" ? null : v]),
    );
    values.name = f.name;
    values.country = f.country;
    if (
      await save.mutateAsync({ version, values }).then(
        () => true,
        () => false,
      )
    ) {
      setSaved(true);
      void refresh(); // Name in der Kopfzeile
    }
  }
  return (
    <form className="card" onSubmit={submit}>
      {saved && <Alert kind="ok">Gespeichert.</Alert>}
      <ErrorAlert error={save.error} />
      <fieldset>
        <legend>Haushalt</legend>
        <div className="grid grid-2">
          <Field label="Name" required maxLength={200} {...text("name")} hint="z. B. „Familie Mustermann“" />
          <Field
            label="Kurzname"
            maxLength={60}
            {...text("short_name")}
            hint="Erscheint in der Kopfzeile, wenn angegeben"
          />
          <Field label="Straße und Hausnummer" maxLength={300} {...text("street")} />
          <Field label="PLZ" maxLength={20} inputMode="numeric" {...text("postal_code")} />
          <Field label="Ort" maxLength={200} {...text("city")} />
          <Field label="Telefon" type="tel" maxLength={50} {...text("phone")} />
          <Field
            label="E-Mail"
            type="email"
            {...text("email")}
            hint="Platzhalter {{haushalt}} nutzt den Namen"
          />
          <Field label="Website" maxLength={200} {...text("website")} />
        </div>
      </fieldset>
      <button className="btn primary" type="submit" disabled={save.isPending}>
        Speichern
      </button>
    </form>
  );
}

/** TA-O02: Logo mit Vorschau vor dem Speichern und Zurücksetzen auf das VAMIREO-Logo. */
function LogoCard({ custom }: { custom: boolean }) {
  const { refresh } = useAuth();
  const { confirm, element } = useConfirm();
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);
  const upload = useAction(
    (f: File) => {
      const fd = new FormData();
      fd.append("file", f);
      return api.put("/admin/organization/logo", fd);
    },
    [["organization"]],
  );
  const reset = useAction(() => api.del("/admin/organization/logo"), [["organization"]]);
  // Vorschau-Adresse beim Auswählen erzeugen und beim Verwerfen bzw. Verlassen freigeben
  const previewRef = useRef<string | null>(null);
  const choose = (f: File | null) => {
    if (previewRef.current) URL.revokeObjectURL(previewRef.current);
    previewRef.current = f ? URL.createObjectURL(f) : null;
    setFile(f);
    setPreview(previewRef.current);
  };
  useEffect(
    () => () => {
      if (previewRef.current) URL.revokeObjectURL(previewRef.current);
    },
    [],
  );
  const done = async (text: string) => {
    choose(null);
    setMsg(text);
    await refresh();
  };
  return (
    <section className="card" aria-labelledby="logo-titel">
      {element}
      <h2 id="logo-titel">Logo</h2>
      <p className="muted">
        Ohne eigenes Logo erscheint das VAMIREO.banking-Logo. Ein eigenes Logo (PNG, JPEG oder WEBP, höchstens
        1 MB; kein SVG) erscheint oben links in der Kopfzeile und auf der Anmeldeseite.
      </p>
      {msg && <Alert kind="ok">{msg}</Alert>}
      {localError && <Alert kind="error">{localError}</Alert>}
      <ErrorAlert error={upload.error ?? reset.error} />
      <div className="row">
        <div>
          <div className="small muted">Aktuell</div>
          <div className="logo-preview">
            <Logo />
          </div>
        </div>
        {preview && (
          <div>
            <div className="small muted">Vorschau (noch nicht gespeichert)</div>
            <div className="logo-preview">
              <span className="logo-frame custom">
                <img src={preview} alt="Vorschau des neuen Logos" />
              </span>
            </div>
          </div>
        )}
      </div>
      <div className="row">
        <input
          type="file"
          accept="image/png,image/jpeg,image/webp"
          className="sr-only"
          id="logo-file"
          onChange={(e) => {
            const chosen = e.target.files?.[0] ?? null;
            e.target.value = "";
            setMsg(null);
            setLocalError(null);
            if (chosen && chosen.size > 1_000_000) {
              setLocalError("Die Datei ist größer als 1 MB.");
              return;
            }
            choose(chosen);
          }}
        />
        <label htmlFor="logo-file" className="btn">
          Datei auswählen
        </label>
        {file && (
          <>
            <button
              className="btn primary"
              disabled={upload.isPending}
              onClick={async () => {
                if (
                  await upload.mutateAsync(file).then(
                    () => true,
                    () => false,
                  )
                )
                  await done("Logo übernommen.");
              }}
            >
              Logo übernehmen
            </button>
            <button className="btn" onClick={() => choose(null)}>
              Verwerfen
            </button>
          </>
        )}
        {custom && !file && (
          <button
            className="btn"
            onClick={async () => {
              if (await confirm("Eigenes Logo entfernen und das VAMIREO-Logo verwenden?"))
                if (
                  await reset.mutateAsync(undefined).then(
                    () => true,
                    () => false,
                  )
                )
                  await done("Das VAMIREO-Logo wird wieder verwendet.");
            }}
          >
            VAMIREO-Logo wiederherstellen
          </button>
        )}
      </div>
    </section>
  );
}
