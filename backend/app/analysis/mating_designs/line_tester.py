"""Line x Tester mating design analysis (Kempthorne 1957, Singh & Chaudhary 1985)."""

from typing import List

import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
from statsmodels.formula.api import ols
from statsmodels.stats.anova import anova_lm

from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class LineTesterAnalyzer(AbstractAnalyzer):
    """Analyse a Line x Tester mating design."""

    # ------------------------------------------------------------------ #
    # interface
    # ------------------------------------------------------------------ #
    def get_required_columns(self) -> dict:
        return {
            "required": ["line", "tester", "rep"],
            "optional": [],  # numeric trait columns detected automatically
        }

    def validate_input(self, df: pd.DataFrame) -> dict:
        df = self._normalize_columns(df)
        errors: List[str] = []
        warnings: List[str] = []
        for col in ("line", "tester", "rep"):
            if col not in df.columns:
                errors.append(f"Missing required column: '{col}'")
        numeric_cols = self._detect_numeric_columns(
            df.drop(columns=["line", "tester", "rep"], errors="ignore")
        )
        if not numeric_cols:
            errors.append("No numeric trait column found.")
        if df.shape[0] < 4:
            errors.append("Too few observations for analysis.")
        return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}

    # ------------------------------------------------------------------ #
    # main entry
    # ------------------------------------------------------------------ #
    def run(self, df: pd.DataFrame, **params) -> AnalysisResult:
        df = self._normalize_columns(df)
        trait = params.get("trait")
        if trait is None:
            trait = self._detect_numeric_columns(
                df.drop(columns=["line", "tester", "rep"], errors="ignore")
            )[0]

        lines = sorted(df["line"].unique())
        testers = sorted(df["tester"].unique())
        l = len(lines)  # noqa: E741
        t = len(testers)
        r = int(df.groupby(["line", "tester"]).size().mode().iloc[0])

        grand_mean = df[trait].mean()

        # ── cross means ──────────────────────────────────────────────
        cross_means = df.groupby(["line", "tester"])[trait].mean().unstack(fill_value=np.nan)
        line_means = df.groupby("line")[trait].mean()
        tester_means = df.groupby("tester")[trait].mean()

        # ── ANOVA via statsmodels ────────────────────────────────────
        formula = f"{trait} ~ C(line) + C(tester) + C(line):C(tester)"
        model = ols(formula, data=df).fit()
        anova_table = anova_lm(model, typ=2)

        ms_lines = anova_table.loc["C(line)", "sum_sq"] / anova_table.loc["C(line)", "df"]
        ms_testers = anova_table.loc["C(tester)", "sum_sq"] / anova_table.loc["C(tester)", "df"]
        ms_lt = anova_table.loc["C(line):C(tester)", "sum_sq"] / anova_table.loc["C(line):C(tester)", "df"]
        ms_error = anova_table.loc["Residual", "sum_sq"] / anova_table.loc["Residual", "df"]
        df_error = anova_table.loc["Residual", "df"]

        # ── GCA effects ─────────────────────────────────────────────
        gca_lines = {li: float(line_means[li] - grand_mean) for li in lines}
        gca_testers = {te: float(tester_means[te] - grand_mean) for te in testers}

        # ── SCA effects ─────────────────────────────────────────────
        sca: dict = {}
        for li in lines:
            for te in testers:
                try:
                    m_ij = cross_means.loc[li, te]
                except KeyError:
                    continue
                sca[(li, te)] = float(m_ij - line_means[li] - tester_means[te] + grand_mean)

        # ── SE & t-tests ────────────────────────────────────────────
        se_gca_line = float(np.sqrt(ms_error / (t * r)))
        se_gca_tester = float(np.sqrt(ms_error / (l * r)))
        se_sca = float(np.sqrt(ms_error / r))

        gca_line_tests = {}
        for li, g in gca_lines.items():
            t_val = g / se_gca_line if se_gca_line > 0 else np.nan
            p_val = 2 * (1 - stats.t.cdf(abs(t_val), df_error))
            gca_line_tests[li] = {"effect": g, "se": se_gca_line, "t": float(t_val), "p": float(p_val)}

        gca_tester_tests = {}
        for te, g in gca_testers.items():
            t_val = g / se_gca_tester if se_gca_tester > 0 else np.nan
            p_val = 2 * (1 - stats.t.cdf(abs(t_val), df_error))
            gca_tester_tests[te] = {"effect": g, "se": se_gca_tester, "t": float(t_val), "p": float(p_val)}

        sca_tests = {}
        for key, s in sca.items():
            t_val = s / se_sca if se_sca > 0 else np.nan
            p_val = 2 * (1 - stats.t.cdf(abs(t_val), df_error))
            sca_tests[key] = {"effect": s, "se": se_sca, "t": float(t_val), "p": float(p_val)}

        # ── Variance components (Singh & Chaudhary 1985) ─────────────
        var_gca_lines = max((ms_lines - ms_lt) / (t * r), 0.0)
        var_gca_testers = max((ms_testers - ms_lt) / (l * r), 0.0)
        var_sca = max((ms_lt - ms_error) / r, 0.0)

        gca_sca_ratio = (var_gca_lines + var_gca_testers) / var_sca if var_sca > 0 else np.inf

        # ── build tables ────────────────────────────────────────────
        anova_df = anova_table.reset_index().rename(columns={"index": "Source"})
        tables = [
            self._build_table("ANOVA", anova_df),
            self._build_table(
                "GCA Effects – Lines",
                pd.DataFrame(gca_line_tests).T.reset_index().rename(columns={"index": "Line"}),
            ),
            self._build_table(
                "GCA Effects – Testers",
                pd.DataFrame(gca_tester_tests).T.reset_index().rename(columns={"index": "Tester"}),
            ),
            self._build_table(
                "SCA Effects",
                pd.DataFrame(
                    [{"Line": k[0], "Tester": k[1], **v} for k, v in sca_tests.items()]
                ),
            ),
            self._build_table(
                "Variance Components",
                pd.DataFrame(
                    [
                        {"Component": "Var_GCA_lines", "Estimate": var_gca_lines},
                        {"Component": "Var_GCA_testers", "Estimate": var_gca_testers},
                        {"Component": "Var_SCA", "Estimate": var_sca},
                        {"Component": "GCA/SCA ratio", "Estimate": gca_sca_ratio},
                    ]
                ),
            ),
        ]

        # ── charts ──────────────────────────────────────────────────
        chart_specs = [
            ChartSpec(
                name="cross_means_heatmap",
                title=f"Cross Means – {trait}",
                chart_type="heatmap",
                data={
                    "x_labels": [str(te) for te in cross_means.columns],
                    "y_labels": [str(li) for li in cross_means.index],
                    "values": cross_means.values.tolist(),
                    "x_title": "Tester",
                    "y_title": "Line",
                },
            ),
            ChartSpec(
                name="gca_lines_bar",
                title="GCA Effects – Lines",
                chart_type="bar",
                data={
                    "categories": [str(li) for li in lines],
                    "values": [gca_lines[li] for li in lines],
                    "y_title": "GCA effect",
                },
            ),
            ChartSpec(
                name="gca_testers_bar",
                title="GCA Effects – Testers",
                chart_type="bar",
                data={
                    "categories": [str(te) for te in testers],
                    "values": [gca_testers[te] for te in testers],
                    "y_title": "GCA effect",
                },
            ),
            ChartSpec(
                name="gca_scatter",
                title="GCA Lines vs GCA Testers",
                chart_type="scatter",
                data={
                    "points": [
                        {"x": gca_lines[li], "y": gca_testers[te], "label": f"{li}x{te}"}
                        for li in lines
                        for te in testers
                    ],
                    "x_title": "GCA Line",
                    "y_title": "GCA Tester",
                },
            ),
        ]

        # ── interpretation ──────────────────────────────────────────
        interpretation = {
            "trait": trait,
            "grand_mean": float(grand_mean),
            "n_lines": l,
            "n_testers": t,
            "n_reps": r,
            "var_gca_lines": float(var_gca_lines),
            "var_gca_testers": float(var_gca_testers),
            "var_sca": float(var_sca),
            "gca_sca_ratio": float(gca_sca_ratio) if np.isfinite(gca_sca_ratio) else None,
            "best_line_gca": max(gca_lines, key=gca_lines.get),
            "best_tester_gca": max(gca_testers, key=gca_testers.get),
            "best_cross": max(sca, key=sca.get),
        }

        return AnalysisResult(
            analysis_type="line_tester",
            summary_stats={
                "grand_mean": float(grand_mean),
                "ms_lines": float(ms_lines),
                "ms_testers": float(ms_testers),
                "ms_lt": float(ms_lt),
                "ms_error": float(ms_error),
            },
            tables=tables,
            chart_specs=chart_specs,
            interpretation_data=interpretation,
        )
