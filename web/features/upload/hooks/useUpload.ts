"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useMemo, useRef, useState } from "react";

import { API_BASE } from "@/lib/api-client";
import { documentService } from "@/services/document.service";
import { TERMINAL_STATUSES, type UploadResult } from "@/types/api";

import type { UploadItem } from "../types/upload.types";

const CONCURRENCY = 3;

/** XHR (not fetch) so we get real upload progress events. */
function sendFile(file: File, onProgress: (pct: number) => void): Promise<{ status: number; body: UploadResult | { detail?: string } }> {
  return new Promise((resolve, reject) => {
    const form = new FormData();
    form.append("files", file);
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE}/documents`);
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(Math.round((e.loaded / e.total) * 100));
    xhr.onload = () => {
      let body: UploadResult | { detail?: string } = {};
      try {
        body = JSON.parse(xhr.responseText);
      } catch {
        body = { detail: xhr.responseText.slice(0, 200) };
      }
      resolve({ status: xhr.status, body });
    };
    xhr.onerror = () => reject(new Error("Network error during upload."));
    xhr.send(form);
  });
}

export function useUpload() {
  const [items, setItems] = useState<UploadItem[]>([]);
  const queue = useRef<UploadItem[]>([]);
  const active = useRef(0);
  const queryClient = useQueryClient();

  const patch = useCallback((key: string, update: Partial<UploadItem>) => {
    setItems((prev) => prev.map((i) => (i.key === key ? { ...i, ...update } : i)));
  }, []);

  /** Start up to CONCURRENCY workers; each drains the shared queue one file at a time. */
  const startWorkers = useCallback(() => {
    const uploadOne = async (item: UploadItem) => {
      patch(item.key, { phase: "uploading" });
      try {
        const { status, body } = await sendFile(item.file, (pct) => patch(item.key, { uploadProgress: pct }));
        if ("accepted" in body && body.accepted.length) {
          const doc = body.accepted[0];
          patch(item.key, { phase: "processing", uploadProgress: 100, documentId: doc.id, status: doc.status, processingProgress: 0 });
        } else if ("rejected" in body && body.rejected.length) {
          patch(item.key, { phase: "rejected", message: body.rejected[0].reason });
        } else if (status === 401) {
          patch(item.key, { phase: "error", message: "Your session expired. Sign in again." });
        } else {
          patch(item.key, { phase: "error", message: ("detail" in body && body.detail) || `Upload failed (${status}).` });
        }
      } catch (err) {
        patch(item.key, { phase: "error", message: (err as Error).message });
      } finally {
        queryClient.invalidateQueries({ queryKey: ["documents"] });
      }
    };
    const worker = async () => {
      active.current += 1;
      try {
        for (let item = queue.current.shift(); item; item = queue.current.shift()) {
          await uploadOne(item);
        }
      } finally {
        active.current -= 1;
      }
    };
    while (active.current < CONCURRENCY && queue.current.length > 0) {
      void worker();
    }
  }, [patch, queryClient]);

  const addFiles = useCallback(
    (files: File[]) => {
      const fresh = files.map<UploadItem>((file) => ({
        key: `${file.name}-${file.size}-${file.lastModified}-${crypto.randomUUID()}`,
        file,
        phase: "waiting",
        uploadProgress: 0,
      }));
      queue.current.push(...fresh);
      setItems((prev) => [...fresh, ...prev]);
      startWorkers();
    },
    [startWorkers],
  );

  const addRejected = useCallback((file: File, message: string) => {
    setItems((prev) => [
      { key: crypto.randomUUID(), file, phase: "rejected", uploadProgress: 0, message },
      ...prev,
    ]);
  }, []);

  const clearFinished = useCallback(() => {
    setItems((prev) => prev.filter((i) => !["done", "rejected", "error"].includes(i.phase)));
  }, []);

  // Poll processing status for every accepted file that is not finished yet.
  const pendingIds = useMemo(
    () => items.filter((i) => i.phase === "processing" && i.documentId).map((i) => i.documentId!),
    [items],
  );
  useQuery({
    queryKey: ["upload-status", pendingIds],
    enabled: pendingIds.length > 0,
    refetchInterval: 1500,
    queryFn: async () => {
      const statuses = await documentService.statuses(pendingIds);
      setItems((prev) =>
        prev.map((item) => {
          const s = statuses.find((x) => x.id === item.documentId);
          if (!s) return item;
          const finished = TERMINAL_STATUSES.includes(s.status);
          return {
            ...item,
            status: s.status,
            processingProgress: s.progress,
            phase: finished ? "done" : "processing",
            message: s.error_message || item.message,
          };
        }),
      );
      if (statuses.some((s) => TERMINAL_STATUSES.includes(s.status))) {
        queryClient.invalidateQueries({ queryKey: ["documents"] });
      }
      return statuses;
    },
  });

  return { items, addFiles, addRejected, clearFinished };
}
