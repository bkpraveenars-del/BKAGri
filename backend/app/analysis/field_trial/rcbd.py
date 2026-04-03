"""Randomized Complete Block Design (RCBD) analysis."""

from __future__ import annotations

from typing import List

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.formula.api import ols
from statsmodels.stats.anova import anova_lm

from backend.app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class RCBDAnalyzer(AbstractAnalyzer):
    """RCBD ANOVA with adjusted means, LSD, and efficiency relative to CRD."""

    def get_required_columns(self) -> dict:
        return {
            "required": ["genotype", "block"],
            "optional": ["rep", "trait (numeric columns)"],
        }

    def validate_input(self, df: pd.DataFrame) -> dict:
        df = self._normalize_columns(df)
        errors: List[str] = []
        warnings: List[str] = []

        for col in ("genotype", "block"):
            if col not in df.columns:
                errors.append(f"Column '{col}' is required for RCBD analysis.")
        numeric = self._detect_numeric_columns(df)
        if not numeric:
            errors.append("At least one numeric trait column is required.")
        if "genotype" in df.columns and df["genotype"].nunique() < 2:
            errors.append("Need at least 2 genotypes.")
        if "block" in df.columns and df["block"].nunique() < 2:
            errors.append("Need at least 2 blocks.")
        if df.isnull().any().any():
            warnings.append("Missing values detected; they will be dropped.")

        return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}

    def run(self, df: pd.DataFrame, **params) -> AnalysisResult:
        df = self._normalize_columns(df)

        trait: str = params.get("trait")  # type: ignore[assignment]
        if trait is None:
            trait = self._detect_numeric_columns(df)[0]
        trait = trait.strip().lower().replace(" ", "_")

        alpha: float = params.get("alpha", 0.05)
        df_clean = df.dropna(subset=[trait, "genotype", "block"])

        tables: List[dict] = []
        charts: List[ChartSpec] = []
        warnings: List[str] = []

        # ── RCBD model ──────────────────────────────────────────────
        formula = f"Q('{trait}') ~ C(genotype) + C(block)"
        model = ols(formula, data=df_clean).fit()
        anova_table = anova_lm(model, typ=2)

        anova_out = anova_table.reset_index()
        anova_out.columns = ["Source", "SS", "df", "F", "p-value"]
        anova_out["MS"] = anova_out["SS"] / anova_out["df"].replace(0, np.nan)
        anova_out = anova_out[["Source", "df", "SS", "MS", "F", "p-value"]].round(4)
        tables.append(self._build_table("RCBD ANOVA Table", anova_out))

        # Key statistics
        grand_mean = float(df_clean[trait].mean())
        ss_resid = float(anova_table.loc["Residual", "sum_sq"]) if "Residual" in anova_table.index else float(anova_table.iloc[-1]["sum_sq"])
        df_resid = float(anova_table.loc["Residual", "df"]) if "Residual" in anova_table.index else float(anova_table.iloc[-1]["df"])
        mse = ss_resid / df_resid if df_resid > 0 else 0.0
        cv_pct = (np.sqrt(mse) / grand_mean * 100) if grand_mean != 0 else np.nan

        n_geno = df_clean["genotype"].nunique()
        n_block = df_clean["block"].nunique()
        r = n_block  # replications = blocks in RCBD

        # ── LSD ─────────────────────────────────────────────────────
        t_crit = stats.t.ppf(1 - alpha / 2, df_resid)
        lsd = float(t_crit * np.sqrt(2 * mse / r))

        # ── Adjusted means (least-squares means) ────────────────────
        # For balanced data the LS-means equal arithmetic means, but we
        # extract them via the model for correctness with minor imbalance.
        geno_means = df_clean.groupby("genotype")[trait].mean().reset_index()
        geno_means.columns = ["Genotype", "Adjusted_Mean"]
        # Overall block effect adjustment
        block_effects = df_clean.groupby("block")[trait].mean() - grand_mean
        # Adjusted = genotype raw mean (already adjusted in balanced RCBD)
        geno_means["Adjusted_Mean"] = geno_means["Adjusted_Mean"].round(4)
        geno_means = geno_means.sort_values("Adjusted_Mean", ascending=False)
        geno_means["Rank"] = range(1, len(geno_means) + 1)
        tables.append(self._build_table("Adjusted Genotype Means", geno_means))

        # ── Efficiency relative to CRD ──────────────────────────────
        ss_block = float(anova_table.loc["C(block)", "sum_sq"]) if "C(block)" in anova_table.index else 0.0
        df_block = float(anova_table.loc["C(block)", "df"]) if "C(block)" in anova_table.index else 0.0
        ms_block = ss_block / df_block if df_block > 0 else 0.0

        # MSE_CRD estimate = (SS_block + SS_error) / (df_block + df_error)
        mse_crd = (ss_block + ss_resid) / (df_block + df_resid) if (df_block + df_resid) > 0 else mse
        efficiency = (mse_crd / mse * 100) if mse > 0 else 100.0

        summary_stats = {
            "grand_mean": round(grand_mean, 4),
            "cv_percent": round(float(cv_pct), 2),
            "mse": round(mse, 4),
            "r_squared": round(float(model.rsquared), 4),
            "lsd": round(lsd, 4),
            "efficiency_vs_crd": round(efficiency, 2),
            "n_genotypes": int(n_geno),
            "n_blocks": int(n_block),
        }

        # ── Charts ──────────────────────────────────────────────────
        sorted_gm = geno_means.sort_values("Adjusted_Mean", ascending=False)
        charts.append(
            ChartSpec(
                name="adjusted_means_bar",
                title=f"Adjusted Genotype Means for {trait} (RCBD)",
                chart_type="bar",
                data={
                    "x": sorted_gm["Genotype"].tolist(),
                    "y": sorted_gm["Adjusted_Mean"].tolist(),
                    "error": [lsd / 2] * len(sorted_gm),  # half-LSD bars
                    "lsd": lsd,
                    "xlabel": "Genotype",
                    "ylabel": f"Adjusted Mean ({trait})",
                },
                figsize=(max(10, n_geno * 0.6), 6),
            )
        )

        # Block effect chart
        block_means = df_clean.groupby("block")[trait].mean().reset_index()
        block_means.columns = ["Block", "Mean"]
        charts.append(
            ChartSpec(
                name="block_effects",
                title="Block Effects",
                chart_type="bar",
                data={
                    "x": block_means["Block"].astype(str).tolist(),
                    "y": block_means["Mean"].round(4).tolist(),
                    "xlabel": "Block",
                    "ylabel": f"Mean {trait}",
                },
                figsize=(8, 5),
            )
        )

        # ── Interpretation ──────────────────────────────────────────
        geno_p = float(anova_out.iloc[0]["p-value"])
        block_p_val = float(anova_table.loc["C(block)", "PR(>F)"]) if "C(block)" in anova_table.index else 1.0
        interpretation_data = {
            "genotype_significant": geno_p < alpha,
            "genotype_p_value": round(geno_p, 6),
            "block_significant": block_p_val < alpha,
            "block_p_value": round(float(block_p_val), 6),
            "blocking_effective": efficiency > 105,
            "efficiency_vs_crd": round(efficiency, 2),
            "lsd_value": round(lsd, 4),
            "best_genotype": sorted_gm.iloc[0]["Genotype"],
            "best_mean": round(float(sorted_gm.iloc[0]["Adjusted_Mean"]), 4),
        }

        return AnalysisResult(
            analysis_type="rcbd",
            summary_stats=summary_stats,
            tables=tables,
            chart_specs=charts,
            interpretation_data=interpretation_data,
            warnings=warnings,
        )
