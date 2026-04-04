"""North Carolina Design II Analysis."""
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from statsmodels.stats.anova import anova_lm
from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class NCII_Analyzer(AbstractAnalyzer):
    def get_required_columns(self):
        return {"required": ["male", "female", "rep"]}

    def validate_input(self, df):
        errors = []
        for col in ["male", "female"]:
            if col not in df.columns:
                errors.append(f"Missing: '{col}'")
        return {"valid": len(errors) == 0, "errors": errors, "warnings": []}

    def run(self, df: pd.DataFrame, trait: str = None, **params) -> AnalysisResult:
        df = df.copy()
        nums = [c for c in df.select_dtypes(include=np.number).columns if c != "rep"]
        trait = trait or nums[0]
        df["male"] = df["male"].astype(str)
        df["female"] = df["female"].astype(str)

        model = smf.ols(f'{trait} ~ C(male) + C(female) + C(male):C(female)', data=df).fit()
        anova_table = anova_lm(model, typ=1)

        def ms(label):
            for idx in anova_table.index:
                if label.lower() in idx.lower():
                    return float(anova_table.loc[idx, "mean_sq"])
            return 0.0

        ms_m = ms("male") if "C(male)" in anova_table.index else 0.0
        ms_f = ms("female") if "C(female)" in anova_table.index else 0.0
        ms_mf = ms("male):C(female") if any("male):C(female" in i for i in anova_table.index) else 0.0
        ms_e = float(anova_table.loc["Residual", "mean_sq"]) if "Residual" in anova_table.index else 1.0

        m = df["male"].nunique()
        f = df["female"].nunique()
        r = df.groupby(["male", "female"]).size().mean()

        var_males = max((ms_m - ms_mf) / (f * r), 0)
        var_females = max((ms_f - ms_mf) / (m * r), 0)
        var_mf = max((ms_mf - ms_e) / r, 0)
        var_error = ms_e

        var_a = 2 * (var_males + var_females)
        var_d = 4 * var_mf
        var_total = var_a + var_d + var_error
        h2_n = var_a / var_total if var_total > 0 else 0
        h2_b = (var_a + var_d) / var_total if var_total > 0 else 0

        anova_rows = [[src, int(anova_table.loc[src, "df"]),
                       round(float(anova_table.loc[src, "sum_sq"]), 4),
                       round(float(anova_table.loc[src, "mean_sq"]), 4),
                       round(float(anova_table.loc[src, "F"]), 3) if not np.isnan(anova_table.loc[src, "F"]) else "-",
                       round(float(anova_table.loc[src, "PR(>F)"]), 4) if not np.isnan(anova_table.loc[src, "PR(>F)"]) else "-"]
                      for src in anova_table.index]

        # Interaction heatmap data
        cross_means = df.groupby(["male", "female"])[trait].mean().unstack(fill_value=0)
        tables = [
            {"title": "ANOVA Table", "columns": ["Source", "df", "SS", "MS", "F", "p"], "rows": anova_rows},
            {"title": "Variance Components & Heritability",
             "columns": ["Component", "Value"],
             "rows": [["Var_A", round(var_a, 6)], ["Var_D", round(var_d, 6)], ["Var_Error", round(var_error, 6)],
                      ["h² narrow", round(h2_n, 4)], ["H² broad", round(h2_b, 4)]]}
        ]
        chart_specs = [
            ChartSpec(name="interaction_heatmap", title="Male × Female Cross Means",
                      chart_type="heatmap",
                      data={"matrix": cross_means.values.tolist(),
                            "row_labels": cross_means.index.tolist(),
                            "col_labels": cross_means.columns.tolist()}, figsize=(10, 8)),
            ChartSpec(name="var_components", title="Variance Components",
                      chart_type="bar",
                      data={"labels": ["Var_A", "Var_D", "Var_Error"],
                            "values": [round(var_a, 4), round(var_d, 4), round(var_error, 4)]}, figsize=(7, 5))
        ]
        return AnalysisResult(
            analysis_type="nc2",
            summary_stats={"var_a": round(var_a, 6), "var_d": round(var_d, 6), "h2_narrow": round(h2_n, 4)},
            tables=tables, chart_specs=chart_specs,
            interpretation_data={"var_a": var_a, "var_d": var_d, "h2_narrow": h2_n},
            metadata={"trait": trait}
        )
