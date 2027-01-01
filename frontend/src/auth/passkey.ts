// Anmeldung mit Fingerabdruck, Gesicht oder Gerätesperre (Passkeys nach WebAuthn, B-X-08).
// Eigene Umwandlung statt PublicKeyCredential.parse…FromJSON, das ältere Smartphones nicht kennen.
import { ApiError, api } from "../api/client";
import type { Me, Passkey } from "../api/types";

export function decode(value: string): Uint8Array<ArrayBuffer> {
  const raw = atob(value.replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(raw, (c) => c.charCodeAt(0));
}

export function encode(value: ArrayBuffer): string {
  let raw = "";
  for (const b of new Uint8Array(value)) raw += String.fromCharCode(b);
  return btoa(raw).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

type Json<T> = Omit<T, "challenge" | "user" | "excludeCredentials" | "allowCredentials"> & {
  challenge: string;
};
type CreationJson = Json<PublicKeyCredentialCreationOptions> & {
  user: { id: string; name: string; displayName: string };
  excludeCredentials: { id: string; type: "public-key" }[];
};

/** Passkeys gelten nur unter der eingetragenen Adresse; unter jeder anderen lehnt der Browser sie ab. */
export function passkeysUsable(host: string | null | undefined): boolean {
  return Boolean(host) && host === window.location.hostname && "PublicKeyCredential" in window;
}

const envelope = (c: PublicKeyCredential, response: Record<string, string | null>) => ({
  id: c.id,
  rawId: encode(c.rawId),
  type: c.type,
  response: { clientDataJSON: encode(c.response.clientDataJSON), ...response },
});

/** Der Browser verrät den Grund bewusst nicht: abgebrochen, abgelaufen oder kein passender Schlüssel. */
function explain(err: unknown, cancelled: string): unknown {
  if (!(err instanceof DOMException)) return err;
  if (err.name === "InvalidStateError")
    return new ApiError(0, "passkey_exists", "Dieses Gerät ist schon eingerichtet.");
  if (err.name === "NotAllowedError" || err.name === "AbortError")
    return new ApiError(0, "passkey_cancelled", cancelled);
  return new ApiError(
    0,
    "passkey_failed",
    "Dieses Gerät oder dieser Browser unterstützt die Anmeldung mit Fingerabdruck nicht.",
  );
}

export async function passkeyLogin(): Promise<Me> {
  const options = await api.post<Json<PublicKeyCredentialRequestOptions>>("/auth/passkey/options");
  let c: PublicKeyCredential;
  try {
    c = (await navigator.credentials.get({
      publicKey: { ...options, challenge: decode(options.challenge), allowCredentials: [] },
    })) as PublicKeyCredential;
  } catch (err) {
    throw explain(
      err,
      "Die Anmeldung wurde abgebrochen, oder dieses Gerät ist noch nicht eingerichtet. Melden Sie sich dann mit " +
        "Benutzername und Passwort an und richten Sie es in den Benutzereinstellungen ein.",
    );
  }
  const r = c.response as AuthenticatorAssertionResponse;
  return api.post<Me>("/auth/passkey/login", {
    credential: envelope(c, {
      authenticatorData: encode(r.authenticatorData),
      signature: encode(r.signature),
      userHandle: r.userHandle ? encode(r.userHandle) : null,
    }),
  });
}

export async function addPasskey(name: string, code: string): Promise<Passkey> {
  const options = await api.post<CreationJson>("/auth/passkeys/options", { code });
  let c: PublicKeyCredential;
  try {
    c = (await navigator.credentials.create({
      publicKey: {
        ...options,
        challenge: decode(options.challenge),
        user: { ...options.user, id: decode(options.user.id) },
        excludeCredentials: options.excludeCredentials.map((x) => ({ type: x.type, id: decode(x.id) })),
      },
    })) as PublicKeyCredential;
  } catch (err) {
    throw explain(
      err,
      "Die Einrichtung wurde abgebrochen. Voraussetzung ist eine Gerätesperre, zum Beispiel Fingerabdruck, Gesicht " +
        "oder PIN. Für einen neuen Versuch brauchen Sie den nächsten Code aus der App.",
    );
  }
  const r = c.response as AuthenticatorAttestationResponse;
  return api.post<Passkey>("/auth/passkeys", {
    name,
    credential: envelope(c, { attestationObject: encode(r.attestationObject) }),
  });
}

/** Vorschlag für die Bezeichnung des Geräts. */
export function deviceName(agent = navigator.userAgent): string {
  if (/iPhone/.test(agent)) return "iPhone";
  if (/iPad/.test(agent)) return "iPad";
  if (/Android/.test(agent)) return /Mobile/.test(agent) ? "Android-Handy" : "Android-Tablet";
  if (/Windows/.test(agent)) return "Windows-PC";
  if (/Mac OS X/.test(agent)) return "Mac";
  return "Mein Gerät";
}
