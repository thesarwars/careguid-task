"use client";

import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input, Label, Textarea } from "@/components/ui/input";
import { HEADER_FIELDS, type HeaderField, type InvoiceDetail } from "@/types/api";

import { useCorrectInvoice } from "../hooks/useInvoices";
import { correctionSchema, type CorrectionFormValues } from "../schemas/correction.schema";
import { FIELD_LABEL } from "../utils/status";

const str = (v: unknown) => (v === null || v === undefined ? "" : String(v));

function initialValues(invoice: InvoiceDetail): CorrectionFormValues {
  return {
    invoice_number: str(invoice.invoice_number),
    invoice_date: str(invoice.invoice_date),
    supplier_name: str(invoice.supplier_name),
    customer_name: str(invoice.customer_name),
    subtotal: str(invoice.subtotal),
    tax: str(invoice.tax),
    total: str(invoice.total),
    currency: str(invoice.currency),
    line_items: invoice.line_items.map((li) => ({
      description: str(li.description),
      quantity: str(li.quantity),
      unit_price: str(li.unit_price),
      amount: str(li.amount),
    })),
    reason: "",
  };
}

export function CorrectionForm({ invoice, onDone }: { invoice: InvoiceDetail; onDone: () => void }) {
  const [values, setValues] = useState<CorrectionFormValues>(() => initialValues(invoice));
  const [errors, setErrors] = useState<Record<string, string>>({});
  const correct = useCorrectInvoice();
  const initial = initialValues(invoice);

  const set = (field: HeaderField, value: string) => setValues((v) => ({ ...v, [field]: value }));
  const setItem = (index: number, key: keyof CorrectionFormValues["line_items"][number], value: string) =>
    setValues((v) => ({ ...v, line_items: v.line_items.map((li, i) => (i === index ? { ...li, [key]: value } : li)) }));

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const parsed = correctionSchema.safeParse(values);
    if (!parsed.success) {
      setErrors(Object.fromEntries(parsed.error.issues.map((i) => [i.path.join("."), i.message])));
      return;
    }
    setErrors({});
    // Send only what changed so the audit trail stays meaningful.
    const fields: Partial<Record<HeaderField, string | null>> = {};
    for (const f of HEADER_FIELDS) {
      if ((values[f] ?? "").trim() !== (initial[f] ?? "").trim()) fields[f] = parsed.data[f];
    }
    const itemsChanged = JSON.stringify(values.line_items) !== JSON.stringify(initial.line_items);
    if (!Object.keys(fields).length && !itemsChanged) {
      onDone();
      return;
    }
    correct.mutate(
      {
        id: invoice.id,
        payload: {
          fields: Object.keys(fields).length ? fields : undefined,
          line_items: itemsChanged ? parsed.data.line_items : undefined,
          reason: parsed.data.reason,
        },
      },
      { onSuccess: onDone },
    );
  }

  return (
    <form onSubmit={submit} className="space-y-5" noValidate>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {HEADER_FIELDS.map((field) => (
          <div key={field} className="space-y-1">
            <Label htmlFor={`f-${field}`}>{FIELD_LABEL[field]}</Label>
            <Input
              id={`f-${field}`}
              value={values[field] ?? ""}
              onChange={(e) => set(field, e.target.value)}
              placeholder={field === "invoice_date" ? "YYYY-MM-DD" : field === "currency" ? "USD" : ""}
              inputMode={["subtotal", "tax", "total"].includes(field) ? "decimal" : undefined}
              aria-invalid={!!errors[field]}
            />
            {errors[field] && <p className="text-xs text-red-600">{errors[field]}</p>}
          </div>
        ))}
      </div>

      <div>
        <div className="mb-2 flex items-center justify-between">
          <Label>Line items</Label>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => setValues((v) => ({ ...v, line_items: [...v.line_items, { description: "", quantity: "", unit_price: "", amount: "" }] }))}
          >
            <Plus className="size-3.5" aria-hidden /> Add line
          </Button>
        </div>
        <div className="space-y-2">
          {values.line_items.map((li, i) => (
            <div key={i} className="grid grid-cols-[1fr_5rem_6rem_6rem_2rem] gap-2">
              <Input aria-label={`Line ${i + 1} description`} value={li.description ?? ""} onChange={(e) => setItem(i, "description", e.target.value)} placeholder="Description" />
              <Input aria-label={`Line ${i + 1} quantity`} value={li.quantity ?? ""} onChange={(e) => setItem(i, "quantity", e.target.value)} placeholder="Qty" aria-invalid={!!errors[`line_items.${i}.quantity`]} />
              <Input aria-label={`Line ${i + 1} unit price`} value={li.unit_price ?? ""} onChange={(e) => setItem(i, "unit_price", e.target.value)} placeholder="Unit price" aria-invalid={!!errors[`line_items.${i}.unit_price`]} />
              <Input aria-label={`Line ${i + 1} amount`} value={li.amount ?? ""} onChange={(e) => setItem(i, "amount", e.target.value)} placeholder="Amount" aria-invalid={!!errors[`line_items.${i}.amount`]} />
              <Button type="button" variant="ghost" size="sm" aria-label={`Remove line ${i + 1}`} onClick={() => setValues((v) => ({ ...v, line_items: v.line_items.filter((_, j) => j !== i) }))}>
                <Trash2 className="size-3.5" />
              </Button>
            </div>
          ))}
          {!values.line_items.length && <p className="text-xs text-slate-400">No line items.</p>}
        </div>
      </div>

      <div className="space-y-1">
        <Label htmlFor="reason">Reason (kept in the audit trail)</Label>
        <Textarea id="reason" rows={2} value={values.reason} onChange={(e) => setValues((v) => ({ ...v, reason: e.target.value }))} placeholder="e.g. OCR misread 8 as 3" />
      </div>

      <div className="flex justify-end gap-2">
        <Button type="button" variant="secondary" onClick={onDone}>Cancel</Button>
        <Button type="submit" loading={correct.isPending}>Save & re-validate</Button>
      </div>
    </form>
  );
}
