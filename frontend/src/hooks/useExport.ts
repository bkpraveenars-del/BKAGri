"use client";
import api from "@/lib/api";

export function useExport(jobId: string) {
  const download = async (format: "word" | "pdf" | "excel" | "zip") => {
    const exts = { word: "docx", pdf: "pdf", excel: "xlsx", zip: "zip" };
    const res = await api.get(`/export/${jobId}/${format}`, { responseType: "blob" });
    const href = URL.createObjectURL(res.data);
    const a = document.createElement("a");
    a.href = href;
    a.download = `PHENOVISTA_${jobId}_report.${exts[format]}`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(href);
  };
  return { download };
}
