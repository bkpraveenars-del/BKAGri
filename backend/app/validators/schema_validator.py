"""Schema validator for PHENOVISTA uploaded files.

validate_file(df, detected_type=None) inspects a pandas DataFrame and returns
a structured dict describing which analysis type best fits the data.
"""

from __future__ import annotations

import re
from typing import Any

import pandas as pd


# ---------------------------------------------------------------------------
# Required-column specifications for every supported analysis type.
# Each entry may contain:
#   required         – column names that must be present (exact, after normalisation)
#   optional         – column names that boost confidence if present
#   numeric_required – at least one numeric (trait) column must exist beyond the key cols
#   min_traits       – minimum number of numeric columns required
#   marker_pattern   – regex; columns matching it are counted as genomic markers
# ---------------------------------------------------------------------------
REQUIRED_COLUMNS: dict[str, dict[str, Any]] = {
    "field_trial": {
        "required": ["genotype", "rep"],
        "numeric_required": True,
    },
    "rcbd": {
        "required": ["genotype", "block"],
        "numeric_required": True,
    },
    "gxe": {
        "required": ["genotype", "environment"],
        "numeric_required": True,
    },
    "ttest": {
        "required": ["value"],
        "optional": ["group"],
    },
    "chi_square": {
        "required": ["observed"],
        "optional": ["expected", "class"],
    },
    "posthoc": {
        "required": ["group", "value"],
        "numeric_required": False,
    },
    "correlation_regression": {
        "required": [],
        "numeric_required": True,
        "min_traits": 2,
    },
    "path_analysis": {
        "required": [],
        "numeric_required": True,
        "min_traits": 2,
    },
    "d2_analysis": {
        "required": [],
        "numeric_required": True,
        "min_traits": 3,
    },
    "dfa": {
        "required": ["group"],
        "numeric_required": True,
    },
    "line_tester": {
        "required": ["line", "tester", "rep"],
        "numeric_required": True,
    },
    "diallel": {
        "required": ["parent_i", "parent_j", "rep"],
        "numeric_required": True,
    },
    "partial_diallel": {
        "required": ["parent_i", "parent_j"],
        "numeric_required": True,
    },
    "nc1": {
        "required": ["set", "male", "female", "rep"],
        "numeric_required": True,
    },
    "nc2": {
        "required": ["male", "female", "rep"],
        "numeric_required": True,
    },
    "nc3": {
        "required": ["family", "parent_cross", "rep"],
        "numeric_required": True,
    },
    "ttc": {
        "required": ["family", "tester", "rep"],
        "numeric_required": True,
    },
    "gma": {
        "required": ["generation", "rep"],
        "numeric_required": True,
    },
    "gwas": {
        "required": ["sample_id", "phenotype"],
        "marker_pattern": r"^(snp|chr|rs|marker)_?\w+",
    },
    "genomic_prediction": {
        "required": ["sample_id"],
        "marker_pattern": r"^(snp|chr|rs|marker)_?\w+",
    },
    "pedigree": {
        "required": ["individual_id", "parent1_id", "parent2_id"],
    },
    "ammi": {
        "required": ["genotype", "environment"],
        "numeric_required": True,
    },
    "gge": {
        "required": ["genotype", "environment"],
        "numeric_required": True,
    },
    "stability": {
        "required": ["genotype", "environment"],
        "numeric_required": True,
    },
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _normalize_headers(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of df with normalised column names."""
    df = df.copy()
    df.columns = [
        str(c).strip().lower().replace(" ", "_").replace("-", "_")
        for c in df.columns
    ]
    return df


def _numeric_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]


def _count_markers(cols: list[str], pattern: str) -> int:
    rx = re.compile(pattern, re.IGNORECASE)
    return sum(1 for c in cols if rx.match(c))


def _score_type(
    analysis_type: str,
    spec: dict[str, Any],
    norm_cols: list[str],
    numeric_cols: list[str],
) -> tuple[float, list[str], list[str]]:
    """Return (confidence_score, errors, warnings) for a single analysis type."""
    errors: list[str] = []
    warnings: list[str] = []
    col_set = set(norm_cols)

    required: list[str] = spec.get("required", [])
    optional: list[str] = spec.get("optional", [])
    numeric_required: bool = spec.get("numeric_required", False)
    min_traits: int = spec.get("min_traits", 0)
    marker_pattern: str | None = spec.get("marker_pattern")

    # --- required columns ---
    present = [c for c in required if c in col_set]
    missing = [c for c in required if c not in col_set]

    if required:
        req_score = len(present) / len(required)
    else:
        req_score = 1.0

    for col in missing:
        errors.append(f"Missing required column: '{col}'")

    # --- optional columns ---
    opt_present = [c for c in optional if c in col_set] if optional else []
    opt_score = len(opt_present) / len(optional) if optional else 0.0

    # --- numeric requirement ---
    numeric_trait_cols = [
        c for c in numeric_cols
        if c not in {"rep", "replication", "block", "set", "row", "col",
                     "column", "plot", "entry", "id"}
    ]

    if numeric_required and not numeric_trait_cols:
        errors.append("No numeric trait column found.")
        numeric_score = 0.0
    elif min_traits and len(numeric_trait_cols) < min_traits:
        errors.append(
            f"At least {min_traits} numeric trait columns required; "
            f"found {len(numeric_trait_cols)}."
        )
        numeric_score = len(numeric_trait_cols) / min_traits
    else:
        numeric_score = 1.0 if (numeric_required or min_traits) else 0.5

    # --- marker columns ---
    marker_score = 0.0
    if marker_pattern:
        n_markers = _count_markers(norm_cols, marker_pattern)
        if n_markers == 0:
            warnings.append(
                "No genomic marker columns detected (expected columns matching "
                f"pattern '{marker_pattern}')."
            )
        elif n_markers < 5:
            warnings.append(f"Only {n_markers} marker column(s) detected; typically >20 are expected.")
            marker_score = 0.4
        else:
            marker_score = min(1.0, n_markers / 100)
        # Override numeric_score when marker columns are the main feature
        numeric_score = max(numeric_score, marker_score)

    # --- missing value warnings ---
    if missing:
        confidence = req_score * 0.7 + opt_score * 0.1 + numeric_score * 0.2
    else:
        confidence = req_score * 0.6 + opt_score * 0.1 + numeric_score * 0.3

    return round(min(confidence, 1.0), 4), errors, warnings


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def validate_file(
    df: pd.DataFrame,
    detected_type: str | None = None,
) -> dict[str, Any]:
    """Validate a DataFrame against all known analysis schemas.

    Parameters
    ----------
    df            : Raw pandas DataFrame from the uploaded file.
    detected_type : Optional pre-detected type (e.g. from Claude or the
                    heuristic detector).  When supplied it is checked first and
                    its result is used for the ``valid`` flag.

    Returns
    -------
    {
        "valid": bool,
        "detected_type": str,
        "confidence": float,
        "errors": list[str],
        "warnings": list[str],
        "all_matches": [{"type": str, "confidence": float, "errors": list, "warnings": list}, ...],
    }
    """
    norm_df = _normalize_headers(df)
    norm_cols = list(norm_df.columns)
    numeric_cols = _numeric_columns(norm_df)

    all_matches: list[dict[str, Any]] = []

    for atype, spec in REQUIRED_COLUMNS.items():
        score, errs, warns = _score_type(atype, spec, norm_cols, numeric_cols)
        all_matches.append(
            {
                "type": atype,
                "confidence": score,
                "errors": errs,
                "warnings": warns,
            }
        )

    # Sort by confidence descending
    all_matches.sort(key=lambda m: m["confidence"], reverse=True)

    # Determine the best match
    if detected_type and detected_type in REQUIRED_COLUMNS:
        # Use the caller-supplied type but still surface its errors/warnings
        primary = next(
            (m for m in all_matches if m["type"] == detected_type),
            all_matches[0],
        )
    else:
        primary = all_matches[0]

    # A result is "valid" if the primary type has no hard errors and confidence > 0.4
    is_valid = len(primary["errors"]) == 0 and primary["confidence"] > 0.4

    return {
        "valid": is_valid,
        "detected_type": primary["type"],
        "confidence": primary["confidence"],
        "errors": primary["errors"],
        "warnings": primary["warnings"],
        "all_matches": all_matches[:8],  # top-8 candidates
    }
