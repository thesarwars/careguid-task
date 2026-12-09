"use client";

import { Search, SlidersHorizontal } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { EmptyState, ErrorState, Spinner } from "@/components/ui/feedback";
import { Input, Label, Select } from "@/components/ui/input";
import { Table, Td, Th } from "@/components/ui/table";
import { ReviewBadge } from "@/features/documents/components/StatusBadge";
import { REVIEW_STATUS } from "@/features/documents/utils/status";
import { useDebounce } from "@/hooks/useDebounce";
import { cn, formatDate, formatMoney } from "@/lib/utils";
import type { SearchParams } from "@/services/search.service";
import type { SearchMode } from "@/types/api";

import { useSearch } from "../hooks/useSearch";

const MODES: { value: SearchMode; label: string; hint: string }[] = [
  { value: "hybrid", label: "Hybrid", hint: "Keyword + meaning, fused" },
  { value: "keyword", label: "Keyword", hint: "Exact words, numbers, names" },
  { value: "semantic", label: "Semantic", hint: "Meaning, e.g. “cloud hosting bills”" },
];

type Filters = Omit<SearchParams, "q" | "mode">;

/** Snippets come from Postgres ts_headline; keep only the <mark> tags it adds. */
function Snippet({ html }: { html: string }) {
  const parts = html.split(/(<mark>.*?<\/mark>)/g);
  return (
    <span>
      {parts.map((part, i) =>
        part.startsWith("<mark>") ? <mark key={i}>{part.slice(6, -7)}</mark> : <span key={i}>{part.replace(/<[^>]+>/g, "")}</span>,
      )}
    </span>
  );
}

export function SearchView() {
  const [q, setQ] = useState("");
  const [mode, setMode] = useState<SearchMode>("hybrid");
  const [filters, setFilters] = useState<Filters>({});
  const [showFilters, setShowFilters] = useState(false);
  const debouncedQ = useDebounce(q, 350);
  const { data, isFetching, error } = useSearch({ q: debouncedQ, mode, ...filters });
  const setFilter = (key: keyof Filters, value: string) => setFilters((f) => ({ ...f, [key]: value || undefined }));

  return (
    <div className="space-y-6">
      <Card className="space-y-4 p-4">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-3 size-5 text-slate-400" aria-hidden />
          <Input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search invoices: number, supplier, item, or describe what you're looking for…"
            className="h-11 pl-10 text-base"
            aria-label="Search query"
            autoFocus
          />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="inline-flex rounded-md border border-slate-200 p-0.5" role="radiogroup" aria-label="Search mode">
            {MODES.map((m) => (
              <button
                key={m.value}
                role="radio"
                aria-checked={mode === m.value}
                title={m.hint}
                onClick={() => setMode(m.value)}
                className={cn("rounded px-3 py-1 text-xs", mode === m.value ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-50")}
              >
                {m.label}
              </button>
            ))}
          </div>
          <Button variant="ghost" size="sm" onClick={() => setShowFilters((s) => !s)} aria-expanded={showFilters}>
            <SlidersHorizontal className="size-3.5" aria-hidden /> Filters
          </Button>
        </div>
        {showFilters && (
          <div className="grid grid-cols-2 gap-3 border-t border-slate-100 pt-4 md:grid-cols-4">
            <div className="space-y-1"><Label>Supplier</Label><Input value={filters.supplier ?? ""} onChange={(e) => setFilter("supplier", e.target.value)} /></div>
            <div className="space-y-1"><Label>Currency</Label><Input value={filters.currency ?? ""} maxLength={3} onChange={(e) => setFilter("currency", e.target.value)} placeholder="USD" /></div>
            <div className="space-y-1"><Label>From date</Label><Input type="date" value={filters.date_from ?? ""} onChange={(e) => setFilter("date_from", e.target.value)} /></div>
            <div className="space-y-1"><Label>To date</Label><Input type="date" value={filters.date_to ?? ""} onChange={(e) => setFilter("date_to", e.target.value)} /></div>
            <div className="space-y-1"><Label>Min total</Label><Input inputMode="decimal" value={filters.total_min ?? ""} onChange={(e) => setFilter("total_min", e.target.value)} /></div>
            <div className="space-y-1"><Label>Max total</Label><Input inputMode="decimal" value={filters.total_max ?? ""} onChange={(e) => setFilter("total_max", e.target.value)} /></div>
            <div className="space-y-1">
              <Label>Review status</Label>
              <Select value={filters.review_status ?? ""} onChange={(e) => setFilter("review_status", e.target.value)}>
                <option value="">Any</option>
                {Object.entries(REVIEW_STATUS).map(([v, { label }]) => <option key={v} value={v}>{label}</option>)}
              </Select>
            </div>
            <div className="space-y-1">
              <Label>File type</Label>
              <Select value={filters.file_type ?? ""} onChange={(e) => setFilter("file_type", e.target.value)}>
                <option value="">Any</option>
                <option value="pdf">PDF</option>
                <option value="image">Image</option>
                <option value="spreadsheet">Excel</option>
                <option value="csv">CSV</option>
              </Select>
            </div>
          </div>
        )}
      </Card>

      {error && <ErrorState error={error} />}
      {data?.notice && <p className="rounded-md bg-amber-50 px-3 py-2 text-xs text-amber-800">{data.notice}</p>}

      {debouncedQ.trim().length < 2 ? (
        <Card><EmptyState title="Search processed documents" description="Type at least two characters. Hybrid mode combines exact keyword matches with semantic similarity." /></Card>
      ) : !data && isFetching ? (
        <Spinner label="Searching" />
      ) : data ? (
        <>
          <Card>
            <CardHeader
              title={`Invoices (${data.invoices.length})`}
              description={`Mode: ${data.mode}${isFetching ? " · updating…" : ""}`}
            />
            {data.invoices.length ? (
              <Table>
                <thead>
                  <tr><Th>Invoice</Th><Th>Supplier</Th><Th>Customer</Th><Th>Date</Th><Th className="text-right">Total</Th><Th>Status</Th><Th className="text-right">Score</Th></tr>
                </thead>
                <tbody>
                  {data.invoices.map((inv) => (
                    <tr key={inv.id} className="hover:bg-slate-50">
                      <Td>
                        <Link href={`/documents/${inv.document}`} className="font-medium text-slate-900 hover:underline">{inv.invoice_number ?? "—"}</Link>
                        <span className="block max-w-52 truncate text-xs text-slate-500">{inv.document_name}</span>
                      </Td>
                      <Td>{inv.supplier_name ?? "—"}</Td>
                      <Td>{inv.customer_name ?? "—"}</Td>
                      <Td className="whitespace-nowrap">{formatDate(inv.invoice_date)}</Td>
                      <Td className="text-right tabular-nums">{formatMoney(inv.total, inv.currency)}</Td>
                      <Td><ReviewBadge status={inv.review_status} /></Td>
                      <Td className="text-right"><Badge>{inv.score.toFixed(3)}</Badge></Td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            ) : (
              <EmptyState title="No matching invoices" />
            )}
          </Card>
          {data.pages.length > 0 && (
            <Card>
              <CardHeader title={`Matching pages (${data.pages.length})`} description="Full-text matches in the extracted document text." />
              <ul className="divide-y divide-slate-100">
                {data.pages.map((p) => (
                  <li key={`${p.document}-${p.page_number}`} className="px-5 py-3 text-sm">
                    <Link href={`/documents/${p.document}`} className="font-medium text-slate-900 hover:underline">{p.document_name}</Link>
                    <span className="text-xs text-slate-500"> · {p.sheet_name && p.sheet_name !== "csv" ? `sheet ${p.sheet_name}` : `page ${p.page_number}`}</span>
                    <p className="mt-1 text-xs leading-relaxed text-slate-600"><Snippet html={p.snippet} /></p>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </>
      ) : null}
    </div>
  );
}
