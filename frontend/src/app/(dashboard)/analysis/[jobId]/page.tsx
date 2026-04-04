"use client";
import { useParams } from "next/navigation";
import { format } from "date-fns";
import { FlaskConical, Clock, AlertTriangle } from "lucide-react";
import * as Progress from "@radix-ui/react-progress";
import { useAnalysisJob, useAnalysisResult } from "@/hooks/useAnalysisJob";
import Badge from "@/components/ui/Badge";
import Card from "@/components/ui/Card";
import ResultsPanel from "@/components/analysis/ResultsPanel";
import ExportPanel from "@/components/export/ExportPanel";
import Spinner from "@/components/ui/Spinner";

export default function JobResultsPage() {
  const { jobId } = useParams<{ jobId: string }>();
  const { data: job, isLoading } = useAnalysisJob(jobId);
  const isDone = job?.status === "completed";
  const { data: result } = useAnalysisResult(jobId, isDone);

  if (isLoading) return <div className="flex items-center justify-center py-32"><Spinner size="lg" /></div>;
  if (!job) return <div className="p-6 text-center text-gray-500">Job not found.</div>;

  return (
    <div className="flex flex-col h-full">
      {/* Top bar */}
      <div className="px-6 py-4 bg-white border-b border-gray-200 flex items-center gap-4 flex-wrap">
        <div className="p-2 bg-primary-100 rounded-lg"><FlaskConical className="w-5 h-5 text-primary-600" /></div>
        <div className="flex-1">
          <p className="font-bold text-gray-900 capitalize">{job.analysis_type?.replace(/_/g, " ")} Analysis</p>
          <p className="text-xs text-gray-500 flex items-center gap-1">
            <Clock className="w-3 h-3" /> {format(new Date(job.created_at), "dd MMM yyyy, HH:mm")}
          </p>
        </div>
        <Badge status={job.status} />
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-6">
        {(job.status === "queued" || job.status === "running") && (
          <Card className="text-center py-12">
            <Spinner size="lg" className="mx-auto mb-4" />
            <p className="font-semibold text-primary-700 text-lg">
              {job.status === "queued" ? "Analysis queued..." : "Running analysis..."}
            </p>
            <p className="text-sm text-gray-500 mt-2">This may take a minute. Results will appear automatically.</p>
            {job.status === "running" && (
              <div className="mt-6 max-w-sm mx-auto">
                <Progress.Root className="h-2 bg-gray-200 rounded-full overflow-hidden">
                  <Progress.Indicator
                    className="h-full bg-primary-600 transition-all duration-500 rounded-full"
                    style={{ width: `${job.progress_pct}%` }}
                  />
                </Progress.Root>
                <p className="text-xs text-gray-400 mt-1">{job.progress_pct}% complete</p>
              </div>
            )}
          </Card>
        )}

        {job.status === "failed" && (
          <Card className="border-red-200 bg-red-50">
            <div className="flex items-center gap-3">
              <AlertTriangle className="w-6 h-6 text-red-600 shrink-0" />
              <div>
                <p className="font-semibold text-red-800">Analysis failed</p>
                <p className="text-sm text-red-600 mt-1">{job.error_message ?? "An unexpected error occurred."}</p>
              </div>
            </div>
          </Card>
        )}

        {job.status === "completed" && result && (
          <ResultsPanel
            statsJson={result.stats_json}
            chartsJson={result.charts_json}
            interpretationText={result.interpretation_text}
            recommendations={result.recommendations}
          />
        )}
      </div>

      {/* Export panel */}
      {job.status === "completed" && <ExportPanel jobId={jobId} />}
    </div>
  );
}
