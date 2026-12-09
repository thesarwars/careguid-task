import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/PageHeader";
import { ReviewQueue } from "@/features/validation/components/ReviewQueue";

export const metadata: Metadata = { title: "Review queue" };

export default function ReviewPage() {
  return (
    <>
      <PageHeader
        title="Review queue"
        description="Invoices with validation errors, warnings or low-confidence fields. Lowest confidence first."
      />
      <ReviewQueue />
    </>
  );
}
