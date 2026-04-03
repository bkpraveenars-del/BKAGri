"""Mixed model analysis: BLUEs, BLUPs, and heritability estimation."""

from __future__ import annotations

from typing import List

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.formula.api import ols
from statsmodels.regression.mixed_linear_model import MixedLM

from backend.app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class MixedModelAnalyzer(AbstractAnalyzer):
    """BLUEs (genotype fixed) and BLUPs (genotype random) with heritability."""

    def get_required_columns(self) -> dict:
        return {
            "required": ["genotype", "trait (at least one numeric column)"],
            "optional": ["rep", "block", "environment"],
        }

    def validate_input(self, df: pd.DataFrame) -> dict:
        df = self._normalize_columns(df)
        errors: List[str] = []
        warnings: List[str] = []

        if "genotype" not in df.columns:
            errors.append("Column 'genotype' is required.")
        numeric = self._detect_numeric_columns(df)
        if not numeric:
            errors.append("At least one numeric trait column is required.")
        if "genotype" in df.columns and df["genotype"].nunique() < 2:
            errors.append("Need at least 2 genotypes.")
        if df.isnull().any().any():
            warnings.append("Missing values will be dropped.")

        return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}

    def run(self, df: pd.DataFrame, **params) -> AnalysisResult:
        df = self._normalize_columns(df)

        trait: str = params.get("trait")  # type: ignore[assignment]
        if trait is None:
            trait = self._detect_numeric_columns(df)[0]
        trait = trait.strip().lower().replace(" ", "_")

        df_clean = df.dropna(subset=[trait, "genotype"])

        tables: List[dict] = []
        charts: List[ChartSpec] = []
        warnings: List[str] = []

        n_geno = df_clean["genotype"].nunique()
        n_obs = len(df_clean)
        grand_mean = float(df_clean[trait].mean())

        # Determine grouping variable for random effects in the mixed model
        grouping_var = None
        for candidate in ("rep", "block", "environment"):
            if candidate in df_clean.columns:
                grouping_var = candidate
                break

        # ── BLUEs: genotype as fixed effect ─────────────────────────
        if grouping_var:
            formula_fixed = f"Q('{trait}') ~ C(genotype) + C({grouping_var})"
        else:
            formula_fixed = f"Q('{trait}') ~ C(genotype)"

        model_fixed = ols(formula_fixed, data=df_clean).fit()

        # Extract least-squares means (BLUEs)
        geno_groups = df_clean.groupby("genotype")
        blues: dict = {}
        for geno, grp in geno_groups:
            blues[geno] = float(grp[trait].mean())

        # A more precise approach: predict for each genotype at average block level
        # For balanced data these coincide with group means.
        blues_df = pd.DataFrame(
            {"Genotype": list(blues.keys()), "BLUE": list(blues.values())}
        ).sort_values("BLUE", ascending=False)
        blues_df["BLUE"] = blues_df["BLUE"].round(4)
        blues_df["Rank"] = range(1, len(blues_df) + 1)
        tables.append(self._build_table("BLUEs (Best Linear Unbiased Estimates)", blues_df))

        # ── BLUPs: genotype as random effect ────────────────────────
        if grouping_var:
            # Mixed model: trait = mu + random(genotype) + fixed(grouping) + error
            exog = pd.get_dummies(df_clean[grouping_var], prefix=grouping_var, drop_first=True).astype(float)
            exog.insert(0, "Intercept", 1.0)
            groups = df_clean["genotype"]

            try:
                mixed_model = MixedLM(
                    endog=df_clean[trait].values,
                    exog=exog.values,
                    groups=groups.values,
                )
                mixed_result = mixed_model.fit(reml=True)
                converged = True
            except Exception as exc:
                warnings.append(f"MixedLM convergence issue: {exc}. Falling back to method-of-moments.")
                converged = False
        else:
            # No grouping variable — fit genotype as random intercept with a dummy group
            exog = np.ones((n_obs, 1))
            groups = df_clean["genotype"]
            try:
                mixed_model = MixedLM(
                    endog=df_clean[trait].values,
                    exog=exog,
                    groups=groups.values,
                )
                mixed_result = mixed_model.fit(reml=True)
                converged = True
            except Exception as exc:
                warnings.append(f"MixedLM convergence issue: {exc}. Falling back to method-of-moments.")
                converged = False

        # Extract BLUPs (random effects)
        if converged:
            random_effects = mixed_result.random_effects  # dict {group: array}
            blups = {
                geno: float(grand_mean + vals.iloc[0]) if hasattr(vals, "iloc") else float(grand_mean + vals[0])
                for geno, vals in random_effects.items()
            }
        else:
            # Fallback: shrinkage estimator
            geno_means_raw = df_clean.groupby("genotype")[trait].mean()
            geno_counts = df_clean.groupby("genotype")[trait].count()
            overall_var = df_clean[trait].var()
            between_var = geno_means_raw.var()
            within_var = max(overall_var - between_var, 0.001)
            shrinkage = between_var / (between_var + within_var / geno_counts)
            blups = {
                g: float(grand_mean + shrinkage[g] * (geno_means_raw[g] - grand_mean))
                for g in geno_means_raw.index
            }

        blups_df = pd.DataFrame(
            {"Genotype": list(blups.keys()), "BLUP": list(blups.values())}
        ).sort_values("BLUP", ascending=False)
        blups_df["BLUP"] = blups_df["BLUP"].round(4)
        blups_df["Rank"] = range(1, len(blups_df) + 1)
        tables.append(self._build_table("BLUPs (Best Linear Unbiased Predictions)", blups_df))

        # ── Variance components & heritability ──────────────────────
        if converged:
            sigma2_e = float(mixed_result.scale)  # residual variance
            # Group (genotype) variance
            cov_re = mixed_result.cov_re
            if hasattr(cov_re, "iloc"):
                sigma2_g = float(cov_re.iloc[0, 0])
            else:
                sigma2_g = float(np.array(cov_re).flat[0])
        else:
            # Method of moments
            geno_means_raw = df_clean.groupby("genotype")[trait].mean()
            r = n_obs / n_geno
            ss_geno = sum((geno_means_raw - grand_mean) ** 2) * r
            ss_total = sum((df_clean[trait] - grand_mean) ** 2)
            ss_error = ss_total - ss_geno
            df_geno = n_geno - 1
            df_error = n_obs - n_geno
            ms_geno = float(ss_geno / df_geno) if df_geno > 0 else 0
            ms_error = float(ss_error / df_error) if df_error > 0 else 0.001
            sigma2_g = max((ms_geno - ms_error) / r, 0)
            sigma2_e = ms_error

        r = n_obs / n_geno  # average replications
        heritability = sigma2_g / (sigma2_g + sigma2_e / r) if (sigma2_g + sigma2_e / r) > 0 else 0.0

        var_components = pd.DataFrame(
            {
                "Component": ["Genotypic (sigma2_g)", "Residual (sigma2_e)", "Heritability (H2)"],
                "Estimate": [round(sigma2_g, 4), round(sigma2_e, 4), round(heritability, 4)],
            }
        )
        tables.append(self._build_table("Variance Components", var_components))

        summary_stats = {
            "grand_mean": round(grand_mean, 4),
            "sigma2_g": round(sigma2_g, 4),
            "sigma2_e": round(sigma2_e, 4),
            "heritability_H2": round(heritability, 4),
            "n_genotypes": int(n_geno),
            "n_observations": int(n_obs),
            "avg_reps": round(r, 2),
        }

        # ── Charts ──────────────────────────────────────────────────
        # BLUPs ranking plot
        sorted_blups = blups_df.sort_values("BLUP", ascending=True)
        charts.append(
            ChartSpec(
                name="blups_ranking",
                title=f"BLUP Ranking for {trait}",
                chart_type="bar",
                data={
                    "x": sorted_blups["Genotype"].tolist(),
                    "y": sorted_blups["BLUP"].tolist(),
                    "orientation": "horizontal",
                    "xlabel": f"BLUP ({trait})",
                    "ylabel": "Genotype",
                    "grand_mean": grand_mean,
                },
                figsize=(10, max(6, n_geno * 0.35)),
            )
        )

        # Variance components bar chart
        charts.append(
            ChartSpec(
                name="variance_components",
                title="Variance Components",
                chart_type="bar",
                data={
                    "x": ["Genotypic (σ²g)", "Residual (σ²e)"],
                    "y": [round(sigma2_g, 4), round(sigma2_e, 4)],
                    "xlabel": "Component",
                    "ylabel": "Variance",
                    "annotation": f"H² = {heritability:.4f}",
                },
                figsize=(8, 5),
            )
        )

        # BLUEs vs BLUPs comparison scatter
        comparison = blues_df.merge(blups_df[["Genotype", "BLUP"]], on="Genotype")
        charts.append(
            ChartSpec(
                name="blues_vs_blups",
                title="BLUEs vs BLUPs",
                chart_type="scatter",
                data={
                    "x": comparison["BLUE"].tolist(),
                    "y": comparison["BLUP"].tolist(),
                    "labels": comparison["Genotype"].tolist(),
                    "xlabel": "BLUE",
                    "ylabel": "BLUP",
                },
                figsize=(8, 8),
            )
        )

        interpretation_data = {
            "heritability": round(heritability, 4),
            "heritability_class": (
                "high" if heritability > 0.6 else "moderate" if heritability > 0.3 else "low"
            ),
            "best_genotype_blue": blues_df.iloc[0]["Genotype"],
            "best_genotype_blup": blups_df.iloc[0]["Genotype"],
            "sigma2_g": round(sigma2_g, 4),
            "sigma2_e": round(sigma2_e, 4),
            "model_converged": converged if grouping_var or not grouping_var else True,
        }

        return AnalysisResult(
            analysis_type="mixed_models",
            summary_stats=summary_stats,
            tables=tables,
            chart_specs=charts,
            interpretation_data=interpretation_data,
            warnings=warnings,
        )
