/** Handbuchabschnitt zur Seite (TA-H07). Reihenfolge zählt: das erste passende Muster gilt. */
const USER: [RegExp, string][] = [
  [/^\/$/, "2-1-uebersicht-und-kontenliste"],
  [/^\/konten/, "2-konten"],
  [/^\/umsaetze/, "3-1-ansehen-und-suchen"],
  [/^\/buchungen\/vorlagen/, "3-6-wiederkehrende-buchungen"],
  [/^\/import/, "4-kontoauszuege-importieren"],
  [/^\/bankzugaenge/, "7-kontenabruf-bei-der-bank"],
  [/^\/nicht-zugeordnet/, "5-1-kategorie-vergeben"],
  [/^\/umbuchungen/, "5-4-umbuchungen"],
  [/^\/regeln/, "5-3-regeln"],
  [/^\/kategorien/, "5-5-kategorien-pflegen"],
  [/^\/auswertungen\/einnahmen/, "8-1-einnahmen-und-ausgaben"],
  [/^\/auswertungen\/kategorien/, "8-2-kategorien-im-vergleich"],
  [/^\/auswertungen\/vermoegen/, "8-3-vermoegensverlauf"],
  [/^\/auswertungen\/budgets/, "8-4-budgets"],
  [/^\/auswertungen\/vorschau/, "8-5-vorschau"],
  [/^\/haushalt/, "6-personen-und-freigaben"],
  [/^\/(konto|benachrichtigungen)$/, "9-oberflaeche-und-einstellungen"],
];
const ADMIN: [RegExp, string][] = [
  [/^\/admin\/benutzer/, "2-benutzer"],
  [/^\/admin\/rollen/, "3-rollen-und-rechte"],
  [/^\/admin\/organisation/, "5-organisation"],
  [/^\/admin\/banking/, "16-banken-und-fints"],
  [/^\/admin\/ldap/, "4-verzeichnisdienst-ldap-active-directory"],
  [/^\/admin\/e-mail\/protokoll/, "6-versandprotokoll"],
  [/^\/admin\/e-mail/, "7-e-mail-versand-smtp"],
  [/^\/admin\/vorlagen/, "8-e-mail-vorlagen"],
  [/^\/admin\/einstellungen/, "9-einstellungen"],
  [/^\/admin\/protokoll/, "10-audit-protokoll"],
  [/^\/admin\/system/, "11-systeminformationen"],
];
export const HELP = { USER, ADMIN };

/** Adresse des passenden Abschnitts, sonst das Handbuch von vorn. */
export function helpFor(path: string): string {
  const find = (list: [RegExp, string][]) => list.find(([pattern]) => pattern.test(path))?.[1];
  const user = find(USER);
  if (user) return `/admin/handbuch#${user}`;
  const admin = find(ADMIN);
  return admin ? `/admin/handbuch/administration#${admin}` : "/admin/handbuch";
}
