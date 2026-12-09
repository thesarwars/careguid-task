"use client";

import { ChevronLeft, ChevronRight, ScanText } from "lucide-react";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { ErrorState, Spinner } from "@/components/ui/feedback";
import { Table, Td, Th } from "@/components/ui/table";

import { useDocumentPages } from "../hooks/useDocuments";

const PAGE_SIZE = 20;

/** Shows the extracted source text (or sheet table) page by page so reviewers can compare. */
export function PageViewer({ documentId, totalPages, focusPage }: { documentId: string; totalPages: number; focusPage?: number }) {
  const [index, setIndex] = useState(0); // 0-based page index across the document
  const [lastFocus, setLastFocus] = useState<number | undefined>(undefined);
  if (focusPage && focusPage !== lastFocus) {
    setLastFocus(focusPage);
    setIndex(Math.max(0, focusPage - 1));
  }
  const apiPage = Math.floor(index / PAGE_SIZE) + 1;
  const { data, isLoading, error } = useDocumentPages(documentId, apiPage, totalPages > 0);
  const page = data?.results[index % PAGE_SIZE];

  return (
    <Card className="flex h-full flex-col">
      <CardHeader
        title={
          <span className="flex items-center gap-2">
            <ScanText className="size-4 text-slate-400" aria-hidden />
            Source {page?.sheet_name && page.sheet_name !== "csv" ? `· ${page.sheet_name}` : ""}
          </span>
        }
        description={totalPages ? `Page ${index + 1} of ${totalPages}` : "No pages"}
        actions={
          <>
            {page?.source === "ocr" && (
              <Badge tone={(page.ocr_confidence ?? 0) < 60 ? "red" : "blue"}>OCR {Math.round(page.ocr_confidence ?? 0)}%</Badge>
            )}
            {page?.source === "text_layer" && <Badge>Digital text</Badge>}
            <Button variant="secondary" size="sm" onClick={() => setIndex((i) => i - 1)} disabled={index === 0} aria-label="Previous page">
              <ChevronLeft className="size-4" />
            </Button>
            <Button variant="secondary" size="sm" onClick={() => setIndex((i) => i + 1)} disabled={index + 1 >= totalPages} aria-label="Next page">
              <ChevronRight className="size-4" />
            </Button>
          </>
        }
      />
      <div className="min-h-0 flex-1 overflow-auto">
        {error ? (
          <div className="p-4"><ErrorState error={error} /></div>
        ) : isLoading || !page ? (
          totalPages ? <Spinner /> : <p className="p-5 text-sm text-slate-500">Nothing extracted yet.</p>
        ) : page.table && page.table.columns.length ? (
          <Table className="text-xs">
            <thead>
              <tr>{page.table.columns.map((c) => <Th key={c}>{c}</Th>)}</tr>
            </thead>
            <tbody>
              {page.table.rows.slice(0, 500).map((row, i) => (
                <tr key={i}>{row.map((cell, j) => <Td key={j} className="py-1.5">{cell === null ? "" : String(cell)}</Td>)}</tr>
              ))}
            </tbody>
          </Table>
        ) : (
          <pre className="whitespace-pre-wrap break-words px-5 py-4 font-mono text-xs leading-relaxed text-slate-700">
            {page.text || "(no text on this page)"}
          </pre>
        )}
      </div>
    </Card>
  );
}
