"use client";
import * as Tabs from "@radix-ui/react-tabs";
import { BarChart2, Table, Image, Lightbulb } from "lucide-react";
import InterpretationCard from "./InterpretationCard";
import StatisticsTable from "./StatisticsTable";
import ChartEmbed from "./ChartEmbed";

interface ResultsPanelProps {
  statsJson: { tables?: any[]; summary?: any };
  chartsJson: Record<string, string>;
  interpretationText: string;
  recommendations?: string;
}

export default function ResultsPanel({ statsJson, chartsJson, interpretationText, recommendations }: ResultsPanelProps) {
  const tables = statsJson?.tables ?? [];
  const chartEntries = Object.entries(chartsJson ?? {});

  return (
    <Tabs.Root defaultValue="summary" className="w-full">
      <Tabs.List className="flex gap-1 bg-gray-100 p-1 rounded-xl mb-6">
        {[
          { value: "summary", label: "Summary", icon: <Lightbulb className="w-4 h-4" /> },
          { value: "statistics", label: "Statistics", icon: <Table className="w-4 h-4" /> },
          { value: "charts", label: "Charts", icon: <Image className="w-4 h-4" /> },
          { value: "recommendations", label: "Recommendations", icon: <BarChart2 className="w-4 h-4" /> },
        ].map(tab => (
          <Tabs.Trigger key={tab.value} value={tab.value}
            className="flex-1 flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-sm font-medium text-gray-600 transition-all data-[state=active]:bg-white data-[state=active]:text-primary-700 data-[state=active]:shadow-sm">
            {tab.icon} {tab.label}
          </Tabs.Trigger>
        ))}
      </Tabs.List>

      <Tabs.Content value="summary">
        <InterpretationCard text={interpretationText} />
      </Tabs.Content>

      <Tabs.Content value="statistics">
        {tables.length === 0 ? (
          <p className="text-gray-400 text-center py-8">No statistical tables available.</p>
        ) : (
          tables.map((t, i) => <StatisticsTable key={i} table={t} />)
        )}
      </Tabs.Content>

      <Tabs.Content value="charts">
        {chartEntries.length === 0 ? (
          <p className="text-gray-400 text-center py-8">No charts generated.</p>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {chartEntries.map(([name, b64]) => (
              <ChartEmbed key={name} title={name.replace(/_/g, " ").replace(/\b\w/g, l => l.toUpperCase())} src={b64} />
            ))}
          </div>
        )}
      </Tabs.Content>

      <Tabs.Content value="recommendations">
        {recommendations ? (
          <div className="bg-amber-50 border border-amber-200 rounded-2xl p-6">
            <h3 className="font-bold text-amber-800 mb-3 flex items-center gap-2">
              <Lightbulb className="w-5 h-5" /> Breeding Recommendations
            </h3>
            <div className="prose prose-sm text-amber-900 whitespace-pre-line">{recommendations}</div>
          </div>
        ) : (
          <p className="text-gray-400 text-center py-8">No recommendations available.</p>
        )}
      </Tabs.Content>
    </Tabs.Root>
  );
}
