"use client";

import { ArrowLeftRight } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { useDocuments } from "@/features/documents/hooks/useDocuments";

import { useCreateCrossVerification } from "../hooks/useCrossVerify";

export function CrossVerifyForm({ onCreated }: { onCreated: (id: number) => void }) {
  const completed = useDocuments({ status: "completed" });
  const review = useDocuments({ status: "needs_review" });
  const docs = [...(completed.data?.results ?? []), ...(review.data?.results ?? [])].sort((a, b) =>
    a.original_name.localeCompare(b.original_name),
  );
  const [source, setSource] = useState("");
  const [target, setTarget] = useState("");
  const [tolerance, setTolerance] = useState("0.01");
  const create = useCreateCrossVerification();

  return (
    <Card>
      <CardHeader title="New comparison" description="Match invoices by number across two documents (PDF↔PDF or PDF↔Excel/CSV) and list every field that differs." />
      <CardBody>
        <form
          className="grid grid-cols-1 items-end gap-4 md:grid-cols-[1fr_auto_1fr_8rem_auto]"
          onSubmit={(e) => {
            e.preventDefault();
            create.mutate({ source_document: source, target_document: target, tolerance }, { onSuccess: (v) => onCreated(v.id) });
          }}
        >
          <div className="space-y-1">
            <Label htmlFor="source">Source document</Label>
            <Select id="source" value={source} onChange={(e) => setSource(e.target.value)} required>
              <option value="">Select…</option>
              {docs.map((d) => <option key={d.id} value={d.id}>{d.original_name} ({d.invoice_count})</option>)}
            </Select>
          </div>
          <Button type="button" variant="ghost" aria-label="Swap documents" onClick={() => { setSource(target); setTarget(source); }}>
            <ArrowLeftRight className="size-4" />
          </Button>
          <div className="space-y-1">
            <Label htmlFor="target">Compare against</Label>
            <Select id="target" value={target} onChange={(e) => setTarget(e.target.value)} required>
              <option value="">Select…</option>
              {docs.filter((d) => d.id !== source).map((d) => <option key={d.id} value={d.id}>{d.original_name} ({d.invoice_count})</option>)}
            </Select>
          </div>
          <div className="space-y-1">
            <Label htmlFor="tolerance">Amount tolerance</Label>
            <Input id="tolerance" inputMode="decimal" value={tolerance} onChange={(e) => setTolerance(e.target.value)} />
          </div>
          <Button type="submit" loading={create.isPending} disabled={!source || !target}>Compare</Button>
        </form>
      </CardBody>
    </Card>
  );
}
