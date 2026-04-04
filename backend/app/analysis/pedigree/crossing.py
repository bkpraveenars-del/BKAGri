"""Crossing records analysis and expected segregation."""
import numpy as np
import pandas as pd
import networkx as nx
from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class CrossingAnalyzer(AbstractAnalyzer):
    def get_required_columns(self):
        return {"required": ["individual_id", "parent1_id", "parent2_id"],
                "optional": ["generation", "cross_date", "notes"]}

    def validate_input(self, df):
        errors = []
        for c in ["individual_id", "parent1_id", "parent2_id"]:
            if c not in df.columns:
                errors.append(f"Missing: '{c}'")
        return {"valid": len(errors) == 0, "errors": errors, "warnings": []}

    def run(self, df: pd.DataFrame, **params) -> AnalysisResult:
        df = df.copy().fillna("")
        df["individual_id"] = df["individual_id"].astype(str)
        df["parent1_id"] = df["parent1_id"].astype(str)
        df["parent2_id"] = df["parent2_id"].astype(str)

        # Build crossing summary
        n_crosses = len(df)
        founders = df[(df["parent1_id"] == "") | (df["parent1_id"] == "nan") |
                      (df["parent2_id"] == "") | (df["parent2_id"] == "nan")]
        n_founders = len(founders)

        # Generation detection
        gen_col = "generation" if "generation" in df.columns else None
        gen_summary = {}
        if gen_col:
            gen_summary = df[gen_col].value_counts().to_dict()

        # Expected Mendelian segregation ratios for F2
        seg_ratios = {
            "F2 (1 gene, qualitative)": {"AA:Aa:aa": "1:2:1", "dominant:recessive": "3:1"},
            "F2 (2 genes, independent)": {"phenotypic ratio": "9:3:3:1"},
            "BC1 (backcross to P1)": {"Aa:aa": "1:1"},
            "BC2 (backcross to P2)": {"AA:Aa": "1:1"},
        }

        # Heterozygosity decay per generation of selfing
        self_table = []
        for n_self in range(0, 8):
            het = (0.5 ** n_self) * 100
            self_table.append([f"F{n_self + 1}" if n_self > 0 else "F1", f"{het:.2f}%"])

        cross_rows = df[["individual_id", "parent1_id", "parent2_id"] +
                        (["cross_date"] if "cross_date" in df.columns else []) +
                        (["notes"] if "notes" in df.columns else [])].values.tolist()

        tables = [
            {"title": "Crossing Records",
             "columns": ["Individual", "Parent 1", "Parent 2"] +
                        (["Cross Date"] if "cross_date" in df.columns else []) +
                        (["Notes"] if "notes" in df.columns else []),
             "rows": cross_rows},
            {"title": "Expected Segregation Ratios",
             "columns": ["Generation/Cross Type", "Ratio Type", "Expected Ratio"],
             "rows": [[gen_type, ratio_name, ratio_val]
                      for gen_type, ratios in seg_ratios.items()
                      for ratio_name, ratio_val in ratios.items()]},
            {"title": "Heterozygosity by Selfing Generation",
             "columns": ["Generation", "Expected Heterozygosity"],
             "rows": self_table}
        ]

        chart_specs = [
            ChartSpec(name="het_decay", title="Expected Heterozygosity by Selfing Generation",
                      chart_type="line",
                      data={"x": list(range(1, 9)),
                            "lines": {"Heterozygosity (%)": [round((0.5 ** n) * 100, 2) for n in range(8)]}},
                      figsize=(8, 5))
        ]

        return AnalysisResult(
            analysis_type="pedigree_crossing",
            summary_stats={"n_crosses": n_crosses, "n_founders": n_founders,
                            "generations": gen_summary},
            tables=tables, chart_specs=chart_specs,
            interpretation_data={"n_crosses": n_crosses, "n_founders": n_founders},
            metadata={"n_individuals": n_crosses}
        )
