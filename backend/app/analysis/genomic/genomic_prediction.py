"""Genomic prediction module for PHENOVISTA — rrBLUP with 5-fold cross-validation."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.stats import pearsonr
from sklearn.model_selection import KFold

from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class GenomicPredictionAnalyzer(AbstractAnalyzer):
    """Ridge-Regression BLUP (rrBLUP) genomic prediction with REML lambda and 5-fold CV."""

    def get_required_columns(self) -> dict:
        return {"required": ["sample_id", "phenotype"], "optional": ["SNP columns (0/1/2 dosage)"]}

    def validate_input(self, df: pd.DataFrame) -> dict:
        errors: List[str] = []
        warnings: List[str] = []
        if "phenotype" not in df.columns:
            errors.append("Column 'phenotype' is required.")
        elif not pd.api.types.is_numeric_dtype(df["phenotype"]):
            errors.append("Column 'phenotype' must be numeric.")
        numeric_cols = self._detect_numeric_columns(df)
        snp_candidates = [c for c in numeric_cols if c != "phenotype"]
        if len(snp_candidates) < 5:
            errors.append("At least 5 SNP marker columns are required.")
        if len(df) < 15:
            errors.append("At least 15 samples are required for genomic prediction.")
        return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}

    # ------------------------------------------------------------------
    # rrBLUP
    # ------------------------------------------------------------------
    @staticmethod
    def _reml_neg_loglik(log_lambda: float, Z: np.ndarray, y: np.ndarray) -> float:
        """Negative REML log-likelihood for scalar variance ratio λ = σ²_e / σ²_u."""
        lam = float(np.exp(log_lambda))
        n, m = Z.shape
        K = Z @ Z.T / m
        V = K + lam * np.eye(n)
        try:
            sign, logdet = np.linalg.slogdet(V)
            if sign <= 0:
                return 1e10
            V_inv = np.linalg.solve(V, np.eye(n))
            P = V_inv - V_inv @ np.ones((n, 1)) @ np.ones((1, n)) @ V_inv / float(np.ones((1, n)) @ V_inv @ np.ones((n, 1)))
            quad = float(y.T @ P @ y)
            return 0.5 * (logdet + quad)
        except np.linalg.LinAlgError:
            return 1e10

    @staticmethod
    def _rrblup_predict(
        Z_train: np.ndarray, y_train: np.ndarray, Z_test: np.ndarray, lam: float
    ) -> np.ndarray:
        """
        rrBLUP: û = Z'(ZZ' + λI)⁻¹y via direct solve.
        Returns predicted values for Z_test samples.
        """
        n_train, m = Z_train.shape
        A = Z_train @ Z_train.T + lam * np.eye(n_train)
        try:
            alpha = np.linalg.solve(A, y_train)
        except np.linalg.LinAlgError:
            alpha = np.linalg.lstsq(A, y_train, rcond=None)[0]
        u_hat = Z_train.T @ alpha / m
        return Z_test @ u_hat

    # ------------------------------------------------------------------
    # run
    # ------------------------------------------------------------------
    def run(self, df: pd.DataFrame, **params) -> AnalysisResult:  # type: ignore[override]
        df = self._normalize_columns(df)
        validation = self.validate_input(df)
        if not validation["valid"]:
            raise ValueError("; ".join(validation["errors"]))

        analysis_warnings: List[str] = list(validation.get("warnings", []))
        n_folds: int = int(params.get("n_folds", 5))
        n_pcs: int = int(params.get("n_pcs", 0))  # optional PC covariates

        numeric_cols = self._detect_numeric_columns(df)
        snp_cols = [c for c in numeric_cols if c != "phenotype"]
        if "sample_id" in snp_cols:
            snp_cols.remove("sample_id")

        df_clean = df[["phenotype"] + snp_cols].dropna()
        sample_ids = (
            df.loc[df_clean.index, "sample_id"].astype(str).tolist()
            if "sample_id" in df.columns
            else [str(i) for i in df_clean.index]
        )
        y = df_clean["phenotype"].to_numpy(dtype=float)
        Z = df_clean[snp_cols].to_numpy(dtype=float)

        # Centre markers
        Z -= Z.mean(axis=0)

        n, m = Z.shape

        # ── Estimate λ via REML ────────────────────────────────────────
        try:
            result = minimize_scalar(
                self._reml_neg_loglik,
                bounds=(-6, 6),
                method="bounded",
                args=(Z, y),
            )
            lam = float(np.exp(result.x))
        except Exception as e:
            lam = 1.0
            analysis_warnings.append(f"REML optimisation failed ({e}); λ=1.0 used.")

        # ── Whole-dataset GEBVs ────────────────────────────────────────
        A = Z @ Z.T + lam * np.eye(n)
        try:
            alpha_all = np.linalg.solve(A, y)
        except np.linalg.LinAlgError:
            alpha_all = np.linalg.lstsq(A, y, rcond=None)[0]
        u_hat_all = Z.T @ alpha_all / m
        gebvs = Z @ u_hat_all
        # Centre GEBVs around phenotype mean for interpretability
        gebvs += np.mean(y) - np.mean(gebvs)

        gebv_df = pd.DataFrame({
            "Sample": sample_ids,
            "Phenotype": np.round(y, 4),
            "GEBV": np.round(gebvs, 4),
        }).sort_values("GEBV", ascending=False).reset_index(drop=True)

        # ── 5-fold cross-validation ────────────────────────────────────
        kf = KFold(n_splits=n_folds, shuffle=True, random_state=42)
        cv_rows: List[dict] = []
        all_observed: List[float] = []
        all_predicted: List[float] = []

        for fold_idx, (train_idx, test_idx) in enumerate(kf.split(Z)):
            Z_train, Z_test = Z[train_idx], Z[test_idx]
            y_train, y_test = y[train_idx], y[test_idx]

            # Estimate λ on training fold
            try:
                res_fold = minimize_scalar(
                    self._reml_neg_loglik,
                    bounds=(-6, 6),
                    method="bounded",
                    args=(Z_train, y_train),
                )
                lam_fold = float(np.exp(res_fold.x))
            except Exception:
                lam_fold = lam

            y_pred = self._rrblup_predict(Z_train, y_train, Z_test, lam_fold)
            y_pred += np.mean(y_train) - np.mean(y_pred)

            if len(y_test) > 1 and np.std(y_pred) > 0:
                r_fold, p_fold = pearsonr(y_test, y_pred)
            else:
                r_fold, p_fold = float("nan"), float("nan")

            cv_rows.append({
                "Fold": fold_idx + 1,
                "n_train": len(y_train),
                "n_test": len(y_test),
                "Pearson_r": round(float(r_fold), 4),
                "p_value": round(float(p_fold), 4) if not np.isnan(p_fold) else None,
                "lambda": round(lam_fold, 4),
            })
            all_observed.extend(y_test.tolist())
            all_predicted.extend(y_pred.tolist())

        cv_df = pd.DataFrame(cv_rows)
        valid_r = cv_df["Pearson_r"].dropna()
        mean_accuracy = float(valid_r.mean()) if len(valid_r) > 0 else float("nan")

        tables = [
            self._build_table("GEBVs (Genomic Estimated Breeding Values)", gebv_df),
            self._build_table("5-Fold Cross-Validation Accuracy", cv_df),
        ]

        chart_specs = [
            ChartSpec(
                name="gebv_histogram",
                title="Distribution of GEBVs",
                chart_type="histogram",
                data={"values": gebvs.tolist(), "label": "GEBV"},
                figsize=(10, 6),
            ),
            ChartSpec(
                name="obs_vs_pred_scatter",
                title="Observed vs Predicted Phenotype (CV)",
                chart_type="scatter",
                data={
                    "observed": all_observed,
                    "predicted": all_predicted,
                    "x_label": "Observed",
                    "y_label": "Predicted",
                    "mean_r": round(mean_accuracy, 4) if not np.isnan(mean_accuracy) else None,
                },
                figsize=(10, 8),
            ),
            ChartSpec(
                name="cv_accuracy_bar",
                title="Prediction Accuracy per CV Fold",
                chart_type="bar",
                data={
                    "folds": [f"Fold {i+1}" for i in range(n_folds)],
                    "accuracy": cv_df["Pearson_r"].tolist(),
                    "mean_accuracy": round(mean_accuracy, 4) if not np.isnan(mean_accuracy) else None,
                },
                figsize=(10, 6),
            ),
        ]

        return AnalysisResult(
            analysis_type="genomic_prediction",
            summary_stats={
                "n_samples": n,
                "n_markers": m,
                "lambda_reml": round(lam, 4),
                "mean_cv_accuracy": round(mean_accuracy, 4) if not np.isnan(mean_accuracy) else None,
                "n_folds": n_folds,
            },
            tables=tables,
            chart_specs=chart_specs,
            interpretation_data={
                "mean_accuracy": round(mean_accuracy, 4) if not np.isnan(mean_accuracy) else None,
                "accuracy_interpretation": (
                    "high" if mean_accuracy > 0.7
                    else "moderate" if mean_accuracy > 0.4
                    else "low"
                ) if not np.isnan(mean_accuracy) else "unknown",
            },
            warnings=analysis_warnings,
        )
