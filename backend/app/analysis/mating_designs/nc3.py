"""North Carolina Design III Analysis."""
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from statsmodels.stats.anova import anova_lm
from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class NCIII_Analyzer(AbstractAnalyzer):
    def get_required_columns(self):
        return {"required": ["family", "parent_cross"]}

    def validate_input(self, df):
        errors = []
        for c in ["family", "parent_cross"]:
            if c not in df.columns:
                errors.append(f"Missing: '{c}'")
        return {"valid": len(errors) == 0, "errors": errors, "warnings": []}

    def run(self, df: pd.DataFrame, trait: str = None, **params) -> AnalysisResult:
        df = df.copy()
        nums = [c for c in df.select_dtypes(include=np.number).columns if c not in ["rep"]]
        trait = trait or nums[0]
        df["family"] = df["family"].astype(str)
        df["parent_cross"] = df["parent_cross"].astype(str).str.upper()

        model = smf.ols(f'{trait} ~ C(family) + C(parent_cross) + C(family):C(parent_cross)', data=df).fit()
        anova_table = anova_lm(model, typ=1)

        def get_ms(key):
            for idx in anova_table.index:
                if key.lower() in idx.lower():
                    return float(anova_table.loc[idx, "mean_sq"])
            return 0.0

        ms_fam = get_ms("family")
        ms_parent = get_ms("parent_cross")
        ms_inter = get_ms("family):C(parent")
        ms_error = float(anova_table.loc["Residual", "mean_sq"]) if "Residual" in anova_table.index else 1.0

        r = df.groupby(["family", "parent_cross"]).size().mean()
        D = max(8 * (ms_fam - ms_inter) / r, 0)  # additive variance
        H = max(8 * (ms_inter - ms_error) / r, 0)  # dominance variance
        D_plus_H = D + H
        h2_n = D / (D_plus_H + ms_error) if (D_plus_H + ms_error) > 0 else 0

        epistasis_f = (ms_inter / ms_error) if ms_error > 0 else 0
        from scipy import stats
        df_inter = int(anova_table.loc[[i for i in anova_table.index if "family):C(parent" in i], "df"].values[0]) if any("family):C(parent" in i for i in anova_table.index) else 1
        df_resid = int(anova_table.loc["Residual", "df"]) if "Residual" in anova_table.index else 1
        p_epistasis = 1 - stats.f.cdf(epistasis_f, df_inter, df_resid)

        anova_rows = [[src, int(anova_table.loc[src, "df"]),
                       round(float(anova_table.loc[src, "sum_sq"]), 4),
                       round(float(anova_table.loc[src, "mean_sq"]), 4)] for src in anova_table.index]

        family_means = df.groupby(["family", "parent_cross"])[trait].mean().unstack(fill_value=np.nan)
        tables = [
            {"title": "ANOVA Table", "columns": ["Source", "df", "SS", "MS"], "rows": anova_rows},
            {"title": "Genetic Parameters",
             "columns": ["Parameter", "Value"],
             "rows": [["D (additive variance estimate)", round(D, 4)],
                      ["H (dominance variance estimate)", round(H, 4)],
                      ["h² narrow-sense", round(h2_n, 4)],
                      ["Epistasis F-test", round(epistasis_f, 3)],
                      ["Epistasis p-value", round(p_epistasis, 4)],
                      ["Epistasis detected", "Yes" if p_epistasis < 0.05 else "No"]]}
        ]
        chart_specs = [
            ChartSpec(name="family_comparison", title="Family Means by Parent Cross",
                      chart_type="heatmap",
                      data={"matrix": family_means.values.tolist(),
                            "row_labels": family_means.index.tolist(),
                            "col_labels": family_means.columns.tolist()}, figsize=(10, 7))
        ]
        return AnalysisResult(
            analysis_type="nc3",
            summary_stats={"D": round(D, 4), "H": round(H, 4), "h2_narrow": round(h2_n, 4),
                            "epistasis_detected": p_epistasis < 0.05},
            tables=tables, chart_specs=chart_specs,
            interpretation_data={"D": D, "H": H, "h2_narrow": h2_n, "epistasis_p": p_epistasis},
            metadata={"trait": trait}
        )
