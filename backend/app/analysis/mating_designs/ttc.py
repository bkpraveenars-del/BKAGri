"""Triple Test Cross Analysis (Kearsey & Jinks 1968)."""
import numpy as np
import pandas as pd
from scipy import stats
from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


class TTC_Analyzer(AbstractAnalyzer):
    def get_required_columns(self):
        return {"required": ["family", "tester"]}

    def validate_input(self, df):
        errors = []
        for c in ["family", "tester"]:
            if c not in df.columns:
                errors.append(f"Missing: '{c}'")
        if "tester" in df.columns:
            testers = set(df["tester"].str.upper().unique())
            if not testers.issuperset({"P1", "P2", "F1"}):
                errors.append(f"Tester column must contain P1, P2, F1. Found: {testers}")
        return {"valid": len(errors) == 0, "errors": errors, "warnings": []}

    def run(self, df: pd.DataFrame, trait: str = None, **params) -> AnalysisResult:
        df = df.copy()
        nums = [c for c in df.select_dtypes(include=np.number).columns if c not in ["rep"]]
        trait = trait or nums[0]
        df["family"] = df["family"].astype(str)
        df["tester"] = df["tester"].str.upper()

        # Mean per family × tester
        fam_means = df.groupby(["family", "tester"])[trait].mean().unstack()
        families = fam_means.index.tolist()

        # L_i = P1_i + P2_i - 2*F1_i (epistasis test)
        L_vals = []
        for fam in families:
            p1 = fam_means.loc[fam, "P1"] if "P1" in fam_means.columns else np.nan
            p2 = fam_means.loc[fam, "P2"] if "P2" in fam_means.columns else np.nan
            f1 = fam_means.loc[fam, "F1"] if "F1" in fam_means.columns else np.nan
            if not any(np.isnan([p1, p2, f1])):
                L_vals.append({"family": fam, "P1": round(p1, 4), "P2": round(p2, 4),
                                "F1": round(f1, 4), "L_i": round(p1 + p2 - 2 * f1, 4)})

        L_arr = np.array([v["L_i"] for v in L_vals])
        if len(L_arr) > 1:
            t_stat, p_val = stats.ttest_1samp(L_arr, 0)
        else:
            t_stat, p_val = 0, 1

        # D and H estimates
        D_vals = [(fam_means.loc[f, "P1"] - fam_means.loc[f, "P2"]) ** 2
                  for f in families if "P1" in fam_means.columns and "P2" in fam_means.columns]
        H_vals = [((fam_means.loc[f, "P1"] + fam_means.loc[f, "P2"]) / 2 - fam_means.loc[f, "F1"]) ** 2
                  for f in families if all(c in fam_means.columns for c in ["P1", "P2", "F1"])]
        D_est = 8 / len(D_vals) * sum(D_vals) if D_vals else 0
        H_est = 8 / len(H_vals) * sum(H_vals) if H_vals else 0

        tables = [
            {"title": "L_i Values (Epistasis Test)",
             "columns": ["Family", "P1 Mean", "P2 Mean", "F1 Mean", "L_i"],
             "rows": [[v["family"], v["P1"], v["P2"], v["F1"], v["L_i"]] for v in L_vals]},
            {"title": "Epistasis Test Summary",
             "columns": ["Statistic", "Value"],
             "rows": [["Mean L_i", round(float(np.mean(L_arr)), 4) if len(L_arr) else 0],
                      ["t-statistic", round(float(t_stat), 3)],
                      ["p-value", round(float(p_val), 4)],
                      ["Epistasis", "Detected (p<0.05)" if p_val < 0.05 else "Not detected"]]},
            {"title": "Genetic Components",
             "columns": ["Parameter", "Estimate"],
             "rows": [["D (additive)", round(D_est, 4)], ["H (dominance)", round(H_est, 4)]]}
        ]
        chart_specs = [
            ChartSpec(name="l_values", title="L_i Values per Family (Epistasis Indicator)",
                      chart_type="bar",
                      data={"labels": [v["family"] for v in L_vals],
                            "values": [v["L_i"] for v in L_vals]}, figsize=(10, 5))
        ]
        return AnalysisResult(
            analysis_type="ttc",
            summary_stats={"epistasis_detected": p_val < 0.05, "t_stat": round(float(t_stat), 3),
                            "p_val": round(float(p_val), 4), "D": round(D_est, 4), "H": round(H_est, 4)},
            tables=tables, chart_specs=chart_specs,
            interpretation_data={"epistasis_p": p_val, "D": D_est, "H": H_est},
            metadata={"trait": trait, "n_families": len(families)}
        )
