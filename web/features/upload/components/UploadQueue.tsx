"use client";

import { CheckCircle2, FileText, XCircle } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { StatusBadge } from "@/features/documents/components/StatusBadge";
import { formatBytes } from "@/lib/utils";

import type { UploadItem } from "../types/upload.types";

function ItemStatus({ item }: { item: UploadItem }) {
  switch (item.phase) {
    case "waiting":
      return <span className="text-xs text-slate-500">Waiting…</span>;
    case "uploading":
      return <span className="text-xs text-slate-500">Uploading {item.uploadProgress}%</span>;
    case "rejected":
    case "error":
      return (
        <span className="flex items-center gap-1 text-xs text-red-600">
          <XCircle className="size-3.5" aria-hidden /> {item.phase === "rejected" ? "Rejected" : "Error"}
        </span>
      );
    default:
      return item.status ? <StatusBadge status={item.status} /> : null;
  }
}

export function UploadQueue({ items, onClear }: { items: UploadItem[]; onClear: () => void }) {
  if (!items.length) return null;
  const finished = items.filter((i) => ["done", "rejected", "error"].includes(i.phase)).length;
  return (
    <Card>
      <CardHeader
        title="Uploads"
        description={`${finished} of ${items.length} finished`}
        actions={
          <Button variant="ghost" size="sm" onClick={onClear} disabled={!finished}>
            Clear finished
          </Button>
        }
      />
      <ul className="divide-y divide-slate-100">
        {items.map((item) => {
          const progress = item.phase === "uploading" || item.phase === "waiting" ? item.uploadProgress / 2 : 50 + (item.processingProgress ?? 0) / 2;
          return (
            <li key={item.key} className="flex items-center gap-4 px-5 py-3">
              {item.phase === "done" && item.status !== "failed" ? (
                <CheckCircle2 className="size-5 shrink-0 text-emerald-500" aria-hidden />
              ) : (
                <FileText className="size-5 shrink-0 text-slate-400" aria-hidden />
              )}
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-3">
                  <p className="truncate text-sm font-medium text-slate-800">
                    {item.documentId ? (
                      <Link href={`/documents/${item.documentId}`} className="hover:underline">
                        {item.file.name}
                      </Link>
                    ) : (
                      item.file.name
                    )}
                  </p>
                  <ItemStatus item={item} />
                </div>
                <div className="mt-1.5 flex items-center gap-3">
                  {["rejected", "error"].includes(item.phase) ? (
                    <p className="text-xs text-red-600">{item.message}</p>
                  ) : (
                    <Progress
                      value={item.phase === "done" ? 100 : (item.processingProgress ?? 0) >= 100 ? 100 : progress}
                      tone={item.status === "failed" ? "red" : item.phase === "done" ? "green" : "slate"}
                    />
                  )}
                  <span className="shrink-0 text-xs text-slate-400">{formatBytes(item.file.size)}</span>
                </div>
                {item.status === "failed" && item.message && <p className="mt-1 text-xs text-red-600">{item.message}</p>}
              </div>
            </li>
          );
        })}
      </ul>
    </Card>
  );
}
