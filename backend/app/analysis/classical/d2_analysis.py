"""D² (Mahalanobis distance) analysis module for PHENOVISTA — Tocher clustering + dendrogram."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist, squareform
from scipy.cluster import hierarchy
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA

from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class D2Analyzer(AbstractAnalyzer):
    """Mahalanobis D² analysis with Tocher clustering and trait contribution."""

    def get_required_columns(self) -> dict:
        return {"required": ["genotype"], "optional": ["trait1", "trait2", "..."]}

    def validate_input(self, df: pd.DataFrame) -> dict:
        errors: List[str] = []
        warnings: List[str] = []
        numeric_cols = self._detect_numeric_columns(df)
        if len(numeric_cols) < 2:
            errors.append("At least 2 numeric trait columns are required.")
        if len(df) < 3:
            errors.append("At least 3 observations are required.")
        return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}

    # ------------------------------------------------------------------
    # Tocher clustering
    # ------------------------------------------------------------------
    @staticmethod
    def _tocher_clustering(D2: np.ndarray, labels: List[str]) -> List[List[str]]:
        n = len(labels)
        theta = float(D2[np.triu_indices(n, k=1)].mean())  # mean pairwise D²
        unassigned = list(range(n))
        clusters: List[List[int]] = []

        while unassigned:
            # Find pair with minimum D²
            best_i, best_j, best_d = unassigned[0], -1, np.inf
            for a in unassigned:
                for b in unassigned:
                    if a != b and D2[a, b] < best_d:
                        best_d = D2[a, b]
                        best_i, best_j = a, b

            if best_j == -1:
                # Only one left
                clusters.append([best_i])
                unassigned.remove(best_i)
                continue

            cluster = [best_i, best_j]
            unassigned.remove(best_i)
            unassigned.remove(best_j)

            # Expand cluster while average D² to cluster stays <= theta
            changed = True
            while changed:
                changed = False
                for candidate in list(unassigned):
                    avg_d = float(np.mean([D2[candidate, m] for m in cluster]))
                    if avg_d <= theta:
                        cluster.append(candidate)
                        unassigned.remove(candidate)
                        changed = True

            clusters.append(cluster)

        return [[labels[i] for i in c] for c in clusters]

    # ------------------------------------------------------------------
    # run
    # ------------------------------------------------------------------
    def run(self, df: pd.DataFrame, **params) -> AnalysisResult:  # type: ignore[override]
        df = self._normalize_columns(df)
        validation = self.validate_input(df)
        if not validation["valid"]:
            raise ValueError("; ".join(validation["errors"]))

        analysis_warnings: List[str] = list(validation.get("warnings", []))
        id_col: str = params.get("id_col", None)

        numeric_cols = self._detect_numeric_columns(df)
        # Identify genotype/id column
        if id_col is None:
            non_numeric = [c for c in df.columns if c not in numeric_cols]
            id_col = non_numeric[0] if non_numeric else df.columns[0]

        trait_cols = [c for c in numeric_cols if c != id_col]
        if len(trait_cols) < 2:
            raise ValueError("At least 2 numeric trait columns are required.")

        labels = df[id_col].astype(str).tolist()
        df_traits = df[trait_cols].dropna()
        if len(df_traits) != len(df):
            analysis_warnings.append("Rows with NaN in trait columns were removed.")
            labels = df.loc[df_traits.index, id_col].astype(str).tolist()

        # Standardise
        scaler = StandardScaler()
        X = scaler.fit_transform(df_traits.values)
        n = len(X)

        # Covariance and inverse
        cov = np.cov(X, rowvar=False)
        try:
            cov_inv = np.linalg.inv(cov)
        except np.linalg.LinAlgError:
            cov_inv = np.linalg.pinv(cov)
            analysis_warnings.append("Covariance matrix is singular; pseudo-inverse used for D².")

        # D² matrix
        D2_matrix = cdist(X, X, metric="mahalanobis", VI=cov_inv) ** 2

        # Tocher clustering
        tocher_clusters = self._tocher_clustering(D2_matrix, labels)

        membership: Dict[str, int] = {}
        for cluster_idx, cluster_members in enumerate(tocher_clusters):
            for member in cluster_members:
                membership[member] = cluster_idx + 1

        membership_df = pd.DataFrame([
            {"Genotype": g, "Cluster": membership.get(g, -1)}
            for g in labels
        ])

        # Inter-cluster average D²
        cluster_ids = sorted(set(membership.values()))
        inter_rows: List[list] = []
        for i in cluster_ids:
            for j in cluster_ids:
                members_i = [labels.index(g) for g in labels if membership.get(g) == i]
                members_j = [labels.index(g) for g in labels if membership.get(g) == j]
                if members_i and members_j:
                    dists = [D2_matrix[a, b] for a in members_i for b in members_j if a != b]
                    avg_d2 = float(np.mean(dists)) if dists else 0.0
                    inter_rows.append([f"Cluster {i}", f"Cluster {j}", round(avg_d2, 4)])
        inter_df = pd.DataFrame(inter_rows, columns=["Cluster A", "Cluster B", "Mean D²"])

        # Trait contribution (proportion of trace of cov_inv @ outer products of mean diffs)
        grand_mean = X.mean(axis=0)
        trait_contributions = np.zeros(len(trait_cols))
        for xi in X:
            diff = xi - grand_mean
            outer = np.outer(diff, diff)
            contrib = np.diag(cov_inv @ outer)
            trait_contributions += contrib
        total_contrib = trait_contributions.sum()
        trait_pct = (trait_contributions / total_contrib * 100) if total_contrib > 0 else np.zeros_like(trait_contributions)
        trait_contrib_df = pd.DataFrame({
            "Trait": trait_cols,
            "Contribution": np.round(trait_contributions, 4).tolist(),
            "Contribution (%)": np.round(trait_pct, 2).tolist(),
        })

        # D² matrix table (truncate to first 20 if large)
        display_n = min(n, 20)
        d2_display = pd.DataFrame(
            np.round(D2_matrix[:display_n, :display_n], 4),
            index=labels[:display_n],
            columns=labels[:display_n],
        ).reset_index().rename(columns={"index": "Genotype"})

        # Hierarchical clustering for dendrogram
        linkage_matrix = hierarchy.linkage(squareform(D2_matrix), method="ward")
        dendrogram_data = {
            "linkage": linkage_matrix.tolist(),
            "labels": labels,
        }

        # PCA for 2D scatter
        pca = PCA(n_components=min(2, len(trait_cols)))
        X_pca = pca.fit_transform(X)
        pca_data = {
            "x": X_pca[:, 0].tolist(),
            "y": X_pca[:, 1].tolist() if X_pca.shape[1] > 1 else [0.0] * n,
            "labels": labels,
            "clusters": [membership.get(g, -1) for g in labels],
            "variance_explained": pca.explained_variance_ratio_.tolist(),
        }

        tables = [
            self._build_table(f"D² Matrix (first {display_n} genotypes)", d2_display),
            self._build_table("Cluster Membership (Tocher's Method)", membership_df),
            self._build_table("Inter-Cluster Average D²", inter_df),
            self._build_table("Trait Contribution to Divergence", trait_contrib_df),
        ]

        chart_specs = [
            ChartSpec(
                name="d2_heatmap",
                title="Mahalanobis D² Heatmap",
                chart_type="heatmap",
                data={
                    "labels": labels[:display_n],
                    "values": np.round(D2_matrix[:display_n, :display_n], 4).tolist(),
                },
                figsize=(12, 10),
            ),
            ChartSpec(
                name="dendrogram",
                title="Hierarchical Clustering Dendrogram (Ward's Method)",
                chart_type="dendrogram",
                data=dendrogram_data,
                figsize=(14, 6),
            ),
            ChartSpec(
                name="pca_scatter",
                title="PCA Biplot of Genotypes (Coloured by Cluster)",
                chart_type="scatter",
                data=pca_data,
                figsize=(10, 8),
            ),
        ]

        return AnalysisResult(
            analysis_type="d2_analysis",
            summary_stats={
                "n_genotypes": n,
                "n_traits": len(trait_cols),
                "n_clusters": len(tocher_clusters),
                "theta_threshold": round(float(D2_matrix[np.triu_indices(n, k=1)].mean()), 4),
            },
            tables=tables,
            chart_specs=chart_specs,
            interpretation_data={
                "clusters": {f"Cluster {i+1}": members for i, members in enumerate(tocher_clusters)},
                "trait_contributions": dict(zip(trait_cols, np.round(trait_pct, 2).tolist())),
            },
            warnings=analysis_warnings,
        )
