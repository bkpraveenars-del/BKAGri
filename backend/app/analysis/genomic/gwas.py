"""GWAS analysis module for PHENOVISTA — single-marker regression with PCA correction."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests
from sklearn.decomposition import PCA

from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class GWASAnalyzer(AbstractAnalyzer):
    """Genome-wide association study with PCA correction, BH-FDR, and Bonferroni thresholds."""

    def get_required_columns(self) -> dict:
        return {"required": ["sample_id", "phenotype"], "optional": ["SNP columns (0/1/2 dosage)"]}

    def validate_input(self, df: pd.DataFrame) -> dict:
        errors: List[str] = []
        warnings: List[str] = []
        if "sample_id" not in df.columns:
            errors.append("Column 'sample_id' is required.")
        if "phenotype" not in df.columns:
            errors.append("Column 'phenotype' is required.")
        elif not pd.api.types.is_numeric_dtype(df["phenotype"]):
            errors.append("Column 'phenotype' must be numeric.")
        numeric_cols = self._detect_numeric_columns(df)
        snp_candidates = [c for c in numeric_cols if c not in ("phenotype",)]
        if len(snp_candidates) < 2:
            errors.append("At least 2 SNP columns (numeric, 0/1/2 dosage) are required.")
        if len(df) < 10:
            errors.append("At least 10 samples are required for GWAS.")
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
        n_pcs: int = int(params.get("n_pcs", 3))
        top_n: int = int(params.get("top_n", 20))
        alpha: float = float(params.get("alpha", 0.05))

        numeric_cols = self._detect_numeric_columns(df)
        snp_cols = [c for c in numeric_cols if c not in ("phenotype",)]
        if "sample_id" in snp_cols:
            snp_cols.remove("sample_id")

        df_clean = df[["phenotype"] + snp_cols].dropna()
        n_samples = len(df_clean)
        n_markers = len(snp_cols)

        y = df_clean["phenotype"].to_numpy(dtype=float)
        M = df_clean[snp_cols].to_numpy(dtype=float)

        # Filter monomorphic markers
        mono_mask = np.std(M, axis=0) > 0
        if not mono_mask.all():
            n_removed = int((~mono_mask).sum())
            analysis_warnings.append(f"Removed {n_removed} monomorphic markers.")
        M = M[:, mono_mask]
        snp_cols_filtered = [c for c, keep in zip(snp_cols, mono_mask) if keep]
        n_markers = len(snp_cols_filtered)

        if n_markers == 0:
            raise ValueError("No polymorphic markers found after filtering.")

        # ── PCA on marker matrix ───────────────────────────────────────
        n_pcs_actual = min(n_pcs, n_markers, n_samples - 1)
        pca = PCA(n_components=n_pcs_actual)
        PCs = pca.fit_transform(M)

        # ── Per-SNP OLS with population structure correction ───────────
        pvals: List[float] = []
        betas: List[float] = []
        ses: List[float] = []

        for i in range(n_markers):
            snp = M[:, i]
            covariates = np.column_stack([snp] + [PCs[:, k] for k in range(n_pcs_actual)])
            X_reg = sm.add_constant(covariates)
            try:
                model = sm.OLS(y, X_reg).fit()
                # SNP is the first non-intercept coefficient (index 1)
                pvals.append(float(model.pvalues[1]))
                betas.append(float(model.params[1]))
                ses.append(float(model.bse[1]))
            except Exception:
                pvals.append(1.0)
                betas.append(0.0)
                ses.append(float("nan"))

        pvals_arr = np.array(pvals)
        betas_arr = np.array(betas)
        ses_arr = np.array(ses)

        # ── Bonferroni threshold ───────────────────────────────────────
        bonferroni_threshold = alpha / n_markers

        # ── BH-FDR ────────────────────────────────────────────────────
        reject_bh, pvals_adj, _, _ = multipletests(pvals_arr, alpha=alpha, method="fdr_bh")

        # ── Genomic inflation λ ────────────────────────────────────────
        z_scores = stats.norm.ppf(1 - pvals_arr / 2)
        chi2_stats = z_scores ** 2
        # Replace zeros/negatives to avoid issues
        valid_chi2 = chi2_stats[np.isfinite(chi2_stats) & (chi2_stats > 0)]
        genomic_lambda = float(np.median(valid_chi2) / 0.455) if len(valid_chi2) > 0 else float("nan")

        # ── Build results table ────────────────────────────────────────
        results_df = pd.DataFrame({
            "SNP": snp_cols_filtered,
            "Beta": np.round(betas_arr, 6),
            "SE": np.round(ses_arr, 6),
            "p_value": np.round(pvals_arr, 6),
            "p_adj_BH": np.round(pvals_adj, 6),
            "significant_BH": reject_bh,
            "significant_Bonferroni": pvals_arr < bonferroni_threshold,
            "-log10(p)": np.round(-np.log10(np.maximum(pvals_arr, 1e-300)), 4),
        })

        results_df_sorted = results_df.sort_values("p_value").reset_index(drop=True)
        top_snps = results_df_sorted.head(top_n)

        lambda_df = pd.DataFrame([
            ["Genomic inflation factor (λ)", round(genomic_lambda, 4) if not np.isnan(genomic_lambda) else "N/A"],
            ["Bonferroni threshold", f"{bonferroni_threshold:.2e}"],
            ["n markers tested", n_markers],
            ["n samples", n_samples],
            ["n significant (Bonferroni)", int((pvals_arr < bonferroni_threshold).sum())],
            ["n significant (BH FDR)", int(reject_bh.sum())],
        ], columns=["Metric", "Value"])

        # Manhattan plot data
        manhattan_data = {
            "snps": snp_cols_filtered,
            "neg_log10_p": (-np.log10(np.maximum(pvals_arr, 1e-300))).tolist(),
            "bonferroni_line": float(-np.log10(bonferroni_threshold)),
            "bh_significant": reject_bh.tolist(),
        }

        # QQ plot data — expected vs observed -log10(p)
        observed_sorted = np.sort(pvals_arr)
        expected_uniform = (np.arange(1, n_markers + 1)) / (n_markers + 1)
        qq_data = {
            "expected": (-np.log10(expected_uniform)).tolist(),
            "observed": (-np.log10(np.maximum(observed_sorted, 1e-300))).tolist(),
            "lambda": round(genomic_lambda, 4) if not np.isnan(genomic_lambda) else None,
        }

        tables = [
            self._build_table(f"Top {top_n} Associated SNPs", top_snps),
            self._build_table("GWAS Summary Statistics", lambda_df),
        ]

        chart_specs = [
            ChartSpec(
                name="manhattan_plot",
                title="Manhattan Plot",
                chart_type="manhattan",
                data=manhattan_data,
                figsize=(16, 6),
            ),
            ChartSpec(
                name="qq_plot",
                title="QQ Plot (Observed vs Expected -log10 p)",
                chart_type="qq",
                data=qq_data,
                figsize=(8, 8),
            ),
        ]

        return AnalysisResult(
            analysis_type="gwas",
            summary_stats={
                "n_markers": n_markers,
                "n_samples": n_samples,
                "genomic_lambda": round(genomic_lambda, 4) if not np.isnan(genomic_lambda) else None,
                "n_significant_bonferroni": int((pvals_arr < bonferroni_threshold).sum()),
                "n_significant_bh": int(reject_bh.sum()),
                "bonferroni_threshold": bonferroni_threshold,
            },
            tables=tables,
            chart_specs=chart_specs,
            interpretation_data={
                "inflation_warning": (not np.isnan(genomic_lambda)) and (genomic_lambda > 1.1),
                "alpha": alpha,
            },
            warnings=analysis_warnings,
        )
