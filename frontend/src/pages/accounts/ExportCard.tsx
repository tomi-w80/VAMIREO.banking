import { useMutation } from "@tanstack/react-query";
import { requestFile, saveFile } from "../../api/client";
import { today } from "../../components/format";
import { Alert, ErrorAlert, useConfirm } from "../../components/ui";

/** Alle Daten des Haushalts in offenen Formaten (B-M-03). */
export function ExportCard() {
  const { confirm, element } = useConfirm();
  const run = useMutation({
    mutationFn: () => requestFile("POST", "/household/export"),
    onSuccess: (blob) => saveFile(blob, `VAMIREO.banking-Export-${today()}.zip`),
  });
  return (
    <section className="card" aria-labelledby="gesamtexport">
      {element}
      <h2 id="gesamtexport">Alle Daten exportieren</h2>
      <p>
        Die ZIP-Datei enthält alle Konten, Umsätze, Kategorien, Regeln, Budgets, Kontoauszüge und Belege des
        Haushalts, lesbar auch ohne diese Anwendung. Zugangsdaten der Banken, Passwörter und persönliche
        Budgets anderer sind nicht enthalten. Eine Datensicherung ersetzt sie nicht.
      </p>
      <ErrorAlert error={run.error} />
      <div aria-live="polite">
        {run.isPending && <p>Der Export wird erstellt. Das kann einige Minuten dauern.</p>}
        {run.isSuccess && <Alert kind="ok">Der Export ist erstellt.</Alert>}
      </div>
      <button
        className="btn"
        disabled={run.isPending}
        onClick={async () => {
          if (
            await confirm(
              "Die Datei ist nicht verschlüsselt und enthält die Finanzdaten aller Personen. Bitte bewahren Sie sie sicher auf. Export erstellen?",
            )
          )
            run.mutate();
        }}
      >
        Export erstellen
      </button>
    </section>
  );
}
