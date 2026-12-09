import "server-only";

import { cookies } from "next/headers";

import { env } from "@/env";

export const SESSION_COOKIE = "cg_session";
const MAX_AGE = 60 * 60 * 12; // 12 hours

export async function getSessionToken(): Promise<string | undefined> {
  return (await cookies()).get(SESSION_COOKIE)?.value;
}

export async function setSessionToken(token: string): Promise<void> {
  (await cookies()).set(SESSION_COOKIE, token, {
    httpOnly: true, // the DRF token is never readable from browser JavaScript
    sameSite: "lax",
    secure: env.SESSION_COOKIE_SECURE,
    path: "/",
    maxAge: MAX_AGE,
  });
}

export async function clearSession(): Promise<void> {
  (await cookies()).delete(SESSION_COOKIE);
}
