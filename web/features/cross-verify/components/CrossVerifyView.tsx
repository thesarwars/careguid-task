"use client";

import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Card, CardHeader } from "@/components/ui/card";
import { cn, formatDate } from "@/lib/utils";

import { useCrossVerifications } from "../hooks/useCrossVerify";
import { CrossVerifyForm } from "./CrossVerifyForm";
import { CrossVerifyResult } from "./CrossVerifyResult";

export function CrossVerifyView() {
  const { data } = useCrossVerifications();
  const [selected, setSelected] = useState<number | undefined>();
  const current = selected ?? data?.results[0]?.id;

  return (
    <div className="space-y-6">
      <CrossVerifyForm onCreated={setSelected} />
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[18rem_1fr]">
        <Card className="self-start">
          <CardHeader title="Previous comparisons" />
          <ul className="max-h-[32rem] divide-y divide-slate-100 overflow-y-auto">
            {data?.results.map((v) => (
              <li key={v.id}>
                <button
                  onClick={() => setSelected(v.id)}
                  className={cn("w-full px-4 py-2.5 text-left text-xs hover:bg-slate-50", v.id === current && "bg-slate-100")}
                >
                  <span className="block truncate font-medium text-slate-800">{v.source_name}</span>
                  <span className="block truncate text-slate-500">vs {v.target_name}</span>
                  <span className="mt-1 flex items-center gap-2">
                    <Badge tone={v.status === "matched" ? "green" : v.status === "mismatched" ? "red" : "slate"}>{v.status}</Badge>
                    <span className="text-slate-400">{formatDate(v.created_at, true)}</span>
                  </span>
                </button>
              </li>
            ))}
            {!data?.results.length && <li className="px-4 py-6 text-center text-xs text-slate-400">No comparisons yet.</li>}
          </ul>
        </Card>
        <div>{current ? <CrossVerifyResult id={current} /> : null}</div>
      </div>
    </div>
  );
}
