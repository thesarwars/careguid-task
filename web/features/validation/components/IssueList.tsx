"use client";

import { CheckCircle2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { SeverityBadge } from "@/features/documents/components/StatusBadge";
import { FIELD_LABEL } from "@/features/documents/utils/status";
import { cn } from "@/lib/utils";
import type { ValidationIssue } from "@/types/api";

import { useResolveIssue } from "../hooks/useIssues";

const ORDER = { error: 0, warning: 1, info: 2 } as const;

export function IssueList({ issues, compact = false }: { issues: ValidationIssue[]; compact?: boolean }) {
  const resolve = useResolveIssue();
  const open = issues.filter((i) => !i.is_resolved).sort((a, b) => ORDER[a.severity] - ORDER[b.severity]);
  const resolved = issues.filter((i) => i.is_resolved);

  if (!issues.length) {
    return (
      <p className="flex items-center gap-2 text-sm text-emerald-700">
        <CheckCircle2 className="size-4" aria-hidden /> All validation checks passed.
      </p>
    );
  }
  return (
    <ul className="space-y-2">
      {[...open, ...resolved].map((issue) => (
        <li
          key={issue.id}
          className={cn(
            "flex items-start gap-3 rounded-md border px-3 py-2 text-sm",
            issue.is_resolved ? "border-slate-100 bg-slate-50 text-slate-400 line-through" : "border-slate-200 bg-white",
          )}
        >
          <SeverityBadge severity={issue.severity} />
          <div className="min-w-0 flex-1">
            <p className={issue.is_resolved ? "" : "text-slate-800"}>{issue.message}</p>
            {!compact && (
              <p className="text-xs text-slate-400">
                {issue.rule.replaceAll("_", " ")}
                {issue.field && ` · ${FIELD_LABEL[issue.field] ?? issue.field}`}
                {issue.document_name && ` · ${issue.document_name}`}
              </p>
            )}
          </div>
          {!issue.is_resolved && issue.severity !== "info" && (
            <Button variant="ghost" size="sm" onClick={() => resolve.mutate(issue.id)} loading={resolve.isPending && resolve.variables === issue.id}>
              Resolve
            </Button>
          )}
        </li>
      ))}
    </ul>
  );
}
