import type { DocumentStatus } from "@/types/api";

export type UploadPhase = "waiting" | "uploading" | "rejected" | "error" | "processing" | "done";

export interface UploadItem {
  key: string;
  file: File;
  phase: UploadPhase;
  uploadProgress: number; // 0-100, bytes sent to the server
  documentId?: string;
  status?: DocumentStatus;
  processingProgress?: number;
  message?: string;
}

export const ACCEPTED_TYPES: Record<string, string[]> = {
  "application/pdf": [".pdf"],
  "image/jpeg": [".jpg", ".jpeg"],
  "image/png": [".png"],
  "image/tiff": [".tif", ".tiff"],
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": [".xlsx"],
  "application/vnd.ms-excel": [".xls"],
  "text/csv": [".csv"],
};
export const MAX_FILE_MB = 200;
