import { useState } from "react";
import type { ImportDetail, ImportMapping } from "../../api/types";
import { Field, SelectField } from "../../components/ui";

/** Die häufigen Felder zuerst; die übrigen stehen unter „Weitere Spalten“. */
const MAIN = ["booking_date", "amount", "counterparty_name", "purpose"];

/** Spaltenzuordnung für CSV und Excel (B-I-10). */
export function MappingForm({
  imp,
  pending,
  onSubmit,
}: {
  imp: ImportDetail;
  pending: boolean;
  onSubmit: (m: ImportMapping) => void;
}) {
  const initial = imp.mapping!;
  const [m, setM] = useState<ImportMapping>({
    ...initial,
    // Spalten, die es in dieser Datei nicht gibt, sind neu zu wählen
    columns: Object.fromEntries(Object.entries(initial.columns).filter(([, c]) => imp.headers.includes(c))),
  });
  const set = (v: Partial<ImportMapping>) => setM({ ...m, ...v });
  const column = (key: string) => (
    <SelectField
      key={key}
      label={imp.fields[key]!}
      value={m.columns[key] ?? ""}
      onChange={(v) => set({ columns: { ...m.columns, [key]: v } })}
      options={[
        { value: "", label: "– nicht vorhanden –" },
        ...imp.headers.map((h) => ({ value: h, label: h })),
      ]}
    />
  );
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit(m);
      }}
    >
      <p className="muted">
        Welche Spalte der Datei gehört zu welcher Angabe? Die Zuordnung wird nach der Übernahme für dieses
        Konto gemerkt.
      </p>
      <div className="grid grid-2 tight">{MAIN.map(column)}</div>
      <label className="check">
        <input type="checkbox" checked={m.invert} onChange={(e) => set({ invert: e.target.checked })} />
        <span>Vorzeichen umkehren (Ausgaben stehen in der Datei ohne Minus)</span>
      </label>
      <details>
        <summary>Weitere Spalten und Format</summary>
        <div className="grid grid-2 tight">
          {Object.keys(imp.fields)
            .filter((k) => !MAIN.includes(k))
            .map(column)}
          <Field
            label="Zeile mit den Spaltennamen"
            type="number"
            min={1}
            max={1000}
            value={m.header_row}
            onChange={(e) => set({ header_row: Number(e.target.value) || 1 })}
            hint="Nach einer Änderung bitte anwenden; danach stehen die neuen Spalten zur Auswahl"
          />
          {imp.sheets.length > 1 && (
            <SelectField
              label="Tabellenblatt"
              value={m.sheet ?? ""}
              onChange={(sheet) => set({ sheet })}
              options={imp.sheets.map((s) => ({ value: s, label: s }))}
            />
          )}
          <SelectField
            label="Datum"
            value={m.date_format}
            onChange={(date_format) => set({ date_format })}
            options={[
              { value: "auto", label: "Automatisch erkennen" },
              { value: "%d.%m.%Y", label: "31.12.2026" },
              { value: "%d.%m.%y", label: "31.12.26" },
              { value: "%Y-%m-%d", label: "2026-12-31" },
              { value: "%d/%m/%Y", label: "31/12/2026" },
            ]}
          />
          <SelectField
            label="Dezimalzeichen"
            value={m.decimal}
            onChange={(v) => set({ decimal: v as "," | "." })}
            options={[
              { value: ",", label: "Komma (1.234,56)" },
              { value: ".", label: "Punkt (1,234.56)" },
            ]}
          />
        </div>
      </details>
      <button className="btn primary" type="submit" disabled={pending}>
        Zuordnung anwenden
      </button>
    </form>
  );
}
