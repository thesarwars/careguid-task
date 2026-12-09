import { api } from "@/lib/api-client";
import type { SearchMode, SearchResult } from "@/types/api";

export interface SearchParams {
  q: string;
  mode: SearchMode;
  supplier?: string;
  currency?: string;
  review_status?: string;
  date_from?: string;
  date_to?: string;
  total_min?: string;
  total_max?: string;
  file_type?: string;
}

export const searchService = {
  search: (params: SearchParams) => api<SearchResult>("/search", { query: { ...params } }),
};
