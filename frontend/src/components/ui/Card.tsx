import { clsx } from "clsx";

interface CardProps {
  children: React.ReactNode;
  className?: string;
  padding?: "sm" | "md" | "lg" | "none";
}

export default function Card({ children, className, padding = "md" }: CardProps) {
  const paddings = { none: "", sm: "p-4", md: "p-6", lg: "p-8" };
  return (
    <div className={clsx("bg-white rounded-xl shadow-sm border border-gray-200", paddings[padding], className)}>
      {children}
    </div>
  );
}
