"use client";

import { Badge, type BadgeTone } from "@/components/ui/badge";
import { Card, CardHeader } from "@/components/ui/card";
import { ErrorState, Spinner } from "@/components/ui/feedback";
import { Table, Td, Th } from "@/components/ui/table";
import { FIELD_LABEL } from "@/features/documents/utils/status";
import type { MatchOutcome } from "@/types/api";

import { useCrossVerification } from "../hooks/useCrossVerify";

const OUTCOME: Record<MatchOutcome, { label: string; tone: BadgeTone }> = {
  matched: { label: "Matched", tone: "green" },
  mismatched: { label: "Differences", tone: "red" },
  only_in_source: { label: "Only in source", tone: "amber" },
  only_in_target: { label: "Only in target", tone: "amber" },
};
const ORDER: MatchOutcome[] = ["mismatched", "only_in_source", "only_in_target", "matched"];

export function CrossVerifyResult({ id }: { id: number }) {
  const { data, isLoading, error } = useCrossVerification(id);
  if (error) return <ErrorState error={error} />;
  if (isLoading || !data) return <Spinner />;
  if (data.status === "pending" || data.status === "running") return <Card><Spinner label="Comparing invoices…" /></Card>;
  if (data.status === "failed") return <ErrorState error={new Error(data.error_message || "Comparison failed.")} />;

  const items = [...(data.items ?? [])].sort((a, b) => ORDER.indexOf(a.outcome) - ORDER.indexOf(b.outcome));
  return (
    <Card>
      <CardHeader
        title={`${data.source_name} ↔ ${data.target_name}`}
        description={`Tolerance ${data.tolerance} · ${data.summary.source_invoices ?? 0} vs ${data.summary.target_invoices ?? 0} invoices`}
        actions={ORDER.map((o) => (
          <Badge key={o} tone={OUTCOME[o].tone}>{OUTCOME[o].label}: {data.summary[o] ?? 0}</Badge>
        ))}
      />
      <Table>
        <thead>
          <tr><Th>Invoice</Th><Th>Outcome</Th><Th>Field</Th><Th>Source</Th><Th>Target</Th></tr>
        </thead>
        <tbody>
          {items.flatMap((item) => {
            const rows = item.differences.length ? item.differences : [null];
            return rows.map((diff, i) => (
              <tr key={`${item.id}-${i}`} className={item.outcome === "mismatched" ? "bg-red-50/40" : undefined}>
                {i === 0 && (
                  <>
                    <Td rowSpan={rows.length} className="font-medium">{item.invoice_number || "—"}</Td>
                    <Td rowSpan={rows.length}><Badge tone={OUTCOME[item.outcome].tone}>{OUTCOME[item.outcome].label}</Badge></Td>
                  </>
                )}
                <Td className="text-slate-600">{diff ? FIELD_LABEL[diff.field] ?? diff.field.replaceAll("_", " ") : "—"}</Td>
                <Td className="tabular-nums">{diff ? String(diff.source ?? "∅") : ""}</Td>
                <Td className="tabular-nums">{diff ? String(diff.target ?? "∅") : ""}</Td>
              </tr>
            ));
          })}
        </tbody>
      </Table>
    </Card>
  );
}
