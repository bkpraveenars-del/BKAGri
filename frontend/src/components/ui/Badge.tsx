"use client";
import { clsx } from "clsx";

type StatusType = "queued" | "running" | "completed" | "failed";

interface BadgeProps {
  status?: StatusType;
  label?: string;
  className?: string;
}

const statusConfig: Record<StatusType, { label: string; cls: string }> = {
  queued:    { label: "Queued",     cls: "bg-gray-100 text-gray-600 border border-gray-300" },
  running:   { label: "Running",    cls: "bg-amber-100 text-amber-700 border border-amber-300 animate-pulse" },
  completed: { label: "Completed",  cls: "bg-green-100 text-green-700 border border-green-300" },
  failed:    { label: "Failed",     cls: "bg-red-100 text-red-700 border border-red-300" },
};

export default function Badge({ status, label, className }: BadgeProps) {
  const config = status ? statusConfig[status] : null;
  return (
    <span className={clsx(
      "inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium",
      config?.cls,
      className
    )}>
      {label ?? config?.label ?? status}
    </span>
  );
}
