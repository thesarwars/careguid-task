"use client";

import { Check, Pencil, X } from "lucide-react";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { ErrorState, Spinner } from "@/components/ui/feedback";
import { Table, Td, Th } from "@/components/ui/table";
import { IssueList } from "@/features/validation/components/IssueList";
import { cn, formatDate, formatMoney, percent } from "@/lib/utils";
import { HEADER_FIELDS, type HeaderField, type InvoiceDetail } from "@/types/api";

import { useInvoice, useReviewDecision } from "../hooks/useInvoices";
import { confidenceTone, FIELD_LABEL, METHOD_LABEL } from "../utils/status";
import { CorrectionForm } from "./CorrectionForm";
import { ReviewBadge } from "./StatusBadge";

function displayValue(invoice: InvoiceDetail, field: HeaderField) {
  const value = invoice[field];
  if (value === null || value === "") return <span className="italic text-slate-400">not found</span>;
  if (field === "invoice_date") return formatDate(value as string);
  if (["subtotal", "tax", "total"].includes(field)) return formatMoney(value as string, invoice.currency);
  return String(value);
}

export function ExtractionPanel({ invoiceId, onFocusPage }: { invoiceId: number; onFocusPage?: (page: number) => void }) {
  const { data: invoice, isLoading, error } = useInvoice(invoiceId);
  const [editing, setEditing] = useState(false);
  const decide = useReviewDecision();

  if (error) return <ErrorState error={error} />;
  if (isLoading || !invoice) return <Spinner />;

  const issueFields = new Set(invoice.validation_issues.filter((i) => !i.is_resolved).map((i) => i.field));
  const corrected = new Set(invoice.corrections.map((c) => c.field));

  return (
    <Card>
      <CardHeader
        title={
          <span className="flex flex-wrap items-center gap-2">
            Invoice {invoice.invoice_number ?? `#${invoice.sequence}`}
            <ReviewBadge status={invoice.review_status} />
            {invoice.is_corrected && <Badge tone="violet">Corrected</Badge>}
          </span>
        }
        description={
          <>
            {METHOD_LABEL[invoice.method] ?? invoice.method}
            {invoice.model_name && ` (${invoice.model_name})`} · confidence {percent(invoice.overall_confidence)}
            {invoice.page_start && (
              <>
                {" · "}
                <button className="underline underline-offset-2 hover:text-slate-900" onClick={() => onFocusPage?.(invoice.page_start!)}>
                  {invoice.page_start === invoice.page_end ? `page ${invoice.page_start}` : `pages ${invoice.page_start}–${invoice.page_end}`}
                </button>
              </>
            )}
          </>
        }
        actions={
          !editing && (
            <>
              <Button variant="secondary" size="sm" onClick={() => setEditing(true)}>
                <Pencil className="size-3.5" aria-hidden /> Correct
              </Button>
              {invoice.review_status !== "approved" && (
                <Button variant="success" size="sm" loading={decide.isPending && decide.variables?.approve} onClick={() => decide.mutate({ id: invoice.id, approve: true })}>
                  <Check className="size-3.5" aria-hidden /> Approve
                </Button>
              )}
              {invoice.review_status !== "rejected" && (
                <Button variant="ghost" size="sm" loading={decide.isPending && decide.variables?.approve === false} onClick={() => decide.mutate({ id: invoice.id, approve: false })}>
                  <X className="size-3.5" aria-hidden /> Reject
                </Button>
              )}
            </>
          )
        }
      />
      <CardBody className="space-y-6">
        {editing ? (
          <CorrectionForm invoice={invoice} onDone={() => setEditing(false)} />
        ) : (
          <>
            <dl className="grid grid-cols-1 gap-x-6 gap-y-3 sm:grid-cols-2">
              {HEADER_FIELDS.map((field) => {
                const conf = invoice.field_confidence[field];
                return (
                  <div key={field} className={cn("rounded-md px-2 py-1.5", issueFields.has(field) && "bg-amber-50 ring-1 ring-amber-200")}>
                    <dt className="flex items-center justify-between text-xs text-slate-500">
                      {FIELD_LABEL[field]}
                      <span className="flex items-center gap-1">
                        {corrected.has(field) && <Badge tone="violet">edited</Badge>}
                        {conf !== undefined && invoice[field] !== null && <Badge tone={confidenceTone(conf)}>{percent(conf)}</Badge>}
                      </span>
                    </dt>
                    <dd className="mt-0.5 truncate text-sm font-medium text-slate-900">{displayValue(invoice, field)}</dd>
                  </div>
                );
              })}
            </dl>

            {invoice.extraction_notes && (
              <p className="rounded-md bg-slate-50 px-3 py-2 text-xs text-slate-600">
                <span className="font-medium">Notes: </span>
                {invoice.extraction_notes}
              </p>
            )}

            <section>
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Line items ({invoice.line_items.length})</h3>
              {invoice.line_items.length ? (
                <div className="rounded-md border border-slate-200">
                  <Table className="text-xs">
                    <thead>
                      <tr>
                        <Th>#</Th>
                        <Th>Description</Th>
                        <Th className="text-right">Qty</Th>
                        <Th className="text-right">Unit price</Th>
                        <Th className="text-right">Amount</Th>
                      </tr>
                    </thead>
                    <tbody>
                      {invoice.line_items.map((li) => (
                        <tr key={li.id} className={cn(issueFields.has(`line_items[${li.position}]`) && "bg-amber-50")}>
                          <Td className="text-slate-400">{li.position}</Td>
                          <Td>{li.description ?? "—"}</Td>
                          <Td className="text-right tabular-nums">{li.quantity !== null ? Number(li.quantity) : "—"}</Td>
                          <Td className="text-right tabular-nums">{formatMoney(li.unit_price)}</Td>
                          <Td className="text-right tabular-nums">{formatMoney(li.amount)}</Td>
                        </tr>
                      ))}
                    </tbody>
                  </Table>
                </div>
              ) : (
                <p className="text-xs text-slate-400">No line items extracted.</p>
              )}
            </section>
          </>
        )}

        <section>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Validation</h3>
          <IssueList issues={invoice.validation_issues} compact />
        </section>

        {invoice.corrections.length > 0 && (
          <section>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Correction history</h3>
            <ul className="space-y-1 text-xs text-slate-600">
              {invoice.corrections.map((c) => (
                <li key={c.id}>
                  <span className="font-medium">{FIELD_LABEL[c.field] ?? c.field}</span>
                  {c.field !== "line_items" && (
                    <>: <span className="line-through">{String(c.old_value ?? "∅")}</span> → {String(c.new_value ?? "∅")}</>
                  )}{" "}
                  <span className="text-slate-400">
                    by {c.corrected_by ?? "unknown"} · {formatDate(c.created_at, true)}
                    {c.reason && ` · “${c.reason}”`}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        )}
      </CardBody>
    </Card>
  );
}
