import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/button";
import { DocumentTable } from "@/features/documents/components/DocumentTable";

export const metadata: Metadata = { title: "Documents" };

export default function DocumentsPage() {
  return (
    <>
      <PageHeader
        title="Documents"
        description="Processing status, extracted invoices and validation results for every upload."
        actions={<Link href="/upload"><Button>Upload</Button></Link>}
      />
      <DocumentTable />
    </>
  );
}
