import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { BankEntry, BankingSettings } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import {
  Alert,
  Dialog,
  ErrorAlert,
  Field,
  Loading,
  ReadOnlyScope,
  TextArea,
  fieldError,
  useConfirm,
} from "../../components/ui";

/** Sys → Banking: Produktnummer, Simulation, Bankenliste (B-F-01, B-F-13, B-F-15). */
export function BankingPage() {
  const { can } = useAuth();
  const settings = useQuery({
    queryKey: ["admin-banking", "settings"],
    queryFn: () => api.get<BankingSettings>("/admin/banking/settings"),
  });
  const banks = useQuery({
    queryKey: ["admin-banking", "banks"],
    queryFn: () => api.get<BankEntry[]>("/admin/banking/banks"),
  });
  const editable = can("system.banking.manage");
  if (settings.isLoading || banks.isLoading) return <Loading />;
  if (!settings.data || !banks.data) return <ErrorAlert error={settings.error ?? banks.error} />;
  return (
    <>
      <div className="page-head">
        <h1>Banken und FinTS</h1>
      </div>
      <ReadOnlyScope editable={editable}>
        <SettingsForm key={settings.data.version} s={settings.data} />
        <BankList banks={banks.data} editable={editable} />
      </ReadOnlyScope>
    </>
  );
}

function SettingsForm({ s }: { s: BankingSettings }) {
  const [product, setProduct] = useState("");
  const [remove, setRemove] = useState(false);
  const [simulation, setSimulation] = useState(s.simulation);
  const save = useAction((v: object) => api.put("/admin/banking/settings", v), [["admin-banking"], ["bank"]]);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    save.mutate({ version: s.version, product: remove ? "" : product.trim() || null, simulation });
  };
  return (
    <form className="card" onSubmit={submit} autoComplete="off">
      <h2>FinTS</h2>
      {!s.product_set && (
        <Alert kind="warn">
          Ohne eigene FinTS-Produktnummer ist kein Abruf bei echten Banken möglich. Sie ist kostenlos und wird
          bei der Deutschen Kreditwirtschaft beantragt (siehe Administrationshandbuch).
        </Alert>
      )}
      <ErrorAlert error={save.error} />
      <Field
        label="FinTS-Produktnummer"
        value={product}
        maxLength={25}
        autoComplete="off"
        disabled={remove}
        error={fieldError(save.error, "product")}
        onChange={(e) => setProduct(e.target.value)}
        hint={
          s.product_set
            ? `Gespeichert: ${s.product_masked}. Leer lassen, um sie beizubehalten.`
            : "Wird verschlüsselt gespeichert und nie wieder vollständig angezeigt."
        }
      />
      {s.product_set && (
        <label className="check">
          <input type="checkbox" checked={remove} onChange={(e) => setRemove(e.target.checked)} />
          <span>Produktnummer löschen</span>
        </label>
      )}
      <label className="check">
        <input type="checkbox" checked={simulation} onChange={(e) => setSimulation(e.target.checked)} />
        <span>
          Simulationsbank anbieten. Zum Ausprobieren ohne Bank: Konten und Umsätze sind erfunden, überall als
          Simulation gekennzeichnet und zählen nicht zum Gesamtsaldo.
        </span>
      </label>
      <button className="btn primary" type="submit" disabled={save.isPending}>
        Speichern
      </button>
    </form>
  );
}

function BankList({ banks, editable }: { banks: BankEntry[]; editable: boolean }) {
  const [edit, setEdit] = useState<BankEntry | "new" | null>(null);
  const { confirm, element } = useConfirm();
  const remove = useAction(
    (b: BankEntry) => api.del(`/admin/banking/banks/${b.id}?version=${b.version}`),
    [["admin-banking"]],
  );
  return (
    <section className="card" aria-labelledby="bankenliste">
      {element}
      <div className="page-head">
        <h2 id="bankenliste">Bankenliste</h2>
        {editable && (
          <button className="btn" onClick={() => setEdit("new")}>
            Bank hinzufügen
          </button>
        )}
      </div>
      <p className="muted">
        Die Anwendung verbindet sich nur mit den hier hinterlegten Adressen. Ändert sich eine Adresse oder
        Bankleitzahl, werden gespeicherte PINs dieser Bank gelöscht und ihre Zugänge angehalten.
      </p>
      <ErrorAlert error={remove.error} />
      <ul className="plain import-list">
        {banks.map((b) => (
          <li key={b.id}>
            <strong>{b.name}</strong> <span className="badge">BLZ {b.blz}</span>{" "}
            {b.kind === "simulation" && <span className="badge warn">Simulation</span>}{" "}
            {!b.is_active && <span className="badge warn">Ausgeschaltet</span>}
            <div className="small muted">
              {b.url || "Keine Verbindung nach außen"} ·{" "}
              {b.connections === 1 ? "1 Zugang" : `${b.connections} Zugänge`}
            </div>
            {editable && b.kind === "fints" && (
              <div className="row">
                <button className="btn small" aria-label={`${b.name} ändern`} onClick={() => setEdit(b)}>
                  Ändern
                </button>
                {b.connections === 0 && (
                  <button
                    className="btn small danger"
                    aria-label={`${b.name} löschen`}
                    disabled={remove.isPending}
                    onClick={async () => {
                      if (await confirm(`„${b.name}“ aus der Bankenliste löschen?`)) remove.mutate(b);
                    }}
                  >
                    Löschen
                  </button>
                )}
              </div>
            )}
          </li>
        ))}
      </ul>
      {edit && <BankDialog bank={edit === "new" ? null : edit} onClose={() => setEdit(null)} />}
    </section>
  );
}

function BankDialog({ bank, onClose }: { bank: BankEntry | null; onClose: () => void }) {
  const [f, setF] = useState({
    name: bank?.name ?? "",
    blz: bank?.blz ?? "",
    bic: bank?.bic ?? "",
    url: bank?.url ?? "https://",
    login_label: bank?.login_label ?? "Anmeldename",
    hint: bank?.hint ?? "",
    is_active: bank?.is_active ?? true,
  });
  const save = useAction(
    (v: object) =>
      bank
        ? api.put(`/admin/banking/banks/${bank.id}`, { ...v, version: bank.version })
        : api.post("/admin/banking/banks", v),
    [["admin-banking"], ["bank"]],
  );
  const field = (key: "name" | "blz" | "bic" | "url" | "login_label", label: string, max: number) => (
    <Field
      label={label}
      value={f[key]}
      maxLength={max}
      required={key !== "bic"}
      error={fieldError(save.error, key)}
      onChange={(e) => setF({ ...f, [key]: e.target.value })}
    />
  );
  return (
    <Dialog
      open
      title={bank ? `${bank.name} ändern` : "Bank hinzufügen"}
      onClose={onClose}
      footer={
        <>
          <button className="btn" type="button" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" form="bank" disabled={save.isPending}>
            Speichern
          </button>
        </>
      }
    >
      <form
        id="bank"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate(
            { ...f, bic: f.bic.trim() || null, hint: f.hint.trim() || null },
            { onSuccess: onClose },
          );
        }}
      >
        <ErrorAlert error={save.error} />
        {field("name", "Name", 100)}
        {field("blz", "Bankleitzahl", 8)}
        {field("bic", "BIC (optional)", 11)}
        {field("url", "FinTS-Adresse", 200)}
        {field("login_label", "Bezeichnung der Kennung", 60)}
        <TextArea
          label="Hinweis für die Einrichtung (optional)"
          value={f.hint}
          maxLength={500}
          onChange={(v) => setF({ ...f, hint: v })}
        />
        <label className="check">
          <input
            type="checkbox"
            checked={f.is_active}
            onChange={(e) => setF({ ...f, is_active: e.target.checked })}
          />
          <span>Bank steht zur Auswahl</span>
        </label>
      </form>
    </Dialog>
  );
}
