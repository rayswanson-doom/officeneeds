from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Sequence

import matplotlib

matplotlib.use("Agg")  # no GUI; required for the .exe and for headless tests
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

from app.pptx_engine.themes import Theme

DPI = 200
FONT = "DejaVu Sans"  # bundled with matplotlib, so the output is identical offline


def _ax(fig_w: float, fig_h: float, theme: Theme):
    fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=DPI)
    fig.patch.set_facecolor(f"#{theme.surface}")
    ax.set_facecolor(f"#{theme.surface}")
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(colors=f"#{theme.muted}", labelsize=11)
    return fig, ax


def _save(fig, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI, facecolor=fig.get_facecolor(), bbox_inches="tight", pad_inches=0.2)
    plt.close(fig)
    return path


def render_kpi_cards(kpis: Sequence[Dict], theme: Theme, path: Path) -> Path:
    """Row of KPI cards: label, big value, and a delta colored by sign."""
    n = max(len(kpis), 1)
    fig, ax = plt.subplots(figsize=(3.2 * n, 2.6), dpi=DPI)
    fig.patch.set_facecolor(f"#{theme.background}")
    ax.set_xlim(0, n)
    ax.set_ylim(0, 1)
    ax.axis("off")
    for i, k in enumerate(kpis):
        x = i + 0.05
        ax.add_patch(FancyBboxPatch((x, 0.05), 0.9, 0.9, boxstyle="round,pad=0.02,rounding_size=0.04",
                                    facecolor=f"#{theme.surface}", edgecolor="none"))
        ax.text(x + 0.45, 0.80, str(k.get("label", "")), ha="center", va="center",
                fontsize=12, color=f"#{theme.muted}", family=FONT)
        ax.text(x + 0.45, 0.48, str(k.get("value", "")), ha="center", va="center",
                fontsize=26, fontweight="bold", color=f"#{theme.accent}", family=FONT)
        delta = str(k.get("delta", ""))
        if delta:
            positive = not delta.strip().startswith("-")
            ax.text(x + 0.45, 0.18, delta, ha="center", va="center", fontsize=12,
                    color=f"#{theme.positive if positive else theme.negative}", family=FONT)
    return _save(fig, path)


def render_timeline(steps: Sequence[Dict[str, str]], theme: Theme, path: Path, orientation: str = "horizontal") -> Path:
    n = max(len(steps), 1)
    if orientation == "horizontal":
        fig, ax = plt.subplots(figsize=(max(6, 2.4 * n), 3.2), dpi=DPI)
    else:
        fig, ax = plt.subplots(figsize=(7, max(3, 1.1 * n)), dpi=DPI)
    fig.patch.set_facecolor(f"#{theme.surface}")
    ax.set_facecolor(f"#{theme.surface}")
    ax.axis("off")
    palette = theme.chart_palette or (theme.accent,)
    if orientation == "horizontal":
        ax.set_xlim(-0.5, n - 0.5)
        ax.set_ylim(-1.4, 1.4)
        ax.plot([0, n - 1], [0, 0], color=f"#{theme.muted}", lw=2, zorder=1)
        for i, s in enumerate(steps):
            c = f"#{palette[i % len(palette)]}"
            ax.scatter([i], [0], s=520, color=c, zorder=2)
            ax.text(i, 0.55, str(i + 1), ha="center", va="center", color="white", fontsize=12, fontweight="bold", family=FONT)
            ax.text(i, -0.55, s.get("label", ""), ha="center", va="top", fontsize=12, color=f"#{theme.text}", family=FONT, wrap=True)
            ax.text(i, -0.95, s.get("detail", ""), ha="center", va="top", fontsize=10, color=f"#{theme.muted}", family=FONT, wrap=True)
    else:
        ax.set_xlim(0, 1)
        ax.set_ylim(-n, 0.5)
        ax.plot([0.1, 0.1], [-(n - 1), 0], color=f"#{theme.muted}", lw=2, zorder=1)
        for i, s in enumerate(steps):
            c = f"#{palette[i % len(palette)]}"
            ax.scatter([0.1], [-i], s=420, color=c, zorder=2)
            ax.text(0.1, -i, str(i + 1), ha="center", va="center", color="white", fontsize=11, fontweight="bold", family=FONT)
            ax.text(0.2, -i + 0.12, s.get("label", ""), va="center", fontsize=13, color=f"#{theme.text}", family=FONT)
            ax.text(0.2, -i - 0.2, s.get("detail", ""), va="center", fontsize=10, color=f"#{theme.muted}", family=FONT)
    return _save(fig, path)


def render_process_flow(steps: Sequence[Dict[str, str]], theme: Theme, path: Path) -> Path:
    """Boxes joined by arrows. Use for process steps where order matters but time does not."""
    n = max(len(steps), 1)
    fig, ax = plt.subplots(figsize=(3.4 * n, 2.4), dpi=DPI)
    fig.patch.set_facecolor(f"#{theme.surface}")
    ax.set_xlim(0, n)
    ax.set_ylim(0, 1)
    ax.axis("off")
    palette = theme.chart_palette or (theme.accent,)
    for i, s in enumerate(steps):
        x = i + 0.06
        ax.add_patch(FancyBboxPatch((x, 0.25), 0.82, 0.55, boxstyle="round,pad=0.02,rounding_size=0.05",
                                    facecolor=f"#{palette[i % len(palette)]}", edgecolor="none", alpha=0.9))
        ax.text(x + 0.41, 0.6, s.get("label", ""), ha="center", va="center", fontsize=12,
                color="#0B1220", fontweight="bold", family=FONT, wrap=True)
        ax.text(x + 0.41, 0.12, s.get("detail", ""), ha="center", va="center", fontsize=10,
                color=f"#{theme.muted}", family=FONT, wrap=True)
        if i < n - 1:
            ax.annotate("", xy=(x + 0.9, 0.52), xytext=(x + 0.84, 0.52),
                        arrowprops=dict(arrowstyle="->", color=f"#{theme.muted}", lw=2))
    return _save(fig, path)


def render_comparison(left: Dict, right: Dict, theme: Theme, path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(9, 5), dpi=DPI)
    fig.patch.set_facecolor(f"#{theme.surface}")
    ax.set_facecolor(f"#{theme.surface}")
    ax.axis("off")
    ax.set_xlim(0, 2)
    ax.set_ylim(0, 1)
    for x, side, color in ((0.02, left, theme.accent), (1.02, right, theme.accent_2)):
        ax.add_patch(FancyBboxPatch((x, 0.04), 0.96, 0.92, boxstyle="round,pad=0.01,rounding_size=0.03",
                                    facecolor="none", edgecolor=f"#{color}", lw=2.5))
        ax.text(x + 0.48, 0.88, str(side.get("heading", "")), ha="center", va="center",
                fontsize=17, fontweight="bold", color=f"#{color}", family=FONT)
        for j, b in enumerate(side.get("bullets", [])[:6]):
            ax.text(x + 0.06, 0.74 - j * 0.11, f"\u2022 {b}", va="center", fontsize=12,
                    color=f"#{theme.text}", family=FONT)
    return _save(fig, path)


def render_stat_chart(labels: Sequence[str], values: Sequence[float], theme: Theme, path: Path, title: str = "") -> Path:
    """A static chart image, for variants PowerPoint's native chart cannot do (for example, annotated bars)."""
    fig, ax = _ax(9, 5, theme)
    colors = [f"#{c}" for c in (theme.chart_palette or (theme.accent,))]
    bars = ax.bar(labels, values, color=[colors[i % len(colors)] for i in range(len(values))])
    for bar, v in zip(bars, values):
        ax.annotate(f"{v:,.0f}", (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                    ha="center", va="bottom", fontsize=11, color=f"#{theme.text}", family=FONT,
                    xytext=(0, 4), textcoords="offset points")
    ax.set_title(title, color=f"#{theme.text}", fontsize=16, family=FONT, loc="left")
    ax.grid(axis="y", color=f"#{theme.muted}", alpha=0.2)
    return _save(fig, path)