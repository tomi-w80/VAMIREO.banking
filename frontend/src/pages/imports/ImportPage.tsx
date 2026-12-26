import { useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ApiError, api } from "../../api/client";
import { BOOKING_DATA, useAccounts, useImports } from "../../api/hooks";
import type { ImportDetail, StatementImport } from "../../api/types";
import { formatBytes, formatDateTime } from "../../components/format";
import { Alert, ErrorAlert, Loading, SelectField } from "../../components/ui";

const STATUS: Record<StatementImport["status"], { label: string; kind: string }> = {
  preview: { label: "Zu prüfen", kind: "warn" },
  applied: { label: "Übernommen", kind: "ok" },
  filed: { label: "Abgelegt", kind: "" },
};

/** Kontoauszüge hochladen (B-I-01); gebucht wird erst nach der Vorschau. */
export function ImportPage() {
  const accounts = useAccounts();
  const imports = useImports();
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [failed, setFailed] = useState<{ name: string; message: string }[]>([]);
  const [done, setDone] = useState(0);
  if (accounts.isLoading) return <Loading />;
  if (!accounts.data) return <ErrorAlert error={accounts.error} />;
  const editable = accounts.data.accounts.filter((a) => a.level !== "view" && !a.archived_at);
  const account = params.get("konto") ?? "";

  async function upload(files: File[]) {
    setFailed([]);
    setDone(0);
    const problems: { name: string; message: string }[] = [];
    const created: ImportDetail[] = [];
    for (const [i, file] of files.entries()) {
      setBusy(
        files.length === 1
          ? `„${file.name}“ wird geprüft …`
          : `Datei ${i + 1} von ${files.length} wird geprüft …`,
      );
      const form = new FormData();
      form.append("file", file);
      if (account) form.append("account_id", account);
      try {
        created.push(await api.post<ImportDetail>("/imports", form));
      } catch (e) {
        problems.push({ name: file.name, message: e instanceof ApiError ? e.message : "Unbekannter Fehler" });
      }
    }
    setBusy(null);
    if (input.current) input.current.value = "";
    BOOKING_DATA.forEach((queryKey) => qc.invalidateQueries({ queryKey }));
    if (files.length === 1 && created[0]) navigate(`/import/${created[0].id}`);
    else {
      setFailed(problems);
      setDone(created.length);
    }
  }
  return (
    <>
      <div className="page-head">
        <h1>Auszüge importieren</h1>
      </div>
      {editable.length === 0 ? (
        <Alert>Es gibt kein Konto, in dem Sie buchen dürfen.</Alert>
      ) : (
        <section className="card" aria-label="Dateien wählen">
          <p className="muted">
            CSV, Excel (XLSX), CAMT (auch als ZIP) und MT940, je Datei bis 10 MB. Als PDF wird die
            „Transaktionsansicht“ der easybank-Kreditkarte gelesen; andere PDF-Auszüge werden nur beim Konto
            abgelegt. Sie sehen immer zuerst eine Vorschau.
          </p>
          <SelectField
            label="Konto"
            value={account}
            onChange={(v) => setParams(v ? { konto: v } : {}, { replace: true })}
            options={[
              { value: "", label: "Automatisch erkennen (anhand der IBAN)" },
              ...editable.map((a) => ({ value: a.id, label: a.name })),
            ]}
          />
          <div className="field">
            <label htmlFor="importdateien">Dateien</label>
            <input
              id="importdateien"
              ref={input}
              type="file"
              multiple
              accept=".csv,.txt,.xlsx,.xml,.zip,.sta,.mt940,.940,.pdf"
              disabled={busy !== null}
              onChange={(e) => {
                const files = [...(e.target.files ?? [])];
                if (files.length > 0) void upload(files);
              }}
            />
          </div>
          <div aria-live="polite">
            {busy && <p>{busy}</p>}
            {done > 0 && (
              <Alert kind="ok">
                {done === 1 ? "1 Datei wurde gelesen." : `${done} Dateien wurden gelesen.`} Bitte prüfen Sie
                die Vorschau.
              </Alert>
            )}
            {failed.map((f) => (
              <Alert key={f.name} kind="error">
                <strong>{f.name}:</strong> {f.message}
              </Alert>
            ))}
          </div>
        </section>
      )}
      <section className="card">
        <h2>Bisherige Dateien</h2>
        {imports.isLoading ? (
          <Loading />
        ) : !imports.data ? (
          <ErrorAlert error={imports.error} />
        ) : imports.data.length === 0 ? (
          <p className="muted">Noch keine Dateien.</p>
        ) : (
          <ul className="plain import-list">
            {imports.data.map((i) => (
              <li key={i.id}>
                <div>
                  <Link to={`/import/${i.id}`}>{i.file_name}</Link>{" "}
                  <span className={`badge ${STATUS[i.status].kind}`}>{STATUS[i.status].label}</span>
                  <div className="small muted">
                    {i.account_name} · {i.format_label} · {formatBytes(i.file_size)} ·{" "}
                    {formatDateTime(i.created_at)}
                    {i.status === "applied" &&
                      ` · ${i.transactions === 1 ? "1 Buchung" : `${i.transactions} Buchungen`}`}
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
