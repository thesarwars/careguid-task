"use client";

import { Check } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState, ErrorState, Spinner } from "@/components/ui/feedback";
import { Input } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { Table, Td, Th } from "@/components/ui/table";
import { useInvoices, useReviewDecision } from "@/features/documents/hooks/useInvoices";
import { confidenceTone } from "@/features/documents/utils/status";
import { useDebounce } from "@/hooks/useDebounce";
import { formatDate, formatMoney, percent } from "@/lib/utils";

/** Invoices flagged by validation, worst confidence first, with one-click approval. */
export function ReviewQueue() {
  const [page, setPage] = useState(1);
  const [supplier, setSupplier] = useState("");
  const debounced = useDebounce(supplier);
  const { data, isLoading, error, refetch } = useInvoices({
    review_status: ["needs_review"],
    supplier: debounced,
    ordering: "overall_confidence",
    page,
  });
  const decide = useReviewDecision();

  return (
    <Card>
      <div className="flex items-center gap-3 border-b border-slate-100 px-4 py-3">
        <Input
          placeholder="Filter by supplier"
          value={supplier}
          onChange={(e) => {
            setSupplier(e.target.value);
            setPage(1);
          }}
          className="max-w-xs"
          aria-label="Filter by supplier"
        />
        {data && <span className="text-xs text-slate-500">{data.count} invoice(s) need review</span>}
      </div>
      {error ? (
        <div className="p-4"><ErrorState error={error} onRetry={() => refetch()} /></div>
      ) : isLoading ? (
        <Spinner />
      ) : !data?.results.length ? (
        <EmptyState title="Review queue is empty" description="Every extracted invoice passed validation or has been reviewed." />
      ) : (
        <>
          <Table>
            <thead>
              <tr>
                <Th>Invoice</Th>
                <Th>Supplier</Th>
                <Th>Date</Th>
                <Th className="text-right">Total</Th>
                <Th className="text-right">Confidence</Th>
                <Th className="text-right">Issues</Th>
                <Th />
              </tr>
            </thead>
            <tbody>
              {data.results.map((inv) => (
                <tr key={inv.id} className="hover:bg-slate-50">
                  <Td>
                    <Link href={`/documents/${inv.document}`} className="font-medium text-slate-900 hover:underline">
                      {inv.invoice_number ?? <span className="italic text-slate-400">no number</span>}
                    </Link>
                    <span className="block max-w-56 truncate text-xs text-slate-500">{inv.document_name}</span>
                  </Td>
                  <Td>{inv.supplier_name ?? <span className="italic text-slate-400">missing</span>}</Td>
                  <Td className="whitespace-nowrap">{formatDate(inv.invoice_date)}</Td>
                  <Td className="text-right tabular-nums">{formatMoney(inv.total, inv.currency)}</Td>
                  <Td className="text-right"><Badge tone={confidenceTone(inv.overall_confidence)}>{percent(inv.overall_confidence)}</Badge></Td>
                  <Td className="text-right tabular-nums font-medium text-amber-700">{inv.open_issue_count}</Td>
                  <Td className="text-right">
                    <div className="flex justify-end gap-2">
                      <Link href={`/documents/${inv.document}`}><Button variant="secondary" size="sm">Review</Button></Link>
                      <Button
                        variant="success"
                        size="sm"
                        aria-label={`Approve ${inv.invoice_number ?? "invoice"}`}
                        loading={decide.isPending && decide.variables?.id === inv.id}
                        onClick={() => decide.mutate({ id: inv.id, approve: true })}
                      >
                        <Check className="size-3.5" />
                      </Button>
                    </div>
                  </Td>
                </tr>
              ))}
            </tbody>
          </Table>
          <Pagination page={page} count={data.count} onChange={setPage} />
        </>
      )}
    </Card>
  );
}
