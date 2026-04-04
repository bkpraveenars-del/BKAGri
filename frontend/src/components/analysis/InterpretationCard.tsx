"use client";
import { Bot, Sparkles } from "lucide-react";

export default function InterpretationCard({ text }: { text: string }) {
  if (!text) return null;
  const paragraphs = text.split("\n").filter(Boolean);
  return (
    <div className="bg-gradient-to-br from-primary-50 to-white border border-primary-200 rounded-2xl p-6 shadow-sm">
      <div className="flex items-center gap-3 mb-4">
        <div className="p-2 bg-primary-600 rounded-xl">
          <Bot className="w-5 h-5 text-white" />
        </div>
        <div>
          <h3 className="font-bold text-primary-800 text-base">AI Analysis by PHENOVISTA</h3>
          <p className="text-xs text-primary-500 flex items-center gap-1"><Sparkles className="w-3 h-3" /> Powered by Claude AI</p>
        </div>
      </div>
      <div className="prose prose-sm max-w-none text-gray-700 space-y-3">
        {paragraphs.map((p, i) => (
          <p key={i} className={p.startsWith("Breeding Recommendations") || p.startsWith("**") ? "font-semibold text-primary-700" : ""}>{p.replace(/\*\*/g, "")}</p>
        ))}
      </div>
    </div>
  );
}
