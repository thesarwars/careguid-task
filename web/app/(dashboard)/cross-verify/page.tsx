import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/PageHeader";
import { CrossVerifyView } from "@/features/cross-verify/components/CrossVerifyView";

export const metadata: Metadata = { title: "Cross-verify" };

export default function CrossVerifyPage() {
  return (
    <>
      <PageHeader title="Cross-verification" description="Check a PDF against another PDF or a spreadsheet export, invoice by invoice." />
      <CrossVerifyView />
    </>
  );
}
