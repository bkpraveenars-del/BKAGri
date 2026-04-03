"""Correlation and regression analysis module for PHENOVISTA."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.stats.diagnostic import het_breuschpagan
from statsmodels.stats.stattools import durbin_watson

from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class CorrelationRegressionAnalyzer(AbstractAnalyzer):
    """Pearson/Spearman correlation matrix + OLS regression with diagnostics."""

    def get_required_columns(self) -> dict:
        return {"required": ["y"], "optional": ["x1", "x2", "..."]}

    def validate_input(self, df: pd.DataFrame) -> dict:
        errors: List[str] = []
        warnings: List[str] = []
        numeric_cols = self._detect_numeric_columns(df)
        if len(numeric_cols) < 2:
            errors.append("At least 2 numeric columns are required.")
        if len(df) < 5:
            errors.append("At least 5 rows are required.")
        return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _sig_stars(p: float) -> str:
        if p < 0.001:
            return "***"
        if p < 0.01:
            return "**"
        if p < 0.05:
            return "*"
        return "ns"

    @staticmethod
    def _pearson_matrix_with_pvalues(df_num: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
        cols = df_num.columns.tolist()
        n = len(cols)
        r_mat = np.ones((n, n))
        p_mat = np.zeros((n, n))
        for i in range(n):
            for j in range(i + 1, n):
                r, p = stats.pearsonr(df_num.iloc[:, i].dropna(), df_num.iloc[:, j].dropna())
                r_mat[i, j] = r_mat[j, i] = r
                p_mat[i, j] = p_mat[j, i] = p
        return (
            pd.DataFrame(r_mat, index=cols, columns=cols),
            pd.DataFrame(p_mat, index=cols, columns=cols),
        )

    @staticmethod
    def _spearman_matrix_with_pvalues(df_num: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
        cols = df_num.columns.tolist()
        n = len(cols)
        r_mat = np.ones((n, n))
        p_mat = np.zeros((n, n))
        for i in range(n):
            for j in range(i + 1, n):
                r, p = stats.spearmanr(df_num.iloc[:, i].dropna(), df_num.iloc[:, j].dropna())
                r_mat[i, j] = r_mat[j, i] = float(r)
                p_mat[i, j] = p_mat[j, i] = float(p)
        return (
            pd.DataFrame(r_mat, index=cols, columns=cols),
            pd.DataFrame(p_mat, index=cols, columns=cols),
        )

    def _annotated_corr_matrix(self, r_mat: pd.DataFrame, p_mat: pd.DataFrame) -> pd.DataFrame:
        cols = r_mat.columns.tolist()
        annotated = {}
        for c in cols:
            annotated[c] = [
                f"{r_mat.loc[row, c]:.3f}{self._sig_stars(p_mat.loc[row, c]) if row != c else ''}"
                for row in cols
            ]
        return pd.DataFrame(annotated, index=cols)

    @staticmethod
    def _compute_vif(X_df: pd.DataFrame) -> pd.DataFrame:
        vif_data = []
        cols = X_df.columns.tolist()
        for i, col in enumerate(cols):
            try:
                vif = variance_inflation_factor(X_df.values, i)
            except Exception:
                vif = float("nan")
            vif_data.append({"Variable": col, "VIF": round(float(vif), 4)})
        return pd.DataFrame(vif_data)

    def _stepwise_aic_forward(
        self, y: pd.Series, X_candidates: pd.DataFrame
    ) -> Tuple[List[str], List[dict]]:
        """Forward stepwise selection by AIC."""
        remaining = list(X_candidates.columns)
        selected: List[str] = []
        path: List[dict] = []

        # null model AIC
        null_model = sm.OLS(y, sm.add_constant(pd.Series(np.ones(len(y)), index=y.index))).fit()
        current_aic = null_model.aic

        while remaining:
            best_aic = current_aic
            best_var: Optional[str] = None
            for var in remaining:
                X_try = sm.add_constant(X_candidates[selected + [var]])
                try:
                    model = sm.OLS(y, X_try).fit()
                    if model.aic < best_aic:
                        best_aic = model.aic
                        best_var = var
                except Exception:
                    continue
            if best_var is None:
                break
            selected.append(best_var)
            remaining.remove(best_var)
            current_aic = best_aic
            path.append({"step": len(selected), "added": best_var, "AIC": round(best_aic, 4)})

        return selected, path

    # ------------------------------------------------------------------
    # run
    # ------------------------------------------------------------------
    def run(self, df: pd.DataFrame, **params) -> AnalysisResult:  # type: ignore[override]
        df = self._normalize_columns(df)
        validation = self.validate_input(df)
        if not validation["valid"]:
            raise ValueError("; ".join(validation["errors"]))

        analysis_warnings: List[str] = list(validation.get("warnings", []))
        response_col: str = params.get("response", None)
        alpha: float = float(params.get("alpha", 0.05))

        numeric_cols = self._detect_numeric_columns(df)
        df_num = df[numeric_cols].dropna()

        if response_col is None:
            response_col = numeric_cols[-1]
            analysis_warnings.append(f"No response column specified; using '{response_col}'.")

        if response_col not in df_num.columns:
            raise ValueError(f"Response column '{response_col}' not found or non-numeric.")

        predictor_cols = [c for c in numeric_cols if c != response_col]

        # ── Correlation matrices ────────────────────────────────────────
        pearson_r, pearson_p = self._pearson_matrix_with_pvalues(df_num)
        spearman_r, spearman_p = self._spearman_matrix_with_pvalues(df_num)

        pearson_annotated = self._annotated_corr_matrix(pearson_r, pearson_p)
        spearman_annotated = self._annotated_corr_matrix(spearman_r, spearman_p)

        pearson_annotated_reset = pearson_annotated.reset_index().rename(columns={"index": "Variable"})
        spearman_annotated_reset = spearman_annotated.reset_index().rename(columns={"index": "Variable"})

        tables: list = [
            self._build_table("Pearson Correlation Matrix (* p<.05, ** p<.01, *** p<.001)", pearson_annotated_reset),
            self._build_table("Spearman Correlation Matrix", spearman_annotated_reset),
        ]

        chart_specs: list = [
            ChartSpec(
                name="pearson_heatmap",
                title="Pearson Correlation Heatmap",
                chart_type="heatmap",
                data={
                    "labels": numeric_cols,
                    "values": pearson_r.values.tolist(),
                    "p_values": pearson_p.values.tolist(),
                },
                figsize=(10, 8),
            )
        ]

        summary: Dict[str, Any] = {"response": response_col, "predictors": predictor_cols}

        if len(predictor_cols) == 0:
            return AnalysisResult(
                analysis_type="correlation_only",
                summary_stats=summary,
                tables=tables,
                chart_specs=chart_specs,
                interpretation_data={"alpha": alpha},
                warnings=analysis_warnings,
            )

        y = df_num[response_col]
        X_df = df_num[predictor_cols]

        # ── Simple OLS (first predictor) ────────────────────────────────
        x_simple = X_df.iloc[:, 0]
        X_simple = sm.add_constant(x_simple)
        model_simple = sm.OLS(y, X_simple).fit()

        simple_reg_rows = []
        for var in model_simple.params.index:
            simple_reg_rows.append([
                var,
                round(float(model_simple.params[var]), 4),
                round(float(model_simple.bse[var]), 4),
                round(float(model_simple.tvalues[var]), 4),
                round(float(model_simple.pvalues[var]), 4),
                self._sig_stars(float(model_simple.pvalues[var])),
                round(float(model_simple.conf_int().loc[var, 0]), 4),
                round(float(model_simple.conf_int().loc[var, 1]), 4),
            ])
        simple_reg_df = pd.DataFrame(
            simple_reg_rows,
            columns=["Variable", "Coef", "SE", "t", "p", "Sig", "CI_low", "CI_high"],
        )
        tables.append(self._build_table(f"Simple OLS: {response_col} ~ {x_simple.name}", simple_reg_df))

        chart_specs.append(
            ChartSpec(
                name="simple_regression_scatter",
                title=f"Scatter + Regression: {response_col} ~ {x_simple.name}",
                chart_type="scatter_regression",
                data={
                    "x": x_simple.tolist(),
                    "y": y.tolist(),
                    "x_label": x_simple.name,
                    "y_label": response_col,
                    "slope": float(model_simple.params.iloc[1]),
                    "intercept": float(model_simple.params.iloc[0]),
                    "r2": round(float(model_simple.rsquared), 4),
                },
                figsize=(10, 6),
            )
        )

        # ── Multiple OLS ────────────────────────────────────────────────
        if len(predictor_cols) > 1:
            X_mult = sm.add_constant(X_df)
            model_mult = sm.OLS(y, X_mult).fit()

            mult_reg_rows = []
            for var in model_mult.params.index:
                mult_reg_rows.append([
                    var,
                    round(float(model_mult.params[var]), 4),
                    round(float(model_mult.bse[var]), 4),
                    round(float(model_mult.tvalues[var]), 4),
                    round(float(model_mult.pvalues[var]), 4),
                    self._sig_stars(float(model_mult.pvalues[var])),
                    round(float(model_mult.conf_int().loc[var, 0]), 4),
                    round(float(model_mult.conf_int().loc[var, 1]), 4),
                ])
            mult_reg_df = pd.DataFrame(
                mult_reg_rows,
                columns=["Variable", "Coef", "SE", "t", "p", "Sig", "CI_low", "CI_high"],
            )
            tables.append(self._build_table("Multiple OLS Regression Coefficients", mult_reg_df))

            model_summary_df = pd.DataFrame([
                ["R²", round(float(model_mult.rsquared), 4)],
                ["Adjusted R²", round(float(model_mult.rsquared_adj), 4)],
                ["F-statistic", round(float(model_mult.fvalue), 4)],
                ["p(F)", round(float(model_mult.f_pvalue), 4)],
                ["AIC", round(float(model_mult.aic), 4)],
                ["BIC", round(float(model_mult.bic), 4)],
                ["n", int(model_mult.nobs)],
            ], columns=["Metric", "Value"])
            tables.append(self._build_table("Multiple OLS Model Summary", model_summary_df))
            summary.update({
                "R2": round(float(model_mult.rsquared), 4),
                "R2_adj": round(float(model_mult.rsquared_adj), 4),
                "F": round(float(model_mult.fvalue), 4),
                "p_F": round(float(model_mult.f_pvalue), 4),
            })

            # VIF
            X_vif = X_df.copy()
            X_vif = sm.add_constant(X_vif)
            vif_df = self._compute_vif(X_vif)
            tables.append(self._build_table("Variance Inflation Factors (VIF)", vif_df))
            if (vif_df["VIF"] > 10).any():
                analysis_warnings.append("Some VIF values > 10 indicate multicollinearity.")

            # Residual diagnostics
            residuals = model_mult.resid.to_numpy()
            fitted = model_mult.fittedvalues.to_numpy()

            bp_stat, bp_p, _, _ = het_breuschpagan(residuals, X_mult)
            dw_stat = durbin_watson(residuals)
            sw_stat, sw_p = stats.shapiro(residuals)

            diag_df = pd.DataFrame([
                ["Breusch-Pagan LM", round(float(bp_stat), 4), round(float(bp_p), 4), "Heteroscedasticity"],
                ["Durbin-Watson", round(float(dw_stat), 4), "—", "Autocorrelation (2=ok)"],
                ["Shapiro-Wilk W", round(float(sw_stat), 4), round(float(sw_p), 4), "Normality of residuals"],
            ], columns=["Test", "Statistic", "p-value", "Tests for"])
            tables.append(self._build_table("Residual Diagnostics", diag_df))

            if bp_p < alpha:
                analysis_warnings.append("Breusch-Pagan test suggests heteroscedasticity.")
            if sw_p < alpha:
                analysis_warnings.append("Shapiro-Wilk test suggests residuals are non-normal.")

            chart_specs.append(
                ChartSpec(
                    name="residuals_vs_fitted",
                    title="Residuals vs Fitted",
                    chart_type="scatter",
                    data={"x": fitted.tolist(), "y": residuals.tolist(), "x_label": "Fitted", "y_label": "Residuals"},
                    figsize=(10, 6),
                )
            )
            chart_specs.append(
                ChartSpec(
                    name="qq_plot",
                    title="QQ Plot of Residuals",
                    chart_type="qq",
                    data={"residuals": residuals.tolist()},
                    figsize=(8, 6),
                )
            )

            # Stepwise forward selection
            selected_vars, step_path = self._stepwise_aic_forward(y, X_df)
            if selected_vars:
                step_df = pd.DataFrame(step_path)
                tables.append(self._build_table("Stepwise Forward Selection Path (AIC)", step_df))

        return AnalysisResult(
            analysis_type="correlation_regression",
            summary_stats=summary,
            tables=tables,
            chart_specs=chart_specs,
            interpretation_data={"alpha": alpha, "response": response_col, "predictors": predictor_cols},
            warnings=analysis_warnings,
        )
