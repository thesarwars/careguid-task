import type { NextRequest } from "next/server";

import { env } from "@/env";
import { getSessionToken } from "@/lib/session";

/**
 * Backend-for-frontend proxy: forwards /api/backend/<path> to Django's /api/v1/<path>/ and adds the
 * session token from the httpOnly cookie. Bodies are streamed both ways, so large uploads and
 * downloads never sit in memory here.
 */
// content-length matters: WSGI servers (Django runserver, gunicorn) do not read chunked request bodies.
const FORWARD_REQUEST_HEADERS = ["content-type", "content-length", "accept", "accept-language"];
const FORWARD_RESPONSE_HEADERS = ["content-type", "content-disposition", "content-length", "retry-after"];
const SAFE_SEGMENT = /^[\w\-.]+$/;

async function forward(request: NextRequest, ctx: RouteContext<"/api/backend/[...path]">) {
  const { path } = await ctx.params;
  if (!path.every((segment) => SAFE_SEGMENT.test(segment) && segment !== "..")) {
    return Response.json({ detail: "Invalid path." }, { status: 400 });
  }
  const token = await getSessionToken();
  if (!token && !(path[0] === "auth" && path[1] === "login")) {
    return Response.json({ detail: "Not authenticated." }, { status: 401 });
  }

  const target = new URL(`/api/v1/${path.join("/")}/`, env.API_URL);
  target.search = request.nextUrl.search;

  const headers = new Headers();
  for (const name of FORWARD_REQUEST_HEADERS) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  if (token) headers.set("authorization", `Token ${token}`);
  const forwardedFor = request.headers.get("x-forwarded-for");
  if (forwardedFor) headers.set("x-forwarded-for", forwardedFor);

  const hasBody = !["GET", "HEAD"].includes(request.method);
  let upstream: Response;
  try {
    upstream = await fetch(target, {
      method: request.method,
      headers,
      body: hasBody ? request.body : undefined,
      // @ts-expect-error -- `duplex` is required by undici for streamed request bodies
      duplex: hasBody ? "half" : undefined,
      redirect: "manual",
      cache: "no-store",
    });
  } catch {
    return Response.json({ detail: "The API server is unreachable." }, { status: 502 });
  }

  const responseHeaders = new Headers();
  for (const name of FORWARD_RESPONSE_HEADERS) {
    const value = upstream.headers.get(name);
    if (value) responseHeaders.set(name, value);
  }
  return new Response(upstream.body, { status: upstream.status, headers: responseHeaders });
}

export const GET = forward;
export const POST = forward;
export const PATCH = forward;
export const PUT = forward;
export const DELETE = forward;
