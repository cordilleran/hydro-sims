"""A basic HAND (height above nearest drainage) flood model on a lidar terrain.

Each land cell is traced downhill (D8) to the first river cell it reaches. A flood is a water surface along the river;
a land cell is wet when that surface, at its own river cell, is higher than the ground, and when wet cells join it to
the river. There is no momentum, no timing and no conveyance: it is a static surface at each level.

After Nobre et al. (2011), doi:10.1016/j.jhydrol.2011.03.051, with a water surface that varies along the river.
"""
from dataclasses import dataclass

import numpy as np
import pyflwdir
from scipy import ndimage as nd

EIGHT = np.ones((3, 3))  # cells touching at a corner are joined, as in the D8 flow paths


def fill_gaps(z, max_steps=400):
    """Fill no-return holes (water, mostly) inward from the lowest neighbouring cell. Returns terrain and a gap mask."""
    z, gaps = z.copy(), np.isnan(z)
    for _ in range(max_steps):
        hole = np.isnan(z)
        if not hole.any():
            return z, gaps
        low = nd.minimum_filter(np.where(hole, np.inf, z), size=3)
        grow = hole & np.isfinite(low)
        z[grow] = low[grow]
    raise ValueError("the terrain still has holes: raise max_steps or crop the window")


def low_water_channel(z, below, exclude, window=31, tolerance=0.3, min_area=20_000):
    """River cells: within `tolerance` m of the local minimum, under `below` m, in bodies of at least `min_area` cells."""
    low = nd.minimum_filter(z, size=window)
    mask = (z - low < tolerance) & (z < below) & ~exclude
    label, n = nd.label(mask)
    if n == 0:
        raise ValueError("no river cells found: check `below`")
    size = nd.sum(mask, label, index=np.arange(1, n + 1))
    return np.isin(label, 1 + np.flatnonzero(size >= min_area))


@dataclass
class Network:
    """Where each cell drains: `river_cell` is the flat index of the first river cell on its flow path."""

    river: np.ndarray       # bool grid
    river_cell: np.ndarray  # flat index, one per cell
    reaches: np.ndarray     # bool grid: the flow path meets the river inside the window


def trace(z, river, transform):
    """D8 flow paths on the depression-filled terrain, each followed to the first river cell."""
    flow = pyflwdir.from_dem(z.astype("float32"), nodata=-9999.0, transform=transform, latlon=False, outlets="edge")
    down = flow.idxs_ds.astype("int64")
    flat = river.ravel()
    jump = np.where(flat, np.arange(flat.size), down)
    for _ in range(int(np.ceil(np.log2(flat.size)))):  # pointer doubling: path length doubles on each pass
        jump = jump[jump]
    return Network(river, jump, flat[jump].reshape(river.shape))


def river_distance(xy, line):
    """Distance along a digitized centreline (m, downstream) of the nearest point on it, for each x, y."""
    line = np.asarray(line, float)
    start, step = line[:-1], np.diff(line, axis=0)
    length = np.hypot(*step.T)
    along = np.r_[0, np.cumsum(length)[:-1]]
    best, out = np.full(len(xy), np.inf), np.zeros(len(xy))
    for s, d, n, a in zip(start, step, length, along, strict=True):
        t = np.clip(((xy - s) @ d) / n**2, 0, 1)
        gap = np.hypot(*(xy - s - t[:, None] * d).T)
        near = gap < best
        best[near], out[near] = gap[near], a + t[near] * n
    return out


def flood(z, net, river_level, valid=None):
    """Wet mask and depth for a water level at each river cell (`river_level`: grid, read only on river cells)."""
    surface = np.where(net.reaches, river_level.ravel()[net.river_cell].reshape(z.shape), -np.inf)
    candidate = (z < surface) | net.river
    label, _ = nd.label(candidate, structure=EIGHT)
    joined = np.unique(label[net.river])
    wet = np.isin(label, joined[joined > 0])
    if valid is not None:
        wet &= valid
    return wet, np.where(wet, np.maximum(surface - z, 0), 0.0)
