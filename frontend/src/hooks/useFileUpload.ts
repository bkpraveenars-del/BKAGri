"use client";
import { useState } from "react";
import api from "@/lib/api";

export function useFileUpload() {
  const [progress, setProgress] = useState(0);
  const [status, setStatus] = useState<"idle" | "uploading" | "validating" | "done" | "error">("idle");
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  const upload = async (file: File) => {
    setStatus("uploading"); setProgress(0); setError(null); setResult(null);
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await api.post("/files/upload", fd, {
        headers: { "Content-Type": "multipart/form-data" },
        onUploadProgress: (e) => setProgress(Math.round((e.loaded / (e.total ?? 1)) * 100)),
      });
      setStatus("done");
      setResult(res.data);
      return res.data;
    } catch (err: any) {
      setStatus("error");
      const msg = err?.response?.data?.detail ?? err?.message ?? "Upload failed";
      setError(msg);
      const valErrors = err?.response?.data;
      if (valErrors?.errors) setResult(valErrors);
      throw err;
    }
  };

  return { upload, progress, status, result, error, reset: () => { setStatus("idle"); setResult(null); setError(null); setProgress(0); } };
}
