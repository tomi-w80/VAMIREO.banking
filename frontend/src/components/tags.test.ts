import { expect, test } from "vitest";
import { addTags } from "./tags";

test("Schlagwörter werden bereinigt, zusammengeführt und begrenzt", () => {
  expect(addTags([], " #Urlaub  2027, hotel; ,")).toEqual(["Urlaub 2027", "hotel"]);
  expect(addTags(["Hotel"], "HOTEL")).toEqual(["Hotel"]);
  // vorhandene Schreibweise übernehmen
  expect(addTags([], "urlaub 2027", ["Urlaub 2027"])).toEqual(["Urlaub 2027"]);
  expect(addTags([], Array.from({ length: 12 }, (_, i) => `t${i}`).join(","))).toHaveLength(10);
  expect(addTags([], "x".repeat(60))[0]).toHaveLength(40);
});
