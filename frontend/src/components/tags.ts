export const MAX_TAGS = 10;
export const MAX_TAG_LENGTH = 40;

/** Eingabe wie „Urlaub 2027, #Hotel“ ergänzen. Groß- und Kleinschreibung unterscheidet Schlagwörter nicht (B-C-09). */
export function addTags(tags: string[], text: string, known: string[] = []): string[] {
  const next = [...tags];
  for (const raw of text.split(/[,;]/)) {
    const name = raw.trim().replace(/^#+/, "").trim().replace(/\s+/g, " ").slice(0, MAX_TAG_LENGTH);
    const same = (t: string) => t.toLocaleLowerCase("de") === name.toLocaleLowerCase("de");
    if (name && next.length < MAX_TAGS && !next.some(same)) next.push(known.find(same) ?? name);
  }
  return next;
}
