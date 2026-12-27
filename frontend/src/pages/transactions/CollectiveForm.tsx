import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api/client";
import { BOOKING_DATA, useAccounts, useAction } from "../../api/hooks";
import type { Candidate, Transaction } from "../../api/types";
import { CategoryField } from "../../components/CategorySelect";
import { formatDate } from "../../components/format";
import { formatMoney, fromCents, toCents } from "../../components/money";
import { ErrorAlert, Field, Loading } from "../../components/ui";
import { Money } from "../accounts/common";

/** Rest einer Sammelbuchung nach Abzug der gewählten Gegenbuchungen, mit dem Vorzeichen der Buchung. */
export const restOf = (total: string, chosen: { amount: string }[]) =>
  fromCents(chosen.reduce((sum, c) => sum + toCents(c.amount), toCents(total)));

/** Eine Buchung mit mehreren Gegenbuchungen auf anderen eigenen Konten verknüpfen (B-U-09). */
export function CollectiveForm({
  transaction: t,
  version,
  onBack,
  onDone,
}: {
  transaction: Transaction;
  version: number;
  onBack: () => void;
  onDone: (message: string) => void;
}) {
  const accounts = useAccounts().data?.accounts ?? [];
  const [picked, setPicked] = useState<string[]>([]);
  const [category, setCategory] = useState(t.parts[0]?.category_id ?? "");
  const [note, setNote] = useState("");
  const q = useQuery({
    queryKey: ["transactions", "candidates", t.id],
    queryFn: () => api.get<Candidate[]>(`/transactions/${t.id}/candidates`),
  });
  const save = useAction(
    (body: object) => api.put<Transaction>(`/transactions/${t.id}/collective`, body),
    BOOKING_DATA,
  );
  if (q.isLoading) return <Loading />;
  if (!q.data) return <ErrorAlert error={q.error} />;
  const chosen = q.data.filter((c) => picked.includes(c.part_id));
  const rest = restOf(t.amount, chosen);
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        const other = rest === "0.00" ? {} : { rest_category_id: category || null, rest_note: note };
        save.mutate(
          { version, part_ids: chosen.map((c) => c.part_id), ...other },
          { onSuccess: () => onDone("Die Sammelbuchung ist mit ihren Gegenbuchungen verknüpft.") },
        );
      }}
    >
      <p>
        Wählen Sie die Buchungen auf Ihren anderen Konten, die zusammen diese Buchung über{" "}
        <strong>{formatMoney(t.amount)}</strong> ergeben. Gezeigt werden offene Buchungen aus den 45 Tagen
        davor und danach.
      </p>
      <ErrorAlert error={save.error} />
      {q.data.length === 0 ? (
        <p className="muted">Keine passenden Buchungen gefunden.</p>
      ) : (
        <ul className="plain pick-list">
          {q.data.map((c) => (
            <li key={c.part_id}>
              <label className="check">
                <input
                  type="checkbox"
                  checked={picked.includes(c.part_id)}
                  onChange={(e) =>
                    setPicked(
                      e.target.checked ? [...picked, c.part_id] : picked.filter((id) => id !== c.part_id),
                    )
                  }
                />
                <span className="tx-main">
                  <span>
                    {formatDate(c.booking_date)} · {accounts.find((a) => a.id === c.account_id)?.name}
                  </span>
                  <span className="small muted">
                    {[c.name, c.purpose].filter(Boolean).join(" · ") || "Buchung"}
                  </span>
                </span>
                <Money value={c.amount} />
              </label>
            </li>
          ))}
        </ul>
      )}
      <p role="status">
        {chosen.length === 0
          ? "Noch nichts gewählt."
          : rest === "0.00"
            ? "Die Auswahl ergibt genau den Betrag der Buchung."
            : `Differenz: ${formatMoney(rest)}. Sie bleibt als eigener Teilbetrag stehen.`}
      </p>
      {chosen.length > 0 && rest !== "0.00" && (
        <div className="grid grid-2 tight">
          <CategoryField label="Kategorie der Differenz" value={category} onChange={setCategory} />
          <Field
            label="Notiz zur Differenz"
            maxLength={500}
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
        </div>
      )}
      <div className="row end">
        <button type="button" className="btn" onClick={onBack}>
          Zurück
        </button>
        <button className="btn primary" type="submit" disabled={chosen.length === 0 || save.isPending}>
          Verknüpfen
        </button>
      </div>
    </form>
  );
}
