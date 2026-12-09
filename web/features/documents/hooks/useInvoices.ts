"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { extractionService, type CorrectionPayload, type InvoiceFilters } from "@/services/extraction.service";
import type { InvoiceDetail } from "@/types/api";

export function useInvoices(filters: InvoiceFilters, enabled = true) {
  return useQuery({
    queryKey: ["invoices", "list", filters],
    queryFn: () => extractionService.list(filters),
    placeholderData: keepPreviousData,
    enabled,
  });
}

export function useInvoice(id: number | undefined) {
  return useQuery({
    queryKey: ["invoices", "detail", id],
    queryFn: () => extractionService.get(id!),
    enabled: id !== undefined,
  });
}

function useInvoiceMutation<V>(fn: (vars: V) => Promise<InvoiceDetail>, success: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (invoice) => {
      toast.success(success);
      qc.setQueryData(["invoices", "detail", invoice.id], invoice);
      qc.invalidateQueries({ queryKey: ["invoices", "list"] });
      qc.invalidateQueries({ queryKey: ["documents"] });
      qc.invalidateQueries({ queryKey: ["issues"] });
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useCorrectInvoice() {
  return useInvoiceMutation(
    ({ id, payload }: { id: number; payload: CorrectionPayload }) => extractionService.correct(id, payload),
    "Corrections saved and re-validated",
  );
}

export function useReviewDecision() {
  return useInvoiceMutation(
    ({ id, approve, note }: { id: number; approve: boolean; note?: string }) =>
      approve ? extractionService.approve(id, note) : extractionService.reject(id, note),
    "Review decision saved",
  );
}
