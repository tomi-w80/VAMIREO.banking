import { afterEach, expect, it, vi } from "vitest";
import { addPasskey, decode, deviceName, encode, passkeyLogin, passkeysUsable } from "./passkey";

afterEach(() => vi.unstubAllGlobals());

const bytes = (...v: number[]) => new Uint8Array(v).buffer;
const answer = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

it("wandelt base64url ohne Verlust um", () => {
  expect(encode(bytes(251, 255, 0, 62))).toBe("-_8APg");
  expect([...decode("-_8APg")]).toEqual([251, 255, 0, 62]);
});

it("bietet Passkeys nur unter der eingetragenen Adresse an", () => {
  expect(passkeysUsable("localhost")).toBe(false); // jsdom kennt kein WebAuthn
  vi.stubGlobal("PublicKeyCredential", class {});
  expect(passkeysUsable("localhost")).toBe(true);
  expect(passkeysUsable("banking.example.org")).toBe(false);
  expect(passkeysUsable(null)).toBe(false);
});

it("schlägt eine Bezeichnung vor", () => {
  expect(deviceName("Mozilla/5.0 (Linux; Android 16; Pixel) Mobile Safari")).toBe("Android-Handy");
  expect(deviceName("Mozilla/5.0 (iPhone; CPU iPhone OS 19_0 like Mac OS X)")).toBe("iPhone");
  expect(deviceName("Mozilla/5.0 (Windows NT 10.0; Win64; x64)")).toBe("Windows-PC");
});

it("sendet die Antwort des Geräts zur Anmeldung", async () => {
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(answer({ challenge: "AQI", rpId: "localhost" }))
    .mockResolvedValueOnce(answer({ session_stage: "full" }));
  vi.stubGlobal("fetch", fetcher);
  const get = vi.fn().mockResolvedValue({
    id: "Aw",
    rawId: bytes(3),
    type: "public-key",
    response: {
      clientDataJSON: bytes(4),
      authenticatorData: bytes(5),
      signature: bytes(6),
      userHandle: null,
    },
  });
  vi.stubGlobal("navigator", { credentials: { get } });
  expect((await passkeyLogin()).session_stage).toBe("full");
  expect([...get.mock.calls[0]![0].publicKey.challenge]).toEqual([1, 2]);
  expect(JSON.parse(fetcher.mock.calls[1]![1].body).credential.response).toEqual({
    clientDataJSON: "BA",
    authenticatorData: "BQ",
    signature: "Bg",
    userHandle: null,
  });
});

it("erklärt Abbruch und schon eingerichtete Geräte", async () => {
  const options = {
    challenge: "AQI",
    user: { id: "AQ", name: "x", displayName: "x" },
    excludeCredentials: [],
  };
  vi.stubGlobal("fetch", () => Promise.resolve(answer(options)));
  const fail = (name: string) => vi.fn().mockRejectedValue(new DOMException("x", name));
  vi.stubGlobal("navigator", { credentials: { create: fail("NotAllowedError") } });
  await expect(addPasskey("Handy", "123456")).rejects.toThrow("abgebrochen");
  vi.stubGlobal("navigator", { credentials: { create: fail("InvalidStateError") } });
  await expect(addPasskey("Handy", "123456")).rejects.toThrow("schon eingerichtet");
  vi.stubGlobal("navigator", { credentials: { create: fail("NotSupportedError") } });
  await expect(addPasskey("Handy", "123456")).rejects.toThrow("unterstützt");
});
