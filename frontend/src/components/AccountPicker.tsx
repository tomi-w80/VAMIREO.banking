import { useEffect, useId, useRef, useState } from "react";

/** Mehrere Konten wählen; ohne Auswahl gilt die Vorgabe der Seite (B-UI-04, B-A-04). */
export function AccountPicker({
  accounts,
  value,
  onChange,
  empty,
}: {
  accounts: { id: string; name: string; archived_at: string | null }[];
  value: string[];
  onChange: (ids: string[]) => void;
  /** Bezeichnung ohne Auswahl, z. B. „Alle Konten“ */
  empty: string;
}) {
  const label = useId();
  const box = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    // Klick daneben oder Escape schließt die Auswahl wie bei einem Auswahlfeld
    const outside = (e: MouseEvent) => {
      if (box.current?.open && !box.current.contains(e.target as Node)) box.current.open = false;
    };
    document.addEventListener("click", outside);
    return () => document.removeEventListener("click", outside);
  }, []);
  // Die Adresszeile ändert sich leicht verzögert; bis dahin zählt die eigene Auswahl, sonst gingen schnelle Klicks verloren
  const [picked, setPicked] = useState(value);
  const [seen, setSeen] = useState(value.join(","));
  if (value.join(",") !== seen) {
    setSeen(value.join(","));
    setPicked(value);
  }
  const pick = (ids: string[]) => {
    setPicked(ids);
    onChange(ids);
  };
  const chosen = accounts.filter((a) => picked.includes(a.id));
  const text =
    picked.length === 0 ? empty : chosen.length === 1 ? chosen[0]!.name : `${picked.length} Konten`;
  return (
    <div className="field">
      <span className="label" id={label}>
        Konten
      </span>
      <details
        ref={box}
        className="picker"
        onKeyDown={(e) => {
          if (e.key !== "Escape" || !box.current?.open) return;
          box.current.open = false;
          box.current.querySelector("summary")?.focus();
        }}
      >
        <summary aria-label={`Konten: ${text}`}>{text}</summary>
        <div role="group" aria-labelledby={label}>
          <label className="check">
            <input type="checkbox" checked={picked.length === 0} onChange={() => pick([])} />
            <span>{empty}</span>
          </label>
          {accounts.map((a) => (
            <label className="check" key={a.id}>
              <input
                type="checkbox"
                checked={picked.includes(a.id)}
                onChange={(e) =>
                  pick(e.target.checked ? [...picked, a.id] : picked.filter((id) => id !== a.id))
                }
              />
              <span>
                {a.name}
                {a.archived_at && " (archiviert)"}
              </span>
            </label>
          ))}
        </div>
      </details>
    </div>
  );
}
