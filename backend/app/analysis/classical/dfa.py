"""Discriminant Function Analysis (DFA) module for PHENOVISTA."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.metrics import confusion_matrix, classification_report
from sklearn.model_selection import LeaveOneOut, cross_val_score

from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class DFAAnalyzer(AbstractAnalyzer):
    """Linear Discriminant Analysis with Wilks' Lambda, LOO cross-validation, and confusion matrix."""

    def get_required_columns(self) -> dict:
        return {"required": ["group"], "optional": ["trait1", "trait2", "..."]}

    def validate_input(self, df: pd.DataFrame) -> dict:
        errors: List[str] = []
        warnings: List[str] = []
        if "group" not in df.columns:
            errors.append("Column 'group' is required.")
        numeric_cols = self._detect_numeric_columns(df)
        trait_candidates = [c for c in numeric_cols if c != "group"]
        if len(trait_candidates) < 2:
            errors.append("At least 2 numeric trait columns are required.")
        if len(df) < 6:
            errors.append("At least 6 rows are required.")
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
        group_col: str = params.get("group_col", "group")

        numeric_cols = self._detect_numeric_columns(df)
        trait_cols = [c for c in numeric_cols if c != group_col]

        df_clean = df[[group_col] + trait_cols].dropna()
        y = df_clean[group_col].to_numpy()
        X = df_clean[trait_cols].to_numpy(dtype=float)
        groups = np.unique(y)
        n, p = X.shape
        g = len(groups)

        # ── LDA ────────────────────────────────────────────────────────
        lda = LinearDiscriminantAnalysis(solver="svd")
        lda.fit(X, y)
        X_canonical = lda.transform(X)

        # ── Wilks' Lambda (manual) ─────────────────────────────────────
        grand_mean = X.mean(axis=0)
        # Within-group SS matrix (W)
        W = np.zeros((p, p))
        for grp in groups:
            X_grp = X[y == grp]
            diff = X_grp - X_grp.mean(axis=0)
            W += diff.T @ diff
        # Total SS matrix (T)
        diff_total = X - grand_mean
        T_mat = diff_total.T @ diff_total

        try:
            wilks_lambda = float(np.linalg.det(W) / np.linalg.det(T_mat))
        except Exception:
            wilks_lambda = float("nan")
            analysis_warnings.append("Could not compute Wilks' Lambda (singular matrix).")

        # Chi-square approximation: -((n-1-(p+g)/2)) * ln(Λ)
        if not np.isnan(wilks_lambda) and wilks_lambda > 0:
            chi2_stat = -((n - 1 - (p + g) / 2)) * np.log(wilks_lambda)
            df_chi2 = p * (g - 1)
            p_wilks = float(stats.chi2.sf(chi2_stat, df_chi2))
        else:
            chi2_stat = float("nan")
            df_chi2 = p * (g - 1)
            p_wilks = float("nan")

        # ── Discriminant coefficients ──────────────────────────────────
        n_components = X_canonical.shape[1]
        coef_df = pd.DataFrame(
            lda.scalings_,
            index=trait_cols,
            columns=[f"DF{i+1}" for i in range(lda.scalings_.shape[1])],
        ).reset_index().rename(columns={"index": "Trait"})

        # ── Confusion matrix ───────────────────────────────────────────
        y_pred = lda.predict(X)
        cm = confusion_matrix(y, y_pred, labels=groups)
        cm_df = pd.DataFrame(cm, index=[f"Actual_{g}" for g in groups], columns=[f"Pred_{g}" for g in groups])
        cm_df = cm_df.reset_index().rename(columns={"index": "Actual \\ Predicted"})

        clf_report = classification_report(y, y_pred, output_dict=True)
        clf_rows = []
        for cls, metrics in clf_report.items():
            if isinstance(metrics, dict):
                clf_rows.append([cls, round(metrics.get("precision", 0), 4),
                                 round(metrics.get("recall", 0), 4),
                                 round(metrics.get("f1-score", 0), 4),
                                 int(metrics.get("support", 0))])
        clf_df = pd.DataFrame(clf_rows, columns=["Class", "Precision", "Recall", "F1", "Support"])

        # ── LOO cross-validation ───────────────────────────────────────
        loo = LeaveOneOut()
        try:
            loo_scores = cross_val_score(
                LinearDiscriminantAnalysis(solver="svd"), X, y, cv=loo, scoring="accuracy"
            )
            loo_accuracy = float(np.mean(loo_scores))
        except Exception as e:
            loo_accuracy = float("nan")
            analysis_warnings.append(f"LOO cross-validation failed: {e}")

        # Wilks' Lambda summary table
        wilks_df = pd.DataFrame([
            ["Wilks' Lambda (Λ)", round(wilks_lambda, 6) if not np.isnan(wilks_lambda) else "N/A"],
            ["Chi-square statistic", round(chi2_stat, 4) if not np.isnan(chi2_stat) else "N/A"],
            ["df", int(df_chi2)],
            ["p-value", round(p_wilks, 4) if not np.isnan(p_wilks) else "N/A"],
            ["n groups", int(g)],
            ["n variables", int(p)],
            ["n observations", int(n)],
            ["LOO accuracy", round(loo_accuracy, 4) if not np.isnan(loo_accuracy) else "N/A"],
        ], columns=["Metric", "Value"])

        # Canonical scores for scatter
        scatter_data: Dict[str, Any] = {
            "df1": X_canonical[:, 0].tolist(),
            "df2": X_canonical[:, 1].tolist() if n_components > 1 else [0.0] * n,
            "groups": y.tolist(),
            "group_labels": groups.tolist(),
        }

        tables = [
            self._build_table("Discriminant Function Coefficients", coef_df),
            self._build_table("Wilks' Lambda Test", wilks_df),
            self._build_table("Confusion Matrix", cm_df),
            self._build_table("Classification Report", clf_df),
        ]

        chart_specs = [
            ChartSpec(
                name="df_scatter",
                title="DF1 vs DF2 Canonical Scores",
                chart_type="scatter",
                data=scatter_data,
                figsize=(10, 8),
            ),
            ChartSpec(
                name="confusion_heatmap",
                title="Confusion Matrix Heatmap",
                chart_type="heatmap",
                data={
                    "labels": groups.tolist(),
                    "values": cm.tolist(),
                },
                figsize=(8, 6),
            ),
        ]

        return AnalysisResult(
            analysis_type="dfa",
            summary_stats={
                "wilks_lambda": round(wilks_lambda, 6) if not np.isnan(wilks_lambda) else None,
                "chi2": round(chi2_stat, 4) if not np.isnan(chi2_stat) else None,
                "p_wilks": round(p_wilks, 4) if not np.isnan(p_wilks) else None,
                "loo_accuracy": round(loo_accuracy, 4) if not np.isnan(loo_accuracy) else None,
                "n_groups": int(g),
                "n_variables": int(p),
            },
            tables=tables,
            chart_specs=chart_specs,
            interpretation_data={
                "significant_discrimination": (not np.isnan(p_wilks)) and (p_wilks < 0.05),
                "n_discriminant_functions": min(g - 1, p),
            },
            warnings=analysis_warnings,
        )
