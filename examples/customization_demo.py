"""
Demonstration of fine-grained customization.

Two approaches:
  A. Quick keyword overrides (fast, covers 90% of needs)
  B. Full PlotConfig objects (maximum control, reusable across figures)
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import geochem
from geochem.diagrams import tas, ree_pattern, harker
from geochem.customize import (
    customize, PlotConfig, AxisConfig, TitleConfig,
    LegendConfig, SpinesConfig, FontConfig,
)

geochem.apply_publication_style()
ds = geochem.load("examples/sample_data.csv")
df = ds.canonical_df()


# ─────────────────────────────────────────────────────────────────────────────
# APPROACH A — quick keyword overrides
# ─────────────────────────────────────────────────────────────────────────────
fig = tas(df, group_col="Rock_type")
customize(
    fig,
    # title
    title="Volcanic suite — TAS",
    title_fontsize=14, title_weight="bold", title_color="#1a1a1a", title_loc="center",
    # axes labels & limits
    xlabel=r"SiO$_2$ (wt%)", ylabel=r"Na$_2$O + K$_2$O (wt%)",
    xlim=(40, 80), ylim=(0, 14),
    xlabel_fontsize=13, ylabel_fontsize=13,
    xtick_fontsize=11, ytick_fontsize=11,
    # legend
    legend_loc="upper left", legend_fontsize=11,
    legend_title="Lithology", legend_ncol=1,
    # global font
    font_family="serif",
    # markers
    marker_size=80, marker_edgecolor="black", marker_edgewidth=0.8, marker_alpha=0.9,
)
geochem.save_figure(fig, "examples/figures/demo_A_tas", formats=("pdf", "png"))


# ─────────────────────────────────────────────────────────────────────────────
# APPROACH B — full PlotConfig (reusable, maximum detail)
# ─────────────────────────────────────────────────────────────────────────────
cfg = PlotConfig(
    figsize=(10, 6),
    dpi=300,
    title=TitleConfig(
        text="Chondrite-normalized REE",
        fontsize=15, fontweight="bold", color="#2c3e50",
        loc="left", pad=12,
    ),
    x=AxisConfig(
        label="Rare Earth Element",
        label_fontsize=13, label_fontweight="bold",
        tick_fontsize=11, tick_rotation=0,
        grid=True, grid_which="major", grid_color="0.85",
        grid_linestyle=":", grid_alpha=0.8,
    ),
    y=AxisConfig(
        label="Sample / Chondrite",
        label_fontsize=13, label_fontweight="bold",
        scale="log", lim=(1, 300),
        tick_fontsize=11,
        minor_ticks=True,
    ),
    legend=LegendConfig(
        show=True, loc="upper right", fontsize=10,
        title="Rock type", title_fontsize=11,
        frameon=True, ncol=2, markerscale=1.2,
    ),
    spines=SpinesConfig(top=False, right=False, linewidth=1.0, color="0.2"),
    font=FontConfig(family="sans-serif"),
    line_width=2.0,
    # extra annotation
    annotations=[
        dict(text="negative Eu anomaly", xy=(5, 12), xytext=(6, 40),
             arrowprops=dict(arrowstyle="->", color="gray"),
             fontsize=9, color="gray"),
    ],
)

fig2 = ree_pattern(df, group_col="Rock_type")
customize(fig2, cfg)
geochem.save_figure(fig2, "examples/figures/demo_B_ree", formats=("pdf", "png"))


# ─────────────────────────────────────────────────────────────────────────────
# Reuse the same config object across many figures for a consistent look
# ─────────────────────────────────────────────────────────────────────────────
house_style = PlotConfig(
    font=FontConfig(family="serif"),
    title=TitleConfig(fontweight="bold", fontsize=13),
    spines=SpinesConfig(top=False, right=False),
    marker_size=60, marker_edgecolor="black", marker_edgewidth=0.6,
)

fig3 = harker(df, group_col="Rock_type")
customize(fig3, house_style)          # applied to every subplot
geochem.save_figure(fig3, "examples/figures/demo_C_harker", formats=("png",))

print("All demo figures generated.")
