"""Post-hoc analysis module for PHENOVISTA — LSD, Tukey HSD, and DMRT with compact letter display."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multicomp import pairwise_tukeyhsd

from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class PostHocAnalyzer(AbstractAnalyzer):
    """Performs LSD, Tukey HSD, and DMRT post-hoc comparisons with compact letter display."""

    def get_required_columns(self) -> dict:
        return {"required": ["group", "value"], "optional": []}

    def validate_input(self, df: pd.DataFrame) -> dict:
        errors: List[str] = []
        warnings: List[str] = []
        if "group" not in df.columns:
            errors.append("Column 'group' is required.")
        if "value" not in df.columns:
            errors.append("Column 'value' is required.")
        elif not pd.api.types.is_numeric_dtype(df["value"]):
            errors.append("Column 'value' must be numeric.")
        if len(df) < 3:
            errors.append("At least 3 rows are required.")
        return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}

    # ------------------------------------------------------------------
    # Compact letter display
    # ------------------------------------------------------------------
    @staticmethod
    def _compact_letters(groups: List[str], reject_matrix: Dict[Tuple[str, str], bool]) -> Dict[str, str]:
        """Closure-based compact letter display algorithm."""
        n = len(groups)
        # Build adjacency: True means pair is NOT significantly different
        adj: Dict[str, set] = {g: set() for g in groups}
        for i in range(n):
            for j in range(i + 1, n):
                pair = (groups[i], groups[j])
                if not reject_matrix.get(pair, reject_matrix.get((groups[j], groups[i]), False)):
                    adj[groups[i]].add(groups[j])
                    adj[groups[j]].add(groups[i])

        letters: Dict[str, List[str]] = {g: [] for g in groups}
        current_letter = ord("a")

        # Greedy clique cover of non-significantly-different pairs
        remaining_groups = list(groups)
        while remaining_groups:
            # find the largest clique starting from first remaining group
            clique = [remaining_groups[0]]
            for g in remaining_groups[1:]:
                if all(g in adj[c] or c == g for c in clique):
                    clique.append(g)
            letter = chr(current_letter)
            for g in clique:
                letters[g].append(letter)
            current_letter += 1
            remaining_groups = [g for g in remaining_groups if g not in clique]

        return {g: "".join(sorted(letters[g])) for g in groups}

    # ------------------------------------------------------------------
    # run
    # ------------------------------------------------------------------
    def run(self, df: pd.DataFrame, **params) -> AnalysisResult:  # type: ignore[override]
        method: str = params.get("method", "tukey")
        alpha: float = float(params.get("alpha", 0.05))
        MSE: Optional[float] = params.get("MSE", None)
        df_error: Optional[float] = params.get("df_error", None)
        r: Optional[float] = params.get("r", None)

        df = self._normalize_columns(df)
        validation = self.validate_input(df)
        if not validation["valid"]:
            raise ValueError("; ".join(validation["errors"]))

        analysis_warnings: List[str] = list(validation.get("warnings", []))

        # Compute group statistics
        group_stats = (
            df.groupby("group")["value"]
            .agg(n="count", mean="mean", std="std")
            .reset_index()
        )
        group_stats["std"] = group_stats["std"].fillna(0.0)
        group_stats = group_stats.sort_values("mean", ascending=False).reset_index(drop=True)
        groups = group_stats["group"].tolist()
        means = dict(zip(group_stats["group"], group_stats["mean"]))
        ns = dict(zip(group_stats["group"], group_stats["n"]))

        # Auto-compute MSE and df_error if not provided
        if MSE is None or df_error is None:
            grand_mean = df["value"].mean()
            ss_within = sum(
                float(((df.loc[df["group"] == g, "value"] - means[g]) ** 2).sum())
                for g in groups
            )
            n_groups = len(groups)
            n_total = len(df)
            df_error_auto = float(n_total - n_groups)
            MSE_auto = ss_within / df_error_auto if df_error_auto > 0 else 1.0
            if MSE is None:
                MSE = MSE_auto
            if df_error is None:
                df_error = df_error_auto

        if r is None:
            # Use harmonic mean of group sizes
            r = len(groups) / sum(1.0 / ns[g] for g in groups)

        MSE = float(MSE)
        df_error = float(df_error)
        r = float(r)

        pairwise_rows: List[list] = []
        reject_matrix: Dict[Tuple[str, str], bool] = {}

        # ── LSD ────────────────────────────────────────────────────────
        if method == "lsd":
            t_crit = stats.t.ppf(1 - alpha / 2, df_error)
            lsd_val = t_crit * np.sqrt(2 * MSE / r)

            for i, g1 in enumerate(groups):
                for j in range(i + 1, len(groups)):
                    g2 = groups[j]
                    diff = abs(means[g1] - means[g2])
                    significant = diff > lsd_val
                    reject_matrix[(g1, g2)] = significant
                    pairwise_rows.append([
                        g1, g2,
                        round(means[g1], 4), round(means[g2], 4),
                        round(diff, 4), round(lsd_val, 4),
                        "Yes" if significant else "No",
                    ])

        # ── Tukey HSD ──────────────────────────────────────────────────
        elif method == "tukey":
            endog = df["value"].to_numpy(dtype=float)
            groups_arr = df["group"].to_numpy()
            tukey = pairwise_tukeyhsd(endog, groups_arr, alpha=alpha)
            tukey_summary = tukey.summary()
            # parse tukey results
            tukey_data = tukey_summary.data[1:]  # skip header
            for row in tukey_data:
                g1, g2, meandiff, p_adj, lo, hi, reject = (
                    str(row[0]), str(row[1]), float(row[2]),
                    float(row[3]), float(row[4]), float(row[5]), bool(row[6]),
                )
                reject_matrix[(g1, g2)] = reject
                pairwise_rows.append([
                    g1, g2,
                    round(means.get(g1, float("nan")), 4),
                    round(means.get(g2, float("nan")), 4),
                    round(meandiff, 4),
                    round(p_adj, 4),
                    "Yes" if reject else "No",
                ])

        # ── DMRT ───────────────────────────────────────────────────────
        elif method == "dmrt":
            # Sort groups by descending mean
            sorted_groups = sorted(groups, key=lambda g: means[g], reverse=True)
            k = len(sorted_groups)
            se = np.sqrt(MSE / r)

            # Critical ranges for p = 2, 3, ..., k using studentized range
            critical_ranges: Dict[int, float] = {}
            for p in range(2, k + 1):
                try:
                    q = stats.studentized_range.ppf(1 - alpha, p, df_error)
                    critical_ranges[p] = float(q) * se
                except Exception:
                    q = stats.t.ppf(1 - alpha / 2, df_error) * np.sqrt(2) * se
                    critical_ranges[p] = float(q)

            for i in range(k):
                for j in range(i + 1, k):
                    p = j - i + 1
                    g1, g2 = sorted_groups[i], sorted_groups[j]
                    diff = abs(means[g1] - means[g2])
                    cr = critical_ranges.get(p, critical_ranges[max(critical_ranges.keys())])
                    significant = diff > cr
                    reject_matrix[(g1, g2)] = significant
                    pairwise_rows.append([
                        g1, g2,
                        round(means[g1], 4), round(means[g2], 4),
                        round(diff, 4), round(cr, 4),
                        p, "Yes" if significant else "No",
                    ])

        else:
            raise ValueError(f"Unknown method: '{method}'. Choose 'lsd', 'tukey', or 'dmrt'.")

        # Compact letter display
        cld = self._compact_letters(groups, reject_matrix)

        group_stats["letter"] = group_stats["group"].map(cld)
        group_stats["mean"] = group_stats["mean"].round(4)
        group_stats["std"] = group_stats["std"].round(4)

        # Build pairwise DataFrame
        if method in ("lsd", "dmrt"):
            pair_cols = ["Group 1", "Group 2", "Mean 1", "Mean 2", "Diff", "Critical Value", "Significant"]
            if method == "dmrt":
                pair_cols = ["Group 1", "Group 2", "Mean 1", "Mean 2", "Diff", "Critical Range", "p", "Significant"]
        else:
            pair_cols = ["Group 1", "Group 2", "Mean 1", "Mean 2", "Mean Diff", "p adj", "Significant"]

        pairwise_df = pd.DataFrame(pairwise_rows, columns=pair_cols)

        tables = [
            self._build_table("Group Means with Letter Display", group_stats),
            self._build_table("Pairwise Comparisons", pairwise_df),
        ]

        chart_specs = [
            ChartSpec(
                name="means_with_letters",
                title=f"Group Means with {method.upper()} Letters",
                chart_type="bar_with_letters",
                data={
                    "groups": groups,
                    "means": [round(means[g], 4) for g in groups],
                    "letters": [cld[g] for g in groups],
                    "std": [round(float(group_stats.loc[group_stats["group"] == g, "std"].iloc[0]), 4) for g in groups],
                },
                figsize=(12, 6),
            )
        ]

        return AnalysisResult(
            analysis_type=f"posthoc_{method}",
            summary_stats={
                "method": method,
                "alpha": alpha,
                "n_groups": len(groups),
                "MSE": round(MSE, 4),
                "df_error": df_error,
            },
            tables=tables,
            chart_specs=chart_specs,
            interpretation_data={
                "compact_letter_display": cld,
                "alpha": alpha,
            },
            warnings=analysis_warnings,
        )
