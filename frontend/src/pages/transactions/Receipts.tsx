import { Suspense, lazy, useRef, useState } from "react";
import { API, ApiError, api } from "../../api/client";
import { BOOKING_DATA, useAction } from "../../api/hooks";
import type { Receipt, Transaction } from "../../api/types";
import { formatBytes } from "../../components/format";
import { Alert, Loading } from "../../components/ui";

const PdfView = lazy(() => import("../../components/PdfView"));

/** Belege einer Buchung ansehen, anhängen und löschen (B-C-10). */
export function Receipts({
  transaction: t,
  editable,
  disabled = false,
  onChanged,
}: {
  transaction: Transaction;
  editable: boolean;
  /** Während das Formular speichert, darf sich der Stand der Buchung nicht ändern. */
  disabled?: boolean;
  onChanged: (t: Transaction) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [asking, setAsking] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [failed, setFailed] = useState<string[]>([]);
  const change = useAction((v: () => Promise<Transaction>) => v(), BOOKING_DATA);
  const busy = change.isPending || disabled;
  const canAdd = editable && !t.pending;

  async function upload(files: File[]) {
    setMessage("");
    const problems: string[] = [];
    let added = 0;
    for (const file of files) {
      const form = new FormData();
      form.append("file", file);
      try {
        onChanged(
          await change.mutateAsync(() => api.post<Transaction>(`/transactions/${t.id}/receipts`, form)),
        );
        added++;
      } catch (e) {
        problems.push(`${file.name}: ${e instanceof ApiError ? e.message : "Unbekannter Fehler"}`);
      }
    }
    if (input.current) input.current.value = "";
    setFailed(problems);
    if (added) setMessage(added === 1 ? "Der Beleg ist angehängt." : `${added} Belege sind angehängt.`);
  }
  async function remove(r: Receipt) {
    setMessage("");
    setFailed([]);
    try {
      onChanged(await change.mutateAsync(() => api.del<Transaction>(`/receipts/${r.id}`)));
      setAsking(null);
      setMessage("Der Beleg wurde gelöscht.");
    } catch (e) {
      setFailed([e instanceof ApiError ? e.message : "Unbekannter Fehler"]);
    }
  }
  if (!canAdd && t.receipts.length === 0) return null;
  return (
    <section className="receipts" aria-labelledby="belege">
      <h3 id="belege">Belege</h3>
      <div aria-live="polite">
        {message && <Alert kind="ok">{message}</Alert>}
        {failed.map((f) => (
          <Alert key={f} kind="error">
            {f}
          </Alert>
        ))}
      </div>
      <ul className="plain">
        {t.receipts.map((r) => (
          <li key={r.id}>
            <div className="row space-between">
              <span className="file-title">
                {r.file_name} <span className="small muted">{formatBytes(r.file_size)}</span>
              </span>
              <span className="row">
                <button
                  type="button"
                  className="btn small"
                  aria-expanded={open === r.id}
                  aria-label={`${r.file_name} ${open === r.id ? "ausblenden" : "ansehen"}`}
                  onClick={() => setOpen(open === r.id ? null : r.id)}
                >
                  {open === r.id ? "Ausblenden" : "Ansehen"}
                </button>
                <a
                  className="btn small"
                  href={`${API}/receipts/${r.id}/file`}
                  download
                  aria-label={`${r.file_name} herunterladen`}
                >
                  Herunterladen
                </a>
                {editable && (
                  <button
                    type="button"
                    className="btn small danger"
                    disabled={busy}
                    aria-label={`${r.file_name} ${asking === r.id ? "wirklich löschen" : "löschen"}`}
                    onClick={() => (asking === r.id ? void remove(r) : setAsking(r.id))}
                  >
                    {asking === r.id ? "Wirklich löschen" : "Löschen"}
                  </button>
                )}
              </span>
            </div>
            {open === r.id &&
              (r.mime === "application/pdf" ? (
                <Suspense fallback={<Loading />}>
                  <PdfView path={`/receipts/${r.id}/file`} name={r.file_name} />
                </Suspense>
              ) : (
                <img className="receipt-image" src={`${API}/receipts/${r.id}/file`} alt={r.file_name} />
              ))}
          </li>
        ))}
      </ul>
      {canAdd && (
        <div className="field">
          <label htmlFor="belegdatei">Beleg anhängen</label>
          <input
            id="belegdatei"
            ref={input}
            type="file"
            multiple
            accept=".pdf,.jpg,.jpeg,.png,.webp"
            disabled={busy}
            aria-describedby="belegdatei-hint"
            onChange={(e) => {
              const files = [...(e.target.files ?? [])];
              if (files.length > 0) void upload(files);
            }}
          />
          <span id="belegdatei-hint" className="hint">
            PDF, JPEG, PNG oder WebP bis 10 MB. Wird sofort gespeichert.
          </span>
        </div>
      )}
    </section>
  );
}
