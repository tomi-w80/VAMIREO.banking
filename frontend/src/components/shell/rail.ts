import { useSyncExternalStore } from "react";

/** Navigation als Symbolleiste (TA-N04), gemerkt je Gerät. Auf kleinen Bildschirmen gilt die Schublade. */
const KEY = "vr-nav-rail";
const listeners = new Set<() => void>();
const wide = window.matchMedia?.("(min-width: 861px)");

const read = () => localStorage.getItem(KEY) === "1" && (wide?.matches ?? true);

export function setRail(on: boolean): void {
  if (on) localStorage.setItem(KEY, "1");
  else localStorage.removeItem(KEY);
  listeners.forEach((l) => l());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  wide?.addEventListener?.("change", listener);
  return () => {
    listeners.delete(listener);
    wide?.removeEventListener?.("change", listener);
  };
}

export const useRail = () => useSyncExternalStore(subscribe, read);
