"use server";

import { redirect } from "next/navigation";

import { env } from "@/env";
import { clearSession, getSessionToken } from "@/lib/session";

export async function logout(): Promise<void> {
  const token = await getSessionToken();
  if (token) {
    // Revoke server-side too; ignore failures so the user is always signed out locally.
    await fetch(new URL("/api/v1/auth/logout/", env.API_URL), {
      method: "POST",
      headers: { Authorization: `Token ${token}` },
      cache: "no-store",
    }).catch(() => undefined);
  }
  await clearSession();
  redirect("/login");
}
