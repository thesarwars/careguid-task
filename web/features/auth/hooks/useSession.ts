"use client";

import { useQuery } from "@tanstack/react-query";

import { authService } from "@/services/auth.service";

export function useSession() {
  return useQuery({ queryKey: ["session"], queryFn: authService.me, staleTime: 5 * 60_000 });
}
