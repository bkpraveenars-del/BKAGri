"""AMMI (Additive Main effects and Multiplicative Interaction) analysis."""

from typing import List

import numpy as np
import pandas as pd
from scipy import stats as scipy_stats

from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class AMMIAnalyzer(AbstractAnalyzer):
    """Additive Main effects and Multiplicative Interaction model."""

    def get_required_columns(self) -> dict:
        return {
            "required": ["genotype", "environment", "yield"],
            "optional": ["replication"],
        }

    def validate_input(self, df: pd.DataFrame) -> dict:
        df = self._normalize_columns(df)
        errors: List[str] = []
        warnings: List[str] = []
        for col in self.get_required_columns()["required"]:
            if col not in df.columns:
                errors.append(f"Missing required column: {col}")
        if not errors:
            n_geno = df["genotype"].nunique()
            n_env = df["environment"].nunique()
            if n_geno < 3:
                errors.append("At least 3 genotypes required for AMMI analysis.")
            if n_env < 3:
                errors.append("At least 3 environments required for AMMI analysis.")
            if not pd.api.types.is_numeric_dtype(df["yield"]):
                errors.append("'yield' column must be numeric.")
            null_count = df["yield"].isna().sum()
            if null_count > 0:
                warnings.append(f"{null_count} missing yield values will be dropped.")
        return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}

    def run(self, df: pd.DataFrame, **params) -> AnalysisResult:
        df = self._normalize_columns(df)
        df = df.dropna(subset=["yield"])

        n_ipca = params.get("n_ipca", 2)

        # Build GxE mean matrix
        ge_means = df.groupby(["genotype", "environment"])["yield"].mean().unstack()
        genotypes = list(ge_means.index)
        environments = list(ge_means.columns)
        Y = ge_means.values.astype(float)

        g, e = Y.shape
        grand_mean = np.nanmean(Y)
        geno_means = np.nanmean(Y, axis=1)
        env_means = np.nanmean(Y, axis=0)

        # Interaction matrix D = Yij - Yi. - Y.j + Y..
        D = Y - geno_means[:, None] - env_means[None, :] + grand_mean

        # SVD of interaction matrix
        U, S, Vt = np.linalg.svd(D, full_matrices=False)

        n_components = min(n_ipca, len(S))
        explained_ss = S ** 2
        total_interaction_ss = np.sum(explained_ss)
        pct_explained = (explained_ss / total_interaction_ss * 100) if total_interaction_ss > 0 else explained_ss * 0

        # IPCA scores
        geno_scores = U[:, :n_components] * S[:n_components][None, :]
        env_scores = Vt[:n_components, :].T * S[:n_components][None, :]

        # AMMI Stability Value (ASV)
        if n_components >= 2 and S[1] > 0:
            weight = S[0] / S[1]
            asv = np.sqrt((weight * geno_scores[:, 0]) ** 2 + geno_scores[:, 1] ** 2)
        else:
            asv = np.abs(geno_scores[:, 0])

        # ANOVA table
        df_geno = g - 1
        df_env = e - 1
        df_gxe = df_geno * df_env
        has_reps = "replication" in df.columns
        if has_reps:
            rep_counts = df.groupby(["genotype", "environment"]).size()
            n_total = len(df)
            df_total = n_total - 1
            ss_total = np.sum((df.groupby(["genotype", "environment"])["yield"].apply(
                lambda x: np.sum((x - x.mean()) ** 2)
            )))
            df_error = n_total - g * e
            ms_error = ss_total / df_error if df_error > 0 else 1.0
        else:
            df_error = 0
            ms_error = 1.0

        ss_geno = e * np.sum((geno_means - grand_mean) ** 2)
        ss_env = g * np.sum((env_means - grand_mean) ** 2)
        ss_gxe = np.sum(D ** 2)

        anova_rows = []
        anova_rows.append({
            "Source": "Genotype",
            "DF": df_geno,
            "SS": round(ss_geno, 4),
            "MS": round(ss_geno / df_geno, 4) if df_geno > 0 else 0,
            "F": round((ss_geno / df_geno) / ms_error, 4) if df_geno > 0 and ms_error > 0 else None,
            "p-value": round(1 - scipy_stats.f.cdf((ss_geno / df_geno) / ms_error, df_geno, max(df_error, 1)), 6)
            if df_geno > 0 and ms_error > 0 else None,
        })
        anova_rows.append({
            "Source": "Environment",
            "DF": df_env,
            "SS": round(ss_env, 4),
            "MS": round(ss_env / df_env, 4) if df_env > 0 else 0,
            "F": round((ss_env / df_env) / ms_error, 4) if df_env > 0 and ms_error > 0 else None,
            "p-value": round(1 - scipy_stats.f.cdf((ss_env / df_env) / ms_error, df_env, max(df_error, 1)), 6)
            if df_env > 0 and ms_error > 0 else None,
        })
        anova_rows.append({
            "Source": "G x E Interaction",
            "DF": df_gxe,
            "SS": round(ss_gxe, 4),
            "MS": round(ss_gxe / df_gxe, 4) if df_gxe > 0 else 0,
            "F": round((ss_gxe / df_gxe) / ms_error, 4) if df_gxe > 0 and ms_error > 0 else None,
            "p-value": round(1 - scipy_stats.f.cdf((ss_gxe / df_gxe) / ms_error, df_gxe, max(df_error, 1)), 6)
            if df_gxe > 0 and ms_error > 0 else None,
        })

        # IPCA rows in ANOVA
        for k in range(n_components):
            ipca_df = g + e - 1 - 2 * (k + 1)
            ipca_ss = explained_ss[k]
            ipca_ms = ipca_ss / ipca_df if ipca_df > 0 else 0
            f_val = ipca_ms / ms_error if ms_error > 0 else None
            p_val = round(1 - scipy_stats.f.cdf(f_val, ipca_df, max(df_error, 1)), 6) if f_val is not None else None
            anova_rows.append({
                "Source": f"IPCA{k + 1}",
                "DF": ipca_df,
                "SS": round(float(ipca_ss), 4),
                "MS": round(float(ipca_ms), 4),
                "F": round(float(f_val), 4) if f_val is not None else None,
                "p-value": p_val,
            })

        if has_reps and df_error > 0:
            anova_rows.append({
                "Source": "Error",
                "DF": df_error,
                "SS": round(float(ss_total), 4),
                "MS": round(float(ms_error), 4),
                "F": None,
                "p-value": None,
            })

        anova_df = pd.DataFrame(anova_rows)

        # Genotype stability table
        stability_rows = []
        for i, geno in enumerate(genotypes):
            row = {"Genotype": geno, "Mean": round(float(geno_means[i]), 4), "ASV": round(float(asv[i]), 4)}
            for k in range(n_components):
                row[f"IPCA{k + 1}"] = round(float(geno_scores[i, k]), 4)
            stability_rows.append(row)
        stability_df = pd.DataFrame(stability_rows).sort_values("ASV")

        # Environment scores table
        env_rows = []
        for j, env in enumerate(environments):
            row = {"Environment": env, "Mean": round(float(env_means[j]), 4)}
            for k in range(n_components):
                row[f"IPCA{k + 1}"] = round(float(env_scores[j, k]), 4)
            env_rows.append(row)
        env_df = pd.DataFrame(env_rows)

        # Charts
        charts = []
        if n_components >= 2:
            charts.append(ChartSpec(
                name="ammi_biplot",
                title="AMMI Biplot (IPCA1 vs IPCA2)",
                chart_type="biplot",
                data={
                    "genotype_labels": genotypes,
                    "genotype_x": geno_scores[:, 0].tolist(),
                    "genotype_y": geno_scores[:, 1].tolist(),
                    "env_labels": environments,
                    "env_x": env_scores[:, 0].tolist(),
                    "env_y": env_scores[:, 1].tolist(),
                    "x_label": f"IPCA1 ({pct_explained[0]:.1f}%)",
                    "y_label": f"IPCA2 ({pct_explained[1]:.1f}%)",
                    "marker_style": {"genotype": "circle", "environment": "arrow"},
                },
                figsize=(10, 8),
            ))

        charts.append(ChartSpec(
            name="ammi_stability",
            title="Mean Yield vs AMMI Stability Value",
            chart_type="scatter",
            data={
                "x": [float(geno_means[i]) for i in range(g)],
                "y": asv.tolist(),
                "labels": genotypes,
                "x_label": "Mean Yield",
                "y_label": "AMMI Stability Value (ASV)",
            },
        ))

        tables = [
            self._build_table("ANOVA Table", anova_df),
            self._build_table("Genotype AMMI Scores & Stability", stability_df),
            self._build_table("Environment AMMI Scores", env_df),
        ]

        summary_stats = {
            "grand_mean": round(float(grand_mean), 4),
            "n_genotypes": g,
            "n_environments": e,
            "ss_gxe": round(float(ss_gxe), 4),
            "pct_explained_ipca1": round(float(pct_explained[0]), 2) if len(pct_explained) > 0 else None,
            "pct_explained_ipca2": round(float(pct_explained[1]), 2) if len(pct_explained) > 1 else None,
            "most_stable_genotype": stability_df.iloc[0]["Genotype"],
            "least_stable_genotype": stability_df.iloc[-1]["Genotype"],
        }

        interpretation_data = {
            "grand_mean": grand_mean,
            "gxe_ss_pct": round(float(ss_gxe / (ss_geno + ss_env + ss_gxe) * 100), 2) if (ss_geno + ss_env + ss_gxe) > 0 else 0,
            "top_3_stable": stability_df.head(3)[["Genotype", "Mean", "ASV"]].to_dict("records"),
            "ipca_explained": [round(float(p), 2) for p in pct_explained[:n_components]],
        }

        return AnalysisResult(
            analysis_type="ammi",
            summary_stats=summary_stats,
            tables=tables,
            chart_specs=charts,
            interpretation_data=interpretation_data,
            metadata={"n_ipca": n_components, "singular_values": S[:n_components].tolist()},
        )
