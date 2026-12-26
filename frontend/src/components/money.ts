/**
 * Beträge werden als Text verarbeitet („-1234.50“), nie als Gleitkommazahl (B-K-06). Verbindlich
 * rechnet der Server; hier wird dargestellt, die deutsche Eingabe umgewandelt und beim Aufteilen in ganzen Cent
 * (BigInt) der offene Rest gezeigt.
 */
const eur = new Intl.NumberFormat("de-DE", { style: "currency", currency: "EUR" });

export function formatMoney(value: string): string {
  // Intl.NumberFormat nimmt Dezimaltexte ohne Umweg über number entgegen (ES2023)
  return eur.format(value as unknown as number);
}

export const isNegative = (value: string) => value.startsWith("-") && /[1-9]/.test(value);

/** Deutsche Eingabe („1.234,56“, „-12,5“, „12.50“) in die Schreibweise der Schnittstelle; null bei Unklarheit. */
export function parseMoney(input: string): string | null {
  const text = input.replace(/[\s€]/g, "").replace(/^[−–]/, "-");
  const german = /^([-+]?)(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?$/.exec(text);
  const plain = german ? null : /^([-+]?)(\d+)\.(\d{1,2})$/.exec(text);
  const m = german ?? plain;
  if (!m) return null;
  const whole = m[2]!.replace(/\./g, "").replace(/^0+(?=\d)/, "");
  if (whole.length > 12) return null;
  return `${m[1] === "-" ? "-" : ""}${whole}.${(m[3] ?? "").padEnd(2, "0")}`;
}

/** Vorbelegung eines Eingabefelds: „-1234.50“ → „-1234,50“. */
export const moneyInput = (value: string) => value.replace(".", ",");

/** „-1234.50“ → -123450n */
export const toCents = (value: string) => BigInt(value.replace(".", ""));

/** -123450n → „-1234.50“ */
export function fromCents(cents: bigint): string {
  const digits = (cents < 0n ? -cents : cents).toString().padStart(3, "0");
  return `${cents < 0n ? "-" : ""}${digits.slice(0, -2)}.${digits.slice(-2)}`;
}

/** IBAN in Vierergruppen. */
export const formatIban = (iban: string) => iban.replace(/(.{4})(?=.)/g, "$1 ");
