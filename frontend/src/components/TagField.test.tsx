import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, expect, test } from "vitest";
import { TagField } from "./TagField";

afterEach(cleanup);

function Form() {
  const [tags, setTags] = useState(["Garten"]);
  return (
    <form onSubmit={() => expect.fail("Die Eingabetaste darf das Formular nicht abschicken")}>
      <TagField value={tags} onChange={setTags} />
    </form>
  );
}

test("Schlagwörter lassen sich ergänzen und entfernen (B-C-09)", () => {
  const client = new QueryClient({ defaultOptions: { queries: { enabled: false } } });
  render(
    <QueryClientProvider client={client}>
      <Form />
    </QueryClientProvider>,
  );
  const input = screen.getByLabelText("Schlagwörter");
  fireEvent.change(input, { target: { value: "Urlaub" } });
  fireEvent.keyDown(input, { key: "Enter" });
  fireEvent.change(input, { target: { value: "Hotel" } });
  fireEvent.blur(input);
  expect(screen.getAllByRole("listitem").map((li) => li.textContent)).toEqual([
    "Garten×",
    "Urlaub×",
    "Hotel×",
  ]);
  fireEvent.click(screen.getByRole("button", { name: "Schlagwort Garten entfernen" }));
  expect(screen.queryByText("Garten")).toBeNull();
});
