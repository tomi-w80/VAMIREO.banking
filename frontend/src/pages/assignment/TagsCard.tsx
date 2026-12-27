import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { BOOKING_DATA, useAction, useTags } from "../../api/hooks";
import type { Tag } from "../../api/types";
import { MAX_TAG_LENGTH } from "../../components/tags";
import { Alert, Dialog, ErrorAlert, Field, fieldError } from "../../components/ui";

/** Schlagwörter umbenennen, zusammenführen und entfernen (B-C-09). */
export function TagsCard({ editable }: { editable: boolean }) {
  const tags = useTags().data ?? [];
  const [edit, setEdit] = useState<Tag | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  return (
    <section className="card" aria-labelledby="schlagwoerter">
      <h2 id="schlagwoerter">Schlagwörter</h2>
      <p className="muted">
        Schlagwörter fassen Buchungen über Kategorien hinweg zusammen, zum Beispiel alle Ausgaben eines
        Urlaubs. Sie vergeben sie an der Buchung.
      </p>
      <div aria-live="polite">{message && <Alert kind="ok">{message}</Alert>}</div>
      {tags.length === 0 ? (
        <p>Noch keine Schlagwörter.</p>
      ) : (
        <ul className="plain cat-tree">
          {tags.map((t) => (
            <li key={t.name} className="cat-row">
              <span className="cat-name">
                <span className="tag">{t.name}</span>
                <Link className="small" to={`/umsaetze?schlagwort=${encodeURIComponent(t.name)}`}>
                  {t.count === 1 ? "1 Buchung" : `${t.count} Buchungen`}
                </Link>
              </span>
              {editable && (
                <button className="btn small" aria-label={`${t.name} ändern`} onClick={() => setEdit(t)}>
                  Ändern
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {edit && (
        <TagDialog key={edit.name} tag={edit} all={tags} onClose={() => setEdit(null)} onSaved={setMessage} />
      )}
    </section>
  );
}

function TagDialog({
  tag,
  all,
  onClose,
  onSaved,
}: {
  tag: Tag;
  all: Tag[];
  onClose: () => void;
  onSaved: (message: string) => void;
}) {
  const [name, setName] = useState(tag.name);
  const save = useAction(
    (new_name: string | null) => api.put<{ changed: number }>("/tags", { name: tag.name, new_name }),
    BOOKING_DATA,
  );
  const run = (value: string | null, text: string) =>
    save.mutate(value, {
      onSuccess: () => {
        onSaved(text);
        onClose();
      },
    });
  const wanted = name.trim();
  const other = all.find((t) => t.name !== tag.name && t.name.toLowerCase() === wanted.toLowerCase());
  return (
    <Dialog open title={`Schlagwort „${tag.name}“`} onClose={onClose}>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          run(
            wanted,
            other
              ? `„${tag.name}“ gehört jetzt zu „${other.name}“.`
              : `„${tag.name}“ heißt jetzt „${wanted}“.`,
          );
        }}
      >
        <ErrorAlert error={save.error} />
        <Field
          label="Bezeichnung"
          autoFocus
          required
          maxLength={MAX_TAG_LENGTH}
          value={name}
          hint={other ? `Wird mit „${other.name}“ zusammengeführt` : undefined}
          error={fieldError(save.error, "new_name")}
          onChange={(e) => setName(e.target.value)}
        />
        <p className="small muted">Geändert werden alle Buchungen, die Sie bearbeiten dürfen.</p>
        <div className="row end">
          <button
            type="button"
            className="btn danger"
            disabled={save.isPending}
            onClick={() => run(null, `„${tag.name}“ wurde entfernt.`)}
          >
            Überall entfernen
          </button>
          <button type="button" className="btn" onClick={onClose}>
            Abbrechen
          </button>
          <button
            className="btn primary"
            type="submit"
            disabled={!wanted || wanted === tag.name || save.isPending}
          >
            Speichern
          </button>
        </div>
      </form>
    </Dialog>
  );
}
