import type { BadgeTone } from "@/components/ui/badge";
import type { DocumentStatus, ReviewStatus, Severity } from "@/types/api";

export const DOCUMENT_STATUS: Record<DocumentStatus, { label: string; tone: BadgeTone }> = {
  queued: { label: "Queued", tone: "slate" },
  parsing: { label: "Parsing / OCR", tone: "blue" },
  extracting: { label: "AI extraction", tone: "violet" },
  validating: { label: "Validating", tone: "blue" },
  completed: { label: "Completed", tone: "green" },
  needs_review: { label: "Needs review", tone: "amber" },
  failed: { label: "Failed", tone: "red" },
};

export const REVIEW_STATUS: Record<ReviewStatus, { label: string; tone: BadgeTone }> = {
  pending: { label: "Pending", tone: "slate" },
  auto_approved: { label: "Auto-approved", tone: "green" },
  needs_review: { label: "Needs review", tone: "amber" },
  approved: { label: "Approved", tone: "green" },
  rejected: { label: "Rejected", tone: "red" },
};

export const SEVERITY: Record<Severity, { label: string; tone: BadgeTone }> = {
  error: { label: "Error", tone: "red" },
  warning: { label: "Warning", tone: "amber" },
  info: { label: "Info", tone: "slate" },
};

export const METHOD_LABEL: Record<string, string> = {
  llm: "Claude",
  column_mapping: "Column mapping",
  rules: "Rule-based",
  manual: "Manual",
};

export const FIELD_LABEL: Record<string, string> = {
  invoice_number: "Invoice number",
  invoice_date: "Invoice date",
  supplier_name: "Supplier",
  customer_name: "Customer",
  subtotal: "Subtotal",
  tax: "Tax",
  total: "Total",
  currency: "Currency",
  line_items: "Line items",
};

export function confidenceTone(value: number | null | undefined): BadgeTone {
  if (value === null || value === undefined) return "slate";
  if (value >= 0.85) return "green";
  if (value >= 0.6) return "amber";
  return "red";
}
