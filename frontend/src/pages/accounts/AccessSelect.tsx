import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { AccountLevel, HouseholdPerson } from "../../api/types";
import { ErrorAlert } from "../../components/ui";
import { LEVEL_LABELS } from "./common";

const ORDER: AccountLevel[] = ["view", "edit", "manage"];

/** Stufe einer Person für ein Konto; wird sofort gespeichert und gilt ab der nächsten Anfrage (B-R-07). */
export function AccessSelect({
  accountId,
  accountName,
  person,
  level,
  onSaved,
}: {
  accountId: string;
  accountName: string;
  person: HouseholdPerson;
  level: AccountLevel | null;
  onSaved: (message: string) => void;
}) {
  const save = useAction(
    (next: AccountLevel | null) => api.put(`/accounts/${accountId}/access/${person.id}`, { level: next }),
    [["household"], ["accounts"]],
  );
  if (person.all_accounts) return <span className="muted">Verwalten (sieht alle Konten)</span>;
  if (person.is_self) return <span>{level ? LEVEL_LABELS[level] : "Kein Zugriff"}</span>;
  const cap = person.max_level ? ORDER.indexOf(person.max_level) : -1;
  // Eine gespeicherte, von der Rolle nicht mehr gedeckte Stufe bleibt sichtbar, ist aber nicht neu wählbar
  const options = ORDER.filter((l, i) => i <= cap || l === level);
  return (
    <>
      <select
        aria-label={`Zugriff von ${person.name} auf ${accountName}`}
        value={level ?? ""}
        disabled={save.isPending}
        onChange={(e) => {
          const next = (e.target.value || null) as AccountLevel | null;
          save.mutate(next, {
            onSuccess: () =>
              onSaved(
                next
                  ? `${person.name}: „${accountName}“ – ${LEVEL_LABELS[next]}.`
                  : `${person.name} hat keinen Zugriff mehr auf „${accountName}“.`,
              ),
          });
        }}
      >
        <option value="">Kein Zugriff</option>
        {options.map((l) => (
          <option key={l} value={l} disabled={ORDER.indexOf(l) > cap}>
            {LEVEL_LABELS[l]}
          </option>
        ))}
      </select>
      <ErrorAlert error={save.error} />
    </>
  );
}
