"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { validationService } from "@/services/validation.service";
import type { Severity } from "@/types/api";

export function useIssues(query: { document?: string; is_resolved?: boolean; severity?: Severity; page?: number }) {
  return useQuery({
    queryKey: ["issues", query],
    queryFn: () => validationService.issues(query),
    placeholderData: keepPreviousData,
  });
}

export function useResolveIssue() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => validationService.resolve(id),
    onSuccess: () => {
      toast.success("Issue resolved");
      qc.invalidateQueries({ queryKey: ["issues"] });
      qc.invalidateQueries({ queryKey: ["invoices"] });
      qc.invalidateQueries({ queryKey: ["documents"] });
    },
    onError: (e: Error) => toast.error(e.message),
  });
}
