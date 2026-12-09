/** Shapes returned by the Django API (/api/v1). Decimal values arrive as strings. */

export type Paginated<T> = { count: number; next: string | null; previous: string | null; results: T[] };

export type FileType = "pdf" | "image" | "spreadsheet" | "csv";
export type DocumentStatus =
  | "queued"
  | "parsing"
  | "extracting"
  | "validating"
  | "completed"
  | "needs_review"
  | "failed";
export const TERMINAL_STATUSES: DocumentStatus[] = ["completed", "needs_review", "failed"];

export type ReviewStatus = "pending" | "auto_approved" | "needs_review" | "approved" | "rejected";
export type Severity = "error" | "warning" | "info";
export type ExtractionMethod = "llm" | "column_mapping" | "rules" | "manual";

export interface User {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  is_staff: boolean;
}

export interface ProcessingEvent {
  id: number;
  stage: string;
  level: "info" | "warning" | "error";
  message: string;
  details: Record<string, unknown>;
  duration_ms: number | null;
  created_at: string;
}

export interface DocumentSummary {
  id: string;
  batch_id: string;
  original_name: string;
  file_type: FileType;
  mime_type: string;
  size_bytes: number;
  status: DocumentStatus;
  progress: number;
  page_count: number;
  ocr_page_count: number;
  sheet_count: number;
  error_message: string;
  attempts: number;
  duplicate_of: string | null;
  invoice_count: number;
  open_issue_count: number;
  processing_ms: number | null;
  processed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentDetail extends DocumentSummary {
  sha256: string;
  events: ProcessingEvent[];
}

export interface DocumentStatusInfo {
  id: string;
  status: DocumentStatus;
  progress: number;
  page_count: number;
  parsed_pages: number;
  error_message: string;
  updated_at: string;
}

export interface DocumentPage {
  id: number;
  page_number: number;
  sheet_name: string;
  source: "text_layer" | "ocr" | "sheet";
  text: string;
  table: { columns: string[]; rows: unknown[][]; preamble?: unknown[][] } | null;
  ocr_confidence: number | null;
}

export interface UploadResult {
  batch_id: string;
  accepted: DocumentSummary[];
  rejected: { filename: string; reason: string }[];
}

export interface LineItem {
  id: number;
  position: number;
  description: string | null;
  quantity: string | null;
  unit_price: string | null;
  amount: string | null;
}

export interface Correction {
  id: number;
  field: string;
  old_value: unknown;
  new_value: unknown;
  reason: string;
  corrected_by: string | null;
  created_at: string;
}

export interface ValidationIssue {
  id: number;
  document?: string;
  document_name?: string;
  invoice?: number | null;
  invoice_number?: string | null;
  rule: string;
  severity: Severity;
  field: string;
  message: string;
  details: Record<string, unknown>;
  is_resolved: boolean;
  resolved_by?: string | null;
  resolved_at?: string | null;
  created_at: string;
}

export interface InvoiceSummary {
  id: number;
  document: string;
  document_name: string;
  sequence: number;
  page_start: number | null;
  page_end: number | null;
  invoice_number: string | null;
  invoice_date: string | null;
  supplier_name: string | null;
  customer_name: string | null;
  subtotal: string | null;
  tax: string | null;
  total: string | null;
  currency: string | null;
  overall_confidence: number | null;
  review_status: ReviewStatus;
  is_corrected: boolean;
  method: ExtractionMethod;
  open_issue_count: number;
  created_at: string;
  updated_at: string;
}

export const HEADER_FIELDS = [
  "invoice_number",
  "invoice_date",
  "supplier_name",
  "customer_name",
  "subtotal",
  "tax",
  "total",
  "currency",
] as const;
export type HeaderField = (typeof HEADER_FIELDS)[number];

export interface InvoiceDetail extends InvoiceSummary {
  field_confidence: Partial<Record<HeaderField | "line_items", number>>;
  extraction_notes: string;
  model_name: string;
  prompt_version: string;
  raw_output: Record<string, unknown>;
  line_items: LineItem[];
  corrections: Correction[];
  validation_issues: ValidationIssue[];
}

export interface InvoiceHit extends InvoiceSummary {
  score: number;
}

export interface PageHit {
  document: string;
  document_name: string;
  page_number: number;
  sheet_name: string;
  snippet: string;
  score: number;
}

export type SearchMode = "keyword" | "semantic" | "hybrid";

export interface SearchResult {
  query: string;
  mode: SearchMode;
  semantic_available: boolean;
  notice: string | null;
  invoices: InvoiceHit[];
  pages: PageHit[];
}

export type MatchOutcome = "matched" | "mismatched" | "only_in_source" | "only_in_target";

export interface CrossVerification {
  id: number;
  source_document: string;
  source_name: string;
  target_document: string;
  target_name: string;
  status: "pending" | "running" | "matched" | "mismatched" | "failed";
  tolerance: string;
  summary: Partial<Record<MatchOutcome | "source_invoices" | "target_invoices", number>>;
  error_message: string;
  created_at: string;
  completed_at: string | null;
  items?: {
    id: number;
    invoice_number: string;
    source_invoice: number | null;
    target_invoice: number | null;
    outcome: MatchOutcome;
    differences: { field: string; source: unknown; target: unknown }[];
  }[];
}
