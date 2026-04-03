"""GGE (Genotype + Genotype-by-Environment) biplot analysis."""

from typing import List

import numpy as np
import pandas as pd
from scipy.spatial import ConvexHull

from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class GGEAnalyzer(AbstractAnalyzer):
    """GGE biplot analysis with which-won-where polygon."""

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
                errors.append("At least 3 genotypes required for GGE analysis.")
            if n_env < 3:
                errors.append("At least 3 environments required for GGE analysis.")
            if not pd.api.types.is_numeric_dtype(df["yield"]):
                errors.append("'yield' column must be numeric.")
            null_count = df["yield"].isna().sum()
            if null_count > 0:
                warnings.append(f"{null_count} missing yield values will be dropped.")
        return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}

    def run(self, df: pd.DataFrame, **params) -> AnalysisResult:
        df = self._normalize_columns(df)
        df = df.dropna(subset=["yield"])

        scaling = params.get("scaling", "tester")  # "tester" = form 2

        # Build GxE mean matrix
        ge_means = df.groupby(["genotype", "environment"])["yield"].mean().unstack()
        genotypes = list(ge_means.index)
        environments = list(ge_means.columns)
        Y = ge_means.values.astype(float)

        g, e = Y.shape
        env_means = np.nanmean(Y, axis=0)

        # GGE matrix: center by environment means only
        GGE = Y - env_means[None, :]

        # SVD
        U, S, Vt = np.linalg.svd(GGE, full_matrices=False)

        explained_ss = S ** 2
        total_ss = np.sum(explained_ss)
        pct_explained = (explained_ss / total_ss * 100) if total_ss > 0 else explained_ss * 0

        # Form 2 scaling (tester-centered): genotype scores absorb singular values,
        # environment scores are unit vectors
        if scaling == "tester":
            geno_scores = U[:, :2] * S[:2][None, :]
            env_scores = Vt[:2, :].T
        else:
            # Symmetric scaling
            sqrt_s = np.sqrt(S[:2])
            geno_scores = U[:, :2] * sqrt_s[None, :]
            env_scores = Vt[:2, :].T * sqrt_s[None, :]

        # Which-won-where polygon via convex hull on genotype scores
        polygon_vertices = []
        hull_genotypes = []
        if g >= 3:
            try:
                hull = ConvexHull(geno_scores)
                hull_indices = hull.vertices.tolist()
                polygon_vertices = geno_scores[hull_indices].tolist()
                # Close the polygon
                polygon_vertices.append(polygon_vertices[0])
                hull_genotypes = [genotypes[i] for i in hull_indices]
            except Exception:
                polygon_vertices = []
                hull_genotypes = []

        # Determine which genotype won in each sector
        # The winning genotype for each environment is the closest vertex
        winners = {}
        for j, env in enumerate(environments):
            distances = np.sqrt((geno_scores[:, 0] - env_scores[j, 0]) ** 2 +
                                (geno_scores[:, 1] - env_scores[j, 1]) ** 2)
            # Actually, the winner is the genotype with highest projection onto env vector
            projections = geno_scores[:, 0] * env_scores[j, 0] + geno_scores[:, 1] * env_scores[j, 1]
            winner_idx = np.argmax(projections)
            winners[env] = genotypes[winner_idx]

        # Mean performance and stability from GGE
        # Average environment coordinate (AEC)
        avg_env = np.mean(env_scores, axis=0)
        avg_env_norm = np.sqrt(np.sum(avg_env ** 2))
        if avg_env_norm > 0:
            aec_unit = avg_env / avg_env_norm
        else:
            aec_unit = np.array([1.0, 0.0])

        # Project genotype scores onto AEC abscissa (mean) and ordinate (stability)
        geno_mean_proj = geno_scores @ aec_unit
        aec_perp = np.array([-aec_unit[1], aec_unit[0]])
        geno_stability_proj = np.abs(geno_scores @ aec_perp)

        # Genotype table
        geno_rows = []
        for i, geno in enumerate(genotypes):
            geno_rows.append({
                "Genotype": geno,
                "Mean_Yield": round(float(np.nanmean(Y[i, :])), 4),
                "PC1": round(float(geno_scores[i, 0]), 4),
                "PC2": round(float(geno_scores[i, 1]), 4),
                "AEC_Mean": round(float(geno_mean_proj[i]), 4),
                "AEC_Stability": round(float(geno_stability_proj[i]), 4),
            })
        geno_df = pd.DataFrame(geno_rows).sort_values("AEC_Mean", ascending=False)

        # Environment table
        env_rows = []
        for j, env in enumerate(environments):
            env_rows.append({
                "Environment": env,
                "Mean_Yield": round(float(env_means[j]), 4),
                "PC1": round(float(env_scores[j, 0]), 4),
                "PC2": round(float(env_scores[j, 1]), 4),
                "Winner": winners.get(env, ""),
            })
        env_table_df = pd.DataFrame(env_rows)

        # Charts
        charts = [
            ChartSpec(
                name="gge_biplot",
                title="GGE Biplot with Which-Won-Where Polygon",
                chart_type="biplot",
                data={
                    "genotype_labels": genotypes,
                    "genotype_x": geno_scores[:, 0].tolist(),
                    "genotype_y": geno_scores[:, 1].tolist(),
                    "env_labels": environments,
                    "env_x": env_scores[:, 0].tolist(),
                    "env_y": env_scores[:, 1].tolist(),
                    "polygon_vertices": polygon_vertices,
                    "hull_genotypes": hull_genotypes,
                    "x_label": f"PC1 ({pct_explained[0]:.1f}%)",
                    "y_label": f"PC2 ({pct_explained[1]:.1f}%)",
                    "marker_style": {"genotype": "circle", "environment": "arrow"},
                    "aec_abscissa": aec_unit.tolist(),
                },
                figsize=(10, 8),
            ),
        ]

        tables = [
            self._build_table("Genotype GGE Scores", geno_df),
            self._build_table("Environment GGE Scores & Winners", env_table_df),
        ]

        summary_stats = {
            "n_genotypes": g,
            "n_environments": e,
            "pc1_explained_pct": round(float(pct_explained[0]), 2),
            "pc2_explained_pct": round(float(pct_explained[1]), 2),
            "total_biplot_pct": round(float(pct_explained[0] + pct_explained[1]), 2),
            "ideal_genotype": geno_df.iloc[0]["Genotype"],
            "winners": winners,
        }

        interpretation_data = {
            "scaling": scaling,
            "pc_explained": [round(float(p), 2) for p in pct_explained[:2]],
            "top_genotype": geno_df.iloc[0]["Genotype"],
            "most_stable": geno_df.sort_values("AEC_Stability").iloc[0]["Genotype"],
            "winners": winners,
            "hull_genotypes": hull_genotypes,
        }

        return AnalysisResult(
            analysis_type="gge",
            summary_stats=summary_stats,
            tables=tables,
            chart_specs=charts,
            interpretation_data=interpretation_data,
            metadata={"scaling": scaling, "singular_values": S[:2].tolist()},
        )
