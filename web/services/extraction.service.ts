import { api } from "@/lib/api-client";
import type { HeaderField, InvoiceDetail, InvoiceSummary, Paginated, ReviewStatus } from "@/types/api";

export interface InvoiceFilters {
  document?: string;
  review_status?: ReviewStatus[];
  supplier?: string;
  number?: string;
  has_issues?: boolean;
  page?: number;
  ordering?: string;
}

export interface LineItemInput {
  description: string | null;
  quantity: string | null;
  unit_price: string | null;
  amount: string | null;
}

export interface CorrectionPayload {
  fields?: Partial<Record<HeaderField, string | null>>;
  line_items?: LineItemInput[];
  reason?: string;
}

export const extractionService = {
  list: (filters: InvoiceFilters = {}) =>
    api<Paginated<InvoiceSummary>>("/invoices", {
      query: { ...filters, has_issues: filters.has_issues === undefined ? undefined : String(filters.has_issues) },
    }),
  get: (id: number) => api<InvoiceDetail>(`/invoices/${id}`),
  correct: (id: number, payload: CorrectionPayload) =>
    api<InvoiceDetail>(`/invoices/${id}`, { method: "PATCH", json: payload }),
  approve: (id: number, note = "") => api<InvoiceDetail>(`/invoices/${id}/approve`, { method: "POST", json: { note } }),
  reject: (id: number, note = "") => api<InvoiceDetail>(`/invoices/${id}/reject`, { method: "POST", json: { note } }),
};
