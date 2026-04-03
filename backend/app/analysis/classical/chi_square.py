"""Chi-square analysis module for PHENOVISTA — goodness-of-fit and independence tests."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from scipy import stats

from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class ChiSquareAnalyzer(AbstractAnalyzer):
    """Chi-square goodness-of-fit and test of independence with Cramer's V and Fisher's exact."""

    def get_required_columns(self) -> dict:
        return {"required": ["observed"], "optional": ["expected", "row_var", "col_var"]}

    def validate_input(self, df: pd.DataFrame) -> dict:
        errors: List[str] = []
        warnings: List[str] = []
        if len(df) < 2:
            errors.append("At least 2 rows are required.")
        return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _cramers_v(chi2: float, n: int, r: int, c: int) -> float:
        return float(np.sqrt(chi2 / (n * (min(r, c) - 1)))) if min(r, c) > 1 else 0.0

    @staticmethod
    def _sig_stars(p: float) -> str:
        if p < 0.001:
            return "***"
        if p < 0.01:
            return "**"
        if p < 0.05:
            return "*"
        return "ns"

    # ------------------------------------------------------------------
    # run
    # ------------------------------------------------------------------
    def run(self, df: pd.DataFrame, **params) -> AnalysisResult:  # type: ignore[override]
        mode: str = params.get("mode", "independence")
        alpha: float = float(params.get("alpha", 0.05))

        df = self._normalize_columns(df)
        analysis_warnings: List[str] = []
        summary: Dict[str, Any] = {}
        tables: list = []
        chart_specs: list = []

        # ── Mode A: Goodness of fit ─────────────────────────────────────
        if mode == "goodness_of_fit":
            if "observed" not in df.columns:
                raise ValueError("Column 'observed' is required for goodness-of-fit test.")

            f_obs = df["observed"].dropna().to_numpy(dtype=float)
            n = f_obs.sum()

            if "expected" in df.columns and df["expected"].notna().any():
                f_exp_raw = df["expected"].dropna().to_numpy(dtype=float)
                if len(f_exp_raw) != len(f_obs):
                    raise ValueError("'observed' and 'expected' columns must have the same length.")
                # normalise to same total
                f_exp = f_exp_raw / f_exp_raw.sum() * n
            else:
                # equal expected frequencies
                f_exp = np.full(len(f_obs), n / len(f_obs))

            if np.any(f_exp < 5):
                analysis_warnings.append(
                    "Some expected frequencies are < 5. Chi-square approximation may be unreliable."
                )

            chi2, p_val = stats.chisquare(f_obs, f_exp=f_exp)
            df_stat = len(f_obs) - 1
            residuals = (f_obs - f_exp) / np.sqrt(f_exp)

            categories = (
                df["category"].tolist()
                if "category" in df.columns
                else [f"Cat{i+1}" for i in range(len(f_obs))]
            )

            summary = {
                "test": "Chi-square goodness-of-fit",
                "chi2_statistic": round(float(chi2), 4),
                "df": int(df_stat),
                "p_value": round(float(p_val), 4),
                "significance": self._sig_stars(p_val),
                "n": int(n),
            }

            gof_df = pd.DataFrame({
                "Category": categories,
                "Observed": f_obs.tolist(),
                "Expected": np.round(f_exp, 4).tolist(),
                "Residual": np.round(residuals, 4).tolist(),
            })
            tables = [self._build_table("Goodness-of-Fit Results", gof_df)]

            chart_specs = [
                ChartSpec(
                    name="gof_bar",
                    title="Observed vs Expected Frequencies",
                    chart_type="bar",
                    data={
                        "categories": categories,
                        "observed": f_obs.tolist(),
                        "expected": f_exp.tolist(),
                    },
                    figsize=(10, 6),
                )
            ]

        # ── Mode B: Independence ────────────────────────────────────────
        elif mode == "independence":
            if "row_var" not in df.columns or "col_var" not in df.columns:
                raise ValueError("Columns 'row_var' and 'col_var' are required for independence test.")

            contingency = pd.crosstab(df["row_var"], df["col_var"])
            obs = contingency.values.astype(float)
            n = int(obs.sum())
            r, c = obs.shape
            row_labels = list(contingency.index.astype(str))
            col_labels = list(contingency.columns.astype(str))

            # Fisher's exact for 2x2 with low expected counts
            use_fisher = False
            if r == 2 and c == 2:
                row_sums = obs.sum(axis=1)
                col_sums = obs.sum(axis=0)
                exp = np.outer(row_sums, col_sums) / n
                if np.any(exp < 5):
                    use_fisher = True
                    analysis_warnings.append(
                        "Expected cell count < 5 detected in 2×2 table — Fisher's exact test used."
                    )

            if use_fisher:
                odds_ratio, p_val = stats.fisher_exact(obs.astype(int))
                chi2 = float("nan")
                df_stat = 1
                cramers_v = float("nan")
                expected = np.outer(obs.sum(axis=1), obs.sum(axis=0)) / n
                test_name = "Fisher's Exact Test"
                summary = {
                    "test": test_name,
                    "odds_ratio": round(float(odds_ratio), 4),
                    "p_value": round(float(p_val), 4),
                    "significance": self._sig_stars(p_val),
                    "n": n,
                    "fisher_exact": True,
                }
            else:
                chi2, p_val, df_stat, expected = stats.chi2_contingency(obs)
                cramers_v = self._cramers_v(chi2, n, r, c)
                test_name = "Chi-square test of independence"
                if np.any(expected < 5):
                    analysis_warnings.append(
                        "Some expected frequencies are < 5. Chi-square approximation may be unreliable."
                    )
                summary = {
                    "test": test_name,
                    "chi2_statistic": round(float(chi2), 4),
                    "df": int(df_stat),
                    "p_value": round(float(p_val), 4),
                    "significance": self._sig_stars(p_val),
                    "cramers_v": round(float(cramers_v), 4),
                    "n": n,
                    "fisher_exact": False,
                }

            # Standardised residuals
            residuals = (obs - expected) / np.sqrt(expected)

            obs_df = pd.DataFrame(obs, index=row_labels, columns=col_labels).reset_index()
            obs_df.rename(columns={"index": "Row \\ Col"}, inplace=True)

            exp_df = pd.DataFrame(
                np.round(expected, 4), index=row_labels, columns=col_labels
            ).reset_index()
            exp_df.rename(columns={"index": "Row \\ Col"}, inplace=True)

            resid_df = pd.DataFrame(
                np.round(residuals, 4), index=row_labels, columns=col_labels
            ).reset_index()
            resid_df.rename(columns={"index": "Row \\ Col"}, inplace=True)

            tables = [
                self._build_table("Observed Frequencies", obs_df),
                self._build_table("Expected Frequencies", exp_df),
                self._build_table("Standardised Residuals", resid_df),
            ]

            chart_specs = [
                ChartSpec(
                    name="contingency_bar",
                    title="Observed vs Expected by Group",
                    chart_type="bar",
                    data={
                        "row_labels": row_labels,
                        "col_labels": col_labels,
                        "observed": obs.tolist(),
                        "expected": np.round(expected, 4).tolist(),
                    },
                    figsize=(12, 6),
                ),
                ChartSpec(
                    name="residual_heatmap",
                    title="Standardised Residuals Heatmap",
                    chart_type="heatmap",
                    data={
                        "row_labels": row_labels,
                        "col_labels": col_labels,
                        "values": np.round(residuals, 4).tolist(),
                    },
                    figsize=(10, 7),
                ),
            ]

        else:
            raise ValueError(f"Unknown mode: '{mode}'. Choose 'goodness_of_fit' or 'independence'.")

        return AnalysisResult(
            analysis_type=f"chi_square_{mode}",
            summary_stats=summary,
            tables=tables,
            chart_specs=chart_specs,
            interpretation_data={
                "significant": summary["p_value"] < alpha,
                "alpha": alpha,
                "mode": mode,
            },
            warnings=analysis_warnings,
        )
