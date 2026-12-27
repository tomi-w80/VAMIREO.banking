import type { Corrected } from "../../api/types";
import { formatDate } from "../../components/format";
import { formatMoney } from "../../components/money";

const LABELS: Record<keyof Corrected, string> = {
  booking_date: "Buchungstag",
  amount: "Betrag",
  currency: "Währung",
  counterparty_name: "Gegenseite",
  purpose: "Verwendungszweck",
};

/** Was die Datei enthielt, bevor die Person die Angabe berichtigt hat (B-I-22). */
export function CorrectedValues({ values }: { values: Corrected }) {
  const text = (Object.keys(LABELS) as (keyof Corrected)[])
    .filter((k) => k in values)
    .map((k) => {
      const v = values[k];
      const shown = !v
        ? "nicht gelesen"
        : k === "amount"
          ? formatMoney(v)
          : k === "booking_date"
            ? formatDate(v)
            : v;
      return `${LABELS[k]}: ${shown}`;
    });
  return <>In der Datei: {text.join(", ")}</>;
}
