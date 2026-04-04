"use client";
import { useState } from "react";

interface TableData { title: string; columns: string[]; rows: (string | number | boolean | null)[][]; }

export default function StatisticsTable({ table }: { table: TableData }) {
  const { title, columns, rows } = table;
  const [sortCol, setSortCol] = useState<number | null>(null);
  const [sortAsc, setSortAsc] = useState(true);

  const sorted = sortCol !== null
    ? [...rows].sort((a, b) => {
        const v1 = a[sortCol], v2 = b[sortCol];
        if (v1 == null) return 1; if (v2 == null) return -1;
        return sortAsc ? (v1 < v2 ? -1 : 1) : (v1 > v2 ? -1 : 1);
      })
    : rows;

  const toggle = (i: number) => {
    if (sortCol === i) setSortAsc(!sortAsc); else { setSortCol(i); setSortAsc(true); }
  };

  const fmt = (v: any) => {
    if (v === null || v === undefined) return "—";
    if (typeof v === "number") return isNaN(v) ? "—" : v.toLocaleString(undefined, { maximumFractionDigits: 4 });
    if (typeof v === "boolean") return v ? "Yes" : "No";
    return String(v);
  };

  return (
    <div className="mb-6">
      <h3 className="text-sm font-bold text-primary-700 mb-2 uppercase tracking-wide">{title}</h3>
      <div className="overflow-x-auto rounded-xl border border-gray-200 shadow-sm">
        <table className="w-full text-sm">
          <thead>
            <tr className="bg-primary-600 text-white text-left">
              {columns.map((col, i) => (
                <th key={i} onClick={() => toggle(i)}
                    className="px-4 py-3 font-semibold cursor-pointer select-none hover:bg-primary-700 transition-colors whitespace-nowrap">
                  {col} {sortCol === i ? (sortAsc ? " ↑" : " ↓") : ""}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {sorted.map((row, ri) => (
              <tr key={ri} className={ri % 2 === 0 ? "bg-white" : "bg-gray-50"}>
                {row.map((cell, ci) => (
                  <td key={ci} className="px-4 py-2.5 text-gray-700 whitespace-nowrap">{fmt(cell)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
