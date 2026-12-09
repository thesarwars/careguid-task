"use client";

import { PageHeader } from "@/components/layout/PageHeader";
import { Dropzone } from "@/features/upload/components/Dropzone";
import { UploadQueue } from "@/features/upload/components/UploadQueue";
import { useUpload } from "@/features/upload/hooks/useUpload";

export default function UploadPage() {
  const { items, addFiles, addRejected, clearFinished } = useUpload();
  return (
    <>
      <PageHeader
        title="Upload documents"
        description="Invoices, receipts, scans and spreadsheets are parsed, OCR'd, extracted with Claude and validated in the background."
      />
      <div className="space-y-6">
        <Dropzone onFiles={addFiles} onReject={addRejected} />
        <UploadQueue items={items} onClear={clearFinished} />
      </div>
    </>
  );
}
