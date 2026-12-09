import { api } from "@/lib/api-client";
import type {
  DocumentDetail,
  DocumentPage,
  DocumentStatus,
  DocumentStatusInfo,
  DocumentSummary,
  FileType,
  Paginated,
} from "@/types/api";

export interface DocumentFilters {
  status?: DocumentStatus | "";
  file_type?: FileType | "";
  name?: string;
  page?: number;
  ordering?: string;
}

export const documentService = {
  list: (filters: DocumentFilters = {}) =>
    api<Paginated<DocumentSummary>>("/documents", { query: { ...filters } }),
  get: (id: string) => api<DocumentDetail>(`/documents/${id}`),
  statuses: (ids: string[]) =>
    api<DocumentStatusInfo[]>("/documents/status", { query: { ids: ids.join(",") } }),
  pages: (id: string, page = 1) => api<Paginated<DocumentPage>>(`/documents/${id}/pages`, { query: { page } }),
  reprocess: (id: string) => api<DocumentStatusInfo>(`/documents/${id}/reprocess`, { method: "POST" }),
  reprocessFailed: () => api<{ queued: number; ids: string[] }>("/documents/reprocess-failed", { method: "POST" }),
  remove: (id: string) => api<void>(`/documents/${id}`, { method: "DELETE" }),
  downloadUrl: (id: string) => `/api/backend/documents/${id}/download`,
};
