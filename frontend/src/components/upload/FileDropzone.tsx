"use client";
import { useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { Upload, FileText, AlertCircle } from "lucide-react";
import { clsx } from "clsx";

interface FileDropzoneProps {
  onFile: (file: File) => void;
  disabled?: boolean;
  error?: string;
}

const ACCEPTED_FORMATS = { "text/csv": [".csv"], "application/vnd.ms-excel": [".xls"], "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": [".xlsx"] };
const MAX_SIZE = 50 * 1024 * 1024;

export default function FileDropzone({ onFile, disabled, error }: FileDropzoneProps) {
  const onDrop = useCallback((accepted: File[]) => { if (accepted[0]) onFile(accepted[0]); }, [onFile]);
  const { getRootProps, getInputProps, isDragActive, isDragReject } = useDropzone({
    onDrop, accept: ACCEPTED_FORMATS, maxSize: MAX_SIZE, multiple: false, disabled,
  });

  return (
    <div
      {...getRootProps()}
      className={clsx(
        "border-2 border-dashed rounded-2xl p-12 text-center cursor-pointer transition-all duration-200",
        isDragActive && !isDragReject && "border-primary-500 bg-primary-50 scale-[1.01]",
        isDragReject && "border-red-400 bg-red-50",
        !isDragActive && !error && "border-gray-300 hover:border-primary-400 hover:bg-gray-50",
        error && "border-red-400 bg-red-50",
        disabled && "opacity-50 cursor-not-allowed"
      )}
    >
      <input {...getInputProps()} />
      <div className="flex flex-col items-center gap-4">
        <div className={clsx("p-4 rounded-full", isDragActive ? "bg-primary-100" : "bg-gray-100")}>
          <Upload className={clsx("w-8 h-8", isDragActive ? "text-primary-600" : "text-gray-400")} />
        </div>
        <div>
          <p className="text-lg font-semibold text-gray-700">
            {isDragActive ? "Drop your file here" : "Drag & drop your data file"}
          </p>
          <p className="text-sm text-gray-500 mt-1">or <span className="text-primary-600 font-medium">click to browse</span></p>
        </div>
        <div className="flex gap-2">
          {["CSV", "XLS", "XLSX"].map(fmt => (
            <span key={fmt} className="flex items-center gap-1 bg-primary-50 text-primary-700 px-3 py-1 rounded-full text-xs font-medium border border-primary-200">
              <FileText className="w-3 h-3" /> {fmt}
            </span>
          ))}
        </div>
        <p className="text-xs text-gray-400">Maximum file size: 50 MB</p>
        {error && (
          <div className="flex items-center gap-2 text-red-600 text-sm mt-2">
            <AlertCircle className="w-4 h-4 shrink-0" /> {error}
          </div>
        )}
      </div>
    </div>
  );
}
