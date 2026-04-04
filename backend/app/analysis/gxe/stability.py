"""GxE Stability analysis module for PHENOVISTA — Finlay-Wilkinson, Eberhart-Russell, Wricke, Shukla."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from scipy import stats

from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class StabilityAnalyzer(AbstractAnalyzer):
    """Genotype stability analysis across environments using multiple regression-based methods."""

    def get_required_columns(self) -> dict:
        return {"required": ["genotype", "environment", "trait"], "optional": []}

    def validate_input(self, df: pd.DataFrame) -> dict:
        errors: List[str] = []
        warnings: List[str] = []
        for col in ["genotype", "environment", "trait"]:
            if col not in df.columns:
                errors.append(f"Column '{col}' is required.")
        if "trait" in df.columns and not pd.api.types.is_numeric_dtype(df["trait"]):
            errors.append("Column 'trait' must be numeric.")
        if len(df) < 4:
            errors.append("At least 4 rows are required.")
        return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}

    # ------------------------------------------------------------------
    # run
    # ------------------------------------------------------------------
    def run(self, df: pd.DataFrame, **params) -> AnalysisResult:  # type: ignore[override]
        df = self._normalize_columns(df)
        validation = self.validate_input(df)
        if not validation["valid"]:
            raise ValueError("; ".join(validation["errors"]))

        analysis_warnings: List[str] = list(validation.get("warnings", []))
        trait_col: str = params.get("trait_col", "trait")
        geno_col: str = "genotype"
        env_col: str = "environment"

        df = df[[geno_col, env_col, trait_col]].dropna()
        df[trait_col] = df[trait_col].astype(float)

        # ── Means ──────────────────────────────────────────────────────
        # Cell means (averaged over reps if any)
        cell_means = df.groupby([geno_col, env_col])[trait_col].mean().reset_index()
        cell_means.rename(columns={trait_col: "cell_mean"}, inplace=True)

        pivot = cell_means.pivot(index=geno_col, columns=env_col, values="cell_mean")
        genotypes = pivot.index.tolist()
        environments = pivot.columns.tolist()
        G = len(genotypes)
        E = len(environments)

        if G < 2 or E < 2:
            raise ValueError("At least 2 genotypes and 2 environments are required.")

        geno_means = pivot.mean(axis=1)             # Yi.
        env_means = pivot.mean(axis=0)              # Y.j
        grand_mean = float(pivot.values[~np.isnan(pivot.values)].mean())  # Y..

        # ── Finlay-Wilkinson ───────────────────────────────────────────
        fw_rows: List[dict] = []
        for geno in genotypes:
            y_vec = pivot.loc[geno].dropna()
            x_vec = env_means[y_vec.index]
            if len(y_vec) < 2:
                analysis_warnings.append(f"Genotype '{geno}' has fewer than 2 environments; FW skipped.")
                continue
            slope, intercept, r_val, p_val, se_slope = stats.linregress(x_vec.values, y_vec.values)
            fw_rows.append({
                "Genotype": geno,
                "Mean": round(float(geno_means[geno]), 4),
                "bi (FW slope)": round(float(slope), 4),
                "Intercept": round(float(intercept), 4),
                "R²": round(float(r_val ** 2), 4),
                "p (slope)": round(float(p_val), 4),
            })

        fw_df = pd.DataFrame(fw_rows)

        # ── Eberhart-Russell S²di ──────────────────────────────────────
        er_rows: List[dict] = []
        for geno in genotypes:
            y_vec = pivot.loc[geno].dropna()
            x_vec = env_means[y_vec.index]
            if len(y_vec) < 3:
                continue
            slope, intercept, _, _, _ = stats.linregress(x_vec.values, y_vec.values)
            fitted = intercept + slope * x_vec.values
            deviations = y_vec.values - fitted
            s2di = float(np.sum(deviations ** 2) / (len(y_vec) - 2))
            er_rows.append({
                "Genotype": geno,
                "Mean": round(float(geno_means[geno]), 4),
                "bi (ER)": round(float(slope), 4),
                "S²di": round(s2di, 6),
                "S²di status": "stable" if s2di < 0.01 else "unstable",
            })
        er_df = pd.DataFrame(er_rows) if er_rows else pd.DataFrame(columns=["Genotype", "bi (ER)", "S²di"])

        # ── Wricke's Ecovalence ────────────────────────────────────────
        wricke_rows: List[dict] = []
        for geno in genotypes:
            wi = 0.0
            for env in environments:
                if geno in pivot.index and env in pivot.columns and not np.isnan(pivot.loc[geno, env]):
                    yij = pivot.loc[geno, env]
                    yi_dot = float(geno_means[geno])
                    y_dot_j = float(env_means[env])
                    wi += (yij - yi_dot - y_dot_j + grand_mean) ** 2
            wricke_rows.append({"Genotype": geno, "Wi (Ecovalence)": round(wi, 4)})
        wricke_df = pd.DataFrame(wricke_rows)
        total_w = wricke_df["Wi (Ecovalence)"].sum()
        wricke_df["Wi (%)"] = (wricke_df["Wi (Ecovalence)"] / total_w * 100).round(2) if total_w > 0 else 0.0

        # ── Shukla's Stability Variance ────────────────────────────────
        shukla_rows: List[dict] = []
        W_total = float(wricke_df["Wi (Ecovalence)"].sum())
        for row in wricke_rows:
            geno = row["Genotype"]
            wi = row["Wi (Ecovalence)"]
            # σ²i = [G*(G-1)*Wi - W_total] / [(E-1)*(G-1)*(G-2)]
            denom = (E - 1) * (G - 1) * (G - 2)
            sigma2i = (G * (G - 1) * wi - W_total) / denom if denom > 0 else 0.0
            shukla_rows.append({"Genotype": geno, "σ²i (Shukla)": round(sigma2i, 6)})
        shukla_df = pd.DataFrame(shukla_rows)

        # ── Combined stability table ───────────────────────────────────
        stability_df = wricke_df.merge(shukla_df, on="Genotype")
        if not fw_df.empty:
            stability_df = stability_df.merge(
                fw_df[["Genotype", "Mean", "bi (FW slope)"]],
                on="Genotype", how="left"
            )
        else:
            stability_df["Mean"] = [round(float(geno_means[g]), 4) for g in stability_df["Genotype"]]
        stability_df = stability_df.sort_values("Mean", ascending=False).reset_index(drop=True)

        # ── Regression chart data (FW lines) ──────────────────────────
        env_mean_vals = [float(env_means[e]) for e in environments]
        fw_line_data: List[dict] = []
        for row in fw_rows:
            geno = row["Genotype"]
            slope = row["bi (FW slope)"]
            intercept = row["Intercept"]
            y_line = [round(intercept + slope * x, 4) for x in env_mean_vals]
            fw_line_data.append({"genotype": geno, "x": env_mean_vals, "y": y_line})

        # Scatter: mean yield vs ecovalence
        scatter_stability = {
            "genotypes": stability_df["Genotype"].tolist(),
            "means": stability_df["Mean"].tolist() if "Mean" in stability_df.columns else [],
            "ecovalence": stability_df["Wi (Ecovalence)"].tolist(),
        }

        tables = [
            self._build_table("Ranked Stability Summary", stability_df),
            self._build_table("Finlay-Wilkinson Regression", fw_df) if not fw_df.empty
            else self._build_table("Finlay-Wilkinson Regression", pd.DataFrame(columns=["Genotype"])),
            self._build_table("Eberhart-Russell Deviation Statistics", er_df),
            self._build_table("Wricke's Ecovalence", wricke_df),
            self._build_table("Shukla's Stability Variance", shukla_df),
        ]

        chart_specs = [
            ChartSpec(
                name="mean_vs_stability",
                title="Mean Yield vs Ecovalence (Wi)",
                chart_type="scatter",
                data=scatter_stability,
                figsize=(10, 7),
            ),
            ChartSpec(
                name="fw_regression_lines",
                title="Finlay-Wilkinson Regression Lines per Genotype",
                chart_type="line",
                data={
                    "x_label": "Environment Mean",
                    "y_label": "Genotype Performance",
                    "lines": fw_line_data,
                    "env_means": {str(e): round(float(env_means[e]), 4) for e in environments},
                },
                figsize=(12, 7),
            ),
        ]

        return AnalysisResult(
            analysis_type="stability_analysis",
            summary_stats={
                "n_genotypes": G,
                "n_environments": E,
                "grand_mean": round(grand_mean, 4),
            },
            tables=tables,
            chart_specs=chart_specs,
            interpretation_data={
                "most_stable_genotype": stability_df.iloc[stability_df["Wi (Ecovalence)"].argmin()]["Genotype"]
                if not stability_df.empty else None,
            },
            warnings=analysis_warnings,
        )
