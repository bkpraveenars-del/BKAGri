"use client";
import { useQuery } from "@tanstack/react-query";
import api from "@/lib/api";
import type { AnalysisJob } from "@/types/analysis";

export function useAnalysisJob(jobId: string | null) {
  return useQuery<AnalysisJob>({
    queryKey: ["job", jobId],
    queryFn: () => api.get(`/analysis/jobs/${jobId}`).then(r => r.data),
    enabled: !!jobId,
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "running" || status === "queued" ? 3000 : false;
    },
  });
}

export function useAnalysisResult(jobId: string | null, enabled = false) {
  return useQuery({
    queryKey: ["result", jobId],
    queryFn: () => api.get(`/results/${jobId}`).then(r => r.data),
    enabled: !!jobId && enabled,
  });
}
