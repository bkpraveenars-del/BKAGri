"""Generation Mean Analysis (Mather & Jinks)."""
import numpy as np
import pandas as pd
from scipy import stats
from app.analysis.base import AbstractAnalyzer, AnalysisResult, ChartSpec


# Generation coefficient matrices for 3-param model [m, d, h]
GEN_COEFFS_3 = {
    "P1":  [1,  1,  0],
    "P2":  [1, -1,  0],
    "F1":  [1,  0,  1],
    "F2":  [1,  0,  0.5],
    "BC1": [1,  0.5, 0.5],
    "BC2": [1, -0.5, 0.5],
}
# 6-param model [m, d, h, i, j, l]
GEN_COEFFS_6 = {
    "P1":  [1,  1,  0,  1,  0,  0],
    "P2":  [1, -1,  0,  1,  0,  0],
    "F1":  [1,  0,  1,  0,  0,  1],
    "F2":  [1,  0,  0.5, 0.25, 0, 0.25],
    "BC1": [1,  0.5, 0.5, 0.25, 0.5, 0.25],
    "BC2": [1, -0.5, 0.5, 0.25, -0.5, 0.25],
}


class GenerationMeanAnalyzer(AbstractAnalyzer):
    def get_required_columns(self):
        return {"required": ["generation", "rep"], "optional": ["trait"]}

    def validate_input(self, df: pd.DataFrame):
        errors, warnings = [], []
        if "generation" not in df.columns:
            errors.append("Missing required column: 'generation'")
        else:
            valid_gens = {"P1", "P2", "F1", "F2", "BC1", "BC2"}
            found = set(df["generation"].str.upper().unique())
            missing = valid_gens - found
            if len(found) < 3:
                errors.append(f"Need at least 3 generation types, found: {found}")
            if missing:
                warnings.append(f"Missing generations: {missing}. Full 6-param model requires all 6.")
        numeric_cols = df.select_dtypes(include=np.number).columns.tolist()
        if not numeric_cols:
            errors.append("No numeric trait columns found.")
        return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}

    def run(self, df: pd.DataFrame, trait: str = None, **params) -> AnalysisResult:
        df = df.copy()
        df["generation"] = df["generation"].str.upper()
        numeric_cols = df.select_dtypes(include=np.number).columns.tolist()
        if trait is None:
            trait = numeric_cols[0]

        # Compute generation means and variances
        gen_stats = df.groupby("generation")[trait].agg(["mean", "var", "count"]).reset_index()
        gen_stats.columns = ["Generation", "Mean", "Variance", "N"]
        gen_stats["SE"] = np.sqrt(gen_stats["Variance"] / gen_stats["N"])

        gen_dict = dict(zip(gen_stats["Generation"], gen_stats["Mean"]))
        var_dict = dict(zip(gen_stats["Generation"], gen_stats["Variance"] / gen_stats["N"]))

        available_gens = set(gen_dict.keys())

        # Scaling tests
        scaling = {}
        if all(g in gen_dict for g in ["BC1", "P1", "F1"]):
            a_val = 2 * gen_dict["BC1"] - gen_dict["P1"] - gen_dict["F1"]
            a_var = 4 * var_dict["BC1"] + var_dict["P1"] + var_dict["F1"]
            a_se = np.sqrt(a_var)
            scaling["A"] = {"value": round(a_val, 4), "SE": round(a_se, 4),
                            "t": round(a_val / a_se, 3) if a_se > 0 else 0,
                            "significant": abs(a_val / a_se) > 1.96 if a_se > 0 else False}
        if all(g in gen_dict for g in ["BC2", "P2", "F1"]):
            b_val = 2 * gen_dict["BC2"] - gen_dict["P2"] - gen_dict["F1"]
            b_var = 4 * var_dict["BC2"] + var_dict["P2"] + var_dict["F1"]
            b_se = np.sqrt(b_var)
            scaling["B"] = {"value": round(b_val, 4), "SE": round(b_se, 4),
                            "t": round(b_val / b_se, 3) if b_se > 0 else 0,
                            "significant": abs(b_val / b_se) > 1.96 if b_se > 0 else False}
        if all(g in gen_dict for g in ["F2", "F1", "P1", "P2"]):
            c_val = 4 * gen_dict["F2"] - 2 * gen_dict["F1"] - gen_dict["P1"] - gen_dict["P2"]
            c_var = 16 * var_dict["F2"] + 4 * var_dict["F1"] + var_dict["P1"] + var_dict["P2"]
            c_se = np.sqrt(c_var)
            scaling["C"] = {"value": round(c_val, 4), "SE": round(c_se, 4),
                            "t": round(c_val / c_se, 3) if c_se > 0 else 0,
                            "significant": abs(c_val / c_se) > 1.96 if c_se > 0 else False}
        if all(g in gen_dict for g in ["F2", "BC1", "BC2"]):
            d_val = 2 * gen_dict["F2"] - gen_dict["BC1"] - gen_dict["BC2"]
            d_var = 4 * var_dict["F2"] + var_dict["BC1"] + var_dict["BC2"]
            d_se = np.sqrt(d_var)
            scaling["D"] = {"value": round(d_val, 4), "SE": round(d_se, 4),
                            "t": round(d_val / d_se, 3) if d_se > 0 else 0,
                            "significant": abs(d_val / d_se) > 1.96 if d_se > 0 else False}

        # 3-parameter WLS
        obs_gens = [g for g in ["P1", "P2", "F1", "F2", "BC1", "BC2"] if g in gen_dict]
        Y = np.array([gen_dict[g] for g in obs_gens])
        W = np.diag([1.0 / max(var_dict[g], 1e-10) for g in obs_gens])
        X3 = np.array([GEN_COEFFS_3[g] for g in obs_gens])
        try:
            beta3, res3, rank3, sv3 = np.linalg.lstsq(X3.T @ W @ X3, X3.T @ W @ Y, rcond=None)
            Y_pred3 = X3 @ beta3
            chi2_3 = float(np.sum((Y - Y_pred3) ** 2 * np.diag(W)))
            df_3 = len(obs_gens) - 3
            p_3 = 1 - stats.chi2.cdf(chi2_3, df_3) if df_3 > 0 else 1.0
        except Exception:
            beta3, chi2_3, df_3, p_3, Y_pred3 = [0, 0, 0], 0, 0, 1, Y

        # 6-parameter WLS (if enough generations)
        X6 = np.array([GEN_COEFFS_6[g] for g in obs_gens])
        try:
            beta6, _, _, _ = np.linalg.lstsq(X6.T @ W @ X6, X6.T @ W @ Y, rcond=None)
            Y_pred6 = X6 @ beta6
            chi2_6 = float(np.sum((Y - Y_pred6) ** 2 * np.diag(W)))
            df_6 = len(obs_gens) - 6
            p_6 = 1 - stats.chi2.cdf(chi2_6, df_6) if df_6 > 0 else 1.0
        except Exception:
            beta6, chi2_6, df_6, p_6, Y_pred6 = [0] * 6, 0, 0, 1, Y

        tables = [
            {
                "title": "Generation Means",
                "columns": ["Generation", "N", "Mean", "Variance", "SE"],
                "rows": gen_stats[["Generation", "N", "Mean", "Variance", "SE"]].round(4).values.tolist()
            },
            {
                "title": "Scaling Tests",
                "columns": ["Test", "Value", "SE", "t-value", "Significant"],
                "rows": [[k, v["value"], v["SE"], v["t"], "Yes" if v["significant"] else "No"]
                         for k, v in scaling.items()]
            },
            {
                "title": "Gene Effects — 3 Parameter Model",
                "columns": ["Parameter", "Estimate"],
                "rows": [["m (mean)", round(float(beta3[0]), 4)],
                         ["[d] (additive)", round(float(beta3[1]), 4)],
                         ["[h] (dominance)", round(float(beta3[2]), 4)],
                         ["Chi² (adequacy)", round(chi2_3, 4)],
                         ["df", df_3], ["p-value", round(p_3, 4)]]
            },
            {
                "title": "Gene Effects — 6 Parameter Model",
                "columns": ["Parameter", "Estimate"],
                "rows": [["m", round(float(beta6[0]), 4)], ["[d]", round(float(beta6[1]), 4)],
                         ["[h]", round(float(beta6[2]), 4)], ["[i] (aa)", round(float(beta6[3]), 4)],
                         ["[j] (ad)", round(float(beta6[4]), 4)], ["[l] (dd)", round(float(beta6[5]), 4)],
                         ["Chi² (adequacy)", round(chi2_6, 4)], ["df", df_6], ["p-value", round(p_6, 4)]]
            }
        ]

        chart_specs = [
            ChartSpec(name="gen_means", title="Observed vs Expected Generation Means",
                      chart_type="bar",
                      data={"labels": obs_gens, "values": Y.tolist(),
                            "overlay": Y_pred3.tolist()}, figsize=(10, 6)),
            ChartSpec(name="gene_effects", title="Estimated Gene Effects (3-Param Model)",
                      chart_type="bar",
                      data={"labels": ["m", "[d]", "[h]"],
                            "values": [round(float(v), 4) for v in beta3]}, figsize=(8, 5)),
        ]

        epistasis = any(v["significant"] for v in scaling.values())
        return AnalysisResult(
            analysis_type="gma", summary_stats={"n_generations": len(obs_gens),
                                                 "epistasis_detected": epistasis,
                                                 "m": round(float(beta3[0]), 4),
                                                 "d": round(float(beta3[1]), 4),
                                                 "h": round(float(beta3[2]), 4)},
            tables=tables, chart_specs=chart_specs,
            interpretation_data={"gene_effects": dict(zip(["m", "d", "h"], beta3.tolist())),
                                  "scaling_tests": scaling, "epistasis": epistasis},
            metadata={"trait": trait, "n_generations": len(obs_gens)},
            warnings=[]
        )
