"""Chart renderer for PHENOVISTA — converts ChartSpec objects to PNG bytes."""

from __future__ import annotations

import base64
import io
import logging
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns

from app.analysis.base import ChartSpec

logger = logging.getLogger(__name__)

PHENO_GREEN = "#1a4731"
PHENO_AMBER = "#f59e0b"
PHENO_LIGHT = "#e8f5ee"

# ---------------------------------------------------------------------------
# Private render helpers
# ---------------------------------------------------------------------------


def _render_bar(ax: plt.Axes, data: dict) -> None:
    """Bar chart with optional error bars and compact letter display."""
    labels = data.get("labels") or data.get("x") or data.get("categories", [])
    values = data.get("values") or data.get("y", [])
    errors = data.get("errors") or data.get("error")
    letters = data.get("letters", [])
    colors = data.get("colors")

    x = np.arange(len(labels))
    bar_colors = colors if colors else [PHENO_GREEN] * len(labels)

    bars = ax.bar(
        x,
        values,
        color=bar_colors,
        edgecolor="white",
        linewidth=0.6,
        zorder=3,
    )

    if errors:
        ax.errorbar(
            x,
            values,
            yerr=errors,
            fmt="none",
            color="black",
            capsize=4,
            linewidth=1.2,
            zorder=4,
        )

    if letters:
        max_val = max(values) if values else 1
        offset = max_val * 0.03
        for xi, (val, letter) in enumerate(zip(values, letters)):
            err_offset = errors[xi] if errors and xi < len(errors) else 0
            ax.text(
                xi,
                val + err_offset + offset,
                str(letter),
                ha="center",
                va="bottom",
                fontsize=9,
                fontweight="bold",
                color=PHENO_GREEN,
            )

    ax.set_xticks(x)
    ax.set_xticklabels([str(lb) for lb in labels], rotation=45, ha="right", fontsize=9)
    ax.set_ylabel(data.get("ylabel") or data.get("y_title", "Value"), fontsize=10)
    ax.set_xlabel(data.get("xlabel") or data.get("x_title", ""), fontsize=10)
    ax.yaxis.grid(True, linestyle="--", alpha=0.5, zorder=0)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def _render_heatmap(fig: plt.Figure, ax: plt.Axes, data: dict) -> None:
    """Heatmap using seaborn."""
    matrix = data.get("matrix") or data.get("values", [])
    row_labels = data.get("row_labels") or data.get("y_labels", [])
    col_labels = data.get("col_labels") or data.get("x_labels", [])

    arr = np.array(matrix, dtype=float)
    # Replace None with NaN
    arr = np.where(arr is None, np.nan, arr)

    mask = np.isnan(arr)

    sns.heatmap(
        arr,
        ax=ax,
        mask=mask,
        annot=True,
        fmt=".2f",
        cmap="YlGn",
        linewidths=0.4,
        linecolor="white",
        xticklabels=[str(c) for c in col_labels] if col_labels else True,
        yticklabels=[str(r) for r in row_labels] if row_labels else True,
        cbar_kws={"shrink": 0.8},
        annot_kws={"size": 8},
    )
    ax.set_xlabel(data.get("xlabel") or data.get("x_title", ""), fontsize=10)
    ax.set_ylabel(data.get("ylabel") or data.get("y_title", ""), fontsize=10)
    ax.tick_params(axis="x", rotation=45, labelsize=8)
    ax.tick_params(axis="y", rotation=0, labelsize=8)


def _render_scatter(ax: plt.Axes, data: dict) -> None:
    """Scatter plot with optional point labels and regression line."""
    # Support both flat x/y and list-of-points formats
    if "points" in data:
        pts = data["points"]
        x_vals = [p["x"] for p in pts]
        y_vals = [p["y"] for p in pts]
        point_labels = [p.get("label", "") for p in pts]
    else:
        x_vals = data.get("x", [])
        y_vals = data.get("y", [])
        point_labels = data.get("labels", [])

    colors = data.get("colors", [PHENO_GREEN] * len(x_vals))
    ax.scatter(x_vals, y_vals, c=colors, s=60, edgecolors="white", linewidths=0.5, zorder=3)

    for i, label in enumerate(point_labels):
        if label:
            ax.annotate(
                str(label),
                (x_vals[i], y_vals[i]),
                xytext=(4, 4),
                textcoords="offset points",
                fontsize=7,
                color=PHENO_GREEN,
            )

    # Regression line
    reg = data.get("regression_line") or data.get("regression")
    if reg:
        if isinstance(reg, dict):
            slope = reg.get("slope")
            intercept = reg.get("intercept")
            if slope is not None and intercept is not None and x_vals:
                x_min, x_max = min(x_vals), max(x_vals)
                ax.plot(
                    [x_min, x_max],
                    [slope * x_min + intercept, slope * x_max + intercept],
                    color=PHENO_AMBER,
                    linewidth=1.5,
                    linestyle="--",
                    label=f"y = {slope:.3f}x + {intercept:.3f}",
                )
                ax.legend(fontsize=8)
        elif isinstance(reg, (list, tuple)) and len(reg) == 4:
            x0, x1, y0, y1 = reg
            ax.plot([x0, x1], [y0, y1], color=PHENO_AMBER, linewidth=1.5, linestyle="--")

    ax.set_xlabel(data.get("xlabel") or data.get("x_label") or data.get("x_title", ""), fontsize=10)
    ax.set_ylabel(data.get("ylabel") or data.get("y_label") or data.get("y_title", ""), fontsize=10)
    ax.yaxis.grid(True, linestyle="--", alpha=0.4, zorder=0)
    ax.xaxis.grid(True, linestyle="--", alpha=0.4, zorder=0)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def _render_biplot(ax: plt.Axes, data: dict) -> None:
    """AMMI/GGE biplot with genotype circles and environment arrows."""
    geno_labels = data.get("genotype_labels", [])
    geno_x = data.get("genotype_x", [])
    geno_y = data.get("genotype_y", [])
    env_labels = data.get("env_labels", [])
    env_x = data.get("env_x", [])
    env_y = data.get("env_y", [])
    x_label = data.get("x_label", "PC1")
    y_label = data.get("y_label", "PC2")

    # Genotype scores as circles
    ax.scatter(geno_x, geno_y, color=PHENO_GREEN, s=80, zorder=4, label="Genotype")
    for i, lbl in enumerate(geno_labels):
        ax.annotate(
            str(lbl),
            (geno_x[i], geno_y[i]),
            xytext=(5, 5),
            textcoords="offset points",
            fontsize=8,
            color=PHENO_GREEN,
            fontweight="bold",
        )

    # Environment arrows from origin
    for j, lbl in enumerate(env_labels):
        ax.annotate(
            "",
            xy=(env_x[j], env_y[j]),
            xytext=(0, 0),
            arrowprops=dict(arrowstyle="->", color=PHENO_AMBER, lw=1.5),
            zorder=3,
        )
        ax.text(
            env_x[j] * 1.05,
            env_y[j] * 1.05,
            str(lbl),
            fontsize=8,
            color=PHENO_AMBER,
            fontweight="bold",
        )

    # Which-won-where polygon (GGE)
    polygon_vertices = data.get("polygon_vertices", [])
    if polygon_vertices:
        poly_x = [v[0] for v in polygon_vertices]
        poly_y = [v[1] for v in polygon_vertices]
        ax.plot(poly_x, poly_y, color="grey", linestyle="--", linewidth=1, zorder=2)

    ax.axhline(0, color="grey", linewidth=0.7, linestyle="-")
    ax.axvline(0, color="grey", linewidth=0.7, linestyle="-")
    ax.set_xlabel(x_label, fontsize=10)
    ax.set_ylabel(y_label, fontsize=10)
    geno_patch = mpatches.Patch(color=PHENO_GREEN, label="Genotype")
    env_patch = mpatches.Patch(color=PHENO_AMBER, label="Environment")
    ax.legend(handles=[geno_patch, env_patch], fontsize=8, loc="upper left")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def _render_manhattan(ax: plt.Axes, data: dict) -> None:
    """Manhattan plot for GWAS results."""
    positions = data.get("positions", [])
    neg_log_p = data.get("neg_log_p", [])
    chr_labels = data.get("chr_labels", {})  # dict {label: x_position}
    bonferroni = data.get("bonferroni_line")
    fdr_line = data.get("fdr_line")

    if not positions or not neg_log_p:
        ax.text(0.5, 0.5, "No GWAS data", ha="center", va="center", transform=ax.transAxes)
        return

    x = np.array(positions, dtype=float)
    y = np.array(neg_log_p, dtype=float)

    # Colour alternating chromosomes
    colors = np.where(np.arange(len(x)) % 2 == 0, PHENO_GREEN, PHENO_AMBER)
    ax.scatter(x, y, c=colors, s=5, alpha=0.7, edgecolors="none", zorder=3)

    if bonferroni is not None:
        ax.axhline(bonferroni, color="red", linestyle="--", linewidth=1,
                   label=f"Bonferroni ({bonferroni:.2f})")
    if fdr_line is not None:
        ax.axhline(fdr_line, color="blue", linestyle=":", linewidth=1,
                   label=f"FDR ({fdr_line:.2f})")

    if chr_labels:
        ax.set_xticks(list(chr_labels.values()))
        ax.set_xticklabels(list(chr_labels.keys()), rotation=45, ha="right", fontsize=8)

    ax.set_ylabel("-log₁₀(p)", fontsize=10)
    ax.set_xlabel("Genomic Position", fontsize=10)
    if bonferroni is not None or fdr_line is not None:
        ax.legend(fontsize=8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def _render_qq(ax: plt.Axes, data: dict) -> None:
    """Quantile-quantile plot for GWAS p-values."""
    expected = data.get("expected", [])
    observed = data.get("observed", [])
    ci_lower = data.get("ci_lower", [])
    ci_upper = data.get("ci_upper", [])

    if not expected or not observed:
        ax.text(0.5, 0.5, "No QQ data", ha="center", va="center", transform=ax.transAxes)
        return

    exp = np.array(expected, dtype=float)
    obs = np.array(observed, dtype=float)

    if ci_lower and ci_upper:
        cl = np.array(ci_lower, dtype=float)
        cu = np.array(ci_upper, dtype=float)
        ax.fill_between(exp, cl, cu, color=PHENO_GREEN, alpha=0.15, label="95% CI")

    ax.scatter(exp, obs, color=PHENO_GREEN, s=12, alpha=0.8, edgecolors="none", zorder=4)

    # Reference line y = x
    lim = max(max(exp), max(obs))
    ax.plot([0, lim], [0, lim], color="red", linewidth=1, linestyle="--", label="Expected")

    ax.set_xlabel("Expected -log₁₀(p)", fontsize=10)
    ax.set_ylabel("Observed -log₁₀(p)", fontsize=10)
    ax.legend(fontsize=8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def _render_dendrogram(ax: plt.Axes, data: dict) -> None:
    """Hierarchical clustering dendrogram using scipy."""
    from scipy.cluster.hierarchy import dendrogram

    linkage_matrix = data.get("linkage_matrix")
    labels = data.get("labels", [])

    if linkage_matrix is None:
        ax.text(0.5, 0.5, "No linkage matrix provided", ha="center", va="center",
                transform=ax.transAxes)
        return

    lm = np.array(linkage_matrix, dtype=float)

    dendrogram(
        lm,
        ax=ax,
        labels=labels if labels else None,
        leaf_rotation=90,
        leaf_font_size=8,
        color_threshold=0.7 * max(lm[:, 2]) if len(lm) > 0 else None,
        above_threshold_color="grey",
    )
    ax.set_xlabel("Genotype / Sample", fontsize=10)
    ax.set_ylabel("Distance", fontsize=10)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def _render_line(ax: plt.Axes, data: dict) -> None:
    """Multi-line chart."""
    x = data.get("x", [])
    lines: dict[str, list] = data.get("lines", {})

    colors = plt.cm.Set2.colors  # type: ignore[attr-defined]

    for idx, (label, y_vals) in enumerate(lines.items()):
        color = colors[idx % len(colors)]
        ax.plot(x, y_vals, marker="o", markersize=4, label=str(label),
                color=color, linewidth=1.5)

    ax.set_xlabel(data.get("xlabel", ""), fontsize=10)
    ax.set_ylabel(data.get("ylabel", "Value"), fontsize=10)
    ax.legend(fontsize=8, loc="best")
    ax.yaxis.grid(True, linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def _render_histogram(ax: plt.Axes, data: dict) -> None:
    """Histogram with KDE overlay."""
    values = data.get("values", [])
    if not values:
        ax.text(0.5, 0.5, "No data", ha="center", va="center", transform=ax.transAxes)
        return

    arr = np.array(values, dtype=float)
    arr = arr[~np.isnan(arr)]

    ax.hist(arr, bins="auto", color=PHENO_GREEN, edgecolor="white",
            alpha=0.8, density=True, zorder=3)

    # KDE
    try:
        from scipy.stats import gaussian_kde
        if len(arr) >= 3:
            kde = gaussian_kde(arr)
            xs = np.linspace(arr.min(), arr.max(), 200)
            ax.plot(xs, kde(xs), color=PHENO_AMBER, linewidth=2, label="KDE")
            ax.legend(fontsize=8)
    except Exception:
        pass

    ax.set_xlabel(data.get("xlabel", "Value"), fontsize=10)
    ax.set_ylabel("Density", fontsize=10)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

_RENDER_MAP = {
    "bar": _render_bar,
    "bar_with_letters": _render_bar,
    "heatmap": _render_heatmap,
    "scatter": _render_scatter,
    "biplot": _render_biplot,
    "manhattan": _render_manhattan,
    "qq": _render_qq,
    "dendrogram": _render_dendrogram,
    "line": _render_line,
    "histogram": _render_histogram,
}


def render_chart(chart_spec: ChartSpec) -> bytes:
    """Render a ChartSpec to PNG bytes."""
    fig, ax = plt.subplots(figsize=chart_spec.figsize, dpi=150)

    chart_type = chart_spec.chart_type
    data = chart_spec.data

    render_fn = _RENDER_MAP.get(chart_type)
    if render_fn is not None:
        if chart_type == "heatmap":
            render_fn(fig, ax, data)  # type: ignore[call-arg]
        else:
            render_fn(ax, data)
    else:
        ax.text(
            0.5, 0.5,
            f"Chart type '{chart_type}' not yet rendered\n({chart_spec.title})",
            ha="center",
            va="center",
            transform=ax.transAxes,
            fontsize=10,
            color="grey",
        )

    ax.set_title(chart_spec.title, color=PHENO_GREEN, fontsize=12, fontweight="bold", pad=10)
    plt.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", facecolor="white", dpi=150)
    plt.close(fig)
    buf.seek(0)
    return buf.read()


def render_all_charts(chart_specs: list) -> dict[str, str]:
    """Render all ChartSpec objects, returning {name: base64_png_string}."""
    results: dict[str, str] = {}
    for spec in chart_specs:
        try:
            png_bytes = render_chart(spec)
            results[spec.name] = base64.b64encode(png_bytes).decode("utf-8")
        except Exception as exc:
            logger.error("Failed to render chart '%s': %s", spec.name, exc)
            results[spec.name] = ""
    return results
