/**
 * Browser-side client. Every call goes to the same-origin BFF route (`/api/backend/*`), which
 * attaches the session token server-side, so no credential is ever exposed to JavaScript.
 */
export const API_BASE = "/api/backend";

export class ApiError extends Error {
  constructor(
    public status: number,
    public body: unknown,
  ) {
    super(ApiError.describe(status, body));
  }

  static describe(status: number, body: unknown): string {
    if (body && typeof body === "object") {
      const b = body as Record<string, unknown>;
      if (typeof b.detail === "string") return b.detail;
      if (b.errors && typeof b.errors === "object") {
        return Object.entries(b.errors as Record<string, string>)
          .map(([k, v]) => `${k}: ${v}`)
          .join("; ");
      }
      const first = Object.entries(b)[0];
      if (first) return `${first[0]}: ${Array.isArray(first[1]) ? first[1].join(", ") : String(first[1])}`;
    }
    return `Request failed (${status})`;
  }
}

type Query = Record<string, string | number | boolean | null | undefined | string[]>;

export function buildQuery(params?: Query): string {
  if (!params) return "";
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    if (Array.isArray(value)) value.forEach((v) => search.append(key, v));
    else search.set(key, String(value));
  }
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

export async function api<T>(
  path: string,
  init: RequestInit & { query?: Query; json?: unknown } = {},
): Promise<T> {
  const { query, json, headers, ...rest } = init;
  const res = await fetch(`${API_BASE}${path}${buildQuery(query)}`, {
    ...rest,
    headers: { ...(json !== undefined ? { "Content-Type": "application/json" } : {}), ...headers },
    body: json !== undefined ? JSON.stringify(json) : rest.body,
    credentials: "same-origin",
  });
  if (res.status === 401 && typeof window !== "undefined") {
    // Full navigation on purpose: a route handler must clear the httpOnly cookie, and all cached
    // client state should be dropped with the expired session.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    window.location.assign(`/api/session/expired?next=${encodeURIComponent(window.location.pathname)}`);
  }
  if (res.status === 204) return undefined as T;
  const text = await res.text();
  const body = text ? safeJson(text) : null;
  if (!res.ok) throw new ApiError(res.status, body);
  return body as T;
}

function safeJson(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return { detail: text.slice(0, 300) };
  }
}
