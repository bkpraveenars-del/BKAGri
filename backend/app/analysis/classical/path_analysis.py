"""Path analysis module for PHENOVISTA — direct and indirect effects with VIF check."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from statsmodels.stats.outliers_influence import variance_inflation_factor
import statsmodels.api as sm

from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class PathAnalyzer(AbstractAnalyzer):
    """Computes path coefficients, direct/indirect effects, and residual path coefficient."""

    def get_required_columns(self) -> dict:
        return {"required": ["y"], "optional": ["x1", "x2", "..."]}

    def validate_input(self, df: pd.DataFrame) -> dict:
        errors: List[str] = []
        warnings: List[str] = []
        numeric_cols = self._detect_numeric_columns(df)
        if len(numeric_cols) < 2:
            errors.append("At least 2 numeric columns are required (1 response + ≥1 predictor).")
        if len(df) < 5:
            errors.append("At least 5 rows are required.")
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
        numeric_cols = self._detect_numeric_columns(df)
        response_col: str = params.get("response", numeric_cols[-1])

        if response_col not in numeric_cols:
            raise ValueError(f"Response column '{response_col}' must be numeric.")

        predictor_cols = [c for c in numeric_cols if c != response_col]
        if len(predictor_cols) == 0:
            raise ValueError("At least one predictor column is required.")

        df_clean = df[predictor_cols + [response_col]].dropna()
        if len(df_clean) < len(predictor_cols) + 2:
            raise ValueError("Insufficient observations after dropping NaN rows.")

        # Standardise
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(df_clean[predictor_cols])
        y_scaled = scaler.fit_transform(df_clean[[response_col]]).ravel()
        df_scaled = pd.DataFrame(X_scaled, columns=predictor_cols)
        df_scaled[response_col] = y_scaled

        # Correlation matrix
        R_full = df_scaled.corr()
        R_xx = R_full.loc[predictor_cols, predictor_cols].values
        r_xy = R_full.loc[predictor_cols, response_col].values

        # Solve for path coefficients (standardised regression coefficients)
        try:
            P = np.linalg.solve(R_xx, r_xy)
        except np.linalg.LinAlgError:
            P = np.linalg.lstsq(R_xx, r_xy, rcond=None)[0]
            analysis_warnings.append("Correlation matrix is singular; least-squares solution used.")

        path_coefficients = dict(zip(predictor_cols, P))

        # R² and residual path
        R2 = float(np.dot(P, r_xy))
        R2 = max(0.0, min(1.0, R2))
        residual_path = float(np.sqrt(max(0.0, 1.0 - R2)))

        # Decompose total correlation into direct and indirect effects
        decomp_rows: List[list] = []
        for i, xi in enumerate(predictor_cols):
            direct = float(P[i])
            indirect_total = float(r_xy[i]) - direct
            indirect_via: Dict[str, float] = {}
            for j, xj in enumerate(predictor_cols):
                if i != j:
                    indirect_via[xj] = round(float(P[j] * R_xx[i, j]), 6)
            decomp_rows.append([
                xi,
                round(direct, 4),
                round(indirect_total, 4),
                round(float(r_xy[i]), 4),
                str({k: v for k, v in indirect_via.items()}),
            ])

        path_rows: List[list] = [
            [xi, round(float(P[i]), 4), round(float(r_xy[i]), 4)]
            for i, xi in enumerate(predictor_cols)
        ]
        path_df = pd.DataFrame(path_rows, columns=["Predictor", "Path Coefficient (β)", "Correlation with Y"])
        path_df.loc[len(path_df)] = ["Residual", round(residual_path, 4), "—"]  # type: ignore[call-overload]

        decomp_df = pd.DataFrame(
            decomp_rows,
            columns=["Predictor", "Direct Effect", "Indirect Total", "Total Corr (r)", "Indirect via (detail)"],
        )

        # VIF
        X_vif = sm.add_constant(pd.DataFrame(X_scaled, columns=predictor_cols))
        vif_rows = []
        for i, col in enumerate(["const"] + predictor_cols):
            try:
                v = variance_inflation_factor(X_vif.values, i)
            except Exception:
                v = float("nan")
            vif_rows.append([col, round(float(v), 4)])
        vif_df = pd.DataFrame(vif_rows, columns=["Variable", "VIF"])
        for v_val in [r[1] for r in vif_rows if r[0] != "const"]:
            if isinstance(v_val, float) and v_val > 10:
                analysis_warnings.append("VIF > 10 detected — multicollinearity may distort path coefficients.")
                break

        tables = [
            self._build_table("Path Coefficients", path_df),
            self._build_table("Direct and Indirect Effects Decomposition", decomp_df),
            self._build_table("Variance Inflation Factors", vif_df),
        ]

        chart_specs = [
            ChartSpec(
                name="path_scatter",
                title="Standardised Predictors vs Response",
                chart_type="scatter",
                data={
                    "predictors": predictor_cols,
                    "path_coefficients": [round(float(P[i]), 4) for i in range(len(predictor_cols))],
                    "correlations": r_xy.tolist(),
                    "y_label": response_col,
                },
                figsize=(10, 6),
            ),
            ChartSpec(
                name="contribution_bar",
                title="Direct vs Indirect Contribution to Y",
                chart_type="bar",
                data={
                    "predictors": predictor_cols,
                    "direct": [round(float(P[i]), 4) for i in range(len(predictor_cols))],
                    "indirect": [round(float(r_xy[i]) - float(P[i]), 4) for i in range(len(predictor_cols))],
                },
                figsize=(10, 6),
            ),
        ]

        return AnalysisResult(
            analysis_type="path_analysis",
            summary_stats={
                "response": response_col,
                "predictors": predictor_cols,
                "R2": round(R2, 4),
                "residual_path": round(residual_path, 4),
            },
            tables=tables,
            chart_specs=chart_specs,
            interpretation_data={
                "path_coefficients": {k: round(float(v), 4) for k, v in path_coefficients.items()},
                "R2": round(R2, 4),
            },
            warnings=analysis_warnings,
        )
