import { z } from "zod";

export const loginSchema = z.object({
  username: z.string().trim().min(1, "Enter your username").max(150),
  password: z.string().min(1, "Enter your password").max(256),
  next: z.string().optional(),
});

/** Only allow same-site relative redirects (prevents open-redirects via ?next=). */
export function safeNext(next: string | undefined | null): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/api/")) return "/documents";
  return next;
}
