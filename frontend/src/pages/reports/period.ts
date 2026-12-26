/** Zeiträume und Adressen der Auswertungen. Tage werden als „JJJJ-MM-TT“ verarbeitet, ohne Zeitzone. */

export const PERIODS = [
  { value: "monat", label: "Dieser Monat" },
  { value: "vormonat", label: "Letzter Monat" },
  { value: "jahr", label: "Dieses Jahr" },
  { value: "vorjahr", label: "Letztes Jahr" },
  { value: "12monate", label: "Letzte 12 Monate" },
  { value: "frei", label: "Freier Zeitraum" },
];

const iso = (y: number, m: number, d: number) => new Date(Date.UTC(y, m, d)).toISOString().slice(0, 10);
const isDay = (v: string | null): v is string => v !== null && /^\d{4}-\d{2}-\d{2}$/.test(v);

export interface Period {
  key: string;
  from: string;
  to: string;
}

export function resolvePeriod(params: URLSearchParams, fallback: string, today: string): Period {
  const key = params.get("zeitraum") ?? fallback;
  const y = Number(today.slice(0, 4));
  const m = Number(today.slice(5, 7)) - 1;
  switch (key) {
    case "frei": {
      const [from, to] = [params.get("von"), params.get("bis")];
      return { key, from: isDay(from) ? from : iso(y, m, 1), to: isDay(to) ? to : today };
    }
    case "monat":
      return { key, from: iso(y, m, 1), to: iso(y, m + 1, 0) };
    case "vormonat":
      return { key, from: iso(y, m - 1, 1), to: iso(y, m, 0) };
    case "vorjahr":
      return { key, from: iso(y - 1, 0, 1), to: iso(y - 1, 11, 31) };
    case "12monate":
      return { key, from: iso(y, m - 11, 1), to: iso(y, m + 1, 0) };
    default:
      return { key: "jahr", from: iso(y, 0, 1), to: iso(y, 11, 31) };
  }
}

export const addMonths = (month: string, n: number) =>
  iso(Number(month.slice(0, 4)), Number(month.slice(5, 7)) - 1 + n, 1);

const long = new Intl.DateTimeFormat("de-DE", { month: "long", year: "numeric", timeZone: "UTC" });
const short = new Intl.DateTimeFormat("de-DE", { month: "short", year: "2-digit", timeZone: "UTC" });
export const monthName = (day: string) => long.format(new Date(`${day}T00:00:00Z`));
export const monthShort = (day: string) => short.format(new Date(`${day}T00:00:00Z`));

/** Umsatzliste mit genau den Buchungen, aus denen eine Zahl besteht (B-UI-03). */
export function listLink(v: {
  accounts: { id: string }[];
  from: string;
  to: string;
  direction?: "in" | "out";
  category?: string;
  exact?: boolean;
}): string {
  const q = new URLSearchParams({
    konto: v.accounts.map((a) => a.id).join(","),
    von: v.from,
    bis: v.to,
    vorgemerkt: "false",
  });
  if (v.direction) q.set("art", v.direction);
  if (v.category) q.set("kategorie", v.category);
  if (v.exact) q.set("genau", "true");
  return `/umsaetze?${q}`;
}

/** Runde Achsenwerte, die alle Werte einschließen; Balken beginnen immer bei 0. */
export function axisTicks(values: number[], zero: boolean): number[] {
  let low = Math.min(...values, ...(zero ? [0] : []));
  let high = Math.max(...values, ...(zero ? [0] : []));
  if (!Number.isFinite(low)) [low, high] = [0, 1];
  if (low === high) [low, high] = zero ? [0, 1] : [low - 1, high + 1];
  const raw = (high - low) / 4;
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((f) => f * magnitude).find((s) => s >= raw * 0.999999)!;
  const out = [];
  for (let i = Math.floor(low / step + 1e-9); i <= Math.ceil(high / step - 1e-9); i++) out.push(i * step);
  return out;
}

/** Veränderung in Prozent als Text; ohne sinnvolle Bezugsgröße leer. */
export function change(now: string, before: string): string {
  const [a, b] = [Math.abs(Number(now)), Math.abs(Number(before))];
  if (!b) return "";
  const p = Math.round(((a - b) / b) * 100);
  return p === 0 ? "unverändert" : `${p > 0 ? "+" : "−"}${Math.abs(p).toLocaleString("de-DE")} %`;
}
