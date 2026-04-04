"use client";
import { FileText, Table, Archive, Download } from "lucide-react";
import Button from "@/components/ui/Button";
import api from "@/lib/api";

interface ExportPanelProps { jobId: string; }

async function downloadFile(url: string, filename: string) {
  const res = await api.get(url, { responseType: "blob" });
  const href = URL.createObjectURL(res.data);
  const a = document.createElement("a");
  a.href = href; a.download = filename; a.click();
  URL.revokeObjectURL(href);
}

export default function ExportPanel({ jobId }: ExportPanelProps) {
  const exports = [
    { label: "Word", icon: <FileText className="w-4 h-4" />, ext: "docx", format: "word" },
    { label: "PDF",  icon: <FileText className="w-4 h-4" />, ext: "pdf",  format: "pdf" },
    { label: "Excel",icon: <Table    className="w-4 h-4" />, ext: "xlsx", format: "excel" },
  ];

  return (
    <div className="bg-white border-t border-gray-200 px-6 py-4 flex items-center gap-3 flex-wrap">
      <span className="text-sm font-semibold text-gray-700 flex items-center gap-2">
        <Download className="w-4 h-4 text-primary-600" /> Download Results:
      </span>
      {exports.map(({ label, icon, ext, format }) => (
        <Button key={format} variant="outline" size="sm"
          onClick={() => downloadFile(`/export/${jobId}/${format}`, `PHENOVISTA_${jobId}_report.${ext}`)}>
          {icon} {label}
        </Button>
      ))}
      <Button variant="primary" size="sm"
        onClick={() => downloadFile(`/export/${jobId}/zip`, `PHENOVISTA_${jobId}_results.zip`)}>
        <Archive className="w-4 h-4" /> Download All (ZIP)
      </Button>
    </div>
  );
}
