"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";

import { searchService, type SearchParams } from "@/services/search.service";

export function useSearch(params: SearchParams) {
  return useQuery({
    queryKey: ["search", params],
    queryFn: () => searchService.search(params),
    enabled: params.q.trim().length >= 2,
    placeholderData: keepPreviousData,
    staleTime: 30_000,
  });
}
