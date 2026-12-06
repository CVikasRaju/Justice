/**
 * Pure request guards shared by the BFF and its tests.
 *
 * The browser never talks to the FastAPI host directly. It calls the
 * same-origin `/api/v1/*` proxy, which forwards the Supabase access token.
 */

export const ALLOWED_API_PREFIXES = new Set([
  "cases",
  "documents",
  "analysis",
  "ocr",
  "drafts",
  "privacy",
  "profile",
  "billing",
]);

const SAFE_SEGMENT = /^[A-Za-z0-9_-]{1,128}$/;

export function isSafePathSegment(segment: string): boolean {
  return SAFE_SEGMENT.test(segment) && segment !== "." && segment !== "..";
}

/**
 * Maps an incoming catch-all path to an allow-listed FastAPI path.
 *
 * Unknown prefixes, encoded traversal and separators are rejected, so the proxy
 * can never be pointed at an arbitrary upstream host or endpoint.
 */
export function resolveApiPath(
  segments: readonly string[],
): string | null {
  if (segments.length === 0) {
    return null;
  }

  const [prefix, ...rest] = segments;
  if (!ALLOWED_API_PREFIXES.has(prefix)) {
    return null;
  }

  for (const segment of segments) {
    if (!isSafePathSegment(segment)) {
      return null;
    }
  }

  return `/api/v1/${[prefix, ...rest].map(encodeURIComponent).join("/")}`;
}

/**
 * Rejects cross-site state-changing requests.
 *
 * Session cookies are SameSite=Lax, and this origin check is the second gate so
 * a forged cross-origin POST, PATCH or DELETE cannot trigger a paid AI call or a
 * DPDP erasure.
 */
export function isSameOriginRequest(
  origin: string | null,
  host: string | null,
): boolean {
  if (!origin || !host) {
    return false;
  }

  try {
    return new URL(origin).host === host;
  } catch {
    return false;
  }
}

/**
 * Only a same-origin absolute path is accepted as a post-login target.
 */
export function safeNextPath(value: string | null | undefined): string | null {
  if (!value || !value.startsWith("/") || value.startsWith("//")) {
    return null;
  }

  return value;
}

const ROLE_HOME: Record<string, string> = {
  citizen: "/citizen",
  advocate: "/advocate",
  student: "/advocate",
  police_io: "/police",
  police_admin: "/police",
};

export function homePathForRole(role: string | null | undefined): string {
  return (role && ROLE_HOME[role]) || "/citizen";
}
