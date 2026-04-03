"""Diallel analysis – Griffing's Methods 2 & 4, Models I & II, plus Hayman Vr-Wr."""

from typing import List

import numpy as np
import pandas as pd
from scipy import stats

from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class DiallelAnalyzer(AbstractAnalyzer):
    """Full / half-diallel analysis following Griffing (1956) and Hayman (1954)."""

    # ------------------------------------------------------------------ #
    # interface
    # ------------------------------------------------------------------ #
    def get_required_columns(self) -> dict:
        return {
            "required": ["parent_i", "parent_j", "rep", "trait"],
            "optional": [],
        }

    def validate_input(self, df: pd.DataFrame) -> dict:
        df = self._normalize_columns(df)
        errors: List[str] = []
        warnings: List[str] = []
        for col in ("parent_i", "parent_j", "rep"):
            if col not in df.columns:
                errors.append(f"Missing required column: '{col}'")
        numeric = self._detect_numeric_columns(
            df.drop(columns=["parent_i", "parent_j", "rep"], errors="ignore")
        )
        if not numeric:
            errors.append("No numeric trait column found.")
        return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}

    # ------------------------------------------------------------------ #
    # main
    # ------------------------------------------------------------------ #
    def run(self, df: pd.DataFrame, **params) -> AnalysisResult:
        df = self._normalize_columns(df)
        trait = params.get("trait")
        if trait is None:
            trait = self._detect_numeric_columns(
                df.drop(columns=["parent_i", "parent_j", "rep"], errors="ignore")
            )[0]

        method = int(params.get("method", 2))  # 2 or 4
        model = int(params.get("model", 1))  # 1 (fixed) or 2 (random)

        parents = sorted(set(df["parent_i"].unique()) | set(df["parent_j"].unique()))
        p = len(parents)
        parent_idx = {par: i for i, par in enumerate(parents)}

        r = int(df.groupby(["parent_i", "parent_j"]).size().mode().iloc[0])

        # ── build half-diallel means matrix ──────────────────────────
        means_mat = np.full((p, p), np.nan)
        for (pi, pj), grp in df.groupby(["parent_i", "parent_j"]):
            i, j = parent_idx[pi], parent_idx[pj]
            m = grp[trait].mean()
            means_mat[i, j] = m
            means_mat[j, i] = m

        grand_mean = float(np.nanmean(df[trait]))

        # ── marginal sums / means ────────────────────────────────────
        # Yi. = sum over row i of the half-diallel (including selfing if method 2)
        include_selfs = method == 2
        Yi = np.zeros(p)
        for i in range(p):
            vals = []
            for j in range(p):
                if not include_selfs and i == j:
                    continue
                if not np.isnan(means_mat[i, j]):
                    vals.append(means_mat[i, j])
            Yi[i] = sum(vals)

        Y_total = Yi.sum() / 2  # each off-diag counted twice
        if include_selfs:
            Y_total = sum(
                means_mat[i, j]
                for i in range(p)
                for j in range(i, p)
                if not np.isnan(means_mat[i, j])
            )

        n_entries = p * (p + 1) // 2 if include_selfs else p * (p - 1) // 2
        correction = 2 * Y_total  # sum of all entries (half-diallel)

        # ── GCA effects ─────────────────────────────────────────────
        if include_selfs:
            # Method 2: gi = 1/(p+2) * (Yi. + Yii - 2*Y../n_entries * ?? )
            # Standard Griffing Method 2:
            # gi = (1/(p+2)) * (sum_row_i(including self) - (2/p(p+2)) * Y_total_half)
            # Simpler re-derivation:
            denom = p + 2
            T = Y_total
            gca = np.array([
                (1.0 / denom) * (Yi[i] + means_mat[i, i] - 2.0 * T / p) for i in range(p)
            ])
        else:
            # Method 4: gi = (1/(p-2)) * (Yi. - 2*Y../p)
            denom = p - 2
            T = Y_total
            gca = np.array([
                (1.0 / denom) * (Yi[i] - 2.0 * T / p) for i in range(p)
            ])

        # ── SCA effects ─────────────────────────────────────────────
        sca_mat = np.full((p, p), np.nan)
        for i in range(p):
            for j in range(i, p):
                if not include_selfs and i == j:
                    continue
                if np.isnan(means_mat[i, j]):
                    continue
                sca_mat[i, j] = means_mat[i, j] - gca[i] - gca[j] - grand_mean
                sca_mat[j, i] = sca_mat[i, j]

        # ── Griffing ANOVA ──────────────────────────────────────────
        # SS_GCA
        if include_selfs:
            ss_gca = (p + 2) * np.sum(gca ** 2)
            df_gca = p - 1
        else:
            ss_gca = (p - 2) * np.sum(gca ** 2)
            df_gca = p - 1

        # SS_SCA
        ss_sca = 0.0
        for i in range(p):
            for j in range(i, p):
                if not include_selfs and i == j:
                    continue
                if np.isnan(sca_mat[i, j]):
                    continue
                ss_sca += sca_mat[i, j] ** 2
        if include_selfs:
            df_sca = p * (p - 1) // 2
        else:
            df_sca = p * (p - 1) // 2 - (p - 1)

        ms_gca = ss_gca / df_gca if df_gca > 0 else 0.0
        ms_sca = ss_sca / df_sca if df_sca > 0 else 0.0

        # Error MS from replications
        ss_error = 0.0
        df_error = 0
        for (pi, pj), grp in df.groupby(["parent_i", "parent_j"]):
            cell_mean = grp[trait].mean()
            ss_error += ((grp[trait] - cell_mean) ** 2).sum()
            df_error += len(grp) - 1
        ms_error = ss_error / df_error if df_error > 0 else 0.0

        f_gca = ms_gca / ms_sca if ms_sca > 0 else np.inf
        f_sca = ms_sca / ms_error if ms_error > 0 else np.inf
        p_gca = 1.0 - stats.f.cdf(f_gca, df_gca, df_sca) if np.isfinite(f_gca) else 0.0
        p_sca = 1.0 - stats.f.cdf(f_sca, df_sca, df_error) if np.isfinite(f_sca) else 0.0

        # ── Variance components (Model II) ───────────────────────────
        var_gca = max((ms_gca - ms_sca) / p, 0.0) if model == 2 else None
        var_sca = max((ms_sca - ms_error) / r, 0.0) if model == 2 else None
        var_error = float(ms_error)

        h2_narrow = None
        if model == 2 and var_gca is not None and var_sca is not None:
            vp = 4 * var_gca + var_sca + var_error
            h2_narrow = (4 * var_gca) / vp if vp > 0 else 0.0

        # ── Hayman Vr-Wr analysis ────────────────────────────────────
        Vr = np.zeros(p)
        Wr = np.zeros(p)
        for i in range(p):
            row_vals = []
            for j in range(p):
                if not np.isnan(means_mat[i, j]):
                    row_vals.append(means_mat[i, j])
            row_arr = np.array(row_vals)
            Vr[i] = np.var(row_arr, ddof=1) if len(row_arr) > 1 else 0.0

            # Wr = cov of array i with the parental values
            paired = []
            for j in range(p):
                if not np.isnan(means_mat[i, j]) and not np.isnan(means_mat[j, j]):
                    paired.append((means_mat[i, j], means_mat[j, j]))
            if len(paired) > 1:
                arr_x = np.array([v[0] for v in paired])
                arr_y = np.array([v[1] for v in paired])
                Wr[i] = np.cov(arr_x, arr_y, ddof=1)[0, 1]
            else:
                Wr[i] = 0.0

        # regression Wr on Vr
        if np.std(Vr) > 0:
            slope, intercept, r_val, p_wr, se_slope = stats.linregress(Vr, Wr)
            # test b = 1
            t_b1 = (slope - 1.0) / se_slope if se_slope > 0 else np.nan
            p_b1 = 2 * (1 - stats.t.cdf(abs(t_b1), p - 2)) if not np.isnan(t_b1) else np.nan
        else:
            slope, intercept, r_val, p_wr, t_b1, p_b1 = (np.nan,) * 6

        # ── build tables ────────────────────────────────────────────
        anova_rows = pd.DataFrame(
            [
                {"Source": "GCA", "df": df_gca, "SS": ss_gca, "MS": ms_gca, "F": f_gca, "p": p_gca},
                {"Source": "SCA", "df": df_sca, "SS": ss_sca, "MS": ms_sca, "F": f_sca, "p": p_sca},
                {"Source": "Error", "df": df_error, "SS": ss_error, "MS": ms_error, "F": np.nan, "p": np.nan},
            ]
        )
        tables = [
            self._build_table("Griffing ANOVA", anova_rows),
            self._build_table(
                "GCA Effects",
                pd.DataFrame({"Parent": parents, "GCA": gca.tolist()}),
            ),
        ]

        sca_records = []
        for i in range(p):
            for j in range(i, p):
                if not np.isnan(sca_mat[i, j]):
                    sca_records.append(
                        {"Parent_i": parents[i], "Parent_j": parents[j], "SCA": sca_mat[i, j]}
                    )
        tables.append(self._build_table("SCA Effects", pd.DataFrame(sca_records)))

        if model == 2:
            tables.append(
                self._build_table(
                    "Variance Components",
                    pd.DataFrame(
                        [
                            {"Component": "sigma2_GCA", "Estimate": var_gca},
                            {"Component": "sigma2_SCA", "Estimate": var_sca},
                            {"Component": "sigma2_Error", "Estimate": var_error},
                            {"Component": "h2_narrow", "Estimate": h2_narrow},
                        ]
                    ),
                )
            )

        tables.append(
            self._build_table(
                "Hayman Vr-Wr",
                pd.DataFrame({"Parent": parents, "Vr": Vr.tolist(), "Wr": Wr.tolist()}),
            )
        )

        # ── charts ──────────────────────────────────────────────────
        chart_specs = [
            ChartSpec(
                name="gca_bar",
                title="GCA Effects",
                chart_type="bar",
                data={
                    "categories": [str(pa) for pa in parents],
                    "values": gca.tolist(),
                    "y_title": "GCA effect",
                },
            ),
            ChartSpec(
                name="sca_heatmap",
                title="SCA Effects (triangular)",
                chart_type="heatmap",
                data={
                    "x_labels": [str(pa) for pa in parents],
                    "y_labels": [str(pa) for pa in parents],
                    "values": np.where(np.isnan(sca_mat), None, sca_mat).tolist(),
                    "triangular": True,
                },
            ),
            ChartSpec(
                name="hayman_vr_wr",
                title="Hayman Vr-Wr Scatter",
                chart_type="scatter",
                data={
                    "points": [
                        {"x": float(Vr[i]), "y": float(Wr[i]), "label": str(parents[i])}
                        for i in range(p)
                    ],
                    "regression": {
                        "slope": float(slope) if np.isfinite(slope) else None,
                        "intercept": float(intercept) if np.isfinite(intercept) else None,
                    },
                    "x_title": "Vr",
                    "y_title": "Wr",
                },
            ),
            ChartSpec(
                name="variance_proportion",
                title="Variance Proportions",
                chart_type="bar",
                data={
                    "categories": ["GCA", "SCA", "Error"],
                    "values": [
                        float(var_gca) if var_gca is not None else float(ms_gca),
                        float(var_sca) if var_sca is not None else float(ms_sca),
                        float(var_error),
                    ],
                    "y_title": "Variance",
                },
            ),
        ]

        interpretation = {
            "trait": trait,
            "method": method,
            "model": model,
            "n_parents": p,
            "n_reps": r,
            "grand_mean": grand_mean,
            "gca_f": float(f_gca) if np.isfinite(f_gca) else None,
            "sca_f": float(f_sca) if np.isfinite(f_sca) else None,
            "gca_p": float(p_gca),
            "sca_p": float(p_sca),
            "h2_narrow": float(h2_narrow) if h2_narrow is not None else None,
            "hayman_slope": float(slope) if np.isfinite(slope) else None,
            "hayman_b1_test_p": float(p_b1) if not np.isnan(p_b1) else None,
            "best_gca_parent": parents[int(np.argmax(gca))],
        }

        return AnalysisResult(
            analysis_type="diallel",
            summary_stats={
                "grand_mean": grand_mean,
                "ms_gca": float(ms_gca),
                "ms_sca": float(ms_sca),
                "ms_error": float(ms_error),
            },
            tables=tables,
            chart_specs=chart_specs,
            interpretation_data=interpretation,
        )
