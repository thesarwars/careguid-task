import { Badge } from "@/components/ui/badge";
import type { DocumentStatus, ReviewStatus, Severity } from "@/types/api";

import { DOCUMENT_STATUS, REVIEW_STATUS, SEVERITY } from "../utils/status";

export function StatusBadge({ status }: { status: DocumentStatus }) {
  const s = DOCUMENT_STATUS[status];
  return <Badge tone={s.tone}>{s.label}</Badge>;
}

export function ReviewBadge({ status }: { status: ReviewStatus }) {
  const s = REVIEW_STATUS[status];
  return <Badge tone={s.tone}>{s.label}</Badge>;
}

export function SeverityBadge({ severity }: { severity: Severity }) {
  const s = SEVERITY[severity];
  return <Badge tone={s.tone}>{s.label}</Badge>;
}
