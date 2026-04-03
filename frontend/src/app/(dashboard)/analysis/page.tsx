"use client";

import { useQuery } from "@tanstack/react-query";
import { format } from "date-fns";
import { History, Eye } from "lucide-react";
import Link from "next/link";
import api from "@/lib/api";
import Badge from "@/components/ui/Badge";
import Card from "@/components/ui/Card";

export default function AnalysisHistoryPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["jobs"],
    queryFn: () => api.get("/analysis/jobs").then((r) => r.data),
  });

  const jobs = data?.items ?? [];

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center gap-3">
        <History className="text-primary-600 w-6 h-6" />
        <h1 className="text-2xl font-bold text-primary-700">Analysis History</h1>
      </div>

      <Card>
        {isLoading ? (
          <div className="py-12 text-center text-gray-500">Loading jobs...</div>
        ) : jobs.length === 0 ? (
          <div className="py-12 text-center text-gray-400">
            <History className="mx-auto w-12 h-12 mb-3 opacity-30" />
            <p>No analyses yet.</p>
            <Link href="/upload" className="mt-2 inline-block text-accent-500 hover:underline text-sm">
              Upload your first file →
            </Link>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="bg-primary-600 text-white text-left">
                  <th className="px-4 py-3 font-semibold rounded-tl-lg">File</th>
                  <th className="px-4 py-3 font-semibold">Analysis Type</th>
                  <th className="px-4 py-3 font-semibold">Status</th>
                  <th className="px-4 py-3 font-semibold">Date</th>
                  <th className="px-4 py-3 font-semibold rounded-tr-lg">Action</th>
                </tr>
              </thead>
              <tbody>
                {jobs.map((job: any, i: number) => (
                  <tr key={job.id} className={i % 2 === 0 ? "bg-white" : "bg-gray-50"}>
                    <td className="px-4 py-3 font-medium text-gray-700 max-w-[200px] truncate">
                      {job.original_name ?? job.file_id}
                    </td>
                    <td className="px-4 py-3">
                      <span className="inline-block bg-primary-100 text-primary-700 px-2 py-0.5 rounded text-xs font-medium capitalize">
                        {job.analysis_type?.replace(/_/g, " ")}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <Badge status={job.status} />
                    </td>
                    <td className="px-4 py-3 text-gray-500">
                      {format(new Date(job.created_at), "dd MMM yyyy HH:mm")}
                    </td>
                    <td className="px-4 py-3">
                      {job.status === "completed" && (
                        <Link
                          href={`/analysis/${job.id}`}
                          className="inline-flex items-center gap-1 text-primary-600 hover:text-accent-600 font-medium text-sm"
                        >
                          <Eye className="w-4 h-4" />
                          View
                        </Link>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
