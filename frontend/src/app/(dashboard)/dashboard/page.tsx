"use client";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { format } from "date-fns";
import { BarChart2, CheckCircle, Clock, XCircle, Upload, Eye } from "lucide-react";
import Card from "@/components/ui/Card";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import api from "@/lib/api";

export default function DashboardPage() {
  const { data } = useQuery({ queryKey: ["jobs"], queryFn: () => api.get("/analysis/jobs?limit=5").then(r => r.data) });
  const jobs = data?.items ?? [];
  const total = data?.total ?? 0;
  const completed = jobs.filter((j: any) => j.status === "completed").length;
  const running = jobs.filter((j: any) => j.status === "running" || j.status === "queued").length;
  const failed = jobs.filter((j: any) => j.status === "failed").length;

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-primary-800">Welcome to PHENOVISTA</h1>
        <p className="text-gray-500 text-sm mt-1">Your plant breeding analysis platform</p>
      </div>

      {/* Stats row */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: "Total Analyses", value: total, icon: <BarChart2 className="w-5 h-5 text-primary-600" />, bg: "bg-primary-50" },
          { label: "Completed", value: completed, icon: <CheckCircle className="w-5 h-5 text-green-600" />, bg: "bg-green-50" },
          { label: "In Progress", value: running, icon: <Clock className="w-5 h-5 text-amber-600" />, bg: "bg-amber-50" },
          { label: "Failed", value: failed, icon: <XCircle className="w-5 h-5 text-red-500" />, bg: "bg-red-50" },
        ].map(({ label, value, icon, bg }) => (
          <Card key={label} className={bg}>
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs font-medium text-gray-500 uppercase tracking-wide">{label}</p>
                <p className="text-3xl font-bold text-gray-900 mt-1">{value}</p>
              </div>
              <div className="p-3 bg-white rounded-xl shadow-sm">{icon}</div>
            </div>
          </Card>
        ))}
      </div>

      {/* Quick upload */}
      <Card className="border-2 border-dashed border-primary-200 bg-primary-50 flex items-center justify-between">
        <div>
          <p className="font-semibold text-primary-800">Ready to analyze?</p>
          <p className="text-sm text-primary-600 mt-0.5">Upload a CSV or Excel file to get started</p>
        </div>
        <Link href="/upload"><Button variant="primary"><Upload className="w-4 h-4" /> Upload Data</Button></Link>
      </Card>

      {/* Recent jobs */}
      <Card padding="none">
        <div className="px-6 py-4 border-b border-gray-200">
          <h2 className="font-bold text-gray-900">Recent Analyses</h2>
        </div>
        {jobs.length === 0 ? (
          <div className="py-12 text-center text-gray-400">
            <BarChart2 className="w-10 h-10 mx-auto mb-2 opacity-30" />
            <p className="text-sm">No analyses yet. Upload your first file!</p>
          </div>
        ) : (
          <div className="divide-y divide-gray-100">
            {jobs.slice(0, 5).map((job: any) => (
              <div key={job.id} className="px-6 py-4 flex items-center gap-4">
                <div className="flex-1 min-w-0">
                  <p className="font-medium text-gray-800 text-sm truncate">{job.original_name ?? "Data file"}</p>
                  <p className="text-xs text-gray-500 mt-0.5 capitalize">{job.analysis_type?.replace(/_/g, " ")}</p>
                </div>
                <Badge status={job.status} />
                <p className="text-xs text-gray-400 hidden sm:block">{format(new Date(job.created_at), "dd MMM yyyy")}</p>
                {job.status === "completed" && (
                  <Link href={`/analysis/${job.id}`}><Button variant="ghost" size="sm"><Eye className="w-4 h-4" /></Button></Link>
                )}
              </div>
            ))}
          </div>
        )}
        {total > 5 && (
          <div className="px-6 py-3 border-t border-gray-100">
            <Link href="/analysis" className="text-sm text-primary-600 hover:underline font-medium">View all {total} analyses →</Link>
          </div>
        )}
      </Card>
    </div>
  );
}
