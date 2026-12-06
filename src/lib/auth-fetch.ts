/**
 * fetch() wrapper that attaches the current Firebase ID token as a Bearer token.
 *
 * The executive analytics endpoints (cc-valuation, cc-portfolio, compliance,
 * model registry) require an authenticated executive-role user. Import as a
 * drop-in replacement:  import { authFetch as fetch } from "@/lib/auth-fetch";
 */
import { auth } from "@/lib/firebase";

export async function authFetch(input: RequestInfo | URL, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  const user = auth?.currentUser;
  if (user && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${await user.getIdToken()}`);
  }
  return globalThis.fetch(input, { ...init, headers });
}
