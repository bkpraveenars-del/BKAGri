"use client";

interface ChartEmbedProps {
  title: string;
  src: string; // base64 PNG
}

export default function ChartEmbed({ title, src }: ChartEmbedProps) {
  if (!src) return null;
  return (
    <div className="bg-white rounded-xl border border-gray-200 overflow-hidden shadow-sm">
      <div className="px-4 py-2 bg-primary-50 border-b border-gray-200">
        <p className="text-sm font-semibold text-primary-700">{title}</p>
      </div>
      <div className="p-3">
        <img
          src={`data:image/png;base64,${src}`}
          alt={title}
          className="w-full rounded object-contain"
          style={{ maxHeight: 400 }}
        />
      </div>
    </div>
  );
}
