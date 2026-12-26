import { describe as group, expect, it } from "vitest";
import type { Transaction } from "../../api/types";
import { EMPTY_RULE, describe, ruleFrom } from "./rules";

const tx = (extra: Partial<Transaction>) =>
  ({
    amount: "-12.00",
    display_name: null,
    counterparty_name: null,
    purpose: null,
    booking_text: null,
    creditor_id: null,
    parts: [{ category_id: "k", transfer: null }],
    ...extra,
  }) as unknown as Transaction;

group("Regeln (B-C-05, B-C-07)", () => {
  it("bevorzugt beim Vorschlag die Gläubiger-ID, dann den Namen", () => {
    const id = "DE98ZZZ09999999999";
    expect(ruleFrom(tx({ creditor_id: id, counterparty_name: "Verein" }))).toMatchObject({
      name: "Verein",
      creditor_id: id,
      counterparty: null,
      direction: "out",
      category_id: "k",
    });
    expect(ruleFrom(tx({ counterparty_name: "A;  B GmbH", purpose: "x" }))).toMatchObject({
      counterparty: "A B GmbH",
      text: null,
    });
    expect(ruleFrom(tx({ purpose: "Zeitung" })).text).toBe("Zeitung");
  });
  it("beschreibt Bedingungen und Wirkung in Worten", () => {
    const text = describe(
      {
        ...EMPTY_RULE,
        counterparty: "Frischo; Kauflust",
        amount_min: "5.00",
        transfer_account_id: "weg",
        display_name: "Markt",
      },
      [],
      [],
    );
    expect(text.when.replace(/\u00a0/g, " ")).toBe("Gegenseite enthält „Frischo“ oder „Kauflust“, ab 5,00 €");
    expect(text.then).toBe("Umbuchung mit „nicht mehr freigegebenes Konto“, Name „Markt“");
  });
});
