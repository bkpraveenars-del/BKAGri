"""Pedigree lineage analysis module for PHENOVISTA — ancestry, inbreeding, and network graph."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np
import pandas as pd

try:
    import networkx as nx
    HAS_NETWORKX = True
except ImportError:
    HAS_NETWORKX = False

from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class LineageAnalyzer(AbstractAnalyzer):
    """Builds a pedigree directed graph and computes ancestry, descendants, depth, and inbreeding."""

    def get_required_columns(self) -> dict:
        return {"required": ["individual_id", "parent1_id", "parent2_id"], "optional": []}

    def validate_input(self, df: pd.DataFrame) -> dict:
        errors: List[str] = []
        warnings: List[str] = []
        for col in ["individual_id", "parent1_id", "parent2_id"]:
            if col not in df.columns:
                errors.append(f"Column '{col}' is required.")
        if len(df) < 2:
            errors.append("At least 2 rows are required.")
        return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _get_ancestors(node: str, graph: "nx.DiGraph") -> Set[str]:  # type: ignore[name-defined]
        """Return all ancestors of a node (predecessors in directed graph)."""
        return set(nx.ancestors(graph, node))

    @staticmethod
    def _get_descendants(node: str, graph: "nx.DiGraph") -> Set[str]:  # type: ignore[name-defined]
        """Return all descendants of a node."""
        return set(nx.descendants(graph, node))

    @staticmethod
    def _generation_depth(node: str, graph: "nx.DiGraph") -> int:  # type: ignore[name-defined]
        """Return the maximum depth (longest path from any root ancestor)."""
        ancestors = list(nx.ancestors(graph, node))
        if not ancestors:
            return 0
        # Find roots (nodes with no predecessors)
        roots = [n for n in graph.nodes if graph.in_degree(n) == 0]
        max_depth = 0
        for root in roots:
            if nx.has_path(graph, root, node):
                try:
                    path_len = nx.shortest_path_length(graph, root, node)
                    max_depth = max(max_depth, path_len)
                except nx.NetworkXNoPath:
                    continue
        return max_depth

    @staticmethod
    def _inbreeding_coefficient(individual: str, graph: "nx.DiGraph") -> float:  # type: ignore[name-defined]
        """
        Wright's path coefficient method for inbreeding coefficient.
        F = sum over common ancestors A: sum over paths [ (0.5)^(L+1) * (1 + F_A) ]
        where L = number of segregation steps in the path through A.
        Simplified: F = sum_{paths} (0.5)^(n_steps)
        """
        parents = list(graph.predecessors(individual))
        if len(parents) < 2:
            return 0.0

        parent1, parent2 = parents[0], parents[1]

        # Find common ancestors
        anc1 = set(nx.ancestors(graph, parent1)) | {parent1}
        anc2 = set(nx.ancestors(graph, parent2)) | {parent2}
        common_ancestors = anc1 & anc2

        F = 0.0
        for ca in common_ancestors:
            # Find all paths from parent1 to ca and parent2 to ca
            try:
                paths1 = list(nx.all_simple_paths(graph, ca, parent1))
            except nx.NetworkXError:
                paths1 = []
            try:
                paths2 = list(nx.all_simple_paths(graph, ca, parent2))
            except nx.NetworkXError:
                paths2 = []
            for p1 in paths1:
                for p2 in paths2:
                    # Steps = len(path) - 1 for each segment
                    n_steps = (len(p1) - 1) + (len(p2) - 1) + 1
                    F += 0.5 ** n_steps
        return round(F, 6)

    # ------------------------------------------------------------------
    # run
    # ------------------------------------------------------------------
    def run(self, df: pd.DataFrame, **params) -> AnalysisResult:  # type: ignore[override]
        df = self._normalize_columns(df)
        validation = self.validate_input(df)
        if not validation["valid"]:
            raise ValueError("; ".join(validation["errors"]))

        analysis_warnings: List[str] = list(validation.get("warnings", []))

        if not HAS_NETWORKX:
            raise ImportError("networkx is required for lineage analysis. Install with: pip install networkx")

        # Build graph
        G: nx.DiGraph = nx.DiGraph()

        for _, row in df.iterrows():
            ind = str(row["individual_id"])
            p1 = str(row["parent1_id"]) if pd.notna(row["parent1_id"]) else None
            p2 = str(row["parent2_id"]) if pd.notna(row["parent2_id"]) else None

            G.add_node(ind)
            if p1 and p1.lower() not in ("nan", "none", ""):
                G.add_node(p1)
                G.add_edge(p1, ind)
            if p2 and p2.lower() not in ("nan", "none", ""):
                G.add_node(p2)
                G.add_edge(p2, ind)

        individuals = list(G.nodes)

        # Ancestry table
        ancestry_rows: List[dict] = []
        inbreeding_rows: List[dict] = []

        for ind in individuals:
            ancestors = self._get_ancestors(ind, G)
            descendants = self._get_descendants(ind, G)
            depth = self._generation_depth(ind, G)
            parents = list(G.predecessors(ind))
            children = list(G.successors(ind))

            ancestry_rows.append({
                "Individual": ind,
                "Parents": ", ".join(parents) if parents else "—",
                "n_ancestors": len(ancestors),
                "n_descendants": len(descendants),
                "Generation depth": depth,
                "Children": ", ".join(children) if children else "—",
            })

            f_coef = self._inbreeding_coefficient(ind, G)
            inbreeding_rows.append({
                "Individual": ind,
                "Inbreeding Coefficient (F)": f_coef,
                "Status": "Inbred" if f_coef > 0 else "Outbred",
            })

        ancestry_df = pd.DataFrame(ancestry_rows)
        inbreeding_df = pd.DataFrame(inbreeding_rows)
        inbreeding_df = inbreeding_df.sort_values("Inbreeding Coefficient (F)", ascending=False).reset_index(drop=True)

        # Pedigree layout for frontend
        try:
            pos = nx.spring_layout(G, seed=42)
            layout_data = {
                "nodes": [
                    {"id": n, "x": round(float(pos[n][0]), 4), "y": round(float(pos[n][1]), 4)}
                    for n in G.nodes
                ],
                "edges": [{"source": u, "target": v} for u, v in G.edges],
            }
        except Exception:
            layout_data = {
                "nodes": [{"id": n, "x": 0.0, "y": i * 0.1} for i, n in enumerate(G.nodes)],
                "edges": [{"source": u, "target": v} for u, v in G.edges],
            }

        tables = [
            self._build_table("Ancestry Summary", ancestry_df),
            self._build_table("Inbreeding Coefficients (Wright's Path Method)", inbreeding_df),
        ]

        chart_specs = [
            ChartSpec(
                name="pedigree_tree",
                title="Pedigree Network Graph",
                chart_type="network",
                data=layout_data,
                figsize=(14, 10),
            )
        ]

        return AnalysisResult(
            analysis_type="lineage_analysis",
            summary_stats={
                "n_individuals": len(individuals),
                "n_edges": G.number_of_edges(),
                "n_inbred": int((inbreeding_df["Inbreeding Coefficient (F)"] > 0).sum()),
                "max_inbreeding": float(inbreeding_df["Inbreeding Coefficient (F)"].max()),
                "mean_inbreeding": round(float(inbreeding_df["Inbreeding Coefficient (F)"].mean()), 6),
            },
            tables=tables,
            chart_specs=chart_specs,
            interpretation_data={
                "has_cycles": not nx.is_directed_acyclic_graph(G),
            },
            warnings=analysis_warnings + (
                ["Pedigree graph contains cycles, which is biologically unusual."]
                if not nx.is_directed_acyclic_graph(G)
                else []
            ),
        )
