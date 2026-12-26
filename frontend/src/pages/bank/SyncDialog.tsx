import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { api } from "../../api/client";
import { BANK_DATA, useAction } from "../../api/hooks";
import type { SyncPrompt, SyncRun } from "../../api/types";
import { Alert, Dialog, ErrorAlert, Field } from "../../components/ui";
import { RUN_STATUS, isOpen, resultText } from "./bank";

/**
 * Begleitet einen oder mehrere Abrufe nacheinander: PIN, Verfahren, Freigabe in der App oder TAN (B-F-07).
 * Eingaben gehen nur an den laufenden Abruf und werden im Browser nicht aufgehoben.
 */
export function SyncDialog({ runIds, onClose }: { runIds: string[]; onClose: () => void }) {
  const qc = useQueryClient();
  const [index, setIndex] = useState(0);
  const id = runIds[index]!;
  const q = useQuery({
    queryKey: ["bank-run", id],
    queryFn: () => api.get<SyncRun>(`/bank/runs/${id}`),
    refetchInterval: (query) => (query.state.data && !isOpen(query.state.data) ? false : 1000),
    refetchIntervalInBackground: true,
    gcTime: 0,
  });
  const cancel = useAction(() => api.post(`/bank/runs/${id}/cancel`), [["bank-run"]]);
  const run = q.data;
  const finished = run !== undefined && !isOpen(run);
  useEffect(() => {
    if (finished) BANK_DATA.forEach((k) => void qc.invalidateQueries({ queryKey: k }));
  }, [finished, id, qc]);
  const more = index < runIds.length - 1;
  const close = () => {
    BANK_DATA.forEach((k) => void qc.invalidateQueries({ queryKey: k }));
    onClose();
  };
  return (
    <Dialog
      open
      title={run ? `Abruf: ${run.connection_name}` : "Abruf"}
      onClose={close}
      footer={
        finished ? (
          <button className="btn primary" onClick={() => (more ? setIndex(index + 1) : close())}>
            {more ? "Nächster Zugang" : "Schließen"}
          </button>
        ) : (
          <button className="btn" disabled={cancel.isPending} onClick={() => cancel.mutate(undefined)}>
            Abruf abbrechen
          </button>
        )
      }
    >
      {runIds.length > 1 && (
        <p className="muted small">
          Zugang {index + 1} von {runIds.length}
        </p>
      )}
      {run?.simulation && <Alert kind="warn">Simulation: Es besteht keine Verbindung zu einer Bank.</Alert>}
      <ErrorAlert error={q.error ?? cancel.error} />
      {run && !finished && (
        <div aria-live="polite">
          {run.prompt ? (
            <PromptStep
              key={run.prompt.id}
              runId={run.id}
              prompt={run.prompt}
              onSent={() => void q.refetch()}
            />
          ) : (
            <p className="sync-busy">
              {run.status === "queued" ? "Der Abruf startet …" : "Daten werden abgerufen …"}
            </p>
          )}
        </div>
      )}
      {run && finished && <RunSummary run={run} />}
    </Dialog>
  );
}

const QUESTIONS: Record<"method" | "medium", string> = {
  method: "Welches Freigabeverfahren möchten Sie nutzen?",
  medium: "Mit welchem Gerät geben Sie frei?",
};

function PromptStep({ runId, prompt, onSent }: { runId: string; prompt: SyncPrompt; onSent: () => void }) {
  const [value, setValue] = useState(prompt.choices[0]?.value ?? "");
  const [save, setSave] = useState(false);
  const [sent, setSent] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  const answer = useAction(
    (v: { value: string; save: boolean }) =>
      api.post(`/bank/runs/${runId}/answer`, { prompt_id: prompt.id, ...v }),
    [],
  );
  useEffect(() => {
    form.current?.querySelector<HTMLElement>("input")?.focus();
  }, []);
  if (prompt.kind === "confirm")
    return (
      <>
        <p>
          <strong>Bitte bestätigen Sie den Abruf in der App Ihrer Bank</strong>
          {prompt.method && ` (${prompt.method})`}. Danach geht es hier von selbst weiter.
        </p>
        {prompt.text && <p className="pre-line">{prompt.text}</p>}
      </>
    );
  if (sent) return <p className="sync-busy">Daten werden abgerufen …</p>;
  const submit = (e: FormEvent) => {
    e.preventDefault();
    answer.mutate(
      { value, save },
      {
        onSuccess: () => {
          setValue("");
          setSent(true);
          onSent();
        },
        onError: onSent,
      },
    );
  };
  return (
    <form ref={form} onSubmit={submit} autoComplete="off">
      <ErrorAlert error={answer.error} />
      {(prompt.kind === "method" || prompt.kind === "medium") && (
        <fieldset className="choice stack-choice">
          <legend>{QUESTIONS[prompt.kind]}</legend>
          {prompt.choices.map((c) => (
            <label key={c.value}>
              <input
                type="radio"
                name="auswahl"
                checked={value === c.value}
                onChange={() => setValue(c.value)}
              />{" "}
              {c.label}
            </label>
          ))}
        </fieldset>
      )}
      {prompt.kind === "pin" && (
        <>
          <Field
            label="PIN oder Passwort des Online-Bankings"
            type="password"
            autoComplete="off"
            required
            maxLength={99}
            value={value}
            onChange={(e) => setValue(e.target.value)}
          />
          <label className="check">
            <input type="checkbox" checked={save} onChange={(e) => setSave(e.target.checked)} />
            <span>
              PIN verschlüsselt speichern. Nötig für den automatischen Abruf; Sie können sie jederzeit
              löschen. Wer den Server vollständig übernimmt, könnte sie lesen.
            </span>
          </label>
        </>
      )}
      {prompt.kind === "tan" && (
        <>
          {prompt.text && <p className="pre-line">{prompt.text}</p>}
          {prompt.image && (
            <img className="tan-image" src={prompt.image} alt="Bildaufgabe der Bank für die TAN" />
          )}
          <Field
            label={prompt.method ? `TAN (${prompt.method})` : "TAN"}
            autoComplete="off"
            required
            maxLength={99}
            value={value}
            onChange={(e) => setValue(e.target.value)}
          />
        </>
      )}
      <button className="btn primary" type="submit" disabled={!value || answer.isPending}>
        Weiter
      </button>
    </form>
  );
}

/** Ergebnis eines Abrufs je Konto (B-F-05). */
export function RunSummary({ run }: { run: SyncRun }) {
  const s = RUN_STATUS[run.status];
  return (
    <div role="status">
      <p>
        <span className={`badge ${s.kind}`}>{s.label}</span>
      </p>
      {run.message && <p>{run.message}</p>}
      {run.bank_codes.length > 0 && (
        <p className="small muted">Rückmeldung der Bank: {run.bank_codes.join(", ")}</p>
      )}
      {run.status === "done" && run.results.length === 0 && (
        <p>
          Die Anmeldung war erfolgreich. Legen Sie nun fest, welche Konten der Bank Sie verwenden möchten.
        </p>
      )}
      <RunResults run={run} />
    </div>
  );
}

export function RunResults({ run }: { run: SyncRun }) {
  if (run.results.length === 0) return null;
  return (
    <ul className="plain sync-results">
      {run.results.map((r, i) => (
        <li key={i}>
          <strong>{r.label}</strong>: {resultText(r)}
          {r.messages.map((m) => (
            <div key={m} className="small">
              {m}
            </div>
          ))}
        </li>
      ))}
    </ul>
  );
}
