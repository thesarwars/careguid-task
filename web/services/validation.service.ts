import { api } from "@/lib/api-client";
import type { CrossVerification, Paginated, Severity, ValidationIssue } from "@/types/api";

export const validationService = {
  issues: (query: { document?: string; is_resolved?: boolean; severity?: Severity; page?: number } = {}) =>
    api<Paginated<ValidationIssue>>("/issues", {
      query: { ...query, is_resolved: query.is_resolved === undefined ? undefined : String(query.is_resolved) },
    }),
  resolve: (id: number) => api<ValidationIssue>(`/issues/${id}/resolve`, { method: "POST" }),
  crossVerifications: () => api<Paginated<CrossVerification>>("/cross-verifications"),
  crossVerification: (id: number) => api<CrossVerification>(`/cross-verifications/${id}`),
  createCrossVerification: (payload: { source_document: string; target_document: string; tolerance?: string }) =>
    api<CrossVerification>("/cross-verifications", { method: "POST", json: payload }),
};
