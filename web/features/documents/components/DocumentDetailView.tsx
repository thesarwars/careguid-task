"use client";

import { useState } from "react";

import { Card } from "@/components/ui/card";
import { EmptyState, ErrorState, Spinner } from "@/components/ui/feedback";
import { cn } from "@/lib/utils";

import { useDocument } from "../hooks/useDocuments";
import { useInvoices } from "../hooks/useInvoices";
import { DocumentHeader } from "./DocumentHeader";
import { EventTimeline } from "./EventTimeline";
import { ExtractionPanel } from "./ExtractionPanel";
import { PageViewer } from "./PageViewer";
import { ReviewBadge } from "./StatusBadge";
import { IssueList } from "@/features/validation/components/IssueList";
import { useIssues } from "@/features/validation/hooks/useIssues";

export function DocumentDetailView({ id }: { id: string }) {
  const { data: doc, isLoading, error } = useDocument(id);
  const finished = !!doc && ["completed", "needs_review", "failed"].includes(doc.status);
  const invoices = useInvoices({ document: id, ordering: "sequence" }, finished);
  const docIssues = useIssues({ document: id, is_resolved: false });
  const [selected, setSelected] = useState<number | undefined>();
  const [focusPage, setFocusPage] = useState<number | undefined>();

  if (error) return <ErrorState error={error} />;
  if (isLoading || !doc) return <Spinner />;

  const list = invoices.data?.results ?? [];
  const current = selected ?? list[0]?.id;
  const documentLevel = (docIssues.data?.results ?? []).filter((i) => !i.invoice);

  return (
    <>
      <DocumentHeader doc={doc} />
      {documentLevel.length > 0 && (
        <Card className="mb-6 px-5 py-4">
          <h2 className="mb-3 text-sm font-semibold text-slate-900">Document-level checks</h2>
          <IssueList issues={documentLevel} compact />
        </Card>
      )}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <div className="space-y-4">
          {list.length > 1 && (
            <div className="flex flex-wrap gap-2" role="tablist" aria-label="Invoices in this document">
              {list.map((inv) => (
                <button
                  key={inv.id}
                  role="tab"
                  aria-selected={inv.id === current}
                  onClick={() => {
                    setSelected(inv.id);
                    if (inv.page_start) setFocusPage(inv.page_start);
                  }}
                  className={cn(
                    "flex items-center gap-2 rounded-md border px-3 py-1.5 text-xs",
                    inv.id === current ? "border-slate-900 bg-white font-medium" : "border-slate-200 bg-white text-slate-600 hover:border-slate-300",
                  )}
                >
                  {inv.invoice_number ?? `#${inv.sequence}`}
                  <ReviewBadge status={inv.review_status} />
                </button>
              ))}
            </div>
          )}
          {current ? (
            <ExtractionPanel invoiceId={current} onFocusPage={setFocusPage} />
          ) : (
            <Card>
              {finished ? (
                <EmptyState title="No invoices extracted" description="Check the document-level issues and the processing history." />
              ) : (
                <Spinner label="Extracting…" />
              )}
            </Card>
          )}
        </div>
        <div className="xl:sticky xl:top-6 xl:h-[calc(100vh-8rem)]">
          <PageViewer documentId={id} totalPages={doc.page_count} focusPage={focusPage} />
        </div>
      </div>
      <div className="mt-6">
        <EventTimeline events={doc.events} />
      </div>
    </>
  );
}
