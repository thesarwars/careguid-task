"use client";

import { UploadCloud } from "lucide-react";
import { useDropzone, type FileRejection } from "react-dropzone";

import { cn } from "@/lib/utils";

import { ACCEPTED_TYPES, MAX_FILE_MB } from "../types/upload.types";

export function Dropzone({ onFiles, onReject }: { onFiles: (files: File[]) => void; onReject: (file: File, reason: string) => void }) {
  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    accept: ACCEPTED_TYPES,
    maxSize: MAX_FILE_MB * 1024 * 1024,
    multiple: true,
    onDrop: (accepted: File[], rejected: FileRejection[]) => {
      if (accepted.length) onFiles(accepted);
      rejected.forEach(({ file, errors }) =>
        onReject(
          file,
          errors[0]?.code === "file-too-large"
            ? `File exceeds the ${MAX_FILE_MB} MB limit.`
            : "Unsupported file type. Allowed: PDF, JPG, PNG, TIFF, XLSX, XLS, CSV.",
        ),
      );
    },
  });

  return (
    <div
      {...getRootProps()}
      className={cn(
        "flex cursor-pointer flex-col items-center justify-center gap-3 rounded-lg border-2 border-dashed px-6 py-14 text-center transition-colors",
        isDragActive ? "border-slate-900 bg-slate-100" : "border-slate-300 bg-white hover:border-slate-400",
      )}
    >
      <input {...getInputProps()} aria-label="Choose files to upload" />
      <UploadCloud className="size-10 text-slate-400" aria-hidden />
      <div>
        <p className="text-sm font-medium text-slate-800">{isDragActive ? "Drop to upload" : "Drag files here or click to browse"}</p>
        <p className="mt-1 text-xs text-slate-500">PDF, JPG, PNG, TIFF, XLSX, XLS, CSV · up to {MAX_FILE_MB} MB each · many files at once</p>
      </div>
    </div>
  );
}
