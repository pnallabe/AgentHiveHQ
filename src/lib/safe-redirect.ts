const DEFAULT_AFTER_LOGIN = "/tenant-portal";

/**
 * Return an in-app path that is safe to redirect to after sign-in.
 * Only same-origin, absolute-path targets are allowed (no scheme, no `//host`,
 * no backslash tricks); anything else falls back to the tenant portal.
 */
export function safeNextPath(next: string | null | undefined): string {
  if (!next) return DEFAULT_AFTER_LOGIN;
  const candidate = next.trim();
  if (!candidate.startsWith("/") || candidate.startsWith("//") || candidate.includes("\\")) {
    return DEFAULT_AFTER_LOGIN;
  }
  try {
    const parsed = new URL(candidate, "http://localhost");
    if (parsed.origin !== "http://localhost") return DEFAULT_AFTER_LOGIN;
    return `${parsed.pathname}${parsed.search}`;
  } catch {
    return DEFAULT_AFTER_LOGIN;
  }
}
