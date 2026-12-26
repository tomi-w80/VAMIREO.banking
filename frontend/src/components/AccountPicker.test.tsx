import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountPicker } from "./AccountPicker";

afterEach(cleanup);
const accounts = [
  { id: "a", name: "Giro", archived_at: null },
  { id: "b", name: "Karte", archived_at: null },
];
const box = (name: string) => screen.getByLabelText<HTMLInputElement>(name);

it("behält schnelle Mehrfachauswahl, auch wenn die Adresse noch nicht folgt", () => {
  const onChange = vi.fn();
  const view = render(
    <AccountPicker accounts={accounts} value={[]} onChange={onChange} empty="Alle Konten" />,
  );
  fireEvent.click(box("Giro"));
  fireEvent.click(box("Karte"));
  expect(onChange).toHaveBeenLastCalledWith(["a", "b"]);
  expect(box("Giro").checked && box("Karte").checked).toBe(true);
  // Zurück im Browser: Die Adresse bestimmt wieder die Auswahl
  view.rerender(<AccountPicker accounts={accounts} value={["b"]} onChange={onChange} empty="Alle Konten" />);
  expect([box("Giro").checked, box("Karte").checked]).toEqual([false, true]);
});
