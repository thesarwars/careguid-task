import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/PageHeader";
import { SearchView } from "@/features/search/components/SearchView";

export const metadata: Metadata = { title: "Search" };

export default function SearchPage() {
  return (
    <>
      <PageHeader title="Search" description="Keyword, semantic and hybrid search across every processed document." />
      <SearchView />
    </>
  );
}
