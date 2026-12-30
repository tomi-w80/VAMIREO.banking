import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";

const ORIGIN = new URL(process.env.E2E_BASE_URL ?? "http://127.0.0.1:8491").origin;

export function watchProblems(page: Page, origin = ORIGIN) {
  const problems: string[] = [];
  page.on("console", (m) => {
    if (m.type() === "error" && !m.text().startsWith("Failed to load resource")) problems.push(m.text());
  });
  page.on("request", (r) => {
    const url = new URL(r.url());
    if (url.protocol.startsWith("http") && url.origin !== origin) problems.push(`Externe Anfrage: ${r.url()}`);
  });
  return problems;
}

export async function axe(page: Page, label: string) {
  const result = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  expect(result.violations.map((v) => `${label}: ${v.id} – ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`)).toEqual(
    [],
  );
}
