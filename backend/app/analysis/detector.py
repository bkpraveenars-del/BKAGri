"""Heuristic detector that infers the most appropriate analysis type from a DataFrame."""

from __future__ import annotations

import re
from typing import Dict, List, Set, Tuple

import pandas as pd


# ── Column-pattern sets for each analysis type ──────────────────────────────
# Each entry is (analysis_type, required_patterns, optional_patterns, bonus_weight)
# Patterns are matched against normalised column names (lowercase, underscores).

_ANALYSIS_SIGNATURES: List[Tuple[str, List[str], List[str], float]] = [
    # Mating designs
    ("diallel", ["parent_i", "parent_j"], ["cross", "f1", "trait"], 0.15),
    ("line_tester", ["line", "tester"], ["cross", "trait", "rep"], 0.15),
    ("north_carolina_i", ["male", "female", "set"], ["rep", "trait"], 0.12),
    ("north_carolina_ii", ["male", "female"], ["rep", "set", "trait"], 0.10),
    ("north_carolina_iii", ["family", "generation"], ["tester", "trait"], 0.10),
    # Generation mean analysis
    ("gma", ["generation", "mean", "variance"], ["n", "se"], 0.15),
    # Genomic / molecular
    ("gwas", ["sample_id"], [], 0.05),  # boosted later if many marker cols
    ("genomic_prediction", ["sample_id"], ["trait"], 0.04),
    ("pedigree", ["individual_id", "parent1_id", "parent2_id"], ["sex", "generation"], 0.15),
    # GxE
    ("gxe", ["genotype", "environment"], ["trait", "rep", "yield"], 0.12),
    ("ammi", ["genotype", "environment"], ["yield", "rep"], 0.11),
    ("gge_biplot", ["genotype", "environment"], ["yield"], 0.10),
    ("stability", ["genotype", "environment"], ["yield", "mean"], 0.09),
    # Field trial designs
    ("rcbd", ["genotype", "block"], ["rep", "trait"], 0.10),
    ("alpha_lattice", ["genotype", "block", "rep", "sub_block"], [], 0.13),
    ("augmented_design", ["genotype", "block", "check"], [], 0.13),
    ("split_plot", ["main_plot", "sub_plot", "rep"], ["trait"], 0.12),
    ("strip_plot", ["row_factor", "col_factor", "rep"], ["trait"], 0.12),
    ("lattice_square", ["genotype", "block", "rep", "row", "col"], [], 0.13),
    ("field_trial", ["genotype", "rep"], [], 0.06),
    # Classical statistics
    ("correlation_regression", ["trait"], [], 0.02),
    ("path_analysis", ["trait", "dependent"], [], 0.05),
    ("d2_analysis", ["genotype"], [], 0.03),
    ("dfa", ["group"], [], 0.04),
    ("chi_square", ["observed"], ["expected"], 0.08),
    ("ttest", ["group", "value"], [], 0.06),
    ("anova", ["genotype"], ["trait"], 0.04),
    ("post_hoc", ["genotype", "trait"], [], 0.03),
]


def _normalise_columns(df: pd.DataFrame) -> List[str]:
    return [str(c).strip().lower().replace(" ", "_") for c in df.columns]


def _col_matches_pattern(col: str, pattern: str) -> bool:
    """Fuzzy match: the pattern appears anywhere in the column name."""
    return pattern in col


def _count_marker_columns(cols: List[str]) -> int:
    """Count columns that look like SNP/marker loci (e.g. 'snp_001', 'chr1_1234', 'S1_1234')."""
    marker_re = re.compile(
        r"^(snp|marker|locus|loc|chr\d|s\d|m\d)", re.IGNORECASE
    )
    return sum(1 for c in cols if marker_re.match(c))


def detect_analysis_type(df: pd.DataFrame) -> Dict:
    """Return {"detected_type": str, "confidence": float, "reasoning": str, "alternatives": list}."""

    norm_cols = _normalise_columns(df)
    norm_set: Set[str] = set(norm_cols)
    num_numeric = sum(
        1 for c in df.columns if pd.api.types.is_numeric_dtype(df[c])
    )

    scores: List[Tuple[str, float, str]] = []

    for atype, required, optional, bonus in _ANALYSIS_SIGNATURES:
        # Count how many required patterns are present
        req_hits = sum(
            1 for pat in required if any(_col_matches_pattern(c, pat) for c in norm_cols)
        )
        if not required:
            req_ratio = 0.0
        else:
            req_ratio = req_hits / len(required)

        # Must have at least half of required patterns
        if required and req_ratio < 0.5:
            continue

        opt_hits = sum(
            1 for pat in optional if any(_col_matches_pattern(c, pat) for c in norm_cols)
        )
        opt_ratio = opt_hits / max(len(optional), 1)

        score = req_ratio * 0.6 + opt_ratio * 0.2 + bonus

        # Bonus for many numeric columns in trait-heavy analyses
        if atype in ("field_trial", "anova", "correlation_regression", "d2_analysis"):
            if num_numeric >= 3:
                score += 0.05

        # GWAS / genomic prediction boost for many marker-like columns
        if atype in ("gwas", "genomic_prediction"):
            n_markers = _count_marker_columns(norm_cols)
            if n_markers > 20:
                score += 0.35
            elif n_markers > 5:
                score += 0.15

        reasoning_parts = []
        if req_hits:
            reasoning_parts.append(
                f"matched {req_hits}/{len(required)} required column patterns"
            )
        if opt_hits:
            reasoning_parts.append(
                f"matched {opt_hits}/{len(optional)} optional patterns"
            )
        reasoning = "; ".join(reasoning_parts) if reasoning_parts else "heuristic match"

        scores.append((atype, round(score, 4), reasoning))

    if not scores:
        return {
            "detected_type": "unknown",
            "confidence": 0.0,
            "reasoning": "No column patterns matched any known analysis type.",
            "alternatives": [],
        }

    scores.sort(key=lambda x: x[1], reverse=True)
    best_type, best_score, best_reason = scores[0]

    # Normalise confidence to 0-1 range (cap at 1.0)
    confidence = min(best_score, 1.0)

    alternatives = [
        {"type": t, "confidence": round(min(s, 1.0), 4), "reasoning": r}
        for t, s, r in scores[1:6]
    ]

    return {
        "detected_type": best_type,
        "confidence": round(confidence, 4),
        "reasoning": best_reason,
        "alternatives": alternatives,
    }
