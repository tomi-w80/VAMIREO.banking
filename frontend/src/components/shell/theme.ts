import { useSyncExternalStore } from "react";

/** Wahl der Person (TA-D01): hell, dunkel oder wie das Gerät. */
export type Theme = "light" | "dark" | "system";
const KEY = "vr-theme";
const listeners = new Set<() => void>();
const device = window.matchMedia?.("(prefers-color-scheme: dark)");

function read(): Theme {
  const stored = localStorage.getItem(KEY);
  return stored === "light" || stored === "dark" ? stored : "system";
}

/** Tatsächlich angezeigtes Farbschema. */
export function shown(theme: Theme): "light" | "dark" {
  if (theme !== "system") return theme;
  return device?.matches ? "dark" : "light";
}

export function applyTheme(theme: Theme = read()): void {
  document.documentElement.dataset.theme = shown(theme);
}

export function setTheme(theme: Theme): void {
  localStorage.setItem(KEY, theme);
  applyTheme(theme);
  listeners.forEach((l) => l());
}

device?.addEventListener?.("change", () => {
  applyTheme();
  listeners.forEach((l) => l());
});

/** Gemeinsamer Zustand für Benutzermenü und Benutzereinstellungen. */
export function useTheme(): [Theme, (t: Theme) => void] {
  const theme = useSyncExternalStore(
    (cb) => {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },
    read,
    () => "system" as Theme,
  );
  return [theme, setTheme];
}
