"use client";
import * as Dialog from "@radix-ui/react-dialog";
import { X, AlertTriangle, Download, RefreshCw } from "lucide-react";
import Button from "@/components/ui/Button";

interface FormatErrorModalProps {
  open: boolean;
  onClose: () => void;
  errors: string[];
  warnings?: string[];
  detectedType?: string;
  suggestedType?: string;
  templateUrl?: string;
}

export default function FormatErrorModal({ open, onClose, errors, warnings = [], detectedType, suggestedType, templateUrl }: FormatErrorModalProps) {
  const downloadTemplate = async () => {
    const type = suggestedType || detectedType || "field_trial";
    const url = `${process.env.NEXT_PUBLIC_API_BASE_URL}/files/templates/${type}`;
    const res = await fetch(url);
    const blob = await res.blob();
    const href = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = href; a.download = `${type}_template.xlsx`; a.click();
    URL.revokeObjectURL(href);
  };

  return (
    <Dialog.Root open={open} onOpenChange={(o) => !o && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 bg-black/50 z-40 animate-in fade-in" />
        <Dialog.Content className="fixed left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 z-50 bg-white rounded-2xl shadow-2xl w-full max-w-lg p-6 animate-in slide-in-from-bottom-4">
          <div className="flex items-start justify-between mb-4">
            <div className="flex items-center gap-3">
              <div className="p-2 bg-red-100 rounded-full"><AlertTriangle className="w-5 h-5 text-red-600" /></div>
              <div>
                <Dialog.Title className="font-bold text-gray-900 text-lg">File Format Error</Dialog.Title>
                <p className="text-sm text-gray-500">Your file does not match the expected format</p>
              </div>
            </div>
            <button onClick={onClose} className="text-gray-400 hover:text-gray-600"><X className="w-5 h-5" /></button>
          </div>

          {errors.length > 0 && (
            <div className="mb-4">
              <p className="text-sm font-semibold text-red-700 mb-2">Errors found:</p>
              <ul className="space-y-1 max-h-40 overflow-y-auto">
                {errors.map((e, i) => (
                  <li key={i} className="flex items-start gap-2 text-sm text-red-600 bg-red-50 rounded-lg px-3 py-2">
                    <span className="mt-0.5 shrink-0">✗</span> {e}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {warnings.length > 0 && (
            <div className="mb-4">
              <p className="text-sm font-semibold text-amber-700 mb-2">Warnings:</p>
              <ul className="space-y-1">
                {warnings.map((w, i) => (
                  <li key={i} className="text-sm text-amber-700 bg-amber-50 rounded-lg px-3 py-2">⚠ {w}</li>
                ))}
              </ul>
            </div>
          )}

          {(suggestedType || detectedType) && (
            <div className="mb-4 p-3 bg-primary-50 rounded-lg border border-primary-200">
              <p className="text-sm text-primary-700">
                <span className="font-semibold">Suggested format:</span>{" "}
                <span className="capitalize">{(suggestedType || detectedType)?.replace(/_/g, " ")}</span>
              </p>
              <p className="text-xs text-primary-600 mt-1">Download the template below to see the required column structure.</p>
            </div>
          )}

          <div className="flex gap-3 mt-6">
            <Button variant="primary" onClick={downloadTemplate} className="flex-1">
              <Download className="w-4 h-4" /> Download Template
            </Button>
            <Button variant="outline" onClick={onClose} className="flex-1">
              <RefreshCw className="w-4 h-4" /> Try Again
            </Button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
