"""Partial Diallel Analysis (Kempthorne & Curnow approach)."""
import numpy as np
import pandas as pd
from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class PartialDiallelAnalyzer(AbstractAnalyzer):
    def get_required_columns(self):
        return {"required": ["parent_i", "parent_j", "rep"]}

    def validate_input(self, df):
        errors = []
        for c in ["parent_i", "parent_j"]:
            if c not in df.columns:
                errors.append(f"Missing: '{c}'")
        return {"valid": len(errors) == 0, "errors": errors, "warnings": [
            "Partial diallel: GCA only estimable; SCA requires full design."]}

    def run(self, df: pd.DataFrame, trait: str = None, **params) -> AnalysisResult:
        df = df.copy()
        nums = [c for c in df.select_dtypes(include=np.number).columns if c != "rep"]
        trait = trait or nums[0]
        df["parent_i"] = df["parent_i"].astype(str)
        df["parent_j"] = df["parent_j"].astype(str)

        # Cross means
        cross_means = df.groupby(["parent_i", "parent_j"])[trait].mean().reset_index()
        cross_means.columns = ["parent_i", "parent_j", "mean"]

        all_parents = sorted(set(cross_means["parent_i"]) | set(cross_means["parent_j"]))
        p = len(all_parents)
        parent_idx = {parent: i for i, parent in enumerate(all_parents)}

        # Design matrix: each row is a cross, each column is a parent indicator (1 if parent in cross)
        n_crosses = len(cross_means)
        X = np.zeros((n_crosses, p))
        y = cross_means["mean"].values
        for k, row in cross_means.iterrows():
            i, j = parent_idx[row["parent_i"]], parent_idx[row["parent_j"]]
            X[k - cross_means.index[0], i] = 1
            X[k - cross_means.index[0], j] = 1

        # WLS (equal weights) for GCA
        beta, residuals, rank, sv = np.linalg.lstsq(X.T @ X, X.T @ y, rcond=None)
        y_pred = X @ beta
        ss_res = np.sum((y - y_pred) ** 2)
        ms_res = ss_res / max(n_crosses - rank, 1)
        se_gca = np.sqrt(ms_res * np.diag(np.linalg.pinv(X.T @ X)))

        gca_rows = [[parent, round(float(beta[i]), 4), round(float(se_gca[i]), 4)]
                    for i, parent in enumerate(all_parents)]

        # Cross performance heatmap
        heatmap_matrix = pd.DataFrame(index=all_parents, columns=all_parents, dtype=float)
        for _, row in cross_means.iterrows():
            heatmap_matrix.loc[row["parent_i"], row["parent_j"]] = row["mean"]
        heatmap_vals = heatmap_matrix.values.tolist()

        tables = [
            {"title": "GCA Effects", "columns": ["Parent", "GCA Effect", "SE"],
             "rows": gca_rows},
            {"title": "Cross Performance", "columns": ["parent_i", "parent_j", "Mean"],
             "rows": cross_means.round(4).values.tolist()}
        ]
        chart_specs = [
            ChartSpec(name="gca_bar", title="GCA Effects per Parent",
                      chart_type="bar",
                      data={"labels": all_parents,
                            "values": [round(float(beta[i]), 4) for i in range(p)],
                            "errors": [round(float(se_gca[i]), 4) for i in range(p)]}, figsize=(10, 5)),
            ChartSpec(name="cross_heatmap", title="Cross Performance Heatmap",
                      chart_type="heatmap",
                      data={"matrix": heatmap_vals, "row_labels": all_parents,
                            "col_labels": all_parents}, figsize=(8, 7))
        ]
        return AnalysisResult(
            analysis_type="partial_diallel",
            summary_stats={"n_parents": p, "n_crosses": n_crosses,
                            "gca_range": [round(float(min(beta)), 4), round(float(max(beta)), 4)]},
            tables=tables, chart_specs=chart_specs,
            interpretation_data={"gca_effects": dict(zip(all_parents, beta.tolist()))},
            metadata={"trait": trait, "n_parents": p, "n_crosses": n_crosses}
        )
