import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Suspense, lazy, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { API, ApiError, api } from "../../api/client";
import { BOOKING_DATA, useAction } from "../../api/hooks";
import type { ImportDecision, ImportDetail, ImportMapping, ImportRow } from "../../api/types";
import { formatDate, formatDateTime } from "../../components/format";
import { Alert, ErrorAlert, Loading, useConfirm } from "../../components/ui";
import { Money } from "../accounts/common";
import { CorrectedValues } from "../transactions/CorrectedValues";
import { CorrectionForm, type Correction } from "./CorrectionForm";
import { MappingForm } from "./MappingForm";

const PdfView = lazy(() => import("../../components/PdfView"));

const ACTIONS: Record<ImportRow["action"], { label: string; kind: string }> = {
  new: { label: "Neu", kind: "ok" },
  match: { label: "Schon von Hand erfasst", kind: "ok" },
  possible_duplicate: { label: "Vermutlich vorhanden", kind: "warn" },
  duplicate: { label: "Bereits vorhanden", kind: "" },
  pending: { label: "Vorgemerkt", kind: "" },
  outside: { label: "Liegt in der Zukunft", kind: "" },
  error: { label: "Nicht lesbar", kind: "err" },
};
const DECISIONS: Partial<Record<ImportRow["action"], [ImportDecision, string][]>> = {
  new: [
    ["import", "Übernehmen"],
    ["skip", "Auslassen"],
  ],
  match: [
    ["merge", "Zusammenführen"],
    ["import", "Zusätzlich buchen"],
    ["skip", "Auslassen"],
  ],
  possible_duplicate: [
    ["skip", "Auslassen"],
    ["import", "Trotzdem buchen"],
  ],
};
const VISIBLE = 200;
const bookings = (n: number) => (n === 1 ? "1 Buchung" : `${n} Buchungen`);

export function ImportDetailPage() {
  const { id = "" } = useParams();
  const qc = useQueryClient();
  const navigate = useNavigate();
  const { confirm, element } = useConfirm();
  const [checked, setChecked] = useState(false);
  const [limit, setLimit] = useState(VISIBLE);
  const [editing, setEditing] = useState<string | null>(null);
  const [showPdf, setShowPdf] = useState(true);
  const key = ["imports", "detail", id];
  const q = useQuery({ queryKey: key, queryFn: () => api.get<ImportDetail>(`/imports/${id}`) });
  const change = useAction(async (v: { method: "put" | "post" | "del"; path: string; body?: object }) => {
    try {
      const path = `/imports/${id}${v.path}`;
      const next = await (v.method === "del"
        ? api.del<ImportDetail>(path)
        : api[v.method]<ImportDetail>(path, v.body));
      qc.setQueryData(key, next);
      return next;
    } catch (e) {
      // Vorschau ist veraltet: neuen Stand zeigen, die Meldung bleibt stehen
      if (e instanceof ApiError && e.status === 409) void qc.invalidateQueries({ queryKey: key });
      throw e;
    }
  }, []);
  const remove = useAction(
    (version: number) => api.del(`/imports/${id}?version=${version}`),
    [["imports", "list"]],
  );
  if (q.isLoading) return <Loading />;
  const imp = q.data;
  if (!imp)
    return (
      <>
        <ErrorAlert error={q.error} />
        <Link to="/import">Zu den Importen</Link>
      </>
    );
  const edit = imp.level !== "view";
  const refreshBookings = () => BOOKING_DATA.forEach((queryKey) => qc.invalidateQueries({ queryKey }));
  const isPdf = imp.format === "pdf" || imp.file_name.toLowerCase().endsWith(".pdf");
  const pdf = isPdf && showPdf && imp.status !== "applied" && !imp.needs_mapping;
  const selected = (imp.counts.decision_import ?? 0) + (imp.counts.decision_merge ?? 0);
  const blocked = imp.errors.length > 0 || imp.needs_mapping || selected === 0;

  return (
    <>
      {element}
      <div className="page-head">
        <div>
          <h1 className="file-title">{imp.file_name}</h1>
          <p className="muted">
            <Link to={`/konten/${imp.account_id}`}>{imp.account_name}</Link> · {imp.format_label}
            {imp.period && ` · ${formatDate(imp.period[0])} bis ${formatDate(imp.period[1])}`}
          </p>
        </div>
        <a className="btn" href={`${API}/imports/${imp.id}/file`} download>
          Original herunterladen
        </a>
      </div>
      <ErrorAlert error={(editing ? null : change.error) ?? remove.error} />
      {imp.errors.map((t) => (
        <Alert key={t} kind="error">
          {t}
        </Alert>
      ))}
      {imp.status !== "applied" &&
        imp.warnings.map((t) => (
          <Alert key={t} kind="warn">
            {t}
          </Alert>
        ))}

      {imp.status === "filed" && (
        <Alert>
          Das PDF ist beim Konto abgelegt. Seine Umsätze lassen sich nicht auslesen; bitte erfassen Sie sie
          von Hand oder importieren Sie zusätzlich die CSV- oder Excel-Datei.
        </Alert>
      )}
      {imp.status === "filed" && (
        <section className="card" aria-label="Inhalt">
          <OriginalPdf imp={imp} />
        </section>
      )}

      {imp.status === "applied" && (
        <section className="card" aria-label="Ergebnis">
          <Alert kind="ok">
            {bookings(imp.transactions)} übernommen am {formatDateTime(imp.applied_at)}.
          </Alert>
          <Totals imp={imp} />
          <div className="row">
            <Link className="btn primary" to={`/konten/${imp.account_id}`}>
              Zum Konto
            </Link>
            {edit && imp.revert && (
              <button
                className="btn danger"
                disabled={change.isPending}
                onClick={async () => {
                  const r = imp.revert!;
                  const parts = [`${bookings(r.removed)} ${r.removed === 1 ? "wird" : "werden"} entfernt.`];
                  if (r.with_own_data)
                    parts.push(
                      `Bei ${r.with_own_data} davon gehen Ihr Name, Ihre Notiz oder Ihre Zuordnung verloren.`,
                    );
                  if (r.restored)
                    parts.push(
                      `${bookings(r.restored)} ${r.restored === 1 ? "wird" : "werden"} wieder zu Ihrer manuellen Buchung.`,
                    );
                  if (await confirm(`Import zurücknehmen? ${parts.join(" ")}`))
                    change.mutate(
                      { method: "post", path: "/revert", body: { version: imp.version } },
                      { onSuccess: refreshBookings },
                    );
                }}
              >
                Import zurücknehmen
              </button>
            )}
          </div>
        </section>
      )}

      {imp.status === "preview" && imp.mapping && edit && (
        <section className="card" aria-labelledby="zuordnung">
          <details open={imp.needs_mapping} key={imp.needs_mapping ? "offen" : "zu"}>
            <summary id="zuordnung">
              <strong>Spalten zuordnen</strong>
            </summary>
            <MappingForm
              key={imp.version}
              imp={imp}
              pending={change.isPending}
              onSubmit={(mapping: ImportMapping) =>
                change.mutate({ method: "put", path: "/mapping", body: { version: imp.version, mapping } })
              }
            />
            {imp.rows.some((r) => r.original) && (
              <p className="small muted">
                Eine neue Zuordnung liest die Datei neu; Ihre Berichtigungen gehen verloren.
              </p>
            )}
          </details>
        </section>
      )}

      {imp.status === "preview" && !imp.needs_mapping && (
        <section className="card" aria-labelledby="vorschau">
          <div className="row space-between">
            <h2 id="vorschau">Vorschau</h2>
            {isPdf && (
              <button className="btn small" aria-pressed={showPdf} onClick={() => setShowPdf(!showPdf)}>
                {showPdf ? "PDF ausblenden" : "PDF daneben zeigen"}
              </button>
            )}
          </div>
          <Totals imp={imp} />
          <div className={pdf ? "beside" : undefined}>
            <div>
              <ul className="plain import-rows">
                {imp.rows.slice(0, limit).map((r) => (
                  <Row
                    key={r.id}
                    row={r}
                    editable={edit}
                    pending={change.isPending}
                    editing={editing === r.id}
                    error={editing === r.id ? change.error : null}
                    onEdit={(on) => {
                      change.reset();
                      setEditing(on ? r.id : null);
                    }}
                    onCorrect={(values) =>
                      change.mutate(
                        values
                          ? {
                              method: "put",
                              path: `/rows/${r.id}/values`,
                              body: { ...values, version: imp.version },
                            }
                          : { method: "del", path: `/rows/${r.id}/values?version=${imp.version}` },
                        { onSuccess: () => setEditing(null) },
                      )
                    }
                    onDecide={(decision) =>
                      change.mutate({
                        method: "put",
                        path: `/rows/${r.id}`,
                        body: { version: imp.version, decision },
                      })
                    }
                  />
                ))}
              </ul>
              {imp.rows.length > limit && (
                <button className="btn" onClick={() => setLimit(limit + 500)}>
                  Weitere {imp.rows.length - limit} Zeilen anzeigen
                </button>
              )}
            </div>
            {pdf && <OriginalPdf imp={imp} />}
          </div>
        </section>
      )}

      {imp.status !== "applied" && edit && (
        <section className="card" aria-label="Abschluss">
          {imp.status === "preview" && imp.problems.length > 0 && (
            <>
              <Alert kind="warn">
                <ul>
                  {imp.problems.map((t) => (
                    <li key={t}>{t}</li>
                  ))}
                </ul>
              </Alert>
              <label className="check">
                <input type="checkbox" checked={checked} onChange={(e) => setChecked(e.target.checked)} />
                <span>Ich habe die Hinweise geprüft und möchte trotzdem übernehmen.</span>
              </label>
            </>
          )}
          <div className="row">
            {imp.status === "preview" && (
              <button
                className="btn primary"
                disabled={blocked || change.isPending || (imp.problems.length > 0 && !checked)}
                onClick={() =>
                  change.mutate(
                    { method: "post", path: "/apply", body: { version: imp.version, confirm: checked } },
                    { onSuccess: refreshBookings },
                  )
                }
              >
                {selected === 1 ? "1 Umsatz übernehmen" : `${selected} Umsätze übernehmen`}
              </button>
            )}
            <button
              className="btn"
              disabled={remove.isPending}
              onClick={async () => {
                if (await confirm("Datei löschen? Gebucht wurde daraus nichts."))
                  remove.mutate(imp.version, { onSuccess: () => navigate("/import", { replace: true }) });
              }}
            >
              {imp.status === "filed" ? "PDF löschen" : "Verwerfen"}
            </button>
          </div>
        </section>
      )}
    </>
  );
}

function OriginalPdf({ imp }: { imp: ImportDetail }) {
  return (
    <Suspense fallback={<Loading />}>
      <PdfView path={`/imports/${imp.id}/file`} name={imp.file_name} />
    </Suspense>
  );
}

function Totals({ imp }: { imp: ImportDetail }) {
  const b = imp.balance;
  return (
    <dl className="facts import-totals">
      <div>
        <dt>Eingänge</dt>
        <dd>
          <Money value={imp.sum_in} />
        </dd>
      </div>
      <div>
        <dt>Ausgänge</dt>
        <dd>
          <Money value={imp.sum_out} />
        </dd>
      </div>
      {b && (
        <div>
          <dt>Kontostand am {formatDate(b.date)}</dt>
          <dd>
            <Money value={b.computed} />{" "}
            {b.ok ? (
              <span className="badge ok">
                {b.derived ? "stimmt mit dem Verfügungsrahmen überein" : "stimmt mit der Datei überein"}
              </span>
            ) : (
              <span className="badge err">
                {b.derived ? "laut Verfügungsrahmen" : "laut Datei"} <Money value={b.file} />
              </span>
            )}
          </dd>
        </div>
      )}
    </dl>
  );
}

function Row({
  row: r,
  editable,
  pending,
  editing,
  error,
  onDecide,
  onEdit,
  onCorrect,
}: {
  row: ImportRow;
  editable: boolean;
  pending: boolean;
  editing: boolean;
  error: unknown;
  onDecide: (d: ImportDecision) => void;
  onEdit: (on: boolean) => void;
  /** null: gelesene Werte wiederherstellen */
  onCorrect: (values: Correction | null) => void;
}) {
  const title = r.counterparty_name ?? r.purpose ?? r.booking_text ?? `Zeile ${r.position}`;
  const options = DECISIONS[r.action];
  return (
    <li className={r.decision === "skip" ? "skipped" : undefined}>
      <span className="tx-date">{formatDate(r.booking_date)}</span>
      <span className="tx-main">
        <strong>{title}</strong>
        {r.purpose && r.purpose !== title && <span className="tx-purpose">{r.purpose}</span>}
        <span>
          <span className={`badge ${ACTIONS[r.action].kind}`}>{ACTIONS[r.action].label}</span>{" "}
          {r.original && <span className="badge">Berichtigt</span>}
        </span>
        {r.original && (
          <span className="small muted">
            <CorrectedValues values={r.original} />
          </span>
        )}
        {r.messages.map((m) => (
          <span key={m} className="small muted">
            {m}
          </span>
        ))}
        {r.match && (
          <span className="small">
            Vorhandene Buchung:{" "}
            {[formatDate(r.match.booking_date), r.match.counterparty_name, r.match.purpose]
              .filter(Boolean)
              .join(" · ")}
          </span>
        )}
      </span>
      <span className="tx-amount">
        {r.amount ? <Money value={r.amount} /> : "–"}
        {r.original_amount && <span className="small muted">{r.original_amount}</span>}
        {options && editable && (
          <select
            aria-label={`Entscheidung zu ${title}, ${formatDate(r.booking_date)}`}
            value={r.decision}
            disabled={pending}
            onChange={(e) => onDecide(e.target.value as ImportDecision)}
          >
            {options.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        )}
        {editable && !editing && r.action !== "pending" && (
          <button
            className="btn small"
            aria-label={`${title} berichtigen`}
            disabled={pending}
            onClick={() => onEdit(true)}
          >
            Berichtigen
          </button>
        )}
      </span>
      {editing && (
        <CorrectionForm
          row={r}
          error={error}
          pending={pending}
          onSubmit={onCorrect}
          onReset={() => onCorrect(null)}
          onCancel={() => onEdit(false)}
        />
      )}
    </li>
  );
}
