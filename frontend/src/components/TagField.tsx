import { useId, useState } from "react";
import { useTags } from "../api/hooks";
import { MAX_TAGS, addTags } from "./tags";

/** Schlagwörter eingeben; Vorschläge stammen aus den sichtbaren Buchungen (B-C-09). */
export function TagField({
  label = "Schlagwörter",
  value,
  onChange,
}: {
  label?: string;
  value: string[];
  onChange: (tags: string[]) => void;
}) {
  const id = useId();
  const [text, setText] = useState("");
  const known = useTags().data?.map((t) => t.name) ?? [];
  const full = value.length >= MAX_TAGS;
  const commit = (input: string) => {
    setText("");
    const next = addTags(value, input, known);
    if (next.length !== value.length) onChange(next);
  };
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {value.length > 0 && (
        <ul className="plain tag-list" aria-label={`Gewählte ${label}`}>
          {value.map((t) => (
            <li key={t} className="tag">
              {t}
              <button
                type="button"
                aria-label={`Schlagwort ${t} entfernen`}
                onClick={() => onChange(value.filter((x) => x !== t))}
              >
                <span aria-hidden="true">×</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      <input
        id={id}
        list={`${id}-bekannt`}
        autoComplete="off"
        value={text}
        disabled={full}
        aria-describedby={`${id}-hint`}
        onChange={(e) => {
          const v = e.target.value;
          // Auswahl aus der Vorschlagsliste oder Komma schließt das Schlagwort ab
          const picked = !(e.nativeEvent as InputEvent).inputType?.startsWith("insertT") && known.includes(v);
          if (picked || /[,;]/.test(v)) commit(v);
          else setText(v);
        }}
        onKeyDown={(e) => {
          if (e.key !== "Enter" || !text.trim()) return;
          e.preventDefault();
          commit(text);
        }}
        onBlur={() => text.trim() && commit(text)}
      />
      <datalist id={`${id}-bekannt`}>
        {known
          .filter((t) => !value.includes(t))
          .map((t) => (
            <option key={t} value={t} />
          ))}
      </datalist>
      <span id={`${id}-hint`} className="hint">
        {full ? `Höchstens ${MAX_TAGS} Schlagwörter` : "Mit Eingabetaste oder Komma abschließen"}
      </span>
    </div>
  );
}
