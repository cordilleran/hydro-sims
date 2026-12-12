"""Draw the maps and charts in `outputs/`. Needs ffmpeg.

  oxbow_filling.mp4, .gif   the rising river beside a gauge that marks each year's peak and flow
  still_2018.png, still_half_percent.png
  how_often.png             the number of years from 1967 in which the river reached each spot
  simulated_gauge.png       each year's highest level, and the days the oxbow was joined to the river
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.colors import BoundaryNorm, LightSource, LinearSegmentedColormap, ListedColormap
from matplotlib.patches import Patch
from matplotlib.patheffects import withStroke

sys.path.insert(0, str(Path(__file__).parents[1]))
from model import DATA, OUT, build

WATER = LinearSegmentedColormap.from_list("water", ["#cfe6fb", "#5aa2e6", "#1f5fb0", "#0b2f66"])
CANOPY = LinearSegmentedColormap.from_list("canopy", ["#a9c98a", "#4f8a4b", "#1d4d2b"])
INK, GREY, YEAR, PUBLISHED, OUTLINE, PARK, ROAD = "#222222", "#666666", "#222222", "#a3541a", "#f2c500", "#c2185b", "#fffdf5"
TREE, TALLEST = 3, 30  # canopy drawn from 3 m, darkest at 30 m
LABELS = [  # text, x, y, rotation
    ("Boothman's Oxbow\nProvincial Park", 400800, 5430035, 0), ("Highway 3", 401500, 5430135, -36), ("rail trail", 401235, 5430222, -4),
    ("Manly Meadows Road", 401235, 5429508, 0), ("Kettle River", 400900, 5429540, 0)]
OFTEN = [(1, 2, "#c9e0f5", "once or twice"), (3, 5, "#98c5e8", "3 to 5 years"), (6, 13, "#5b9fd3", "6 to 13 years"),
         (14, 30, "#2470b3", "14 to 30 years"), (31, 60, "#0b3c78", "more than 30 years")]
STANDING = "#17a2a2"
STEP, FPS, HOLD, END_HOLD = 0.05, 8, 10, 32   # level step (m); frames a second; frames held at a marked level
CREDIT = ("HAND model on 2025 LidarBC terrain; levels tied to NHC's 2023 floodplain maps for the RDKB. Simulated gauge: no instrument here.\n"
          "An illustration, not a flood map: not for design, regulation or emergency use. Map data: Province of BC (OGL-BC).")


def spread(levels, gap):
    """Label positions at least `gap` apart, kept close to their levels (pool neighbours, then centre each pool)."""
    pools = []
    for z in levels:
        pools.append([z])
        while len(pools) > 1 and np.mean(pools[-1]) - np.mean(pools[-2]) < gap * (len(pools[-1]) + len(pools[-2])) / 2:
            last = pools.pop()
            pools[-1] += last
    return [np.mean(p) + gap * (i - (len(p) - 1) / 2) for p in pools for i in range(len(p))]


def hillshade(site):
    ground = np.where(site.valid, site.z, np.nan)
    shade = LightSource(azdeg=315, altdeg=40).hillshade(np.nan_to_num(ground, nan=np.nanmin(ground)), vert_exag=2)
    return 0.35 + 0.65 * shade


def canopy():
    with rasterio.open(DATA / "canopy_1m.tif") as src:
        height = src.read(1) * src.scales[0]
    return np.ma.masked_less(height, TREE)


def draw_ground(ax, site, shade):
    ax.imshow(shade, cmap="gray", extent=site.extent, vmin=0, vmax=1)
    view = site.config["map"]["view"]
    ax.set(xlim=view[:2], ylim=view[2:], xticks=[], yticks=[])


def draw_places(ax, site, trees):
    """Trees, roads, park boundary, oxbow outline, names, scale and north arrow, over whatever water is drawn."""
    ax.imshow(trees, cmap=CANOPY, vmin=TREE, vmax=TALLEST, extent=site.extent, alpha=0.6, interpolation="nearest")
    for feature in json.loads((DATA / "layers.geojson").read_text())["features"]:
        layer, shape = feature["properties"]["layer"], feature["geometry"]
        lines = shape["coordinates"] if shape["type"] in ("Polygon", "MultiLineString") else [shape["coordinates"]]
        for line in lines:
            if layer == "park":
                ax.plot(*np.array(line).T, color="white", lw=3.2, alpha=0.7)
                ax.plot(*np.array(line).T, color=PARK, lw=1.7)
            elif layer == "road":
                trail = "Trail" in feature["properties"]["name"]
                ax.plot(*np.array(line).T, color=GREY, lw=1.2 if trail else 3)
                ax.plot(*np.array(line).T, color=ROAD, lw=0.9 if trail else 1.8, ls=(0, (3, 2)) if trail else "-")
    outline = np.array(site.config["wetland"]["outline"] + site.config["wetland"]["outline"][:1])
    ax.plot(*outline.T, color=OUTLINE, lw=1.3, ls="--")
    halo = [withStroke(linewidth=2.5, foreground="white", alpha=0.85)]
    for text, x, y, angle in LABELS:
        ax.text(x, y, text, rotation=angle, fontsize=8.5, color=INK, ha="center", va="center", path_effects=halo)
    xmin, xmax, ymin, _ = site.config["map"]["view"]
    ax.plot([xmin + 60, xmin + 260], [ymin + 40, ymin + 40], color=INK, lw=3, solid_capstyle="butt", path_effects=halo)
    ax.text(xmin + 160, ymin + 52, "200 m", color=INK, ha="center", fontsize=9, path_effects=halo)
    ax.annotate("", (xmax - 45, ymin + 110), (xmax - 45, ymin + 30), arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.8))
    ax.text(xmax - 45, ymin + 113, "N", color=INK, ha="center", fontsize=10, weight="bold", path_effects=halo)


def draw_standing_water(ax, site):
    pond = site.standing_water()
    ax.imshow(np.ma.masked_where(~pond, pond), cmap=ListedColormap([STANDING]), extent=site.extent, interpolation="nearest")


def draw_map(ax, site, shade, trees, wet, depth):
    draw_ground(ax, site, shade)
    draw_standing_water(ax, site)
    water = ax.imshow(np.ma.masked_where(~wet, depth), cmap=WATER, vmin=0, vmax=4, extent=site.extent, alpha=0.85, interpolation="nearest")
    draw_places(ax, site, trees)
    return water


def draw_gauge(ax, site, events, level):
    bottom, top = site.levels[0] - 0.15, site.levels[2] + 0.85
    ax.set(xlim=(0, 1), ylim=(bottom, top), xticks=[])
    ax.axhspan(bottom, level, color="#5aa2e6", alpha=0.6, lw=0)
    ax.set_ylabel("Simulated river level at the outlet (m, CGVD2013)", fontsize=9, color=INK)
    ax.tick_params(labelsize=8.5, colors=INK)
    fcl = site.levels[2] + site.config["published_flows"]["freeboard"]
    for name, z in [("low water, July 2025", site.levels[0]), ("outlet sill", site.sill), ("construction level", fcl)]:
        ax.axhline(z, color=GREY, lw=0.9, ls="--")
        ax.text(0.04, z + 0.03, name, fontsize=7, color=INK)
    for row, y in zip(events.itertuples(), spread(events.level_m, 0.185), strict=True):
        color = YEAR if row.kind == "year" else PUBLISHED
        now = abs(level - row.level_m) <= STEP / 2
        ax.plot([0.9, 0.9], [row.level_low_m, row.level_m + 0.012], color=color, lw=5, solid_capstyle="butt")
        ax.plot([0.93, 1.0, 1.1], [row.level_m, row.level_m, y], color=color, lw=0.7, clip_on=False)
        ax.text(1.14, y, f"{row.event}   {row.flow_m3s:,.0f} m³/s", fontsize=9 if now else 8.5, weight="bold" if now else "normal",
                color=color, va="center")


def frame(site, shade, trees, events, level):
    fig = plt.figure(figsize=(12.8, 7.2), dpi=100, facecolor="white")
    ax = fig.add_axes([0.01, 0.075, 0.665, 0.845])
    wet, depth = site.flood(level)
    image = draw_map(ax, site, shade, trees, wet, depth)
    draw_gauge(fig.add_axes([0.735, 0.1, 0.08, 0.8]), site, events, level)
    fig.legend(handles=[Patch(color=STANDING, label="standing water, July 2025"), Patch(color=CANOPY(0.6), label="trees over 3 m"), Patch(fill=False, edgecolor=PARK, lw=1.7, label="park boundary")],
               loc="upper left", bbox_to_anchor=(0.012, 0.836), fontsize=8, facecolor="white", framealpha=0.8, edgecolor="none")
    scale = fig.colorbar(image, cax=fig.add_axes([0.03, 0.865, 0.13, 0.016]), orientation="horizontal", ticks=[0, 2, 4])
    scale.ax.set_title("water depth (m)", fontsize=8, color=INK, pad=3)
    scale.ax.tick_params(labelsize=8, colors=INK, length=2)
    area, volume = site.wetland_totals(flooded=(wet, depth))
    fig.text(0.012, 0.95, "How Boothman's Oxbow fills: Kettle River, Grand Forks, BC", fontsize=14, color=INK, weight="bold")
    fig.text(0.675, 0.95, f"river {level:.2f} m", fontsize=11, color=INK, ha="right")
    state = f"{area:.1f} ha wet, {volume:,.0f} thousand m³" if level >= site.sill else "standing water only: the river is below the outlet sill"
    fig.text(0.665, 0.0845, f"Inside the oxbow (yellow): {state}", fontsize=10, color="white", weight="bold", ha="right",
             bbox=dict(facecolor="#222222", alpha=0.65, lw=0, pad=4))
    fig.text(0.012, 0.015, CREDIT, fontsize=8, color=GREY)
    fig.text(0.735, 0.015, "Bars: daily mean to instantaneous peak.\nBrown: design floods. 0.5% AEP: a half percent\nchance in any year (with climate change).", fontsize=8, color=GREY)
    return fig


def animate(site, events):
    shade, trees = hillshade(site), canopy()
    named = events.set_index("event").level_m
    steps = np.arange(site.levels[0], site.levels[2], STEP)
    marked = np.r_[events.level_m, site.sill]
    levels = np.unique(np.round(np.r_[steps, marked], 3))
    with tempfile.TemporaryDirectory() as folder:
        n = 0
        for level in levels:
            is_marked = np.isclose(level, marked, atol=1e-3).any()
            fig = frame(site, shade, trees, events, level)
            repeats = END_HOLD if level == levels[-1] else HOLD if is_marked else 1
            first = Path(folder, f"f{n:04d}.png")
            fig.savefig(first)
            for event, name in [("2018", "still_2018.png"), ("0.5% AEP (1:200)", "still_half_percent.png")]:
                if np.isclose(level, named[event], atol=1e-3):
                    fig.savefig(OUT / name)
            plt.close(fig)
            for k in range(1, repeats):
                Path(folder, f"f{n + k:04d}.png").symlink_to(first)
            n += repeats
        source = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{folder}/f%04d.png"]
        subprocess.run([*source, "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUT / "oxbow_filling.mp4")], check=True)
        subprocess.run([*source, "-vf", "scale=900:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle",
                        str(OUT / "oxbow_filling.gif")], check=True)
    print(n, "frames")


def chart_gauge(site):
    """The simulated record: the highest daily level of each year, and the days the oxbow was joined to the river."""
    gauge = pd.read_csv(OUT / "simulated_gauge_daily.csv", index_col="date", parse_dates=True)
    days = pd.read_csv(OUT / "days_connected.csv", index_col="year").days_connected
    peak = gauge.level_m.groupby(gauge.index.year).max()
    fig, (a, b) = plt.subplots(2, 1, figsize=(11, 5.6), sharex=True, height_ratios=[1.6, 1])
    joined = days.reindex(peak.index) > 0
    a.vlines(peak.index, site.levels[0], peak, color=np.where(joined, "#1f5fb0", "#b9c4cf"), lw=3)
    a.axhline(site.sill, color=PUBLISHED, lw=1, ls="--")
    a.text(peak.index[0] - 1, site.sill + 0.06, "outlet sill", fontsize=8.5, color=PUBLISHED)
    a.set_ylabel("Highest daily level (m)")
    a.set_title("Simulated gauge at the outlet of Boothman's Oxbow, 1967 to 2026", loc="left", fontsize=12, weight="bold")
    b.bar(days.index, days, color="#1f5fb0", width=0.65)
    b.set_ylabel("Days above the sill")
    for ax in (a, b):
        ax.spines[["top", "right"]].set_visible(False)
    fig.text(0.01, 0.005, "Level from the summed daily flow of the Granby and the Kettle near Ferry, through the synthetic rating. "
             "Partial years: 2025 (no Granby flow to 5 May) and 2026 (to 4 December).", fontsize=8, color=GREY)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(OUT / "simulated_gauge.png", dpi=130)
    plt.close(fig)


def map_how_often(site):
    """The number of years in the record whose highest daily level reached each spot."""
    with rasterio.open(OUT / "years_reached.tif") as src:
        years = src.read(1)
    colors = ListedColormap([c for _, _, c, _ in OFTEN])
    norm = BoundaryNorm([low - 0.5 for low, *_ in OFTEN] + [OFTEN[-1][1] + 0.5], len(OFTEN))
    fig = plt.figure(figsize=(12.8, 8.4), dpi=110, facecolor="white")
    ax = fig.add_axes([0.01, 0.06, 0.81, 0.86])
    draw_ground(ax, site, hillshade(site))
    shown = np.ma.masked_where((years == 0) | ~site.valid, years)
    ax.imshow(shown, cmap=colors, norm=norm, extent=site.extent, alpha=0.85, interpolation="nearest")
    draw_standing_water(ax, site)
    draw_places(ax, site, canopy())
    handles = [Patch(color=c, label=name) for *_, c, name in reversed(OFTEN)]
    handles += [Patch(facecolor="#d9d9d9", label="not reached"), Patch(color=STANDING, label="standing water, July 2025"), Patch(color=CANOPY(0.6), label="trees over 3 m, 2025"),
                Patch(fill=False, edgecolor=PARK, lw=1.7, label="park boundary"), Patch(fill=False, edgecolor=OUTLINE, ls="--", label="oxbow outline")]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.823, 0.92), fontsize=9, frameon=False, title="River reached it in",
               alignment="left", title_fontproperties=dict(weight="bold", size=10))
    fig.text(0.012, 0.945, "How often the river reaches each spot: simulated, 60 years from 1967 to 2026", fontsize=14, color=INK, weight="bold")
    fig.text(0.012, 0.012, "Highest daily mean of each year; short peaks are missed. River water only: no pumped water, groundwater or rain. 2025 ground. A 0.3 m error in level would "
             "change the oxbow's\ncount from 13 years to between 7 and 27. " + CREDIT.split("\n")[1], fontsize=8, color=GREY)
    fig.savefig(OUT / "how_often.png")
    plt.close(fig)


def main():
    site = build()
    events = pd.read_csv(OUT / "events.csv").sort_values("level_m")
    chart_gauge(site)
    map_how_often(site)
    animate(site, events)


if __name__ == "__main__":
    main()
