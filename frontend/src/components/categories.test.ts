import { describe, expect, it } from "vitest";
import type { Category } from "../api/types";
import { categoryName, categoryTree, selectableTree } from "./categories";

const cat = (id: string, parent_id: string | null = null, is_active = true): Category => ({
  id,
  parent_id,
  name: id.toUpperCase(),
  direction: "out",
  color: "grau",
  icon: "tag",
  is_active,
  version: 1,
  transactions: 0,
});
const all = [cat("a"), cat("a1", "a"), cat("a2", "a", false), cat("b", null, false), cat("b1", "b", false)];

describe("Kategorien (B-C-01, B-C-03)", () => {
  it("bildet zwei Ebenen", () => {
    expect(categoryTree(all).map((n) => [n.main.id, n.children.map((c) => c.id)])).toEqual([
      ["a", ["a1", "a2"]],
      ["b", ["b1"]],
    ]);
  });
  it("nennt die Hauptkategorie mit", () => {
    expect(categoryName(all, "a1")).toBe("A › A1");
    expect(categoryName(all, "a")).toBe("A");
    expect(categoryName(all, null)).toBeUndefined();
  });
  it("bietet deaktivierte nur an, wenn sie bereits gesetzt sind", () => {
    const ids = (current?: string) =>
      selectableTree(all, current).flatMap((n) => [n.main.id, ...n.children.map((c) => c.id)]);
    expect(ids()).toEqual(["a", "a1"]);
    expect(ids("b1")).toEqual(["a", "a1", "b", "b1"]);
  });
});
