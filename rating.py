"""A synthetic rating for the simulated gauge: river flow from water level, with no gauge at the site.

The method is the HAND synthetic rating curve (Zheng et al. 2018, doi:10.1111/1752-1688.12661) with Manning's equation
applied cell by cell. Lidar does not see the bed, so a uniform hidden depth is added to the channel, set so that the low-water
surface carries the flow of the day the lidar was flown. The curve is then scaled to pass through the published
5% and 0.5% AEP points (1:20-year and 1:200-year); `raw` holds it before scaling, as a test of the method.
"""
import numpy as np
import pandas as pd

import hand

STEP = 0.05


def conveyance(site, level, hidden_depth, reach, length):
    """Flow (m3/s) at a level: Manning's equation on each wet cell of the reach, summed over its width."""
    return manning(*hydraulics(site, level, reach), hidden_depth, length)


def hydraulics(site, level, reach):
    """What Manning's equation needs at a level: channel depths, the overbank sum, and the slope."""
    _, depth = site.flood(level)
    surface = site.river_surface(level)
    channel = site.net.river & reach
    slope = -np.polyfit(site.along[channel], surface[channel], 1)[0]
    n = site.config["roughness"]
    return depth[channel], (depth[reach & ~channel] ** (5 / 3)).sum() / n["floodplain"], slope, n["channel"]


def manning(channel_depth, overbank, slope, n_channel, hidden_depth, length):
    in_channel = ((channel_depth + hidden_depth) ** (5 / 3)).sum() / n_channel
    return np.sqrt(slope) * (in_channel + overbank) / length


def rating_reach(site):
    """Cells that drain to the river between the two published isolines either side of the gauge, less the wetland."""
    marks = hand.river_distance(np.array([m["at"] for m in site.config["published"]], float), site.config["river"]["centreline"])
    top, bottom = marks[marks < site.gauge].max(), marks[marks > site.gauge].min()
    home = np.where(site.net.reaches, site.along.ravel()[site.net.river_cell].reshape(site.z.shape), np.nan)
    return (home > top) & (home < bottom) & ~site.wetland, bottom - top


def hidden_depth(site, reach, length):
    """Depth below the lidar water surface that carries the low-water flow, by bisection."""
    at_low_water = hydraulics(site, site.levels[0], reach)
    target, low, high = site.config["low_water"]["flow_m3s"], 0.0, 5.0
    for _ in range(40):
        middle = (low + high) / 2
        if manning(*at_low_water, middle, length) > target:
            high = middle
        else:
            low = middle
    return (low + high) / 2


def build_rating(site):
    reach, length = rating_reach(site)
    hidden = hidden_depth(site, reach, length)
    top = site.levels[2] + site.config["published_flows"]["freeboard"]
    level = np.unique(np.r_[np.arange(site.levels[0], top + STEP, STEP), site.levels])
    raw = np.array([conveyance(site, z, hidden, reach, length) for z in level])
    flows = site.config["published_flows"]
    known = np.array([site.config["low_water"]["flow_m3s"], flows["aep_5"], flows["aep_half"]])
    scale = known / np.interp(site.levels, level, raw)
    table = pd.DataFrame({"level_m": level, "flow_raw_m3s": raw, "flow_m3s": raw * np.interp(level, site.levels, scale)})
    if not (table.flow_m3s.diff().dropna() > 0).all():
        raise ValueError("the rating is not increasing: check the published levels and flows")
    return table, dict(hidden_depth_m=hidden, reach_length_m=length, scale=scale)


def level_at(table, flow):
    return np.interp(flow, table.flow_m3s, table.level_m)


def years_at_or_above(level, highest):
    """For each cell, the number of yearly highest levels that are at or above `level`. Years with no level are skipped."""
    highest = np.sort(highest[np.isfinite(highest)])
    return highest.size - np.searchsorted(highest, level, side="left")
