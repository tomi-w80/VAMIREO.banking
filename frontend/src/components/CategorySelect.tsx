import { useId, useRef, useState } from "react";
import { useCategories } from "../api/hooks";
import type { Category } from "../api/types";
import { selectableTree } from "./categories";
import { Icon, type IconName } from "./shell/Icon";

/** Symbol in der Farbe der Kategorie. Der Name steht immer daneben, die Farbe trägt keine eigene Aussage. */
export function CategoryIcon({ category, size = 18 }: { category: Category | undefined; size?: number }) {
  if (!category) return null;
  return (
    <span className={`cat-icon acc-${category.color}`}>
      <Icon name={category.icon as IconName} size={size} />
    </span>
  );
}

function Options({ current, only = () => true }: { current: string; only?: (c: Category) => boolean }) {
  const all = useCategories().data?.categories ?? [];
  return selectableTree(all, current).map((node) => {
    const { main } = node;
    // Unterkategorien bleiben wählbar, auch wenn ihre Hauptkategorie ausgeschlossen ist
    const children = node.children.filter(only);
    if (children.length === 0)
      return (
        only(main) && (
          <option key={main.id} value={main.id}>
            {main.name}
          </option>
        )
      );
    return (
      <optgroup key={main.id} label={main.name}>
        {only(main) && <option value={main.id}>{main.name} (allgemein)</option>}
        {children.map((c) => (
          <option key={c.id} value={c.id}>
            {c.name}
          </option>
        ))}
      </optgroup>
    );
  });
}

export function CategoryField({
  label = "Kategorie",
  value,
  onChange,
  empty = "Keine Kategorie",
  extra,
  only,
  hint,
  error,
}: {
  label?: string;
  value: string;
  onChange: (v: string) => void;
  empty?: string;
  /** Weitere Einträge nach dem leeren, z. B. „Nicht zugeordnet“ im Filter. */
  extra?: { value: string; label: string }[];
  /** Schränkt die Auswahl ein */
  only?: (c: Category) => boolean;
  hint?: string;
  error?: string;
}) {
  const id = useId();
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <select
        id={id}
        value={value}
        aria-invalid={error ? true : undefined}
        aria-describedby={hint || error ? `${id}-hint` : undefined}
        onChange={(e) => onChange(e.target.value)}
      >
        <option value="">{empty}</option>
        {extra?.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
        <Options current={value} only={only} />
      </select>
      {(error ?? hint) && (
        <span id={`${id}-hint`} className={error ? "error" : "hint"}>
          {error ?? hint}
        </span>
      )}
    </div>
  );
}

/**
 * Auswahl, die sofort speichert (B-UI-04). Mit der Tastatur erst nach Enter oder beim Verlassen: Sonst würde
 * jeder Schritt mit den Pfeiltasten eine Kategorie speichern (WCAG 3.2.2).
 */
export function InlineCategorySelect({
  label,
  value,
  disabled,
  onCommit,
}: {
  label: string;
  value: string;
  disabled?: boolean;
  onCommit: (v: string) => void;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const keyed = useRef(false);
  const commit = (v: string | null) => {
    setDraft(null);
    if (v !== null && v !== value) onCommit(v);
  };
  return (
    <select
      aria-label={label}
      value={draft ?? value}
      disabled={disabled}
      onPointerDown={() => (keyed.current = false)}
      onKeyDown={(e) => {
        keyed.current = true;
        if (e.key === "Enter" && draft !== null) {
          e.preventDefault();
          commit(draft);
        } else if (e.key === "Escape") setDraft(null);
      }}
      onChange={(e) => (keyed.current ? setDraft(e.target.value) : commit(e.target.value))}
      onBlur={() => commit(draft)}
    >
      <option value="">Kategorie wählen</option>
      <Options current={value} />
    </select>
  );
}
