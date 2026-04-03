"""One-way and two-way ANOVA with Tukey HSD mean separation for field trials."""

from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.formula.api import ols
from statsmodels.stats.anova import anova_lm
from statsmodels.stats.multicomp import pairwise_tukeyhsd

from backend.app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class ANOVAAnalyzer(AbstractAnalyzer):
    """One-way or two-way ANOVA with Tukey HSD post-hoc."""

    def get_required_columns(self) -> dict:
        return {
            "required": ["genotype", "trait (at least one numeric column)"],
            "optional": ["environment", "rep"],
        }

    # ── validation ──────────────────────────────────────────────────
    def validate_input(self, df: pd.DataFrame) -> dict:
        df = self._normalize_columns(df)
        errors: List[str] = []
        warnings: List[str] = []

        if "genotype" not in df.columns:
            errors.append("Column 'genotype' is required.")
        numeric_cols = self._detect_numeric_columns(df)
        if not numeric_cols:
            errors.append("At least one numeric trait column is required.")
        if "genotype" in df.columns and df["genotype"].nunique() < 2:
            errors.append("Need at least 2 genotypes for ANOVA.")

        if df.isnull().any().any():
            warnings.append("Dataset contains missing values; they will be dropped row-wise.")

        return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}

    # ── main entry ──────────────────────────────────────────────────
    def run(self, df: pd.DataFrame, **params) -> AnalysisResult:
        df = self._normalize_columns(df)

        trait: str = params.get("trait")  # type: ignore[assignment]
        if trait is None:
            numeric = self._detect_numeric_columns(df)
            trait = numeric[0]
        trait = trait.strip().lower().replace(" ", "_")

        alpha: float = params.get("alpha", 0.05)
        two_way: bool = "environment" in df.columns

        df_clean = df.dropna(subset=[trait, "genotype"])
        if two_way:
            df_clean = df_clean.dropna(subset=["environment"])

        tables: List[dict] = []
        charts: List[ChartSpec] = []
        warnings: List[str] = []

        # ── fit model ───────────────────────────────────────────────
        if two_way:
            formula = f"Q('{trait}') ~ C(genotype) + C(environment) + C(genotype):C(environment)"
        else:
            formula = f"Q('{trait}') ~ C(genotype)"

        model = ols(formula, data=df_clean).fit()
        anova_table = anova_lm(model, typ=2)

        # Build nice ANOVA table
        anova_df = anova_table.reset_index()
        anova_df.columns = ["Source", "SS", "df", "F", "p-value"]
        anova_df["MS"] = anova_df["SS"] / anova_df["df"].replace(0, np.nan)
        anova_df = anova_df[["Source", "df", "SS", "MS", "F", "p-value"]]
        anova_df = anova_df.round(4)
        tables.append(self._build_table("ANOVA Table", anova_df))

        # Summary statistics
        grand_mean = df_clean[trait].mean()
        ss_resid = anova_table.loc["Residual", "sum_sq"] if "Residual" in anova_table.index else anova_table.iloc[-1]["sum_sq"]
        df_resid = anova_table.loc["Residual", "df"] if "Residual" in anova_table.index else anova_table.iloc[-1]["df"]
        mse = ss_resid / df_resid if df_resid > 0 else 0.0
        cv_pct = (np.sqrt(mse) / grand_mean * 100) if grand_mean != 0 else np.nan
        r_squared = model.rsquared

        summary_stats = {
            "grand_mean": round(float(grand_mean), 4),
            "r_squared": round(float(r_squared), 4),
            "cv_percent": round(float(cv_pct), 2),
            "mse": round(float(mse), 4),
            "n_genotypes": int(df_clean["genotype"].nunique()),
            "n_observations": int(len(df_clean)),
        }

        # ── genotype means ──────────────────────────────────────────
        geno_means = (
            df_clean.groupby("genotype")[trait]
            .agg(["mean", "std", "count"])
            .reset_index()
        )
        geno_means.columns = ["Genotype", "Mean", "Std", "N"]
        geno_means["SE"] = geno_means["Std"] / np.sqrt(geno_means["N"])
        geno_means = geno_means.sort_values("Mean", ascending=False).round(4)
        tables.append(self._build_table("Genotype Means", geno_means))

        # ── Tukey HSD ───────────────────────────────────────────────
        tukey = pairwise_tukeyhsd(
            df_clean[trait].values,
            df_clean["genotype"].values,
            alpha=alpha,
        )
        tukey_df = pd.DataFrame(
            data=tukey._results_table.data[1:],
            columns=tukey._results_table.data[0],
        )
        tables.append(self._build_table("Tukey HSD Pairwise Comparisons", tukey_df))

        # ── letter groupings ────────────────────────────────────────
        letters = self._compact_letter_display(tukey, df_clean, trait)
        letters_df = pd.DataFrame(
            list(letters.items()), columns=["Genotype", "Group"]
        )
        letters_df = letters_df.merge(
            geno_means[["Genotype", "Mean"]], on="Genotype"
        ).sort_values("Mean", ascending=False)
        tables.append(self._build_table("Mean Separation (Letter Grouping)", letters_df))

        # ── charts ──────────────────────────────────────────────────
        sorted_gm = geno_means.sort_values("Mean", ascending=False)
        charts.append(
            ChartSpec(
                name="genotype_means_bar",
                title=f"Genotype Means for {trait}",
                chart_type="bar",
                data={
                    "x": sorted_gm["Genotype"].tolist(),
                    "y": sorted_gm["Mean"].tolist(),
                    "error": sorted_gm["SE"].tolist(),
                    "letters": [
                        letters.get(g, "") for g in sorted_gm["Genotype"]
                    ],
                    "xlabel": "Genotype",
                    "ylabel": trait,
                },
                figsize=(max(10, len(sorted_gm) * 0.6), 6),
            )
        )

        if two_way:
            interaction_means = (
                df_clean.groupby(["genotype", "environment"])[trait]
                .mean()
                .unstack(fill_value=np.nan)
            )
            charts.append(
                ChartSpec(
                    name="interaction_heatmap",
                    title=f"Genotype x Environment Interaction for {trait}",
                    chart_type="heatmap",
                    data={
                        "matrix": interaction_means.round(4).values.tolist(),
                        "row_labels": interaction_means.index.tolist(),
                        "col_labels": interaction_means.columns.tolist(),
                        "xlabel": "Environment",
                        "ylabel": "Genotype",
                    },
                )
            )

        # ── interpretation data ─────────────────────────────────────
        geno_p = float(anova_table.iloc[0]["PR(>F)"]) if "PR(>F)" in anova_table.columns else float(anova_df.iloc[0]["p-value"])
        interpretation_data = {
            "genotype_significant": geno_p < alpha,
            "genotype_p_value": round(geno_p, 6),
            "alpha": alpha,
            "best_genotype": sorted_gm.iloc[0]["Genotype"],
            "best_mean": round(float(sorted_gm.iloc[0]["Mean"]), 4),
        }

        if two_way and len(anova_df) > 2:
            interaction_row = anova_df[anova_df["Source"].str.contains(":")]
            if not interaction_row.empty:
                int_p = float(interaction_row.iloc[0]["p-value"])
                interpretation_data["interaction_significant"] = int_p < alpha
                interpretation_data["interaction_p_value"] = round(int_p, 6)

        return AnalysisResult(
            analysis_type="anova_two_way" if two_way else "anova_one_way",
            summary_stats=summary_stats,
            tables=tables,
            chart_specs=charts,
            interpretation_data=interpretation_data,
            warnings=warnings,
        )

    # ── compact letter display ──────────────────────────────────────
    @staticmethod
    def _compact_letter_display(
        tukey_result, df: pd.DataFrame, trait: str
    ) -> Dict[str, str]:
        """Generate compact letter display from Tukey HSD result."""
        groups = sorted(df["genotype"].unique())
        means = df.groupby("genotype")[trait].mean()
        groups = sorted(groups, key=lambda g: -means[g])

        reject_matrix: Dict[tuple, bool] = {}
        for row in tukey_result._results_table.data[1:]:
            g1, g2, _, _, rej = row[0], row[1], row[2], row[3], row[4]
            if isinstance(rej, str):
                rej = rej.strip().lower() == "true"
            reject_matrix[(g1, g2)] = bool(rej)
            reject_matrix[(g2, g1)] = bool(rej)

        letters = {}
        current_letter = ord("a")
        assigned = {g: [] for g in groups}

        for g in groups:
            if not assigned[g]:
                letter = chr(current_letter)
                assigned[g].append(letter)
                current_letter += 1

            for g2 in groups:
                if g2 == g:
                    continue
                pair = (g, g2)
                if pair in reject_matrix and not reject_matrix[pair]:
                    # Not significantly different — share a letter
                    shared = False
                    for lt in assigned[g]:
                        if lt in assigned[g2]:
                            shared = True
                            break
                    if not shared:
                        if assigned[g]:
                            assigned[g2].append(assigned[g][-1])

        for g in groups:
            if not assigned[g]:
                assigned[g] = [chr(current_letter)]
                current_letter += 1
            letters[g] = "".join(sorted(set(assigned[g])))

        return letters
