import { describe, expect, it } from "vitest";
import type { TransactionPart } from "../../api/types";
import { changed, newDraft, openRest, toBody, toDraft } from "./parts";

const part = (amount: string, extra: Partial<TransactionPart> = {}): TransactionPart => ({
  id: `p${amount}`,
  amount,
  category_id: null,
  category_source: null,
  rule: null,
  note: null,
  transfer: null,
  ...extra,
});

describe("Aufteilung (B-C-04)", () => {
  it("zeigt den offenen Rest centgenau in Richtung der Buchung", () => {
    const drafts = [newDraft("420,00"), newDraft("79,99")];
    expect(openRest("-500.00", drafts)).toBe("0.01");
    expect(openRest("-500.00", [newDraft("500,30"), newDraft("-0,30")])).toBe("0.00");
    expect(openRest("500.00", [newDraft("")])).toBe("500.00");
    expect(openRest("500.00", [newDraft("abc")])).toBeNull();
  });
  it("sendet Beträge mit dem Vorzeichen der Buchung", () => {
    const drafts = [newDraft("420,00"), { ...newDraft("80,00"), category: "k", note: " Januar " }];
    expect(toBody("-500.00", drafts).map((p) => [p.amount, p.category_id, p.note])).toEqual([
      ["-420.00", null, null],
      ["-80.00", "k", "Januar"],
    ]);
    // Ein Teilbetrag folgt dem Betrag der Buchung, auch nach dessen Änderung
    expect(toBody("-12.00", [newDraft("10,00")])[0]!.amount).toBe("-12.00");
  });
  it("erkennt, ob etwas geändert wurde", () => {
    const parts = [part("-420.00"), part("-80.00", { note: "x" })];
    const drafts = parts.map((p) => toDraft(p, true));
    expect(changed(parts, drafts, true)).toBe(false);
    expect(changed(parts, drafts.slice(0, 1), true)).toBe(true);
    expect(changed(parts, [{ ...drafts[0]!, category: "k" }, drafts[1]!], true)).toBe(true);
    expect(changed(parts.slice(0, 1), [{ ...drafts[0]!, amount: "1,00" }], true)).toBe(false);
  });
});
