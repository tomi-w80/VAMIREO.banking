import type { Category } from "../api/types";

export interface CategoryNode {
  main: Category;
  children: Category[];
}

/** Hauptkategorien mit ihren Unterkategorien; die Reihenfolge (nach Namen) liefert der Server. */
export const categoryTree = (all: Category[]): CategoryNode[] =>
  all
    .filter((c) => !c.parent_id)
    .map((main) => ({ main, children: all.filter((c) => c.parent_id === main.id) }));

/** „Lebensmittel › Supermarkt“ */
export function categoryName(all: Category[], id: string | null | undefined): string | undefined {
  const c = all.find((x) => x.id === id);
  const parent = c?.parent_id && all.find((x) => x.id === c.parent_id);
  return c && parent ? `${parent.name} › ${c.name}` : c?.name;
}

/** Auswählbar sind aktive Kategorien und die bereits gesetzte (B-C-03). */
export const selectableTree = (all: Category[], current?: string | null): CategoryNode[] =>
  categoryTree(
    all.filter(
      (c) => c.is_active || c.id === current || all.some((x) => x.id === current && x.parent_id === c.id),
    ),
  );
