import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../../api/client";
import { BOOKING_DATA, useAccounts, useAction, useCategories, useRules } from "../../api/hooks";
import type { Rule, RuleData, RulePreview, Transaction } from "../../api/types";
import { Alert, ErrorAlert, Loading, useConfirm } from "../../components/ui";
import { RuleDialog } from "./RuleDialog";
import { EMPTY_RULE, describe, ruleFrom } from "./rules";

const CHANGED = [...BOOKING_DATA, ["rules"]];

const ruleData = (r: Rule): RuleData => {
  const { id: _i, owner: _o, own: _w, editable: _e, version: _v, ...data } = r;
  void [_i, _o, _w, _e, _v];
  return data;
};

/** Regeln für die automatische Zuordnung (B-C-05 bis B-C-08). */
export function RulesPage() {
  const rules = useRules();
  const accounts = useAccounts();
  const categories = useCategories();
  const [params, setParams] = useSearchParams();
  const from = params.get("aus");
  const source = useQuery({
    queryKey: ["transactions", "single", from],
    queryFn: () => api.get<Transaction>(`/transactions/${from}`),
    enabled: Boolean(from),
  });
  const { confirm, element } = useConfirm();
  const [edit, setEdit] = useState<{ rule?: Rule; data: RuleData } | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const change = useAction((v: () => Promise<unknown>) => v(), CHANGED);
  if (rules.isLoading || accounts.isLoading || categories.isLoading) return <Loading />;
  if (!rules.data || !accounts.data || !categories.data)
    return <ErrorAlert error={rules.error ?? accounts.error ?? categories.error} />;
  const list = rules.data;
  const all = accounts.data.accounts;
  const cats = categories.data.categories;
  const draft = edit ?? (from && source.data ? { data: ruleFrom(source.data) } : null);
  const close = () => {
    setEdit(null);
    if (from) setParams({}, { replace: true });
  };
  const run = (action: () => Promise<unknown>, text: string) => {
    setMessage(null);
    change.mutate(action, { onSuccess: () => setMessage(text) });
  };

  /** Vorhandene Buchungen ändern sich nur nach Vorschau und Bestätigung (B-C-05). */
  const offer = (rule: Rule, saved: boolean) =>
    change.mutate(async () => {
      setMessage(saved ? "Die Regel wurde gespeichert." : null);
      const p = await api.post<RulePreview>("/rules/preview", { rule: ruleData(rule), rule_id: rule.id });
      if (p.changing === 0) {
        if (!saved) setMessage("Keine vorhandene Buchung würde sich ändern.");
        return;
      }
      const n = p.changing === 1 ? "1 vorhandene Buchung" : `${p.changing} vorhandene Buchungen`;
      const ok = await confirm(
        `Regel „${rule.name}“ auf ${n} anwenden? Von Hand vergebene Kategorien bleiben unverändert.`,
      );
      if (!ok) return;
      const r = await api.post<{ changed: number }>(`/rules/${rule.id}/apply`, { version: rule.version });
      setMessage(r.changed === 1 ? "1 Buchung wurde geändert." : `${r.changed} Buchungen wurden geändert.`);
    });

  return (
    <>
      {element}
      <div className="page-head">
        <h1>Regeln</h1>
        <button className="btn primary" onClick={() => setEdit({ data: EMPTY_RULE })}>
          Regel anlegen
        </button>
      </div>
      <p className="muted">
        Neue Buchungen werden von oben nach unten geprüft, die erste passende Regel entscheidet. Eine Regel
        wirkt nur auf Konten, die die Person bearbeiten darf, die sie angelegt hat.
      </p>
      <div aria-live="polite">{message && <Alert kind="ok">{message}</Alert>}</div>
      <ErrorAlert error={change.error ?? source.error} />
      <section className="card" aria-label="Alle Regeln">
        {list.length === 0 ? (
          <p className="muted">
            Noch keine Regeln. Am einfachsten entsteht eine aus einer Buchung: Umsatz öffnen und „Regel daraus
            erstellen“ wählen.
          </p>
        ) : (
          <ol className="plain rule-list">
            {list.map((r, i) => {
              const text = describe(r, all, cats);
              return (
                <li key={r.id}>
                  <div className="rule-main">
                    <div>
                      <strong>{r.name}</strong>{" "}
                      {!r.is_active && <span className="badge warn">Ausgeschaltet</span>}{" "}
                      {!r.own && r.owner && <span className="badge">von {r.owner}</span>}
                    </div>
                    <div className="small">Wenn: {text.when}</div>
                    <div className="small">Dann: {text.then}</div>
                  </div>
                  {r.editable && (
                    <div className="row">
                      <button
                        className="btn small"
                        aria-label={`${r.name} nach oben`}
                        disabled={i === 0 || change.isPending}
                        onClick={() =>
                          run(
                            () => api.post(`/rules/${r.id}/move`, { version: r.version, up: true }),
                            `„${r.name}“ steht jetzt weiter oben.`,
                          )
                        }
                      >
                        ↑
                      </button>
                      <button
                        className="btn small"
                        aria-label={`${r.name} nach unten`}
                        disabled={i === list.length - 1 || change.isPending}
                        onClick={() =>
                          run(
                            () => api.post(`/rules/${r.id}/move`, { version: r.version, up: false }),
                            `„${r.name}“ steht jetzt weiter unten.`,
                          )
                        }
                      >
                        ↓
                      </button>
                      <button
                        className="btn small"
                        aria-label={`${r.name} ändern`}
                        onClick={() => setEdit({ rule: r, data: ruleData(r) })}
                      >
                        Ändern
                      </button>
                      {r.is_active && (
                        <button
                          className="btn small"
                          aria-label={`${r.name} auf vorhandene Buchungen anwenden`}
                          disabled={change.isPending}
                          onClick={() => offer(r, false)}
                        >
                          Anwenden
                        </button>
                      )}
                      <button
                        className="btn small danger"
                        aria-label={`${r.name} löschen`}
                        disabled={change.isPending}
                        onClick={async () => {
                          if (
                            await confirm(
                              `Regel „${r.name}“ löschen? Bisherige Zuordnungen bleiben bestehen.`,
                            )
                          )
                            run(
                              () => api.del(`/rules/${r.id}?version=${r.version}`),
                              `„${r.name}“ wurde gelöscht.`,
                            );
                        }}
                      >
                        Löschen
                      </button>
                    </div>
                  )}
                </li>
              );
            })}
          </ol>
        )}
      </section>
      {draft && (
        <RuleDialog
          key={edit?.rule?.id ?? from ?? "neu"}
          rule={edit?.rule}
          data={draft.data}
          accounts={all}
          onClose={close}
          onSaved={(r) => {
            close();
            if (r.is_active) offer(r, true);
            else setMessage("Die Regel wurde gespeichert und ist ausgeschaltet.");
          }}
        />
      )}
    </>
  );
}
