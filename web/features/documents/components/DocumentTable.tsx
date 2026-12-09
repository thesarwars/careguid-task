"use client";

import { RotateCcw, Search } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState, ErrorState, Spinner } from "@/components/ui/feedback";
import { Input, Select } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { Progress } from "@/components/ui/progress";
import { Table, Td, Th } from "@/components/ui/table";
import { useDebounce } from "@/hooks/useDebounce";
import { formatBytes, formatDate, formatDuration } from "@/lib/utils";
import type { DocumentStatus, FileType } from "@/types/api";
import { TERMINAL_STATUSES } from "@/types/api";

import { useDocuments, useReprocessFailed } from "../hooks/useDocuments";
import { DOCUMENT_STATUS } from "../utils/status";
import { StatusBadge } from "./StatusBadge";

const FILE_TYPES: Record<FileType, string> = { pdf: "PDF", image: "Image", spreadsheet: "Excel", csv: "CSV" };

export function DocumentTable() {
  const [status, setStatus] = useState<DocumentStatus | "">("");
  const [fileType, setFileType] = useState<FileType | "">("");
  const [name, setName] = useState("");
  const [page, setPage] = useState(1);
  const debouncedName = useDebounce(name);
  const { data, isLoading, error, refetch } = useDocuments({ status, file_type: fileType, name: debouncedName, page });
  const retryFailed = useReprocessFailed();

  return (
    <Card>
      <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 px-4 py-3">
        <div className="relative min-w-52 flex-1">
          <Search className="pointer-events-none absolute left-2.5 top-2.5 size-4 text-slate-400" aria-hidden />
          <Input
            placeholder="Filter by file name"
            value={name}
            onChange={(e) => {
              setName(e.target.value);
              setPage(1);
            }}
            className="pl-8"
            aria-label="Filter by file name"
          />
        </div>
        <Select value={status} onChange={(e) => { setStatus(e.target.value as DocumentStatus | ""); setPage(1); }} className="w-44" aria-label="Status">
          <option value="">All statuses</option>
          {Object.entries(DOCUMENT_STATUS).map(([value, { label }]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </Select>
        <Select value={fileType} onChange={(e) => { setFileType(e.target.value as FileType | ""); setPage(1); }} className="w-36" aria-label="File type">
          <option value="">All types</option>
          {Object.entries(FILE_TYPES).map(([value, label]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </Select>
        <Button variant="secondary" size="md" onClick={() => retryFailed.mutate()} loading={retryFailed.isPending}>
          <RotateCcw className="size-4" aria-hidden /> Retry failed
        </Button>
      </div>

      {error ? (
        <div className="p-4"><ErrorState error={error} onRetry={() => refetch()} /></div>
      ) : isLoading ? (
        <Spinner />
      ) : !data?.results.length ? (
        <EmptyState
          title="No documents yet"
          description="Upload invoices, receipts, scans or spreadsheets to get started."
          action={<Link href="/upload"><Button>Upload documents</Button></Link>}
        />
      ) : (
        <>
          <Table>
            <thead>
              <tr>
                <Th>Document</Th>
                <Th>Status</Th>
                <Th className="text-right">Pages</Th>
                <Th className="text-right">Invoices</Th>
                <Th className="text-right">Open issues</Th>
                <Th className="text-right">Time</Th>
                <Th>Uploaded</Th>
              </tr>
            </thead>
            <tbody>
              {data.results.map((doc) => (
                <tr key={doc.id} className="hover:bg-slate-50">
                  <Td className="max-w-80">
                    <Link href={`/documents/${doc.id}`} className="block truncate font-medium text-slate-900 hover:underline">
                      {doc.original_name}
                    </Link>
                    <span className="text-xs text-slate-500">
                      {FILE_TYPES[doc.file_type]} · {formatBytes(doc.size_bytes)}
                      {doc.duplicate_of && <Badge tone="amber" className="ml-2">Duplicate file</Badge>}
                    </span>
                  </Td>
                  <Td className="w-48">
                    <StatusBadge status={doc.status} />
                    {!TERMINAL_STATUSES.includes(doc.status) && <Progress value={doc.progress} className="mt-1.5" />}
                    {doc.status === "failed" && <p className="mt-1 max-w-56 truncate text-xs text-red-600" title={doc.error_message}>{doc.error_message}</p>}
                  </Td>
                  <Td className="text-right tabular-nums">
                    {doc.page_count || "—"}
                    {doc.ocr_page_count > 0 && <span className="block text-xs text-slate-400">{doc.ocr_page_count} OCR</span>}
                  </Td>
                  <Td className="text-right tabular-nums">{doc.invoice_count}</Td>
                  <Td className="text-right tabular-nums">
                    {doc.open_issue_count ? <span className="font-medium text-amber-700">{doc.open_issue_count}</span> : "0"}
                  </Td>
                  <Td className="text-right tabular-nums text-slate-500">{formatDuration(doc.processing_ms)}</Td>
                  <Td className="whitespace-nowrap text-slate-500">{formatDate(doc.created_at, true)}</Td>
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
