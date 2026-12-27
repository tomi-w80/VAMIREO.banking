import { expect, test } from "vitest";
import { restOf } from "./CollectiveForm";

test("Differenz einer Sammelbuchung behält das Vorzeichen der Buchung (B-U-09)", () => {
  expect(restOf("-152.50", [{ amount: "100.00" }, { amount: "50.00" }])).toBe("-2.50");
  expect(restOf("-90.00", [{ amount: "60.00" }, { amount: "30.00" }])).toBe("0.00");
  expect(restOf("100.00", [{ amount: "-99.99" }])).toBe("0.01");
  expect(restOf("-10.00", [])).toBe("-10.00");
});
