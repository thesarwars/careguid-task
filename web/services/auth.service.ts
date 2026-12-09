import { api } from "@/lib/api-client";
import type { User } from "@/types/api";

export const authService = {
  me: () => api<User>("/auth/me"),
};
