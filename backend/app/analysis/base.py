"""Base classes and data structures for the PHENOVISTA analysis engine."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd


@dataclass
class ChartSpec:
    """Specification for a single chart to be rendered by the frontend."""

    name: str
    title: str
    chart_type: str  # "bar", "heatmap", "scatter", "biplot", "manhattan", "dendrogram", etc.
    data: dict
    figsize: tuple = (10, 6)


@dataclass
class AnalysisResult:
    """Standardised container returned by every analyzer."""

    analysis_type: str
    summary_stats: dict
    tables: list  # list of {"title": str, "columns": list, "rows": list}
    chart_specs: list  # list of ChartSpec
    interpretation_data: dict
    metadata: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)


class AbstractAnalyzer(ABC):
    """Every concrete analyzer must subclass this."""

    @abstractmethod
    def validate_input(self, df: pd.DataFrame) -> dict:
        """Return {"valid": bool, "errors": list, "warnings": list}."""

    @abstractmethod
    def run(self, df: pd.DataFrame, **params) -> AnalysisResult:
        """Run the analysis and return structured results."""

    @abstractmethod
    def get_required_columns(self) -> dict:
        """Return {"required": [...], "optional": [...]}."""

    # ── helpers available to all analyzers ──────────────────────────
    @staticmethod
    def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
        """Return a copy with lowercase, stripped, underscore-separated column names."""
        df = df.copy()
        df.columns = [
            str(c).strip().lower().replace(" ", "_") for c in df.columns
        ]
        return df

    @staticmethod
    def _detect_numeric_columns(df: pd.DataFrame) -> List[str]:
        return [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]

    @staticmethod
    def _build_table(title: str, df_table: pd.DataFrame) -> dict:
        """Convert a pandas DataFrame into the standard table dict."""
        return {
            "title": title,
            "columns": list(df_table.columns),
            "rows": df_table.values.tolist(),
        }
