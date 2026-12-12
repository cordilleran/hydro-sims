"""The site model: terrain, river, wetland and the water surface along the river, built from `site.toml`."""
import heapq
import tomllib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import rasterio
from matplotlib.path import Path as Outline
from scipy import ndimage

import hand

ROOT = Path(__file__).parent
DATA, OUT = ROOT / "data", ROOT / "outputs"
BIN = 20.0  # length of river (m) over which the low-water surface is averaged


def load_config(path=ROOT / "site.toml"):
    with open(path, "rb") as f:
        return tomllib.load(f)


@dataclass
class Site:
    config: dict
    z: np.ndarray          # terrain, gaps filled (m)
    valid: np.ndarray      # cells the lidar measured, plus gaps low enough to be river water
    x: np.ndarray
    y: np.ndarray
    extent: list           # xmin, xmax, ymin, ymax, for plotting
    net: hand.Network
    wetland: np.ndarray    # bool grid
    along: np.ndarray      # distance down the river (m); read on river cells
    sill: float            # lowest gauge level that brings river water to the floor of the old channel (m)
    gauge: float           # distance down the river of the simulated gauge: where the wetland's outlet meets the river
    station: np.ndarray    # distances of the profile nodes (m)
    profiles: np.ndarray   # rows: low water, 5% AEP (1:20-year), 0.5% AEP (1:200-year); columns: stations

    @property
    def levels(self):
        """Level at the gauge for each of the three known profiles."""
        return np.array([np.interp(self.gauge, self.station, p) for p in self.profiles])

    def river_surface(self, level):
        """Level at every river cell for a level at the gauge: interpolated between the known profiles."""
        known = self.levels
        i = int(np.clip(np.searchsorted(known, level) - 1, 0, 1))
        w = (level - known[i]) / (known[i + 1] - known[i])  # outside the range the end pair is extended
        profile = (1 - w) * self.profiles[i] + w * self.profiles[i + 1]
        return np.where(self.net.river, np.interp(self.along, self.station, profile), np.nan)

    def standing_water(self):
        """Cells where the lidar recorded still water inside the wetland. The water's depth is unknown: lidar sees its surface."""
        pond = self.config["standing_water"]
        low = self.wetland & (self.z < pond["level"] + pond["tolerance"])
        label, n = ndimage.label(low, structure=hand.EIGHT)
        size = np.bincount(label.ravel(), minlength=n + 1)
        return low & (size[label] >= pond["min_area"])

    def flood(self, level):
        return hand.flood(self.z, self.net, self.river_surface(level), self.valid)

    def wetland_totals(self, level=None, flooded=None):
        """Wet area (ha) and volume (thousand m3) inside the wetland outline, for a level or a result of `flood`."""
        wet, depth = flooded or self.flood(level)
        return (wet & self.wetland).sum() / 1e4, depth[self.wetland].sum() / 1e3


def connection(z, river, start):
    """Lowest level at which water can reach `start` from the river, and the river cell it comes from (least-maximum path)."""
    rows, cols = z.shape
    best = np.full(z.shape, np.inf)
    best[start] = z[start]
    queue = [(z[start], start)]
    while queue:
        level, (r, c) = heapq.heappop(queue)
        if river[r, c]:
            return float(level), (r, c)
        if level > best[r, c]:
            continue
        for i in range(max(r - 1, 0), min(r + 2, rows)):
            for j in range(max(c - 1, 0), min(c + 2, cols)):
                new = max(level, z[i, j])
                if new < best[i, j]:
                    best[i, j] = new
                    heapq.heappush(queue, (new, (i, j)))
    raise ValueError("the wetland does not connect to the river in this window")


def line_through(x, y, at):
    """Interpolate, and extend past both ends at the end slopes. `x` must increase."""
    if (np.diff(x) <= 0).any():
        raise ValueError("list the published levels from upstream to downstream")
    out = np.interp(at, x, y)
    first, last = np.diff(y[:2]) / np.diff(x[:2]), np.diff(y[-2:]) / np.diff(x[-2:])
    out = np.where(at < x[0], y[0] + first * (at - x[0]), out)
    return np.where(at > x[-1], y[-1] + last * (at - x[-1]), out)


def build(config=None):
    config = config or load_config()
    with rasterio.open(DATA / "terrain_1m.tif") as src:
        raw = src.read(1, masked=True).astype(float).filled(np.nan)
        transform = src.transform
        bounds = src.bounds
    if (transform.a, transform.e) != (1.0, -1.0):
        raise ValueError("the model assumes 1 m cells: resample the terrain first")
    z, gaps = hand.fill_gaps(raw)
    rows, cols = z.shape
    x, y = np.meshgrid(transform.c + np.arange(cols) + 0.5, transform.f - np.arange(rows) - 0.5)
    points = np.c_[x.ravel(), y.ravel()]
    wetland = Outline(config["wetland"]["outline"]).contains_points(points).reshape(z.shape)

    river = hand.low_water_channel(z, config["river"]["below"], wetland)
    net = hand.trace(z, river, transform)
    centreline = config["river"]["centreline"]
    along = np.full(z.shape, np.nan)
    along[river] = hand.river_distance(points[river.ravel()], centreline)

    east, north = config["wetland"]["ring"]
    floor = (int(transform.f - north), int(east - transform.c))
    saddle, mouth = connection(z, river, floor)
    gauge = float(along[mouth])

    station = np.arange(0, np.hypot(*np.diff(np.array(centreline, float), axis=0).T).sum() + BIN, BIN)
    group = np.round(along[river] / BIN).astype(int)
    seen = np.unique(group)
    low = np.interp(station, seen * BIN, [np.median(z[river][group == k]) for k in seen])
    low = np.minimum.accumulate(low)  # a river does not flow uphill
    marks = config["published"]
    at = hand.river_distance(np.array([m["at"] for m in marks], float), centreline)
    design = [m["fcl"] - config["published_flows"]["freeboard"] for m in marks]
    profiles = np.array([low, line_through(at, [m["aep_5"] for m in marks], station), line_through(at, design, station)])

    site = Site(config, z, ~gaps | (z < config["river"]["below"]), x, y, [bounds.left, bounds.right, bounds.bottom, bounds.top],
                net, wetland, along, saddle, gauge, station, profiles)
    site.sill = connecting_level(site, floor)
    return site


def connecting_level(site, floor):
    """The saddle's height read at the gauge. The river slopes, so the two differ by a few centimetres. Rounded up to 1 cm."""
    for level in np.arange(np.floor(site.sill * 100) / 100 - 0.2, site.sill + 0.5, 0.01):
        if site.flood(level)[0][floor]:
            return round(float(level), 2)
    raise ValueError("the old channel does not flood near its saddle height")


def first_wet_level(site, top, step=0.05):
    """Lowest gauge level, to `step`, at which each cell floods from the river; infinite if it stays dry up to `top`."""
    first = np.full(site.z.shape, np.inf)
    levels = np.arange(site.levels[0], top + step, step)
    for level in np.unique(np.r_[levels, site.sill]):
        wet, _ = site.flood(level)
        first[wet & np.isinf(first)] = level
    return first
