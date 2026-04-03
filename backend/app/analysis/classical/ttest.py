"""T-test analysis module for PHENOVISTA — independent, paired, and one-sample tests."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from scipy import stats

from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class TTestAnalyzer(AbstractAnalyzer):
    """Performs independent, paired, and one-sample t-tests with effect sizes and diagnostics."""

    def get_required_columns(self) -> dict:
        return {"required": ["value"], "optional": ["group"]}

    def validate_input(self, df: pd.DataFrame) -> dict:
        errors: List[str] = []
        warnings: List[str] = []

        if len(df) < 2:
            errors.append("At least 2 rows are required.")

        if "value" not in df.columns:
            errors.append("Column 'value' is required.")
        elif not pd.api.types.is_numeric_dtype(df["value"]):
            errors.append("Column 'value' must be numeric.")

        return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _cohens_d(a: np.ndarray, b: np.ndarray) -> float:
        n1, n2 = len(a), len(b)
        pooled_std = np.sqrt(
            ((n1 - 1) * np.var(a, ddof=1) + (n2 - 1) * np.var(b, ddof=1))
            / (n1 + n2 - 2)
        )
        if pooled_std == 0:
            return 0.0
        return float((np.mean(a) - np.mean(b)) / pooled_std)

    @staticmethod
    def _shapiro_info(data: np.ndarray, label: str) -> dict:
        if len(data) < 3:
            return {"group": label, "W": None, "p_normality": None, "normal": None}
        w, p = stats.shapiro(data)
        return {"group": label, "W": round(float(w), 4), "p_normality": round(float(p), 4), "normal": p > 0.05}

    @staticmethod
    def _ci_diff(a: np.ndarray, b: np.ndarray, alpha: float, equal_var: bool) -> tuple:
        diff = np.mean(a) - np.mean(b)
        n1, n2 = len(a), len(b)
        s1, s2 = np.var(a, ddof=1), np.var(b, ddof=1)
        if equal_var:
            sp = np.sqrt(((n1 - 1) * s1 + (n2 - 1) * s2) / (n1 + n2 - 2))
            se = sp * np.sqrt(1 / n1 + 1 / n2)
            df = n1 + n2 - 2
        else:
            se = np.sqrt(s1 / n1 + s2 / n2)
            df = (s1 / n1 + s2 / n2) ** 2 / (
                (s1 / n1) ** 2 / (n1 - 1) + (s2 / n2) ** 2 / (n2 - 1)
            )
        t_crit = stats.t.ppf(1 - alpha / 2, df)
        return (round(diff - t_crit * se, 4), round(diff + t_crit * se, 4))

    # ------------------------------------------------------------------
    # run
    # ------------------------------------------------------------------
    def run(self, df: pd.DataFrame, **params) -> AnalysisResult:  # type: ignore[override]
        mode: str = params.get("mode", "independent")
        mu: float = float(params.get("mu", 0.0))
        alpha: float = float(params.get("alpha", 0.05))

        df = self._normalize_columns(df)
        validation = self.validate_input(df)
        if not validation["valid"]:
            raise ValueError("; ".join(validation["errors"]))

        analysis_warnings: List[str] = list(validation.get("warnings", []))
        values = df["value"].dropna().to_numpy(dtype=float)
        summary: Dict[str, Any] = {}
        normality_rows: List[list] = []
        anova_rows: List[list] = []
        chart_data: Dict[str, Any] = {}

        # ── Independent ────────────────────────────────────────────────
        if mode == "independent":
            if "group" not in df.columns:
                raise ValueError("Column 'group' is required for independent t-test.")
            groups = df["group"].dropna().unique()
            if len(groups) < 2:
                raise ValueError("At least 2 groups are required for independent t-test.")
            a = df.loc[df["group"] == groups[0], "value"].dropna().to_numpy(dtype=float)
            b = df.loc[df["group"] == groups[1], "value"].dropna().to_numpy(dtype=float)
            g_a, g_b = str(groups[0]), str(groups[1])

            # Levene test for equal variance
            _, p_levene = stats.levene(a, b)
            equal_var = p_levene >= 0.05
            if not equal_var:
                analysis_warnings.append(
                    f"Levene's test p={p_levene:.4f} < 0.05 — Welch's t-test used."
                )

            t_stat, p_val = stats.ttest_ind(a, b, equal_var=equal_var)
            df_val = len(a) + len(b) - 2 if equal_var else None
            ci_lo, ci_hi = self._ci_diff(a, b, alpha, equal_var)
            d = self._cohens_d(a, b)

            summary = {
                "test": "Welch t-test" if not equal_var else "Student t-test",
                "t_statistic": round(float(t_stat), 4),
                "p_value": round(float(p_val), 4),
                "cohens_d": round(d, 4),
                "ci_low": ci_lo,
                "ci_high": ci_hi,
                "mean_a": round(float(np.mean(a)), 4),
                "mean_b": round(float(np.mean(b)), 4),
                "equal_variance": equal_var,
                "levene_p": round(float(p_levene), 4),
            }
            anova_rows = [
                ["Source", "Value"],
                ["Group A", g_a],
                ["Group B", g_b],
                ["n_A", len(a)],
                ["n_B", len(b)],
                ["Mean A", round(float(np.mean(a)), 4)],
                ["Mean B", round(float(np.mean(b)), 4)],
                ["t statistic", round(float(t_stat), 4)],
                ["df", round(float(df_val), 2) if df_val is not None else "Welch"],
                ["p-value", round(float(p_val), 4)],
                ["Cohen's d", round(d, 4)],
                [f"95% CI ({1-alpha:.0%})", f"[{ci_lo}, {ci_hi}]"],
            ]
            normality_rows = [self._shapiro_info(a, g_a), self._shapiro_info(b, g_b)]
            chart_data = {
                "groups": [g_a] * len(a) + [g_b] * len(b),
                "values": list(a) + list(b),
                "group_labels": [g_a, g_b],
            }

        # ── Paired ─────────────────────────────────────────────────────
        elif mode == "paired":
            if "group" not in df.columns:
                raise ValueError("Column 'group' is required for paired t-test.")
            groups = df["group"].dropna().unique()
            if len(groups) < 2:
                raise ValueError("At least 2 groups (before/after) required for paired t-test.")
            g_before, g_after = str(groups[0]), str(groups[1])
            before = df.loc[df["group"] == groups[0], "value"].dropna().to_numpy(dtype=float)
            after = df.loc[df["group"] == groups[1], "value"].dropna().to_numpy(dtype=float)
            min_n = min(len(before), len(after))
            before, after = before[:min_n], after[:min_n]

            t_stat, p_val = stats.ttest_rel(before, after)
            diff = after - before
            se_diff = np.std(diff, ddof=1) / np.sqrt(len(diff))
            t_crit = stats.t.ppf(1 - alpha / 2, len(diff) - 1)
            ci_lo = round(float(np.mean(diff) - t_crit * se_diff), 4)
            ci_hi = round(float(np.mean(diff) + t_crit * se_diff), 4)
            d = float(np.mean(diff) / np.std(diff, ddof=1)) if np.std(diff, ddof=1) > 0 else 0.0

            summary = {
                "test": "Paired t-test",
                "t_statistic": round(float(t_stat), 4),
                "p_value": round(float(p_val), 4),
                "cohens_d": round(d, 4),
                "ci_low": ci_lo,
                "ci_high": ci_hi,
                "mean_before": round(float(np.mean(before)), 4),
                "mean_after": round(float(np.mean(after)), 4),
                "mean_difference": round(float(np.mean(diff)), 4),
            }
            anova_rows = [
                ["Source", "Value"],
                ["n pairs", min_n],
                ["Mean before", round(float(np.mean(before)), 4)],
                ["Mean after", round(float(np.mean(after)), 4)],
                ["Mean difference", round(float(np.mean(diff)), 4)],
                ["t statistic", round(float(t_stat), 4)],
                ["df", min_n - 1],
                ["p-value", round(float(p_val), 4)],
                ["Cohen's d", round(d, 4)],
                [f"95% CI ({1-alpha:.0%})", f"[{ci_lo}, {ci_hi}]"],
            ]
            normality_rows = [self._shapiro_info(diff, "Differences")]
            chart_data = {
                "groups": [g_before] * len(before) + [g_after] * len(after),
                "values": list(before) + list(after),
                "group_labels": [g_before, g_after],
            }

        # ── One sample ─────────────────────────────────────────────────
        elif mode == "one_sample":
            t_stat, p_val = stats.ttest_1samp(values, popmean=mu)
            se = np.std(values, ddof=1) / np.sqrt(len(values))
            t_crit = stats.t.ppf(1 - alpha / 2, len(values) - 1)
            ci_lo = round(float(np.mean(values) - t_crit * se), 4)
            ci_hi = round(float(np.mean(values) + t_crit * se), 4)
            d = (np.mean(values) - mu) / np.std(values, ddof=1) if np.std(values, ddof=1) > 0 else 0.0

            summary = {
                "test": "One-sample t-test",
                "t_statistic": round(float(t_stat), 4),
                "p_value": round(float(p_val), 4),
                "cohens_d": round(float(d), 4),
                "ci_low": ci_lo,
                "ci_high": ci_hi,
                "sample_mean": round(float(np.mean(values)), 4),
                "population_mean": mu,
            }
            anova_rows = [
                ["Source", "Value"],
                ["n", len(values)],
                ["Sample mean", round(float(np.mean(values)), 4)],
                ["Population mean (μ)", mu],
                ["t statistic", round(float(t_stat), 4)],
                ["df", len(values) - 1],
                ["p-value", round(float(p_val), 4)],
                ["Cohen's d", round(float(d), 4)],
                [f"95% CI ({1-alpha:.0%})", f"[{ci_lo}, {ci_hi}]"],
            ]
            normality_rows = [self._shapiro_info(values, "Sample")]
            chart_data = {
                "groups": ["Sample"] * len(values),
                "values": list(values),
                "group_labels": ["Sample"],
                "reference_line": mu,
            }

        else:
            raise ValueError(f"Unknown mode: '{mode}'. Choose 'independent', 'paired', or 'one_sample'.")

        # ── Build tables ────────────────────────────────────────────────
        summary_df = pd.DataFrame(anova_rows[1:], columns=["Metric", "Value"])
        normality_df = pd.DataFrame(normality_rows)

        tables = [
            self._build_table("T-Test Summary", summary_df),
            self._build_table("Shapiro-Wilk Normality Test", normality_df),
        ]

        # ── Chart spec ─────────────────────────────────────────────────
        chart_specs = [
            ChartSpec(
                name="box_strip_chart",
                title="Distribution by Group (Box + Strip)",
                chart_type="box_strip",
                data=chart_data,
                figsize=(10, 6),
            )
        ]

        return AnalysisResult(
            analysis_type=f"t_test_{mode}",
            summary_stats=summary,
            tables=tables,
            chart_specs=chart_specs,
            interpretation_data={
                "significant": summary["p_value"] < alpha,
                "alpha": alpha,
                "mode": mode,
                "effect_size_label": (
                    "small" if abs(summary["cohens_d"]) < 0.5
                    else "medium" if abs(summary["cohens_d"]) < 0.8
                    else "large"
                ),
            },
            warnings=analysis_warnings,
        )
