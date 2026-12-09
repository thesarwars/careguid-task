"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { documentService, type DocumentFilters } from "@/services/document.service";
import { TERMINAL_STATUSES } from "@/types/api";

const POLL_MS = 2000;

export function useDocuments(filters: DocumentFilters) {
  return useQuery({
    queryKey: ["documents", "list", filters],
    queryFn: () => documentService.list(filters),
    placeholderData: keepPreviousData,
    refetchInterval: (query) =>
      query.state.data?.results.some((d) => !TERMINAL_STATUSES.includes(d.status)) ? POLL_MS : false,
  });
}

export function useDocument(id: string) {
  return useQuery({
    queryKey: ["documents", "detail", id],
    queryFn: () => documentService.get(id),
    refetchInterval: (query) => (query.state.data && !TERMINAL_STATUSES.includes(query.state.data.status) ? POLL_MS : false),
  });
}

export function useDocumentPages(id: string, page: number, enabled = true) {
  return useQuery({
    queryKey: ["documents", "pages", id, page],
    queryFn: () => documentService.pages(id, page),
    placeholderData: keepPreviousData,
    enabled,
  });
}

export function useReprocess() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => documentService.reprocess(id),
    onSuccess: () => {
      toast.success("Reprocessing started");
      qc.invalidateQueries({ queryKey: ["documents"] });
      qc.invalidateQueries({ queryKey: ["invoices"] });
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useReprocessFailed() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: documentService.reprocessFailed,
    onSuccess: (res) => {
      toast.success(res.queued ? `Requeued ${res.queued} failed document(s)` : "No failed documents to retry");
      qc.invalidateQueries({ queryKey: ["documents"] });
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useDeleteDocument() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => documentService.remove(id),
    onSuccess: () => {
      toast.success("Document deleted");
      qc.invalidateQueries({ queryKey: ["documents"] });
      qc.invalidateQueries({ queryKey: ["invoices"] });
    },
    onError: (e: Error) => toast.error(e.message),
  });
}
