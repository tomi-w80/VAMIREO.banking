import { describe, expect, it } from "vitest";
import { DOCS } from "../../pages/info/docs";
import { headings } from "../../pages/info/Markdown";
import { HELP, helpFor } from "./help";
import { isGroup, SYS_NAV, WORK_NAV } from "./nav";

describe("Hilfe im Kontext (TA-H07)", () => {
  it("verweist nur auf vorhandene Abschnitte", () => {
    const ids = (source: string) => new Set(headings(source).map((h) => h.id));
    const user = ids(DOCS.userHandbook);
    const admin = ids(DOCS.adminHandbook);
    expect(HELP.USER.filter(([, id]) => !user.has(id))).toEqual([]);
    expect(HELP.ADMIN.filter(([, id]) => !admin.has(id))).toEqual([]);
  });

  it("kennt jede Seite der Navigation", () => {
    const pages = [...WORK_NAV, ...SYS_NAV.filter((g) => g.id !== "info")].flatMap((e) =>
      isGroup(e) ? e.items.map((i) => i.to) : [e.to],
    );
    expect(pages.filter((p) => !helpFor(p.split("?")[0] ?? "").includes("#"))).toEqual([]);
  });
});
