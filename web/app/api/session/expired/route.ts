import { NextResponse, type NextRequest } from "next/server";

import { SESSION_COOKIE } from "@/lib/session";

/**
 * Called when the API rejects the session (token revoked/expired): drop the stale cookie so the
 * proxy stops treating the browser as signed in, then send the user to /login.
 */
export function GET(request: NextRequest) {
  const next = request.nextUrl.searchParams.get("next") ?? "";
  const url = new URL("/login", request.url);
  if (next.startsWith("/") && !next.startsWith("//")) url.searchParams.set("next", next);
  const response = NextResponse.redirect(url);
  response.cookies.delete(SESSION_COOKIE);
  return response;
}
