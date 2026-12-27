import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { BOOKING_DATA, useAction, useCategories } from "../../api/hooks";
import type { Category } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { CategoryIcon } from "../../components/CategorySelect";
import { categoryName, categoryTree } from "../../components/categories";
import {
  Alert,
  Dialog,
  ErrorAlert,
  Field,
  Loading,
  SelectField,
  fieldError,
  useConfirm,
} from "../../components/ui";
import { TagsCard } from "./TagsCard";
import { COLORS } from "../accounts/common";

const DIRECTIONS = [
  { value: "out", label: "Ausgaben" },
  { value: "in", label: "Einnahmen" },
  { value: "both", label: "Beides" },
];
const ICONS = [
  ["home", "Haus"],
  ["cart", "Einkaufswagen"],
  ["car", "Auto"],
  ["heart", "Herz"],
  ["book", "Buch"],
  ["plane", "Flugzeug"],
  ["gift", "Geschenk"],
  ["shield", "Schild"],
  ["phone", "Telefon"],
  ["euro", "Euro"],
  ["wallet", "Geldbörse"],
  ["coffee", "Tasse"],
  ["shirt", "Hemd"],
  ["child", "Kind"],
  ["paw", "Pfote"],
  ["tool", "Werkzeug"],
  ["bolt", "Blitz"],
  ["ball", "Ball"],
  ["stats", "Diagramm"],
  ["organization", "Gebäude"],
  ["tag", "Etikett"],
].map(([value, label]) => ({ value: value!, label: label! }));

const CHANGED = [...BOOKING_DATA, ["rules"]];
const count = (n: number) => (n === 1 ? "1 Buchung" : `${n} Buchungen`);

/** Kategorien in zwei Ebenen ansehen und pflegen (B-C-01 bis B-C-03). */
export function CategoriesPage() {
  const { can } = useAuth();
  const manage = can("categories.manage");
  const q = useCategories();
  const { confirm, element } = useConfirm();
  const [edit, setEdit] = useState<{ category?: Category; parent?: Category } | null>(null);
  const [merge, setMerge] = useState<Category | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const change = useAction((v: () => Promise<unknown>) => v(), CHANGED);
  if (q.isLoading) return <Loading />;
  if (!q.data) return <ErrorAlert error={q.error} />;
  const all = q.data.categories;
  const run = (action: () => Promise<unknown>, text: string) => {
    setMessage(null);
    change.mutate(action, { onSuccess: () => setMessage(text) });
  };

  const row = (c: Category) => (
    <div className={`cat-row acc-${c.color}`}>
      <span className="cat-name">
        <CategoryIcon category={c} />
        {c.parent_id ? c.name : <strong>{c.name}</strong>}
        {!c.is_active && <span className="badge warn">Deaktiviert</span>}
        {c.transactions > 0 && (
          <Link className="small" to={`/umsaetze?kategorie=${c.id}`}>
            {count(c.transactions)}
          </Link>
        )}
      </span>
      {manage && (
        <details className="cat-actions">
          <summary aria-label={`${c.name} bearbeiten`}>Bearbeiten</summary>
          <div className="row">
            <button className="btn small" onClick={() => setEdit({ category: c })}>
              Ändern
            </button>
            {!c.parent_id && c.is_active && (
              <button className="btn small" onClick={() => setEdit({ parent: c })}>
                Unterkategorie anlegen
              </button>
            )}
            <button className="btn small" onClick={() => setMerge(c)}>
              Zusammenführen
            </button>
            <button
              className="btn small"
              disabled={change.isPending}
              onClick={() =>
                run(
                  () => api.put(`/categories/${c.id}/active`, { version: c.version, active: !c.is_active }),
                  `„${c.name}“ ist jetzt ${c.is_active ? "deaktiviert" : "aktiv"}.`,
                )
              }
            >
              {c.is_active ? "Deaktivieren" : "Aktivieren"}
            </button>
            <button
              className="btn small danger"
              disabled={change.isPending}
              onClick={async () => {
                if (await confirm(`Kategorie „${c.name}“ löschen?`))
                  run(
                    () => api.del(`/categories/${c.id}?version=${c.version}`),
                    `„${c.name}“ wurde gelöscht.`,
                  );
              }}
            >
              Löschen
            </button>
          </div>
        </details>
      )}
    </div>
  );
  return (
    <>
      {element}
      <div className="page-head">
        <h1>Kategorien</h1>
        {manage && (
          <button className="btn primary" onClick={() => setEdit({})}>
            Hauptkategorie anlegen
          </button>
        )}
      </div>
      <div aria-live="polite">{message && <Alert kind="ok">{message}</Alert>}</div>
      <ErrorAlert error={change.error} />
      <section className="card" aria-label="Alle Kategorien">
        <ul className="plain cat-tree">
          {categoryTree(all).map(({ main, children }) => (
            <li key={main.id}>
              {row(main)}
              {children.length > 0 && (
                <ul className="plain">
                  {children.map((c) => (
                    <li key={c.id}>{row(c)}</li>
                  ))}
                </ul>
              )}
            </li>
          ))}
        </ul>
        {!q.data.complete && (
          <p className="small muted">Gezählt sind nur Buchungen auf Konten, die für Sie freigegeben sind.</p>
        )}
      </section>
      <TagsCard editable={can("accounts.write")} />
      {edit && (
        <CategoryDialog
          all={all}
          category={edit.category}
          parent={edit.parent}
          onClose={() => setEdit(null)}
          onSaved={setMessage}
        />
      )}
      {merge && <MergeDialog all={all} source={merge} onClose={() => setMerge(null)} onSaved={setMessage} />}
    </>
  );
}

function CategoryDialog({
  all,
  category: c,
  parent,
  onClose,
  onSaved,
}: {
  all: Category[];
  category?: Category;
  parent?: Category;
  onClose: () => void;
  onSaved: (message: string) => void;
}) {
  const from = c ?? parent;
  const [f, setF] = useState({
    name: c?.name ?? "",
    parent_id: c ? (c.parent_id ?? "") : (parent?.id ?? ""),
    direction: from?.direction ?? "out",
    color: from?.color ?? "grau",
    icon: from?.icon ?? "tag",
  });
  const save = useAction(
    (v: object) => (c ? api.put(`/categories/${c.id}`, v) : api.post("/categories", v)),
    CHANGED,
  );
  const set = (k: keyof typeof f) => (v: string) => setF({ ...f, [k]: v });
  const hasChildren = Boolean(c && all.some((x) => x.parent_id === c.id));
  function submit(e: FormEvent) {
    e.preventDefault();
    const body = { ...f, parent_id: f.parent_id || null };
    save.mutate(c ? { ...body, version: c.version } : body, {
      onSuccess: () => {
        onSaved(`„${f.name.trim()}“ wurde gespeichert.`);
        onClose();
      },
    });
  }
  return (
    <Dialog open title={c ? `„${c.name}“ ändern` : "Kategorie anlegen"} onClose={onClose}>
      <form onSubmit={submit} noValidate>
        <ErrorAlert error={save.error} />
        <Field
          label="Bezeichnung"
          autoFocus
          required
          maxLength={60}
          value={f.name}
          error={fieldError(save.error, "name")}
          onChange={(e) => set("name")(e.target.value)}
        />
        <SelectField
          label="Gehört zu"
          value={f.parent_id}
          disabled={hasChildren}
          hint={hasChildren ? "Hat Unterkategorien und bleibt deshalb Hauptkategorie" : undefined}
          error={fieldError(save.error, "parent_id")}
          onChange={set("parent_id")}
          options={[
            { value: "", label: "Hauptkategorie" },
            ...all
              .filter((x) => !x.parent_id && x.id !== c?.id && (x.is_active || x.id === c?.parent_id))
              .map((x) => ({ value: x.id, label: x.name })),
          ]}
        />
        <SelectField label="Art" value={f.direction} onChange={set("direction")} options={DIRECTIONS} />
        <div className="grid grid-2 tight">
          <SelectField label="Farbe" value={f.color} onChange={set("color")} options={COLORS} />
          <SelectField label="Symbol" value={f.icon} onChange={set("icon")} options={ICONS} />
        </div>
        <p className="muted cat-name">
          <CategoryIcon category={{ ...f, color: f.color, icon: f.icon } as unknown as Category} size={24} />{" "}
          Vorschau
        </p>
        <div className="row end">
          <button type="button" className="btn" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" disabled={save.isPending}>
            Speichern
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function MergeDialog({
  all,
  source,
  onClose,
  onSaved,
}: {
  all: Category[];
  source: Category;
  onClose: () => void;
  onSaved: (message: string) => void;
}) {
  const hasChildren = all.some((c) => c.parent_id === source.id);
  const targets = all.filter(
    (c) => c.id !== source.id && c.is_active && c.parent_id !== source.id && !(hasChildren && c.parent_id),
  );
  const [target, setTarget] = useState("");
  const save = useAction(
    () => api.post(`/categories/${source.id}/merge`, { version: source.version, target_id: target }),
    CHANGED,
  );
  return (
    <Dialog open title={`„${source.name}“ zusammenführen`} onClose={onClose}>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate(undefined, {
            onSuccess: () => {
              onSaved(`„${source.name}“ gehört jetzt zu „${categoryName(all, target)}“.`);
              onClose();
            },
          });
        }}
      >
        <ErrorAlert error={save.error} />
        <p>
          Alle Buchungen{hasChildren ? ", Unterkategorien" : ""} und Regeln gehen auf die gewählte Kategorie
          über. „{source.name}“ wird danach gelöscht. Das lässt sich nicht rückgängig machen.
        </p>
        <SelectField
          label="Neue Kategorie"
          required
          value={target}
          onChange={setTarget}
          options={[
            { value: "", label: "Bitte wählen" },
            ...targets
              .map((c) => ({ value: c.id, label: categoryName(all, c.id)! }))
              .sort((a, b) => a.label.localeCompare(b.label, "de")),
          ]}
        />
        <div className="row end">
          <button type="button" className="btn" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" disabled={!target || save.isPending}>
            Zusammenführen
          </button>
        </div>
      </form>
    </Dialog>
  );
}
