"use client";

import { Download, RotateCcw, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";

import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { formatBytes, formatDate, formatDuration } from "@/lib/utils";
import { documentService } from "@/services/document.service";
import { TERMINAL_STATUSES, type DocumentDetail } from "@/types/api";

import { useDeleteDocument, useReprocess } from "../hooks/useDocuments";
import { StatusBadge } from "./StatusBadge";

function Stat({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd className="mt-0.5 text-sm font-medium text-slate-900">{value}</dd>
    </div>
  );
}

export function DocumentHeader({ doc }: { doc: DocumentDetail }) {
  const reprocess = useReprocess();
  const remove = useDeleteDocument();
  const router = useRouter();
  const running = !TERMINAL_STATUSES.includes(doc.status);

  return (
    <>
      <PageHeader
        title={doc.original_name}
        description={`Uploaded ${formatDate(doc.created_at, true)} · ${formatBytes(doc.size_bytes)}`}
        actions={
          <>
            <a href={documentService.downloadUrl(doc.id)}>
              <Button variant="secondary"><Download className="size-4" aria-hidden /> Original</Button>
            </a>
            <Button variant="secondary" onClick={() => reprocess.mutate(doc.id)} loading={reprocess.isPending} disabled={running}>
              <RotateCcw className="size-4" aria-hidden /> Reprocess
            </Button>
            <Button
              variant="ghost"
              aria-label="Delete document"
              onClick={() => {
                if (confirm(`Delete "${doc.original_name}" and all extracted data?`)) {
                  remove.mutate(doc.id, { onSuccess: () => router.push("/documents") });
                }
              }}
            >
              <Trash2 className="size-4" />
            </Button>
          </>
        }
      />
      <Card className="mb-6 px-5 py-4">
        <dl className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
          <Stat label="Status" value={<StatusBadge status={doc.status} />} />
          <Stat label="Pages / sheets" value={doc.page_count || "—"} />
          <Stat label="OCR pages" value={doc.ocr_page_count} />
          <Stat label="Invoices" value={doc.invoice_count} />
          <Stat label="Open issues" value={doc.open_issue_count} />
          <Stat label="Processing time" value={formatDuration(doc.processing_ms)} />
        </dl>
        {running && <Progress value={doc.progress} className="mt-4" />}
        {doc.status === "failed" && <p className="mt-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{doc.error_message}</p>}
      </Card>
    </>
  );
}
