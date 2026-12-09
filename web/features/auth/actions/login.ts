"use server";

import { redirect } from "next/navigation";

import { env } from "@/env";
import { setSessionToken } from "@/lib/session";

import { loginSchema, safeNext } from "../schemas/login.schema";
import type { LoginState } from "../types/auth.types";

export async function login(_prev: LoginState, formData: FormData): Promise<LoginState> {
  const parsed = loginSchema.safeParse(Object.fromEntries(formData));
  if (!parsed.success) {
    const fieldErrors: LoginState["fieldErrors"] = {};
    for (const issue of parsed.error.issues) {
      const key = issue.path[0] as "username" | "password";
      fieldErrors[key] ??= issue.message;
    }
    return { fieldErrors, username: String(formData.get("username") ?? "") };
  }

  const { username, password, next } = parsed.data;
  let res: Response;
  try {
    res = await fetch(new URL("/api/v1/auth/login/", env.API_URL), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
      cache: "no-store",
    });
  } catch {
    return { error: "The API server is unreachable. Is the backend running?", username };
  }
  if (res.status === 429) return { error: "Too many attempts. Wait a minute and try again.", username };
  if (!res.ok) return { error: "Invalid username or password.", username };

  const { token } = (await res.json()) as { token: string };
  await setSessionToken(token);
  redirect(safeNext(next));
}
