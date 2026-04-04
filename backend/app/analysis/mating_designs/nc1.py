"""North Carolina Design I Analysis."""
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from statsmodels.stats.anova import anova_lm
from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class NCI_Analyzer(AbstractAnalyzer):
    def get_required_columns(self):
        return {"required": ["male", "female", "rep"], "optional": ["set"]}

    def validate_input(self, df):
        errors = []
        for col in ["male", "female"]:
            if col not in df.columns:
                errors.append(f"Missing required column: '{col}'")
        nums = df.select_dtypes(include=np.number).columns.tolist()
        if not nums:
            errors.append("No numeric trait columns found.")
        return {"valid": len(errors) == 0, "errors": errors, "warnings": []}

    def run(self, df: pd.DataFrame, trait: str = None, **params) -> AnalysisResult:
        df = df.copy()
        nums = df.select_dtypes(include=np.number).columns.tolist()
        if trait is None:
            rep_col = "rep" if "rep" in df.columns else None
            nums = [c for c in nums if c != rep_col]
            trait = nums[0] if nums else df.columns[-1]

        # Nested ANOVA: trait ~ male + female(male)
        df["male"] = df["male"].astype(str)
        df["female"] = df["female"].astype(str)
        model = smf.ols(f'{trait} ~ C(male) + C(female):C(male)', data=df).fit()
        anova_table = anova_lm(model, typ=1)

        ms_males = float(anova_table.loc["C(male)", "mean_sq"]) if "C(male)" in anova_table.index else 0
        ms_females = 0
        for idx in anova_table.index:
            if "female" in idx.lower():
                ms_females = float(anova_table.loc[idx, "mean_sq"])
                break
        ms_error = float(anova_table.loc["Residual", "mean_sq"]) if "Residual" in anova_table.index else 1

        n_males = df["male"].nunique()
        n_females = df.groupby("male")["female"].nunique().mean()
        r = df.groupby(["male", "female"]).size().mean()

        var_males = max((ms_males - ms_females) / (n_females * r), 0)
        var_females = max((ms_females - ms_error) / r, 0)
        var_error = ms_error

        var_a = 4 * var_males
        var_d = 4 * (var_females - var_males) if var_females > var_males else 0
        var_total = var_a + var_d + var_error
        h2_narrow = var_a / var_total if var_total > 0 else 0
        h2_broad = (var_a + var_d) / var_total if var_total > 0 else 0

        anova_rows = []
        for source in anova_table.index:
            row = anova_table.loc[source]
            anova_rows.append([source, int(row.get("df", 0)), round(float(row.get("sum_sq", 0)), 4),
                                round(float(row.get("mean_sq", 0)), 4),
                                round(float(row.get("F", 0)), 3) if not np.isnan(row.get("F", np.nan)) else "-",
                                round(float(row.get("PR(>F)", 1)), 4) if not np.isnan(row.get("PR(>F)", np.nan)) else "-"])

        tables = [
            {"title": "ANOVA Table", "columns": ["Source", "df", "SS", "MS", "F", "p-value"], "rows": anova_rows},
            {"title": "Variance Components", "columns": ["Component", "Estimate"],
             "rows": [["Var_males (σ²_m)", round(var_males, 6)], ["Var_females/males (σ²_f)", round(var_females, 6)],
                      ["Var_error (σ²_e)", round(var_error, 6)], ["Var_A (additive)", round(var_a, 6)],
                      ["Var_D (dominance)", round(var_d, 6)]]},
            {"title": "Heritability", "columns": ["Estimate", "Value"],
             "rows": [["h² narrow-sense", round(h2_narrow, 4)], ["H² broad-sense", round(h2_broad, 4)]]}
        ]
        chart_specs = [
            ChartSpec(name="var_components", title="Variance Components",
                      chart_type="bar",
                      data={"labels": ["Var_A", "Var_D", "Var_Error"],
                            "values": [round(var_a, 4), round(var_d, 4), round(var_error, 4)]}, figsize=(8, 5))
        ]
        return AnalysisResult(
            analysis_type="nc1",
            summary_stats={"var_a": round(var_a, 6), "var_d": round(var_d, 6), "h2_narrow": round(h2_narrow, 4)},
            tables=tables, chart_specs=chart_specs,
            interpretation_data={"var_a": var_a, "var_d": var_d, "h2_narrow": h2_narrow, "h2_broad": h2_broad},
            metadata={"trait": trait}
        )
