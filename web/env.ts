import { createEnv } from "@t3-oss/env-nextjs";
import { z } from "zod";

/** Type-safe environment variables. Server values never reach the browser bundle. */
export const env = createEnv({
  server: {
    API_URL: z.url().default("http://localhost:8000"),
    SESSION_COOKIE_SECURE: z
      .enum(["true", "false"])
      .default("false")
      .transform((v) => v === "true"),
  },
  client: {},
  runtimeEnv: {
    API_URL: process.env.API_URL,
    SESSION_COOKIE_SECURE: process.env.SESSION_COOKIE_SECURE,
  },
  emptyStringAsUndefined: true,
});
