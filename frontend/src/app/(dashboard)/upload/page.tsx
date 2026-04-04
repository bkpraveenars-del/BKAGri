"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { CheckCircle, FlaskConical } from "lucide-react";
import FileDropzone from "@/components/upload/FileDropzone";
import FormatErrorModal from "@/components/upload/FormatErrorModal";
import UploadProgress from "@/components/upload/UploadProgress";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { useFileUpload } from "@/hooks/useFileUpload";
import api from "@/lib/api";

export default function UploadPage() {
  const router = useRouter();
  const { upload, progress, status, result, error, reset } = useFileUpload();
  const [filename, setFilename] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);

  // validation_errors is a dict: { errors: string[], warnings: string[], detected_type, ... }
  const valErrors: string[] = result?.validation_errors?.errors ?? [];
  const valWarnings: string[] = result?.validation_errors?.warnings ?? [];

  const handleFile = async (file: File) => {
    setFilename(file.name);
    reset();
    try {
      const res = await upload(file);
      const errs: string[] = res?.validation_errors?.errors ?? [];
      if (errs.length > 0 || res?.validation_status === "invalid") {
        setModalOpen(true);
      }
    } catch {
      setModalOpen(true);
    }
  };

  const runAnalysis = async () => {
    if (!result?.id) return;
    setAnalyzing(true);
    try {
      const res = await api.post(`/analysis/run/${result.id}`);
      router.push(`/analysis/${res.data.job_id ?? res.data.id}`);
    } catch (e: any) {
      console.error("Failed to start analysis", e);
      setAnalyzing(false);
    }
  };

  const isSuccess = status === "done" && result && valErrors.length === 0 && result.validation_status !== "invalid";
  const isError = status === "error" || valErrors.length > 0 || result?.validation_status === "invalid";

  return (
    <div className="p-6 max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-primary-800">Upload Your Data</h1>
        <p className="text-gray-500 text-sm mt-1">Upload a CSV or Excel file. The AI will automatically detect the analysis type and run the appropriate statistics.</p>
      </div>

      <Card>
        <FileDropzone onFile={handleFile} disabled={status === "uploading" || status === "validating"} />
      </Card>

      {(status !== "idle") && (
        <UploadProgress filename={filename} progress={progress} status={status as any} error={error ?? undefined} />
      )}

      {isSuccess && (
        <Card className="border-green-200 bg-green-50">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <CheckCircle className="w-6 h-6 text-green-600 shrink-0" />
              <div>
                <p className="font-semibold text-green-800">File validated successfully!</p>
                <p className="text-sm text-green-700 mt-0.5">
                  Detected as: <span className="font-bold capitalize">{result.detected_type?.replace(/_/g, " ") ?? "Unknown"}</span>
                </p>
                {valWarnings.length > 0 && (
                  <p className="text-xs text-amber-600 mt-1">{valWarnings.length} warning{valWarnings.length > 1 ? "s" : ""} — results may be approximate</p>
                )}
              </div>
            </div>
            <Button variant="primary" loading={analyzing} onClick={runAnalysis}>
              <FlaskConical className="w-4 h-4" /> Run Analysis
            </Button>
          </div>
        </Card>
      )}

      <FormatErrorModal
        open={modalOpen}
        onClose={() => { setModalOpen(false); reset(); }}
        errors={valErrors.length > 0 ? valErrors : (error ? [error] : [])}
        warnings={valWarnings}
        suggestedType={result?.detected_type ?? result?.validation_errors?.suggested_template}
      />

      {/* Supported formats info */}
      <Card>
        <h3 className="font-semibold text-gray-800 mb-3">Supported Analysis Types</h3>
        <div className="grid grid-cols-2 md:grid-cols-3 gap-2">
          {["Field Trial (ANOVA/RCBD)", "BLUEs/BLUPs", "GxE / AMMI / GGE", "Line × Tester", "Diallel Analysis", "Gen. Mean Analysis", "GWAS", "Genomic Prediction", "D² Analysis", "Path Analysis", "Discriminant Function", "Pedigree / Lineage"].map(t => (
            <div key={t} className="text-xs bg-primary-50 text-primary-700 px-3 py-2 rounded-lg font-medium">{t}</div>
          ))}
        </div>
      </Card>
    </div>
  );
}
