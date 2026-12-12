"""Checks on a made-up valley, where the right answer is known, and on the shipped site."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from rasterio.transform import from_origin

sys.path.insert(0, str(Path(__file__).parents[1]))
import hand
from model import DATA, OUT, build, first_wet_level
from rating import build_rating, years_at_or_above


def valley():
    """A flat river down the middle, banks rising 0.1 m a cell, and a walled-off hollow on the right bank."""
    z = np.abs(np.arange(61) - 30) * 0.1 + np.linspace(0.6, 0, 40)[:, None] * 0.01
    z[10:20, 50:56] = 0.5
    river = np.zeros(z.shape, bool)
    river[:, 30] = True
    return z, river


def test_flood_matches_the_valley_shape():
    z, river = valley()
    wet, depth = hand.flood(z, hand.trace(z, river, from_origin(0, 40, 1, 1)), np.where(river, 1.0, np.nan))
    assert wet[30, 21:40].all() and not wet[30, :19].any()
    assert depth[30, 30] == pytest.approx(1.0, abs=0.01)


def test_unconnected_hollow_stays_dry():
    z, river = valley()
    net = hand.trace(z, river, from_origin(0, 40, 1, 1))
    assert not hand.flood(z, net, np.where(river, 1.0, np.nan))[0][15, 52]
    assert hand.flood(z, net, np.where(river, 2.1, np.nan))[0][15, 52]


def test_river_distance():
    line = [(0, 0), (10, 0), (10, 10)]
    assert hand.river_distance(np.array([[4.0, 1.0], [11.0, 6.0]]), line) == pytest.approx([4, 16])


def test_gaps_fill_from_the_lowest_edge():
    z = np.full((5, 5), 3.0)
    z[0, 0], z[1:4, 1:4] = 1.0, np.nan
    filled, gaps = hand.fill_gaps(z)
    assert gaps.sum() == 9 and filled[1, 1] == 1.0 and not np.isnan(filled).any()


@pytest.fixture(scope="module")
def site():
    if not (DATA / "terrain_1m.tif").exists():
        pytest.skip("no terrain")
    return build()


def test_oxbow_is_dry_below_its_sill_and_wet_above(site):
    assert site.wetland_totals(site.sill - 0.05)[0] < 0.1
    assert site.wetland_totals(site.sill + 0.05)[0] > 5


def test_standing_water_is_perched_above_the_river(site):
    pond = site.standing_water()
    assert 0.3 < pond.sum() / 1e4 < 1.5 and not (pond & ~site.wetland).any()
    assert site.config["standing_water"]["level"] > site.levels[0] + 1.5
    assert not (pond & site.flood(site.sill - 0.05)[0]).any()


def test_water_only_rises(site):
    low, high = site.flood(503.5)[0], site.flood(504.5)[0]
    assert not (low & ~high).any()


def test_years_are_counted_at_or_above_the_level():
    highest = np.array([1.0, 3.0, np.nan, 2.0])
    assert years_at_or_above(np.array([0.5, 2.0, 3.5, np.inf]), highest).tolist() == [3, 2, 0, 0]


def test_oxbow_floor_is_reached_in_the_years_it_was_connected(site):
    gauge = pd.read_csv(OUT / "simulated_gauge_daily.csv", index_col="date", parse_dates=True)
    days = pd.read_csv(OUT / "days_connected.csv", index_col="year").days_connected
    floor = int(site.extent[3] - site.config["wetland"]["ring"][1]), int(site.config["wetland"]["ring"][0] - site.extent[0])
    reached = first_wet_level(site, site.sill + 0.1)[floor]
    assert years_at_or_above(reached, gauge.level_m.groupby(gauge.index.year).max().to_numpy()) == (days > 0).sum()


def test_rating_passes_through_the_published_points(site):
    table, _ = build_rating(site)
    flows = site.config["published_flows"]
    assert np.interp(site.levels[1:], table.level_m, table.flow_m3s) == pytest.approx([flows["aep_5"], flows["aep_half"]], abs=1)
