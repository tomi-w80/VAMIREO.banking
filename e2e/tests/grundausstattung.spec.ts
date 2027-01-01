/**
 * Grundausstattung, Konten, Buchungen und Dateiimport: Anmeldung, Zwei-Faktor-Pflicht, Sys-Gliederung (TA §5.1), Organisation,
 * VAMIREO-Anwendungen, Benachrichtigungen und Barrierefreiheit (axe). Nur fiktive Daten.
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { expect, test, type Page } from "@playwright/test";
import { axe, watchProblems } from "./helpers";
import { totp } from "./totp";

const ADMIN = process.env.E2E_ADMIN_USER ?? "admin";
const ADMIN_PW = process.env.E2E_ADMIN_PASSWORD ?? "";
const ORIGINAL_LOGO = new URL("../../assets/branding/vamireo-banking-logo.webp", import.meta.url);

test.describe.configure({ mode: "serial" });
let secret = "";
let recovery: string[] = [];

async function login(page: Page) {
  await page.goto("/app/");
  await page.getByLabel("Benutzername").fill(ADMIN);
  await page.getByLabel("Passwort", { exact: true }).fill(ADMIN_PW);
  await page.getByRole("button", { name: "Anmelden", exact: true }).click();
}

async function loginWithCode(page: Page) {
  await login(page);
  // Wiederherstellungscodes: der TOTP-Code eines Zeitfensters ist nur einmal verwendbar
  await page.getByLabel("Code").fill(recovery.shift()!);
  await page.getByRole("button", { name: "Bestätigen" }).click();
  await expect(page.getByRole("navigation", { name: "Systemverwaltung" })).toBeVisible();
}

test("Anmeldeseite: Original-Logo unverändert, keine externen Anfragen, barrierefrei", async ({ page }) => {
  const problems = watchProblems(page);
  await page.goto("/app/");
  await expect(page.getByRole("heading", { name: "Anmelden" })).toBeVisible();
  const logo = page.getByRole("img", { name: "VAMIREO.banking" });
  await expect(logo).toBeVisible();
  const res = await page.request.get((await logo.getAttribute("src"))!);
  expect(Buffer.from(await res.body()).equals(readFileSync(ORIGINAL_LOGO))).toBe(true);
  await axe(page, "Anmeldung");
  expect(problems).toEqual([]);
});

test("Administrator: Zwei-Faktor-Pflicht, danach direkt sys in der Pflichtgliederung (TA-P03, TA-N03, TA §5.1)", async ({
  page,
}) => {
  const problems = watchProblems(page);
  await login(page);
  await expect(page.getByRole("heading", { name: "Zwei-Faktor-Anmeldung einrichten" })).toBeVisible();
  await page.getByRole("button", { name: "Einrichtung starten" }).click();
  secret = (await page.locator("code").first().innerText()).trim();
  await page.getByLabel("Code aus der App").fill(totp(secret));
  await page.getByRole("button", { name: "Aktivieren" }).click();
  await expect(page.locator(".codes li")).toHaveCount(10);
  recovery = (await page.locator(".codes li").allInnerTexts()).map((c) => c.trim());
  await page.getByRole("button", { name: /Codes gesichert/ }).click();

  // Nur Verwaltungsrechte: Start im Systembereich
  await expect(page.getByRole("heading", { name: "Benutzer", exact: true })).toBeVisible();
  const sys = page.getByRole("navigation", { name: "Systemverwaltung" });
  const groups = await sys.locator("button.nav-group .nav-label").allInnerTexts();
  expect(groups).toEqual(["Benutzer und Rechte", "Organisation", "Banking", "Anbindungen", "System", "Info"]);
  await axe(page, "Benutzer");
  // Kein fachlicher Menüpunkt ohne fachliche Rechte
  await page.getByRole("navigation", { name: "Anwendungen" }).getByRole("link", { name: "banking" }).click();
  const work = page.getByRole("navigation", { name: "Hauptnavigation" });
  await expect(work.getByRole("link")).toHaveCount(1);
  expect(problems).toEqual([]);
});

test("Organisation: Stammdaten mit Prüfung, Name erscheint in der Kopfzeile (TA-O01)", async ({ page }) => {
  await loginWithCode(page);
  await page.goto("/app/admin/organisation");
  await expect(page.getByRole("heading", { name: "Organisation", level: 1 })).toBeVisible();
  await page.getByLabel("Name", { exact: true }).fill("Familie Mustermann");
  await page.getByLabel("Website").fill("keine Adresse");
  await page.getByRole("button", { name: "Speichern" }).click();
  await expect(page.locator(".field .error")).toBeVisible();
  await page.getByLabel("Website").fill("");
  await page.getByRole("button", { name: "Speichern" }).click();
  await expect(page.getByText("Gespeichert.")).toBeVisible();
  await expect(page.getByRole("banner").getByText("Familie Mustermann")).toBeVisible();
  await axe(page, "Organisation");
});

test("Einstellungen: VAMIREO-Anwendungen als Liste, nur https, Link öffnet neuen Tab (TA-Q01–Q04)", async ({ page }) => {
  await loginWithCode(page);
  await page.goto("/app/admin/einstellungen");
  const first = page.getByRole("listitem", { name: "Anwendung 1" });
  await first.getByLabel("Adresse").fill("http://doku.example.org");
  await page.getByRole("button", { name: "Speichern" }).click();
  await expect(first.locator(".error")).toBeVisible();
  await first.getByLabel("Adresse").fill("https://doku.example.org");
  await page.getByRole("button", { name: "Speichern" }).click();
  await expect(page.getByText("Gespeichert. Die Einstellungen gelten ab sofort.")).toBeVisible();
  const link = page.getByRole("navigation", { name: "Weitere VAMIREO-Anwendungen" }).getByRole("link");
  await expect(link).toHaveCount(1);
  await expect(link).toHaveAttribute("target", "_blank");
  await expect(link).toHaveAttribute("rel", /noopener/);
  await axe(page, "Einstellungen");
});

test("Versandprotokoll, Benachrichtigungen und Info sind erreichbar und barrierefrei", async ({ page }) => {
  await loginWithCode(page);
  await page.goto("/app/admin/e-mail/protokoll");
  await expect(page.getByRole("heading", { name: "Versandprotokoll" })).toBeVisible();
  await axe(page, "Versandprotokoll");
  await page.goto("/app/benachrichtigungen");
  await expect(page.getByRole("heading", { name: "Benachrichtigungen" })).toBeVisible();
  await axe(page, "Benachrichtigungen");
  await page.goto("/app/admin/software-info");
  await expect(page.getByRole("heading", { name: /Software-Info/ })).toBeVisible();
  await axe(page, "Software-Info");
  // Dunkler Modus: gleiche Prüfung (TA-F02, TA-D01)
  await page.evaluate(() => document.documentElement.setAttribute("data-theme", "dark"));
  await axe(page, "Software-Info dunkel");
});

/* ---- Familie: Personen, Konten und Freigaben ---- */
const START_PW = "Startpasswort-fuer-Tests-1";
const FAMILY_PW = "Familien-Passwort-2026";
const codes: Record<string, string[]> = {};
const keys: Record<string, string> = {};
/** Zeitfenster des zuletzt benutzten Codes je Person: Jeder Code gilt nur einmal. */
const usedWindow: Record<string, number> = {};

/** Aufruf der internen Schnittstelle mit der Sitzung der Seite. */
async function call(page: Page, method: string, path: string, body?: unknown) {
  return page.evaluate(
    async ([m, p, b]) => {
      const base = "/api/internal/v1";
      const me = await (await fetch(`${base}/auth/me`)).json();
      const r = await fetch(base + p, {
        method: m as string,
        headers: { "Content-Type": "application/json", "X-CSRF-Token": me.csrf_token },
        body: b === undefined ? undefined : JSON.stringify(b),
      });
      return { status: r.status, json: await r.json().catch(() => null) };
    },
    [method, path, body] as const,
  );
}

async function signIn(page: Page, user: string, password: string) {
  await page.goto("/app/");
  await page.getByLabel("Benutzername").fill(user);
  await page.getByLabel("Passwort", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Anmelden", exact: true }).click();
}

/** Erste Anmeldung: Startpasswort ändern, Zwei-Faktor einrichten. */
async function firstLogin(page: Page, user: string) {
  await signIn(page, user, START_PW);
  await page.getByLabel("Aktuelles Passwort").fill(START_PW);
  await page.getByLabel("Neues Passwort", { exact: true }).fill(FAMILY_PW);
  await page.getByLabel("Neues Passwort wiederholen").fill(FAMILY_PW);
  await page.getByRole("button", { name: "Passwort ändern" }).click();
  await page.getByRole("button", { name: "Einrichtung starten" }).click();
  const key = (await page.locator("code").first().innerText()).trim();
  keys[user] = key;
  usedWindow[user] = Math.floor(Date.now() / 30_000);
  await page.getByLabel("Code aus der App").fill(totp(key));
  await page.getByRole("button", { name: "Aktivieren" }).click();
  await expect(page.locator(".codes li")).toHaveCount(10);
  codes[user] = (await page.locator(".codes li").allInnerTexts()).map((c) => c.trim());
  await page.getByRole("button", { name: /Codes gesichert/ }).click();
  await expect(page.getByRole("heading", { name: /Willkommen/ })).toBeVisible();
}

async function again(page: Page, user: string) {
  await signIn(page, user, FAMILY_PW);
  // Sind die zehn Ersatzcodes verbraucht, folgt der Code aus der App; er gilt nur einmal je Zeitfenster
  const window = () => Math.floor(Date.now() / 30_000);
  let code = codes[user]!.shift();
  if (!code) {
    while (window() === usedWindow[user]) await page.waitForTimeout(500);
    usedWindow[user] = window();
    code = totp(keys[user]!);
  }
  await page.getByLabel("Code").fill(code);
  await page.getByRole("button", { name: "Bestätigen" }).click();
  await expect(page.getByRole("heading", { name: /Willkommen/ })).toBeVisible();
}

test("Administration legt Eltern und Kind an, sieht aber selbst keine Konten (AT-15)", async ({ page }) => {
  await loginWithCode(page);
  const roles = (await call(page, "GET", "/admin/roles")).json as { id: string; key: string }[];
  for (const [username, first_name, role] of [
    ["petra", "Petra", "eltern"],
    ["kim", "Kim", "kind"],
  ]) {
    const u = await call(page, "POST", "/admin/users", {
      username,
      first_name,
      last_name: "Mustermann",
      password: START_PW,
    });
    expect(u.status).toBe(201);
    const r = await call(page, "POST", `/admin/users/${u.json.id}/roles`, {
      role_id: roles.find((x) => x.key === role)!.id,
      reason: "Fiktive Testfamilie",
    });
    expect(r.status).toBe(201);
  }
  expect((await call(page, "GET", "/accounts")).status).toBe(403);
});

test("Eltern: Konten anlegen, freigeben und die Sicht des Kindes prüfen (AT-09, B-R-08)", async ({ page }) => {
  const problems = watchProblems(page);
  await firstLogin(page, "petra");
  for (const [name, balance, group] of [
    ["Haushaltskonto", "1.234,56", "Alltag"],
    ["Taschengeld Kim", "25", "Kinder"],
  ]) {
    await page.goto("/app/konten/neu");
    await page.getByLabel("Bezeichnung").fill(name!);
    await page.getByLabel("Betrag in Euro").fill(balance!);
    await page.getByLabel("Gruppe").fill(group!);
    if (name === "Haushaltskonto") await axe(page, "Konto anlegen");
    await page.getByRole("button", { name: "Konto anlegen" }).click();
    await expect(page.getByRole("heading", { name: name!, level: 1 })).toBeVisible();
  }
  await axe(page, "Konto");
  await page.goto("/app/konten");
  await expect(page.locator(".stat.total")).toContainText(/1\.259,56\s€/);
  await axe(page, "Kontenliste");

  await page.goto("/app/haushalt/freigaben");
  await page.getByLabel("Zugriff von Kim Mustermann auf Taschengeld Kim").selectOption("view");
  await expect(page.getByText("Kim Mustermann: „Taschengeld Kim“ – Sehen.")).toBeVisible();
  await axe(page, "Freigaben");
  await page.getByRole("button", { name: "Was sieht Kim Mustermann?" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByText("Taschengeld Kim")).toBeVisible();
  await expect(dialog.getByText("Haushaltskonto")).toHaveCount(0);
  await axe(page, "Was sieht …?");
  await dialog.getByRole("button", { name: "Schließen" }).last().click();
  await page.evaluate(() => document.documentElement.setAttribute("data-theme", "dark"));
  await axe(page, "Freigaben dunkel");
  await page.goto("/app/konten");
  await page.evaluate(() => document.documentElement.setAttribute("data-theme", "dark"));
  await axe(page, "Kontenliste dunkel");
  expect(problems).toEqual([]);
});

test("Kind: sieht nur das freigegebene Konto, auch nicht über Adressen (AT-08)", async ({ page, browser }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  await firstLogin(page, "kim");
  await expect(page.getByRole("link", { name: "Taschengeld Kim" })).toBeVisible();
  await expect(page.locator("body")).not.toContainText("Haushaltskonto");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await axe(page, "Übersicht Kind (360 px)");

  const other = await browser.newContext();
  const parent = await other.newPage();
  await again(parent, "petra");
  const all = (await call(parent, "GET", "/accounts")).json.accounts as { id: string; name: string }[];
  await other.close();
  const secret = all.find((a) => a.name === "Haushaltskonto")!.id;
  await page.goto(`/app/konten/${secret}`);
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(page.locator("body")).not.toContainText("Haushaltskonto");
  await page.goto("/app/haushalt/freigaben");
  await expect(page.getByLabel(/Zugriff von/)).toHaveCount(0);
  // Sehen genügt nicht zum Ändern: kein Formular
  await page.goto(`/app/konten/${all.find((a) => a.name === "Taschengeld Kim")!.id}`);
  await expect(page.getByRole("heading", { name: "Taschengeld Kim", level: 1 })).toBeVisible();
  await expect(page.getByRole("button", { name: "Speichern" })).toHaveCount(0);
});

test("Konto archivieren und nach Rückfrage endgültig löschen (B-K-07)", async ({ page }) => {
  await again(page, "petra");
  await page.goto("/app/konten/neu");
  await page.getByLabel("Bezeichnung").fill("Altes Sparbuch");
  await page.getByLabel("Betrag in Euro").fill("zwölf");
  await page.getByRole("button", { name: "Konto anlegen" }).click();
  await expect(page.getByText("Bitte einen Betrag wie", { exact: false })).toBeVisible();
  await page.getByLabel("Betrag in Euro").fill("12,00");
  await page.getByRole("button", { name: "Konto anlegen" }).click();
  await expect(page.getByRole("heading", { name: "Altes Sparbuch", level: 1 })).toBeVisible();
  await page.getByRole("button", { name: "Kontodaten, Freigaben und Importordner" }).click();
  await page.getByRole("button", { name: "Archivieren" }).click();
  await expect(page.getByText("Das Konto ist archiviert.", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Endgültig löschen" }).click();
  await page.getByRole("dialog").getByRole("button", { name: /Bestätigen|Löschen|Ja/ }).click();
  await expect(page.getByText("„Altes Sparbuch“ wurde endgültig gelöscht.")).toBeVisible();
  // Zwei Konten bleiben für die anschließende Prüfung von Sicherung und Wiederherstellung
  expect((await call(page, "GET", "/accounts")).json.accounts).toHaveLength(2);
});

/* ---- 0.2: Buchungen und Dateiimport ---- */
const de = (iso: string) => iso.split("-").reverse().join(".");
/** Tag relativ zu heute (Berlin) als „JJJJ-MM-TT“. */
const day = (offset: number) =>
  new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Berlin" }).format(new Date(Date.now() + offset * 864e5));

async function openAccount(page: Page, name: string) {
  await page.goto("/app/konten");
  await page.getByRole("link", { name }).first().click();
  await expect(page.getByRole("heading", { name, level: 1 })).toBeVisible();
}

test("Buchung von Hand erfassen und Auszug importieren: Vorschau, Zusammenführen, Übernahme, Rücknahme (B-I-01, B-I-05, B-I-31)", async ({
  page,
}) => {
  const problems = watchProblems(page);
  await again(page, "petra");
  await openAccount(page, "Haushaltskonto");
  // Anfangssaldo auf einen Stichtag vor den Buchungen legen
  await page.getByRole("button", { name: "Kontodaten, Freigaben und Importordner" }).click();
  await page.getByLabel("Stand am Ende des Tages").fill(day(-30));
  await page.getByRole("button", { name: "Speichern" }).click();
  await expect(page.getByText(`Anfangssaldo vom ${de(day(-30))}`).first()).toBeVisible();

  await page.getByRole("button", { name: "Buchung erfassen" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Betrag in Euro").fill("42,90");
  await dialog.getByLabel("Datum").fill(day(-6));
  await dialog.getByLabel("An wen").fill("Supermarkt Beispiel");
  await dialog.getByLabel("Wofür").fill("Wocheneinkauf");
  await axe(page, "Buchung erfassen");
  await dialog.getByRole("button", { name: "Speichern" }).click();
  await expect(page.getByText("Die Buchung wurde erfasst.")).toBeVisible();
  await expect(page.locator(".tx-list li")).toHaveCount(1);
  await expect(page.locator("main")).toContainText(/1\.191,66\s€/);

  await page.getByRole("link", { name: "Auszug importieren" }).click();
  await expect(page.getByRole("heading", { name: "Auszüge importieren" })).toBeVisible();
  await expect(page.getByRole("option", { name: "Haushaltskonto" })).toBeAttached();
  await axe(page, "Import");
  const csv = [
    "Buchungstag;Name Zahlungsbeteiligter;Verwendungszweck;Betrag",
    `${de(day(-5))};SUPERMARKT BEISPIEL GMBH;Kartenzahlung;-42,90`,
    `${de(day(-4))};Muster AG;Erstattung;100,00`,
    `${de(day(-4))};Kiosk Beispiel;Zeitung;-3,50`,
  ].join("\n");
  const file = { name: "umsaetze-fiktiv.csv", mimeType: "text/csv", buffer: Buffer.from(csv) };
  await page.getByLabel("Dateien", { exact: true }).setInputFiles(file);
  await expect(page.getByRole("heading", { name: "umsaetze-fiktiv.csv" })).toBeVisible();
  const rows = page.locator(".import-rows > li");
  await expect(rows).toHaveCount(3);
  await expect(rows.first()).toContainText("Schon von Hand erfasst");
  await axe(page, "Importvorschau");
  await page.getByLabel(/Entscheidung zu Kiosk Beispiel/).selectOption("skip");
  await page.getByRole("button", { name: "2 Umsätze übernehmen" }).click();
  await expect(page.getByText(/2 Buchungen übernommen/)).toBeVisible();
  await axe(page, "Import übernommen");
  await page.getByRole("link", { name: "Zum Konto" }).click();
  await expect(page.locator(".tx-list li")).toHaveCount(2);
  await expect(page.locator("main")).toContainText(/1\.291,66\s€/);

  // Zweiter Import derselben Datei: nichts doppelt
  await page.getByRole("link", { name: "Auszug importieren" }).click();
  await page.getByLabel("Dateien", { exact: true }).setInputFiles(file);
  await expect(rows.first()).toContainText("Vermutlich vorhanden");
  await expect(page.getByRole("button", { name: "1 Umsatz übernehmen" })).toBeVisible();
  await page.getByRole("button", { name: "Verwerfen" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Bestätigen" }).click();
  await expect(page.getByRole("heading", { name: "Auszüge importieren" })).toBeVisible();
  await expect(page.locator(".import-list li")).toHaveCount(1);

  // Rücknahme stellt die Handbuchung wieder her
  await page.getByRole("link", { name: "umsaetze-fiktiv.csv" }).click();
  await page.getByRole("button", { name: "Import zurücknehmen" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Bestätigen" }).click();
  await expect(rows).toHaveCount(3);
  await page.goto("/app/umsaetze");
  await expect(page.locator(".tx-list li")).toHaveCount(1);
  await expect(page.locator(".tx-list")).toContainText("Wocheneinkauf");
  await page.getByLabel("Suche").fill("42,90");
  await expect(page.getByRole("status")).toContainText("1 Umsatz");
  await axe(page, "Umsätze");
  await page.evaluate(() => document.documentElement.setAttribute("data-theme", "dark"));
  await axe(page, "Umsätze dunkel");
  expect(problems).toEqual([]);
});

test("Unbekannte Spalten zuordnen, PDF ablegen, falsche Datei ablehnen (B-I-10, B-I-24)", async ({ page }) => {
  await again(page, "petra");
  await page.goto("/app/import");
  await page.getByLabel("Konto", { exact: true }).selectOption({ label: "Taschengeld Kim" });
  const csv = `Tag;Wer;Summe\n${de(day(-1))};Eisdiele;2,50\n`;
  await page.getByLabel("Dateien", { exact: true }).setInputFiles({ name: "a.csv", mimeType: "text/csv", buffer: Buffer.from(csv) });
  await page.getByLabel("Buchungstag").selectOption("Tag");
  await page.getByLabel("Betrag (mit Vorzeichen)").selectOption("Summe");
  await page.getByLabel("Name der Gegenseite").selectOption("Wer");
  await page.getByLabel(/Vorzeichen umkehren/).check();
  await axe(page, "Spaltenzuordnung");
  await page.getByRole("button", { name: "Zuordnung anwenden" }).click();
  await expect(page.locator(".import-rows > li")).toContainText("-2,50");
  await page.getByRole("button", { name: "1 Umsatz übernehmen" }).click();
  await expect(page.getByText(/1 Buchung übernommen/)).toBeVisible();

  await page.goto("/app/import");
  await page.getByLabel("Konto", { exact: true }).selectOption({ label: "Taschengeld Kim" });
  await page.getByLabel("Dateien", { exact: true }).setInputFiles([
    { name: "auszug.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF") },
    { name: "bild.png", mimeType: "image/png", buffer: Buffer.from("89504e470d0a1a0a0000", "hex") },
  ]);
  await expect(page.getByRole("alert")).toContainText("bild.png");
  await expect(page.getByRole("link", { name: "auszug.pdf" })).toBeVisible();
  await expect(page.locator(".import-list li")).toHaveCount(3);

  // Transaktionsansicht der easybank als PDF (frei erfunden, erzeugt aus backend/tests/statements)
  await page
    .getByLabel("Dateien", { exact: true })
    .setInputFiles(fileURLToPath(new URL("../fixtures/easybank-fiktiv.pdf", import.meta.url)));
  await expect(page.locator(".import-rows > li")).toHaveCount(3);
  await expect(page.locator(".import-rows > li").last()).toContainText("-1.019,99");
  await expect(page.locator("main")).toContainText("3 Umsätze liegen nicht nach dem Anfangssaldo");
  await axe(page, "Vorschau easybank-PDF");
  await page.getByRole("button", { name: "Verwerfen" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Bestätigen" }).click();
  await expect(page.locator(".import-list li")).toHaveCount(3);
});

test("Kind mit Stufe Sehen: Umsätze lesen, aber nichts ändern (AT-08), 360 px", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  await again(page, "kim");
  await page.goto("/app/umsaetze");
  // Nur die Buchungen des freigegebenen Kontos
  await expect(page.locator("main")).not.toContainText("Wocheneinkauf");
  await page.locator(".tx-row", { hasText: "Eisdiele" }).click();
  await expect(page.getByRole("dialog")).toContainText("Taschengeld Kim");
  await expect(page.getByRole("dialog").getByRole("button", { name: "Speichern" })).toHaveCount(0);
  await axe(page, "Buchung ansehen (360 px)");
  await page.getByRole("dialog").getByRole("button", { name: "Schließen" }).last().click();
  await expect(page.getByRole("button", { name: "Buchung erfassen" })).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await axe(page, "Umsätze (360 px)");
});

/* ---- 0.3: Kategorien, Regeln, Umbuchungen ---- */
const narrow = (page: Page) => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);

test("Zuordnen in der Liste, aufteilen und Regel aus einer Buchung (B-UI-04, B-C-04, B-C-07)", async ({ page }) => {
  const problems = watchProblems(page);
  await again(page, "petra");
  await page.getByRole("link", { name: "2 Buchungen ohne Kategorie" }).click();
  await expect(page.getByRole("heading", { name: "Nicht zugeordnet", level: 1 })).toBeVisible();
  const rows = page.locator(".tx-list > li");
  await expect(rows).toHaveCount(2);
  await axe(page, "Nicht zugeordnet");
  await page.getByLabel(/^Kategorie zu Supermarkt Beispiel/).selectOption({ label: "Supermarkt" });
  await expect(page.getByText("„Supermarkt Beispiel“ gehört jetzt zu Lebensmittel › Supermarkt.")).toBeVisible();
  await expect(rows).toHaveCount(1);

  // Mit der Tastatur speichert erst Enter, nicht schon jeder Schritt
  const inline = page.getByLabel(/^Kategorie zu Eisdiele/);
  await inline.focus();
  await page.keyboard.press("ArrowDown");
  await page.waitForTimeout(500);
  await expect(rows).toHaveCount(1);
  await page.keyboard.press("Escape");

  // Aufteilen: Speichern erst, wenn alles verteilt ist
  await page.goto("/app/umsaetze");
  await page.locator(".tx-row", { hasText: "Wocheneinkauf" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: "Buchung aufteilen" }).click();
  await dialog.getByLabel("Betrag 1", { exact: true }).fill("40,00");
  await expect(dialog.getByText(/Noch zu verteilen: 2,90/)).toBeVisible();
  await expect(dialog.getByRole("button", { name: "Speichern" })).toBeDisabled();
  await dialog.getByLabel("Betrag 2", { exact: true }).fill("2,90");
  await dialog.getByLabel("Kategorie 2").selectOption({ label: "Drogerie" });
  await axe(page, "Buchung aufteilen");
  await dialog.getByRole("button", { name: "Speichern" }).click();
  await expect(page.getByText("Die Buchung wurde geändert.")).toBeVisible();
  await expect(rows.filter({ hasText: "Wocheneinkauf" })).toContainText("Lebensmittel › Drogerie");
  await page.getByLabel("Kategorie", { exact: true }).selectOption({ label: "Drogerie" });
  await expect(page.locator(".tx-summary")).toContainText("-2,90");

  // Regel aus einer Buchung, Test, Speichern und Anwenden nach Rückfrage
  await page.goto("/app/umsaetze");
  await page.locator(".tx-row", { hasText: "Eisdiele" }).click();
  await dialog.getByRole("link", { name: "Regel daraus erstellen" }).click();
  await expect(dialog.getByLabel("Gegenseite enthält")).toHaveValue("Eisdiele");
  await dialog.getByLabel("Kategorie zuordnen").selectOption({ label: "Restaurant und Café" });
  await dialog.getByRole("button", { name: "Testen" }).click();
  await expect(dialog.getByText("Trifft auf 1 Buchung zu, 1 davon würden sich ändern.")).toBeVisible();
  await axe(page, "Regel anlegen");
  await dialog.getByRole("button", { name: "Speichern" }).click();
  await expect(page.getByText(/auf 1 vorhandene Buchung anwenden/)).toBeVisible();
  await page.getByRole("dialog").getByRole("button", { name: "Bestätigen" }).click();
  await expect(page.getByText("1 Buchung wurde geändert.")).toBeVisible();
  await expect(page.locator(".rule-list > li")).toContainText("Kategorie Freizeit › Restaurant und Café");
  await axe(page, "Regeln");
  expect(problems).toEqual([]);
});

test("Umbuchungen erfassen, vorschlagen und verknüpfen; neutral in der Gesamtsicht (B-U-02, B-U-05)", async ({ page }) => {
  const problems = watchProblems(page);
  await again(page, "petra");
  await page.goto("/app/umsaetze");
  const dialog = page.getByRole("dialog");
  await page.getByRole("button", { name: "Buchung erfassen" }).click();
  await dialog.getByRole("button", { name: "Umbuchung" }).click();
  await dialog.getByLabel("Betrag in Euro").fill("20,00");
  await dialog.getByLabel("Von Konto").selectOption({ label: "Haushaltskonto" });
  await dialog.getByLabel("Auf Konto").selectOption({ label: "Taschengeld Kim" });
  await dialog.getByLabel("Wofür").fill("Taschengeld Januar");
  await axe(page, "Umbuchung erfassen");
  await dialog.getByRole("button", { name: "Speichern" }).click();
  await expect(page.locator(".tx-summary")).toContainText("2 Umbuchungen nicht mitgezählt");
  await expect(page.locator(".tx-list")).toContainText("Umbuchung mit Taschengeld Kim");

  // Zwei getrennt erfasste Buchungen: Die Anwendung schlägt vor, die Person entscheidet
  for (const [kind, name] of [["Ausgabe", "Haushaltskonto"], ["Einnahme", "Taschengeld Kim"]] as const) {
    await page.getByRole("button", { name: "Buchung erfassen" }).click();
    await dialog.getByRole("button", { name: kind }).click();
    await dialog.getByLabel("Betrag in Euro").fill("5,00");
    await dialog.getByLabel("Konto", { exact: true }).selectOption({ label: name });
    await dialog.getByLabel("Wofür").fill("Zoo");
    await dialog.getByRole("button", { name: "Speichern" }).click();
    await expect(dialog).toHaveCount(0);
  }
  await page.goto("/app/");
  await page.getByRole("link", { name: "1 mögliche Umbuchung prüfen" }).click();
  await expect(page.locator(".transfer-list > li")).toHaveCount(1);
  await axe(page, "Umbuchungen");
  await page.getByRole("button", { name: /^Verknüpfen: Zoo/ }).click();
  await expect(page.getByText("Die Buchungen sind verknüpft.")).toBeVisible();
  await expect(page.getByText("Keine offenen Vorschläge.")).toBeVisible();

  // Mehrere Buchungen auf einmal zuordnen
  await page.goto("/app/umsaetze?umbuchung=no");
  await page.getByRole("button", { name: "Mehrere auswählen" }).click();
  await page.getByLabel("Alle auf dieser Seite").check();
  await page.getByLabel("Kategorie für die Auswahl").selectOption({ label: "Sport" });
  await axe(page, "Mehrfachauswahl");
  await page.getByRole("button", { name: "2 Buchungen zuordnen" }).click();
  await expect(page.getByText("1 Buchung zugeordnet. 1 aufgeteilte blieben unverändert.")).toBeVisible();
  await page.setViewportSize({ width: 360, height: 740 });
  expect(await narrow(page)).toBe(true);
  await axe(page, "Umsätze mit Auswahl (360 px)");
  expect(problems).toEqual([]);
});

test("Kategorien pflegen und zusammenführen (B-C-02, B-C-03)", async ({ page }) => {
  const problems = watchProblems(page);
  await again(page, "petra");
  await page.goto("/app/kategorien");
  await axe(page, "Kategorien");
  await page.getByRole("button", { name: "Hauptkategorie anlegen" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Bezeichnung").fill("Hobby");
  await dialog.getByLabel("Symbol").selectOption({ label: "Werkzeug" });
  await axe(page, "Kategorie anlegen");
  await dialog.getByRole("button", { name: "Speichern" }).click();
  await expect(page.getByText("„Hobby“ wurde gespeichert.")).toBeVisible();
  const row = page.locator(".cat-row", { hasText: "Sport" });
  await row.getByLabel("Sport bearbeiten").click();
  await axe(page, "Kategorie bearbeiten");
  await row.getByRole("button", { name: "Zusammenführen" }).click();
  await dialog.getByLabel("Neue Kategorie").selectOption({ label: "Hobby" });
  await dialog.getByRole("button", { name: "Zusammenführen" }).click();
  await expect(page.locator(".cat-row", { hasText: "Hobby" })).toContainText("1 Buchung");
  await expect(row).toHaveCount(0);
  await page.evaluate(() => document.documentElement.setAttribute("data-theme", "dark"));
  await axe(page, "Kategorien dunkel");
  for (const path of ["kategorien", "regeln", "umbuchungen", "nicht-zugeordnet"]) {
    await page.setViewportSize({ width: 360, height: 740 });
    await page.goto(`/app/${path}`);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    expect(await narrow(page), path).toBe(true);
  }
  expect(problems).toEqual([]);
});

test("Kind sieht die Gegenseite einer Umbuchung nicht (AT-08, B-U-07), 360 px", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  await again(page, "kim");
  await page.goto("/app/umsaetze");
  await expect(page.locator(".tx-list")).toContainText("Einzahlung");
  await expect(page.locator(".tx-summary")).toContainText("25,00");
  await expect(page.locator("body")).not.toContainText("Haushaltskonto");
  await expect(page.locator("main")).not.toContainText("Umbuchung mit");
  await page.goto("/app/regeln");
  await expect(page.locator("main")).not.toContainText("Haushaltskonto");
  await page.goto("/app/kategorien");
  await expect(page.getByRole("heading", { name: "Kategorien" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Hauptkategorie anlegen" })).toHaveCount(0);
  await axe(page, "Kategorien Kind (360 px)");
});

/* ---- 0.4: Bankabruf, ausschließlich mit der Simulationsbank (B-F-15) ---- */
test("sys → Banking: Simulation einschalten, Bankenliste pflegen (B-F-01, B-F-15, B-G-06)", async ({ page }) => {
  const problems = watchProblems(page);
  await loginWithCode(page);
  await page.goto("/app/admin/banking");
  await expect(page.getByRole("heading", { name: "Banken und FinTS", level: 1 })).toBeVisible();
  await expect(page.getByText(/Ohne eigene FinTS-Produktnummer/)).toBeVisible();
  await axe(page, "Banking");
  await page.getByLabel(/Simulationsbank anbieten/).check();
  await page.getByRole("button", { name: "Speichern" }).click();
  await expect(page.getByLabel(/Simulationsbank anbieten/)).toBeChecked();
  const dialog = page.getByRole("dialog");
  await page.getByRole("button", { name: "Bank hinzufügen" }).click();
  await dialog.getByLabel("Name", { exact: true }).fill("Beispielbank");
  await dialog.getByLabel("Bankleitzahl").fill("12345678");
  await dialog.getByLabel("FinTS-Adresse").fill("http://fints.example.org/");
  await dialog.getByRole("button", { name: "Speichern" }).click();
  await expect(dialog.locator(".error").first()).toBeVisible();
  await axe(page, "Bank hinzufügen");
  await dialog.getByLabel("FinTS-Adresse").fill("https://fints.example.org/");
  await dialog.getByRole("button", { name: "Speichern" }).click();
  await expect(page.locator(".import-list")).toContainText("Beispielbank");
  await page.getByRole("button", { name: "Beispielbank löschen" }).click();
  await dialog.getByRole("button", { name: "Bestätigen" }).click();
  await expect(page.locator(".import-list")).not.toContainText("Beispielbank");
  // Die Systemadministration sieht keine Zugänge (AT-15)
  await page.goto("/app/bankzugaenge");
  await expect(page.locator("main")).not.toContainText("Zugang einrichten");
  expect(problems).toEqual([]);
});

test("Zugang einrichten: falsche PIN, Freigabe in der App, Konten zuordnen, abrufen (B-F-02 bis B-F-07)", async ({ page }) => {
  test.setTimeout(120_000);
  const problems = watchProblems(page);
  await again(page, "petra");
  await page.goto("/app/bankzugaenge");
  await axe(page, "Kontenabruf leer");
  const dialog = page.getByRole("dialog");
  await page.getByRole("button", { name: "Zugang einrichten" }).click();
  await dialog.getByLabel("Bank", { exact: true }).selectOption({ label: "Harzer Volksbank (80063508)" });
  await expect(dialog.getByText(/fehlt noch die FinTS-Produktnummer/)).toBeVisible();
  await expect(dialog.getByRole("button", { name: "Weiter zur Anmeldung" })).toBeDisabled();
  await dialog.getByLabel("Bank", { exact: true }).selectOption({ label: "Simulationsbank (99999999)" });
  await dialog.locator("input[required]").first().fill("e2e-petra");
  await axe(page, "Zugang einrichten");
  await dialog.getByRole("button", { name: "Weiter zur Anmeldung" }).click();

  // Falsche PIN: angehalten, kein weiterer Versuch von selbst (B-F-08)
  await dialog.getByLabel(/^PIN oder Passwort/).fill("00000");
  await axe(page, "PIN-Eingabe");
  await dialog.getByRole("button", { name: "Weiter" }).click();
  await expect(dialog.getByText(/Die Bank hat die Anmeldung abgelehnt/)).toBeVisible();
  await dialog.getByRole("button", { name: "Schließen" }).click();
  await expect(page.locator("main").getByText("Angehalten")).toBeVisible();
  await page.goto("/app/");
  await page.getByRole("link", { name: /Abruf angehalten/ }).click();

  await page.getByRole("button", { name: /: Abrufen$/ }).click();
  await dialog.getByLabel(/^PIN oder Passwort/).fill("12345");
  await dialog.getByLabel(/PIN verschlüsselt speichern/).check();
  await dialog.getByRole("button", { name: "Weiter" }).click();
  await dialog.getByLabel("Simulations-App (Simulation)").check();
  await axe(page, "Verfahren wählen");
  await dialog.getByRole("button", { name: "Weiter" }).click();
  await expect(dialog.getByText(/Bitte bestätigen Sie den Abruf in der App/)).toBeVisible();
  await expect(dialog.getByText(/Die Anmeldung war erfolgreich/)).toBeVisible({ timeout: 20_000 });
  await axe(page, "Abruf fertig");
  await dialog.getByRole("button", { name: "Schließen" }).click();

  await axe(page, "Konten zuordnen");
  await page.getByRole("button", { name: "Giro (Simulation): Neues Konto anlegen" }).click();
  await expect(page.getByText("Verbunden mit")).toHaveCount(1);
  await page.getByRole("button", { name: "Kreditkarte (Simulation): Neues Konto anlegen" }).click();
  await expect(page.getByText("Verbunden mit")).toHaveCount(2);
  await page.getByRole("button", { name: "Depot (Simulation): Nicht verwenden" }).click();
  await expect(page.getByText("Nicht verwendete Konten (1)")).toBeVisible();
  // Gespeicherte PIN und bestätigtes Verfahren: keine Rückfrage mehr
  await page.getByRole("button", { name: "Alle abrufen" }).click();
  await expect(dialog.getByText(/neue Buchungen/)).toBeVisible({ timeout: 20_000 });
  await dialog.getByRole("button", { name: "Schließen" }).click();

  await page.goto("/app/");
  await expect(page.getByRole("link", { name: "1 gemeldetes Konto zuordnen" })).toBeVisible();
  await page.getByRole("link", { name: "Giro (Simulation)" }).click();
  await expect(page.locator("main")).toContainText("Simulation");
  await expect(page.locator("main")).toContainText("online");
  await expect(page.getByText(/^Letzter erfolgreicher Abruf/)).toBeVisible();
  // Der Anfangssaldo ist aus dem Banksaldo abgeleitet, also keine Abweichung (B-K-06)
  await expect(page.locator("main")).not.toContainText("weicht");
  await axe(page, "Online-Konto");
  await page.getByRole("button", { name: "Abrufen", exact: true }).click();
  await expect(dialog.getByText("keine neuen Buchungen", { exact: false })).toBeVisible({ timeout: 20_000 });
  await dialog.getByRole("button", { name: "Schließen" }).click();
  expect(problems).toEqual([]);
});

test("Zeitplan, Verlauf, TAN mit Bild, Abbruch und Benachrichtigungswahl (B-F-05 bis B-F-07, TA-K04), 360 px", async ({ page }) => {
  test.setTimeout(120_000);
  const problems = watchProblems(page);
  await again(page, "petra");
  await page.setViewportSize({ width: 360, height: 740 });
  await page.goto("/app/bankzugaenge");
  expect(await narrow(page)).toBe(true);
  await axe(page, "Kontenabruf (360 px)");
  const dialog = page.getByRole("dialog");
  await page.getByRole("button", { name: /: Einstellungen$/ }).click();
  await dialog.getByRole("button", { name: "Uhrzeit hinzufügen" }).click();
  await axe(page, "Zugang bearbeiten (360 px)");
  await dialog.getByRole("button", { name: "Speichern" }).click();
  await expect(page.locator("main")).toContainText("automatisch um 07:10 Uhr");
  // Wieder entfernen, damit kein Zeitplan in spätere Prüfungen hineinläuft
  await page.getByRole("button", { name: /: Einstellungen$/ }).click();
  await dialog.getByRole("button", { name: "Uhrzeit 1 entfernen" }).click();
  await dialog.getByRole("button", { name: "Speichern" }).click();
  await expect(page.locator("main")).not.toContainText("automatisch um");
  await page.getByRole("button", { name: "Verlauf der Abrufe anzeigen" }).click();
  await expect(page.getByRole("region", { name: "Verlauf" })).toContainText("Fehlgeschlagen");
  await axe(page, "Verlauf (360 px)");

  // Zweiter Zugang: TAN mit Bildaufgabe, danach ein abgebrochener Abruf
  await page.getByRole("button", { name: "Zugang einrichten" }).click();
  await dialog.getByLabel("Bank", { exact: true }).selectOption({ label: "Simulationsbank (99999999)" });
  await dialog.locator("input[required]").first().fill("e2e-zweit");
  await dialog.getByLabel("Bezeichnung (optional)").fill("Zweitzugang");
  await dialog.getByRole("button", { name: "Weiter zur Anmeldung" }).click();
  await dialog.getByLabel(/^PIN oder Passwort/).fill("12345");
  await dialog.getByRole("button", { name: "Weiter" }).click();
  await dialog.getByLabel("Simulations-TAN (Simulation)").check();
  await dialog.getByRole("button", { name: "Weiter" }).click();
  await expect(dialog.getByAltText("Bildaufgabe der Bank für die TAN")).toBeVisible();
  expect(await dialog.locator("img").evaluate((i: HTMLImageElement) => i.naturalWidth)).toBeGreaterThan(0);
  await axe(page, "TAN mit Bild (360 px)");
  await dialog.getByLabel(/^TAN/).fill("123456");
  await dialog.getByRole("button", { name: "Weiter" }).click();
  await expect(dialog.getByText(/Die Anmeldung war erfolgreich/)).toBeVisible({ timeout: 20_000 });
  await dialog.getByRole("button", { name: "Schließen" }).click();
  await page.getByRole("button", { name: "Zweitzugang: Abrufen" }).click();
  await expect(dialog.getByLabel(/^PIN oder Passwort/)).toBeVisible();
  await dialog.getByRole("button", { name: "Abruf abbrechen" }).click();
  await expect(dialog.getByText("Der Abruf wurde abgebrochen.")).toBeVisible();
  await dialog.getByRole("button", { name: "Schließen" }).click();
  await page.getByRole("button", { name: "Zweitzugang: Einstellungen" }).click();
  await dialog.getByRole("button", { name: "Zugang löschen" }).click();
  await page.getByRole("dialog", { name: "Bitte bestätigen" }).getByRole("button", { name: "Bestätigen" }).click();
  await expect(page.getByText("Der Zugang wurde gelöscht.")).toBeVisible();

  await page.goto("/app/konto");
  await expect(page.getByRole("heading", { name: "Benachrichtigungen" })).toBeVisible();
  await axe(page, "Benutzereinstellungen (360 px)");
  expect(problems).toEqual([]);
});

test("Kind sieht weder Bankzugänge noch abgerufene Konten der Eltern (AT-08, B-R-05)", async ({ page }) => {
  await again(page, "kim");
  await expect(page.getByRole("link", { name: "Kontenabruf" })).toHaveCount(0);
  await expect(page.locator("main")).not.toContainText("Simulation");
  await page.goto("/app/bankzugaenge");
  await expect(page.locator("main")).not.toContainText("Zugang einrichten");
});

/* ---- 0.5: Auswertungen, Budgets, Vorschau, Export und Hinweise ---- */
const euro = (text: string) => Number(text.replace(/[^\d,-]/g, "").replace(",", "."));

test("Auswertungen: Zahlen führen zu genau ihren Umsätzen, Export als CSV und PDF (B-A-01 bis B-A-05)", async ({ page }) => {
  test.setTimeout(120_000);
  const problems = watchProblems(page);
  await again(page, "petra");
  const accounts = (await call(page, "GET", "/accounts")).json.accounts as { id: string; name: string }[];
  const home = accounts.find((a) => a.name === "Haushaltskonto")!.id;
  const categories = (await call(page, "GET", "/categories")).json.categories as { id: string; name: string }[];
  const rent = categories.find((c) => c.name === "Miete" || c.name === "Wohnen")!.id;
  for (let n = 1; n <= 5; n++)
    for (const [amount, name, category_id] of [["-640.00", "Hausverwaltung Beispiel", rent], ["1800.00", "Muster AG", null]]) {
      const r = await call(page, "POST", "/transactions", {
        account_id: home, amount, booking_date: day(-30 * n), counterparty_name: name, category_id,
      });
      expect(r.status, JSON.stringify(r.json)).toBe(201);
    }

  await page.goto("/app/auswertungen/einnahmen-ausgaben?zeitraum=12monate");
  await expect(page.getByRole("heading", { name: "Einnahmen und Ausgaben", level: 1 })).toBeVisible();
  await expect(page.locator(".report-accounts")).toContainText("Haushaltskonto");
  await expect(page.locator(".report-accounts")).not.toContainText("Simulation");
  await axe(page, "Einnahmen und Ausgaben");
  const chart = page.getByRole("group", { name: /^Einnahmen und Ausgaben\. Mit den Pfeiltasten/ });
  await chart.focus();
  await page.keyboard.press("End");
  await page.keyboard.press("ArrowLeft");
  await expect(page.locator(".chart-tip")).toContainText("Ausgaben");
  const out = page.getByRole("link", { name: /^Ausgaben: .*Umsätze anzeigen$/ });
  const sum = euro(await out.innerText());
  expect(sum).toBeLessThan(-3000);
  await out.click();
  await expect(page.getByRole("heading", { name: "Umsätze", level: 1 })).toBeVisible();
  expect(euro((await page.locator(".tx-summary .money").nth(1).innerText()))).toBe(sum);

  // Der Export der Liste enthält alle gefundenen Umsätze
  let download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Als CSV speichern" }).click();
  const csv = readFileSync((await (await download).path())!, "utf8");
  expect(csv).toContain("Hausverwaltung Beispiel");
  expect(csv).not.toContain("Muster AG");

  await page.goto("/app/auswertungen/kategorien?zeitraum=12monate");
  await expect(page.locator(".cat-report > li").first()).toContainText("Wohnen");
  await page.locator(".cat-report summary").first().click();
  await axe(page, "Kategorien im Vergleich");
  const row = page.locator(".cat-report > li").first().getByRole("link").first();
  const wohnen = euro(await row.innerText());
  await row.click();
  expect(euro((await page.locator(".tx-summary .money").nth(1).innerText()))).toBe(wohnen);
  await page.goBack();
  download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Als PDF" }).click();
  expect((await download).suggestedFilename()).toMatch(/\.pdf$/);
  expect(readFileSync((await (await download).path())!).subarray(0, 4).toString()).toBe("%PDF");

  // Nur ein Konto: Die Auswahl steht in der Adresse und gilt sofort
  await page.goto("/app/auswertungen/vermoegen");
  await page.locator(".picker > summary").click();
  await axe(page, "Vermögensverlauf mit Kontenauswahl");
  await page.getByRole("checkbox", { name: "Haushaltskonto" }).check();
  await page.keyboard.press("Escape");
  await expect(page.locator(".series-grid > li")).toHaveCount(1);
  await expect(page).toHaveURL(new RegExp(`konto=${home}`));
  await page.getByText("Werte als Tabelle").click();
  await axe(page, "Vermögensverlauf");
  await page.evaluate(() => document.documentElement.setAttribute("data-theme", "dark"));
  await axe(page, "Vermögensverlauf dunkel");
  expect(problems).toEqual([]);
});

test("Budgets, Vorschau und Hinweise (B-A-06, B-A-07, B-N-02), 360 px", async ({ page }) => {
  test.setTimeout(120_000);
  const problems = watchProblems(page);
  await again(page, "petra");
  await page.goto("/app/auswertungen/budgets");
  await page.getByRole("button", { name: "Budget anlegen" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Kategorie").selectOption({ label: "Lebensmittel (allgemein)" });
  await dialog.getByLabel("Betrag je Monat in Euro").fill("1,00");
  await axe(page, "Budget anlegen");
  await dialog.getByRole("button", { name: "Speichern" }).click();
  await expect(page.getByText("Budget für „Lebensmittel“ gespeichert.")).toBeVisible();
  await expect(page.getByRole("meter", { name: "Lebensmittel" })).toBeVisible();
  await page.getByRole("button", { name: "Budget Lebensmittel ändern" }).click();
  await dialog.getByLabel("Betrag je Monat in Euro").fill("300");
  await dialog.getByRole("button", { name: "Speichern" }).click();
  await expect(page.locator(".budget-list")).toContainText(/von 300,00/);
  // Die Unterkategorien bleiben wählbar, die Hauptkategorie selbst nicht
  await page.getByRole("button", { name: "Budget anlegen" }).click();
  await expect(dialog.getByLabel("Kategorie").locator("option", { hasText: "Lebensmittel (allgemein)" })).toHaveCount(0);
  await dialog.getByLabel("Kategorie").selectOption({ label: "Drogerie" });
  await dialog.getByLabel("Betrag je Monat in Euro").fill("20");
  await dialog.getByRole("button", { name: "Speichern" }).click();
  await expect(page.getByRole("meter", { name: "Lebensmittel › Drogerie" })).toBeVisible();
  await axe(page, "Budgets");

  await page.goto("/app/auswertungen/vorschau");
  await expect(page.getByRole("region", { name: "Erwartete Zahlungen als Tabelle" })).toContainText("Hausverwaltung Beispiel");
  await axe(page, "Vorschau");
  await page.getByLabel("In der Vorschau: Hausverwaltung Beispiel").uncheck();
  await expect(page.getByRole("region", { name: "Erwartete Zahlungen als Tabelle" })).not.toContainText("Hausverwaltung");

  await page.goto("/app/konten");
  await page.getByRole("link", { name: "Haushaltskonto" }).click();
  await page.getByText("Meine Hinweise").click();
  await page.getByLabel(/Kontostand unter diesen Betrag/).fill("200,00");
  await page.getByLabel(/kein Auszug importiert/).fill("35");
  await axe(page, "Hinweise zum Konto");
  await page.getByRole("button", { name: "Hinweise speichern" }).click();
  await expect(page.getByText("aktiv: Kontostand, Auszug")).toBeVisible();
  await page.goto("/app/konto");
  await page.getByLabel("Ab Betrag in Euro").fill("500");
  await page.keyboard.press("Enter");
  await page.reload();
  await expect(page.getByLabel("Ab Betrag in Euro")).toHaveValue("500,00");
  await axe(page, "Benachrichtigungen einstellen");

  await page.setViewportSize({ width: 360, height: 740 });
  for (const path of ["", "auswertungen/einnahmen-ausgaben", "auswertungen/kategorien", "auswertungen/vermoegen", "auswertungen/budgets", "auswertungen/vorschau", "konto", "umsaetze"]) {
    await page.goto(`/app/${path}`);
    await expect(page.locator("main .card").first()).toBeVisible();
    await expect(page.getByText("Wird geladen …")).toHaveCount(0);
    await page.waitForTimeout(300);
    expect(await narrow(page), path).toBe(true);
    await axe(page, `${path || "Startseite"} (360 px)`);
  }
  expect(problems).toEqual([]);
});

test("Kind: Auswertungen und Budgets nur mit eigenen Konten (AT-08)", async ({ page }) => {
  await again(page, "kim");
  await page.goto("/app/auswertungen/einnahmen-ausgaben");
  await expect(page.locator(".report-accounts")).toHaveText(/Einbezogen:\s*Taschengeld Kim$/);
  for (const path of ["kategorien?art=in", "vermoegen", "vorschau", "budgets"]) {
    await page.goto(`/app/auswertungen/${path}`);
    await expect(page.locator(".report-accounts")).toContainText("Taschengeld Kim");
    await expect(page.locator("main")).not.toContainText("Haushaltskonto");
    await expect(page.locator("main")).not.toContainText("Umbuchung mit");
  }
  await expect(page.locator("main")).toContainText("Diese Budgets sehen nur Sie.");
  await expect(page.locator("main")).toContainText("Für diesen Monat gibt es kein Budget.");
});

const PNG_1PX =
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYGD4DwABBAEAX+XDSwAAAABJRU5ErkJggg==";
const EASYBANK = fileURLToPath(new URL("../fixtures/easybank-fiktiv.pdf", import.meta.url));

test("Importvorschau neben dem PDF berichtigen (B-I-22)", async ({ page }) => {
  test.setTimeout(90_000);
  const problems = watchProblems(page);
  await again(page, "petra");
  await page.setViewportSize({ width: 1400, height: 900 });
  await page.goto("/app/import");
  await page.getByLabel("Konto", { exact: true }).selectOption({ label: "Haushaltskonto" });
  await page.getByLabel("Dateien", { exact: true }).setInputFiles(EASYBANK);
  const rows = page.locator(".import-rows > li");
  await expect(rows).toHaveCount(3);
  // Das PDF ist wirklich gezeichnet: Die Leinwand enthält dunkle Bildpunkte
  const sheet = page.getByRole("img", { name: /^Seite 1 von/ });
  await expect
    .poll(() =>
      sheet.evaluate((c: HTMLCanvasElement) => {
        const d = c.getContext("2d")!.getImageData(0, 0, c.width, c.height).data;
        let dark = 0;
        for (let i = 0; i < d.length; i += 4) if (d[i]! < 100 && d[i + 3]! > 200) dark++;
        return dark;
      }),
    )
    .toBeGreaterThan(200);
  await page.setViewportSize({ width: 360, height: 740 });
  await expect(sheet).toBeVisible();
  expect(await narrow(page), "Importvorschau (360 px)").toBe(true);
  await axe(page, "Importvorschau (360 px)");
  await page.setViewportSize({ width: 1400, height: 900 });
  await rows.first().getByRole("button", { name: /berichtigen/ }).click();
  const form = page.getByRole("form", { name: /berichtigen/ });
  await axe(page, "Berichtigen neben dem PDF");
  await form.getByLabel("Betrag in Euro").fill("abc");
  await form.getByRole("button", { name: "Berichtigen" }).click();
  await expect(form).toContainText("Bitte einen Betrag wie");
  await form.getByLabel("Betrag in Euro").fill("-8,10");
  await form.getByRole("button", { name: "Berichtigen" }).click();
  await expect(rows.first()).toContainText("In der Datei: Betrag: -7,10");
  await rows.first().getByRole("button", { name: /berichtigen/ }).click();
  await form.getByRole("button", { name: "Gelesene Werte wiederherstellen" }).click();
  await expect(rows.first()).not.toContainText("In der Datei");
  await page.getByRole("button", { name: "Verwerfen" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Bestätigen" }).click();
  await expect(page.getByRole("heading", { name: "Auszüge importieren" })).toBeVisible();

  // Eine unlesbare Zeile berichtigen und übernehmen
  await page.getByLabel("Konto", { exact: true }).selectOption({ label: "Haushaltskonto" });
  const csv = `Buchungstag;Name Zahlungsbeteiligter;Verwendungszweck;Betrag\n${de(day(-2))};Baumarkt Beispiel;Farbe;-1O,00\n`;
  await page.getByLabel("Dateien", { exact: true }).setInputFiles({ name: "b.csv", mimeType: "text/csv", buffer: Buffer.from(csv) });
  await expect(rows.first()).toContainText("Nicht lesbar");
  await rows.first().getByRole("button", { name: /berichtigen/ }).click();
  await form.getByLabel("Betrag in Euro").fill("-10");
  await form.getByRole("button", { name: "Berichtigen" }).click();
  await expect(rows.first()).toContainText("Berichtigt");
  await page.getByRole("button", { name: "1 Umsatz übernehmen" }).click();
  await expect(page.getByText(/1 Buchung übernommen/)).toBeVisible();
  await page.goto("/app/umsaetze?suche=Baumarkt");
  await expect(page.locator(".tx-list > li")).toContainText("berichtigt");
  expect(problems).toEqual([]);
});

test("Schlagwörter, Belege, Kassensturz und Sammelbuchung (B-C-09, B-C-10, B-I-34, B-U-09)", async ({ page }) => {
  test.setTimeout(120_000);
  const problems = watchProblems(page);
  await again(page, "petra");
  await page.goto("/app/umsaetze?suche=Baumarkt");
  await page.locator(".tx-row").click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Schlagwörter").fill("Renovierung");
  await page.keyboard.press("Enter");
  await dialog.getByLabel("Beleg anhängen").setInputFiles([
    { name: "rechnung.pdf", mimeType: "application/pdf", buffer: readFileSync(EASYBANK) },
    { name: "foto.png", mimeType: "image/png", buffer: Buffer.from(PNG_1PX, "base64") },
    { name: "programm.exe", mimeType: "application/pdf", buffer: Buffer.from("MZ") },
  ]);
  await expect(dialog.getByText("2 Belege sind angehängt.")).toBeVisible();
  await expect(dialog.getByRole("alert")).toContainText("programm.exe");
  await dialog.getByRole("button", { name: "rechnung.pdf ansehen" }).click();
  await expect(dialog.getByRole("img", { name: /^Seite 1 von/ })).toBeVisible();
  await axe(page, "Buchung mit Belegen");
  await dialog.getByRole("button", { name: "foto.png ansehen" }).click();
  await expect
    .poll(() => dialog.getByRole("img", { name: "foto.png" }).evaluate((i: HTMLImageElement) => i.naturalWidth))
    .toBe(1);
  await dialog.getByRole("button", { name: "foto.png löschen" }).click();
  await dialog.getByRole("button", { name: "foto.png wirklich löschen" }).click();
  await expect(dialog.getByText("Der Beleg wurde gelöscht.")).toBeVisible();
  // Nach dem Anhängen gilt die neue Fassung der Buchung: Speichern gelingt
  await dialog.getByRole("button", { name: "Speichern" }).click();
  await expect(page.getByText("Ihre Angaben wurden gespeichert.")).toBeVisible();
  await expect(page.locator(".tx-list > li")).toContainText("Renovierung");
  await expect(page.locator(".tx-list > li")).toContainText("1 Beleg");
  await page.goto("/app/umsaetze");
  await page.getByLabel("Schlagwort", { exact: true }).selectOption("Renovierung");
  await expect(page.getByRole("status").filter({ hasText: "1 Umsatz" })).toBeVisible();
  await page.getByRole("button", { name: "Mehrere auswählen" }).click();
  await page.getByLabel("Alle auf dieser Seite").check();
  await page.getByLabel("Schlagwörter für die Auswahl").fill("Haus");
  await page.keyboard.press("Enter");
  await axe(page, "Schlagwörter für mehrere Buchungen");
  await page.getByRole("button", { name: "Schlagwörter ergänzen" }).click();
  await expect(page.getByText("Schlagwörter bei 1 Buchung ergänzt.")).toBeVisible();
  await page.goto("/app/kategorien");
  await page.getByRole("button", { name: "Haus ändern" }).click();
  await dialog.getByLabel("Bezeichnung").fill("renovierung");
  await expect(dialog).toContainText("Wird mit „Renovierung“ zusammengeführt");
  await dialog.getByRole("button", { name: "Speichern" }).click();
  await expect(page.getByRole("button", { name: "Haus ändern" })).toHaveCount(0);
  await axe(page, "Kategorien und Schlagwörter");

  // Kassensturz
  const cash = await call(page, "POST", "/accounts", {
    name: "Haushaltskasse", type: "bargeld", opening_balance: "80.00", opening_date: day(-60),
  });
  expect(cash.status, JSON.stringify(cash.json)).toBe(201);
  await openAccount(page, "Haushaltskasse");
  await page.getByRole("button", { name: "Kassensturz" }).click();
  await dialog.getByLabel("Gezähltes Bargeld in Euro").fill("77,50");
  await expect(dialog).toContainText(/Differenz: -2,50/);
  await axe(page, "Kassensturz");
  await dialog.getByRole("button", { name: "Übernehmen" }).click();
  await expect(page.getByText(/Die Differenz von -2,50/)).toBeVisible();
  await expect(page.locator(".tx-list > li")).toContainText("Kassensturz");

  // Sammelbuchung: 152,50 vom Haushaltskonto an zwei Konten, 2,50 Gebühr bleiben übrig
  const accounts = (await call(page, "GET", "/accounts")).json.accounts as { id: string; name: string }[];
  const id = (name: string) => accounts.find((a) => a.name === name)!.id;
  for (const [account, amount, purpose] of [
    ["Haushaltskonto", "-152.50", "Sammelauftrag"],
    ["Haushaltskasse", "50.00", "Anteil Kasse"],
    ["Taschengeld Kim", "100.00", "Anteil Kim"],
  ] as const) {
    const r = await call(page, "POST", "/transactions", {
      account_id: id(account), amount, booking_date: day(-1), purpose,
    });
    expect(r.status, JSON.stringify(r.json)).toBe(201);
  }
  await page.goto("/app/umsaetze?suche=Sammelauftrag");
  await page.locator(".tx-row").click();
  await dialog.getByRole("button", { name: "Mehrere Gegenbuchungen" }).click();
  await dialog.getByRole("checkbox", { name: /Anteil Kasse/ }).check();
  await dialog.getByRole("checkbox", { name: /Anteil Kim/ }).check();
  await expect(dialog.getByRole("status")).toContainText(/Differenz: -2,50/);
  await dialog.getByLabel("Notiz zur Differenz").fill("Gebühr");
  await axe(page, "Sammelbuchung");
  await dialog.getByRole("button", { name: "Verknüpfen" }).click();
  await expect(page.getByText("Die Sammelbuchung ist mit ihren Gegenbuchungen verknüpft.")).toBeVisible();
  await expect(page.locator(".tx-assign")).toContainText("Umbuchung mit Haushaltskasse");
  await expect(page.locator(".tx-assign")).toContainText("Umbuchung mit Taschengeld Kim");
  expect(problems).toEqual([]);
});

test("Wiederkehrende Buchungen, Importordner und Export aller Daten (B-I-33, B-I-06, B-M-03), 360 px", async ({ page }) => {
  test.setTimeout(120_000);
  const problems = watchProblems(page);
  await again(page, "petra");
  await page.goto("/app/buchungen/vorlagen");
  await page.getByRole("button", { name: "Vorlage anlegen" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: "Umbuchung" }).click();
  await dialog.getByLabel("Betrag in Euro").fill("10");
  await dialog.getByLabel("Von Konto").selectOption({ label: "Haushaltskasse" });
  await dialog.getByLabel("Auf Konto").selectOption({ label: "Taschengeld Kim" });
  await dialog.getByLabel("Wofür").fill("Taschengeld in bar");
  await dialog.getByLabel("Wiederholung").selectOption("weekly");
  await axe(page, "Vorlage anlegen");
  await dialog.getByRole("button", { name: "Speichern" }).click();
  await expect(page.getByText("Die Vorlage wurde gespeichert.")).toBeVisible();
  await expect(page.getByRole("region", { name: "Fällig" })).toContainText("Haushaltskasse an Taschengeld Kim (Umbuchung)");
  await axe(page, "Wiederkehrende Buchungen");
  await page.goto("/app/");
  await page.getByRole("link", { name: "1 wiederkehrende Buchung fällig" }).click();
  await page.getByRole("button", { name: "Taschengeld in bar buchen" }).click();
  await dialog.getByLabel("Ausgabe in Euro").fill("12");
  await dialog.getByRole("button", { name: "Buchen" }).click();
  await expect(page.getByText("„Taschengeld in bar“ ist gebucht.")).toBeVisible();
  await expect(page.getByRole("region", { name: "Fällig" })).toHaveCount(0);
  await page.goto("/app/umsaetze?suche=Taschengeld%20in%20bar");
  // Die Gegenbuchung nennt ihren Zweck nicht (B-U-07); verknüpft ist sie trotzdem
  await expect(page.locator(".tx-list > li")).toHaveCount(1);
  await expect(page.locator(".tx-list > li")).toContainText("Umbuchung mit Taschengeld Kim");
  await expect(page.locator(".tx-list > li")).toContainText("-12,00");

  await openAccount(page, "Haushaltskonto");
  await page.getByRole("button", { name: "Kontodaten, Freigaben und Importordner" }).click();
  await page.getByLabel("Unterordner").fill("haus halt");
  await page.getByRole("button", { name: "Ordner überwachen" }).click();
  await expect(page.locator(".field .error")).toContainText("Erlaubt sind");
  await page.getByLabel("Unterordner").fill("haushalt");
  await page.getByRole("button", { name: "Ordner überwachen" }).click();
  await expect(page.getByText("Eingelesen wird mit den Rechten von Petra Mustermann.")).toBeVisible();
  await axe(page, "Importordner");

  await page.goto("/app/haushalt/freigaben");
  await page.getByRole("button", { name: "Export erstellen" }).click();
  const download = page.waitForEvent("download");
  await dialog.getByRole("button", { name: "Bestätigen" }).click();
  const file = await download;
  expect(file.suggestedFilename()).toMatch(/^VAMIREO\.banking-Export-.*\.zip$/);
  const zip = readFileSync((await file.path())!).toString("latin1");
  expect(zip.slice(0, 2)).toBe("PK");
  for (const name of ["LIESMICH.txt", "umsaetze.csv", "daten/transactions.json", "_rechnung.pdf"]) expect(zip).toContain(name);
  await expect(page.getByText("Der Export ist erstellt.")).toBeVisible();
  await axe(page, "Export aller Daten");

  await page.setViewportSize({ width: 360, height: 740 });
  for (const path of ["buchungen/vorlagen", "kategorien", "umsaetze", "haushalt/freigaben"]) {
    await page.goto(`/app/${path}`);
    await expect(page.locator("main .card").first()).toBeVisible();
    await expect(page.getByText("Wird geladen …")).toHaveCount(0);
    expect(await narrow(page), path).toBe(true);
    await axe(page, `${path} (360 px)`);
  }
  await page.goto("/app/umsaetze?suche=Baumarkt");
  await page.locator(".tx-row").click();
  await dialog.getByRole("button", { name: "rechnung.pdf ansehen" }).click();
  await expect(dialog.getByRole("img", { name: /^Seite 1 von/ })).toBeVisible();
  expect(await narrow(page)).toBe(true);
  await axe(page, "Beleg (360 px)");
  expect(problems).toEqual([]);
});

test("Kind: keine Belege, Schlagwörter, Vorlagen oder Gesamtexporte der Eltern (AT-08)", async ({ page }) => {
  await again(page, "kim");
  expect((await call(page, "GET", "/tags")).json).toEqual([]);
  expect((await call(page, "GET", "/booking-templates")).json).toEqual([]);
  expect((await call(page, "POST", "/household/export")).status).toBe(403);
  await page.goto("/app/umsaetze?suche=Anteil");
  await expect(page.locator(".tx-list > li")).toHaveCount(1);
  await expect(page.locator("main")).not.toContainText("Haushaltskonto");
  await expect(page.locator("main")).not.toContainText("Umbuchung mit");
  await expect(page.locator("main")).not.toContainText("Renovierung");
});

/** Zu kleine Ziele für die Bedienung mit dem Finger (TA-D02); Verweise im Fließtext sind ausgenommen (WCAG 2.5.8). */
async function smallTargets(page: Page) {
  return page.evaluate(() => {
    const found: string[] = [];
    for (const el of document.querySelectorAll<HTMLElement>("button, a[href], input, select, textarea, summary")) {
      if (el instanceof HTMLInputElement && ["hidden", "file"].includes(el.type)) continue;
      const choice = el instanceof HTMLInputElement && ["checkbox", "radio"].includes(el.type);
      const target = (choice && el.closest("label")) || el;
      const box = target.getBoundingClientRect();
      const style = getComputedStyle(target);
      if (!box.width || !box.height || style.visibility === "hidden" || el.closest(".sr-only")) continue;
      if (el.tagName === "A" && style.display === "inline") continue;
      if (box.width < 43.5 || box.height < 43.5)
        found.push(`${el.tagName.toLowerCase()}.${el.className} „${(el.getAttribute("aria-label") ?? el.textContent ?? "").trim().slice(0, 30)}“ ${Math.round(box.width)}×${Math.round(box.height)}`);
    }
    return [...new Set(found)];
  });
}

const FAMILY_PAGES = [
  "", "konten", "konten/neu", "umsaetze", "buchungen/vorlagen", "import", "bankzugaenge", "nicht-zugeordnet",
  "umbuchungen", "regeln", "kategorien", "auswertungen/einnahmen-ausgaben", "auswertungen/kategorien",
  "auswertungen/vermoegen", "auswertungen/budgets", "auswertungen/vorschau", "haushalt/freigaben", "konto",
  "benachrichtigungen",
];
const SYS_PAGES = [
  "benutzer", "rollen", "organisation", "banking", "ldap", "e-mail", "e-mail/protokoll", "vorlagen", "einstellungen",
  "protokoll", "system", "software-info", "handbuch", "handbuch/administration",
].map((p) => `admin/${p}`);

/** Jede Seite am Smartphone: hell und dunkel barrierefrei, kein seitliches Rollen, große Bedienelemente. */
async function checkOnPhone(page: Page, paths: string[]) {
  const phone = await page.context().browser()!.newContext({
    viewport: { width: 360, height: 740 },
    hasTouch: true,
    isMobile: true,
    storageState: await page.context().storageState(),
  });
  const p = await phone.newPage();
  const problems = watchProblems(p);
  const faults: string[] = [];
  for (const path of paths) {
    await p.goto(`/app/${path}`);
    await expect(p.locator("main h1").first()).toBeVisible();
    await expect(p.getByText("Wird geladen …")).toHaveCount(0);
    if (!(await narrow(p))) faults.push(`${path}: breiter als der Bildschirm`);
    faults.push(...(await smallTargets(p)).map((t) => `${path}: ${t}`));
    for (const theme of ["light", "dark"]) {
      await p.evaluate((t) => document.documentElement.setAttribute("data-theme", t), theme);
      await axe(p, `${path || "Startseite"} (Smartphone, ${theme})`);
    }
  }
  await phone.close();
  expect(faults).toEqual([]);
  expect(problems).toEqual([]);
}

test("Alle Seiten der Familie am Smartphone: barrierefrei, hell und dunkel, große Bedienelemente (TA-D02, TA-G08)", async ({ page }) => {
  test.setTimeout(150_000);
  await again(page, "petra");
  await checkOnPhone(page, FAMILY_PAGES);
});

test("Alle Verwaltungsseiten am Smartphone: barrierefrei, hell und dunkel, große Bedienelemente (TA-D02, TA-G08)", async ({ page }) => {
  test.setTimeout(150_000);
  await loginWithCode(page);
  await checkOnPhone(page, SYS_PAGES);
});

/* ---- Passkeys: Browser verlangen einen Namen, deshalb hier localhost statt 127.0.0.1 ---- */
const PASSKEY_URL = (process.env.E2E_BASE_URL ?? "http://127.0.0.1:8491").replace("127.0.0.1", "localhost");

test("Anmeldung mit Fingerabdruck: einrichten, anmelden, entfernen; nicht für die Verwaltung (B-X-08), 360 px", async ({
  page,
  browser,
}) => {
  test.setTimeout(90_000);
  // Ohne öffentliche Adresse gibt es keine Schaltfläche, danach nur unter dieser Adresse
  await loginWithCode(page);
  await page.goto("/app/admin/einstellungen");
  await page.getByLabel("Öffentliche Adresse der Anwendung").fill(PASSKEY_URL);
  await page.getByRole("button", { name: "Speichern" }).click();
  await expect(page.getByText("Gespeichert. Die Einstellungen gelten ab sofort.")).toBeVisible();
  await page.goto("/app/konto");
  await expect(page.getByText("Mit Verwaltungsrechten nicht möglich")).toBeVisible();

  const context = await browser.newContext({
    baseURL: PASSKEY_URL,
    viewport: { width: 360, height: 740 },
    hasTouch: true,
    isMobile: true,
  });
  const phone = await context.newPage();
  const problems = watchProblems(phone, new URL(PASSKEY_URL).origin);
  // Nachgebildetes Gerät des Browsers: Fingerabdrucksensor mit Prüfung der Person
  const cdp = await context.newCDPSession(phone);
  await cdp.send("WebAuthn.enable");
  await cdp.send("WebAuthn.addVirtualAuthenticator", {
    options: {
      protocol: "ctap2",
      transport: "internal",
      hasResidentKey: true,
      hasUserVerification: true,
      isUserVerified: true,
      automaticPresenceSimulation: true,
    },
  });
  await again(phone, "petra");
  await phone.goto("/app/konto");
  await phone.getByLabel("Bezeichnung des Geräts").fill("Petras Handy");
  while (Math.floor(Date.now() / 30_000) === usedWindow.petra) await phone.waitForTimeout(500);
  usedWindow.petra = Math.floor(Date.now() / 30_000);
  await phone.getByLabel("Aktueller Code aus der App").fill(totp(keys.petra!));
  await phone.getByRole("button", { name: "Fingerabdruck einrichten" }).click();
  await expect(phone.getByText("„Petras Handy“ ist eingerichtet.")).toBeVisible();
  expect(await narrow(phone)).toBe(true);
  expect(await smallTargets(phone)).toEqual([]);
  await axe(phone, "Benutzereinstellungen mit Gerät (360 px)");

  const fingerprint = phone.getByRole("button", { name: "Mit Fingerabdruck anmelden" });
  await call(phone, "POST", "/auth/logout");
  await phone.goto("/app/");
  await expect(fingerprint).toBeVisible();
  await axe(phone, "Anmeldung mit Fingerabdruck");
  await fingerprint.click();
  await expect(phone.getByRole("heading", { name: /Willkommen/ })).toBeVisible();

  // Entfernt: Das Gerät bietet den Schlüssel noch an, der Server lehnt ihn ab
  await phone.goto("/app/konto");
  await phone.getByRole("button", { name: "Petras Handy entfernen" }).click();
  await phone.getByRole("dialog").getByRole("button", { name: "Bestätigen" }).click();
  await expect(phone.getByText("„Petras Handy“ wurde entfernt.")).toBeVisible();
  expect(problems).toEqual([]);
  await call(phone, "POST", "/auth/logout");
  await phone.goto("/app/");
  await fingerprint.click();
  await expect(phone.getByText("Dieses Gerät ist hier nicht mehr eingerichtet.")).toBeVisible();
  await expect(phone.getByLabel("Passwort", { exact: true })).toBeVisible();
  await context.close();
});

test("Navigation einklappen und Hilfe zur Seite (TA-N04, TA-H07), Sicherheits-Header (TA-X01)", async ({ page }) => {
  await again(page, "petra");
  await page.goto("/app/regeln");
  const nav = page.getByRole("navigation", { name: "Hauptnavigation" });
  await page.getByRole("button", { name: "Navigation einklappen" }).click();
  await expect(nav.getByRole("link", { name: "Regeln" })).toBeHidden();
  await axe(page, "Navigation als Symbolleiste");
  await page.reload();
  // Bleibt nach dem Neuladen eingeklappt; ein Klick auf eine Gruppe klappt sie wieder aus
  await nav.getByRole("button", { name: "Auswertungen" }).click();
  await expect(nav.getByRole("link", { name: "Budgets" })).toBeVisible();
  await page.getByRole("link", { name: "Hilfe zu dieser Seite" }).click();
  await expect(page).toHaveURL(/handbuch#5-3-regeln$/);
  await expect(page.locator("[id='5-3-regeln']")).toBeInViewport();
  for (const path of ["/app/", "/app/manifest.webmanifest", "/api/health/ready", "/api/internal/v1/auth/me"]) {
    const headers = (await page.request.get(path)).headers();
    expect(headers["strict-transport-security"], path).toContain("max-age=31536000");
    expect(headers["x-content-type-options"], path).toBe("nosniff");
    expect(headers["content-security-policy"], path).toContain("default-src");
  }
});
