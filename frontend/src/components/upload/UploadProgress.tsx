"use client";
import { FileText, CheckCircle, XCircle, Loader2 } from "lucide-react";

interface UploadProgressProps {
  filename: string;
  progress: number;
  status: "uploading" | "validating" | "done" | "error";
  error?: string;
}

export default function UploadProgress({ filename, progress, status, error }: UploadProgressProps) {
  return (
    <div className="border rounded-xl p-4 bg-gray-50">
      <div className="flex items-center gap-3 mb-3">
        <div className="p-2 bg-primary-100 rounded-lg"><FileText className="w-5 h-5 text-primary-600" /></div>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium text-gray-900 truncate">{filename}</p>
          <p className="text-xs text-gray-500">
            {status === "uploading" && `Uploading... ${progress}%`}
            {status === "validating" && "Validating format..."}
            {status === "done" && "Upload complete"}
            {status === "error" && (error || "Upload failed")}
          </p>
        </div>
        <div>
          {status === "uploading" && <Loader2 className="w-5 h-5 text-primary-500 animate-spin" />}
          {status === "validating" && <Loader2 className="w-5 h-5 text-amber-500 animate-spin" />}
          {status === "done" && <CheckCircle className="w-5 h-5 text-green-600" />}
          {status === "error" && <XCircle className="w-5 h-5 text-red-500" />}
        </div>
      </div>
      {status === "uploading" && (
        <div className="h-1.5 bg-gray-200 rounded-full overflow-hidden">
          <div className="h-full bg-primary-600 rounded-full transition-all duration-300" style={{ width: `${progress}%` }} />
        </div>
      )}
    </div>
  );
}
