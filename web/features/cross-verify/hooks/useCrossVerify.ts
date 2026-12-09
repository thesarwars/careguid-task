"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { validationService } from "@/services/validation.service";

const RUNNING = ["pending", "running"];

export function useCrossVerifications() {
  return useQuery({
    queryKey: ["cross-verifications"],
    queryFn: validationService.crossVerifications,
    refetchInterval: (q) => (q.state.data?.results.some((v) => RUNNING.includes(v.status)) ? 1500 : false),
  });
}

export function useCrossVerification(id: number | undefined) {
  return useQuery({
    queryKey: ["cross-verifications", id],
    queryFn: () => validationService.crossVerification(id!),
    enabled: id !== undefined,
    refetchInterval: (q) => (q.state.data && RUNNING.includes(q.state.data.status) ? 1500 : false),
  });
}

export function useCreateCrossVerification() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: validationService.createCrossVerification,
    onSuccess: () => {
      toast.success("Cross-verification started");
      qc.invalidateQueries({ queryKey: ["cross-verifications"] });
    },
    onError: (e: Error) => toast.error(e.message),
  });
}
