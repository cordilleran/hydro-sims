"""Run the model: rating, event levels, simulated gauge record and wetland curves. Writes CSV files to `outputs/`."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

sys.path.insert(0, str(Path(__file__).parents[1]))
from model import DATA, OUT, build, first_wet_level
from rating import build_rating, level_at, years_at_or_above


def events(site, rating, flows):
    """Peak of each year. Low: daily mean. High: instantaneous, from the NHC report where it gives both gauges, or else
    the daily mean times the average ratio of those years."""
    daily = flows.flow_m3s.groupby(flows.index.year).max()
    measured = pd.read_csv(DATA / "peaks_instantaneous.csv", index_col="year").sum(axis=1)
    ratio = (measured / daily).mean()
    rows = []
    for year in site.config["map"]["years"]:
        peak = measured.get(year, daily[year] * ratio)
        source = "measured flow, simulated level" if year in measured.index else "instantaneous flow estimated, simulated level"
        rows.append(dict(event=str(year), kind="year", flow_daily_m3s=daily[year], flow_m3s=peak,
                         level_low_m=level_at(rating, daily[year]), level_m=level_at(rating, peak), source=source))
    flows_5, flows_half = site.config["published_flows"]["aep_5"], site.config["published_flows"]["aep_half"]
    for name, flow, level in [("5% AEP (1:20)", flows_5, site.levels[1]), ("0.5% AEP (1:200)", flows_half, site.levels[2])]:
        rows.append(dict(event=name, kind="published", flow_daily_m3s=np.nan, flow_m3s=flow, level_low_m=level, level_m=level,
                         source="NHC 2023, with climate change, without freeboard"))
    return pd.DataFrame(rows).sort_values("level_m"), ratio


def main():
    OUT.mkdir(exist_ok=True)
    site = build()
    rating, info = build_rating(site)
    rating.to_csv(OUT / "rating.csv", index=False, float_format="%.2f")

    flows = pd.read_csv(DATA / "flows_daily.csv", index_col="date", parse_dates=True)
    peaks, ratio = events(site, rating, flows)
    peaks.to_csv(OUT / "events.csv", index=False, float_format="%.2f")

    gauge = pd.DataFrame({"flow_m3s": flows.flow_m3s, "level_m": level_at(rating, flows.flow_m3s)})
    gauge.loc[flows.flow_m3s < rating.flow_m3s.iloc[0], "level_m"] = np.nan  # below the lidar water surface: not modelled
    gauge["connected"] = gauge.level_m >= site.sill
    gauge.to_csv(OUT / "simulated_gauge_daily.csv", float_format="%.2f")
    by_year = gauge.connected.groupby(gauge.index.year).agg(days_connected="sum", days_of_record="size")
    by_year.index.name = "year"
    by_year.to_csv(OUT / "days_connected.csv")

    reached = first_wet_level(site, level_at(rating, flows.flow_m3s.max()))
    highest = gauge.level_m.groupby(gauge.index.year).max().to_numpy()
    years = years_at_or_above(reached, highest)
    with rasterio.open(DATA / "terrain_1m.tif") as src:
        profile = {**src.profile, "dtype": "uint8", "nodata": None, "predictor": 2}
    with rasterio.open(OUT / "years_reached.tif", "w", **profile) as dst:
        dst.write(years.astype("uint8"), 1)

    construction = site.levels[2] + site.config["published_flows"]["freeboard"]
    levels = np.unique(np.round(np.r_[np.arange(site.levels[0], construction, 0.1), site.sill - 0.01, site.sill, site.levels[1:], construction], 2))
    curve = pd.DataFrame([(z, *site.wetland_totals(z)) for z in levels], columns=["level_m", "wet_area_ha", "volume_thousand_m3"])
    curve.to_csv(OUT / "wetland_curve.csv", index=False, float_format="%.2f")

    raw_5, raw_half = np.interp(site.levels[1:], rating.level_m, rating.flow_raw_m3s)
    print(f"outlet sill {site.sill:.2f} m, reached at {np.interp(site.sill, rating.level_m, rating.flow_m3s):.0f} m3/s")
    print(f"gauge levels: low water {site.levels[0]:.2f}, 5% AEP {site.levels[1]:.2f}, 0.5% AEP {site.levels[2]:.2f} m")
    for shift in (-0.3, 0, 0.3):
        above = gauge.level_m >= site.sill + shift
        print(f"sill {shift:+.1f} m: joined in {above.groupby(above.index.year).any().sum()} of {len(highest)} years, {above.sum()} days")
    print(f"hidden channel depth {info['hidden_depth_m']:.2f} m; reach {info['reach_length_m']:.0f} m")
    print(f"rating before scaling: {raw_5:.0f} m3/s at the 5% AEP (1:20-year) level (published {site.config['published_flows']['aep_5']}), "
          f"{raw_half:.0f} at the 0.5% AEP (1:200-year) level (published {site.config['published_flows']['aep_half']})")
    print(f"instantaneous / daily peak {ratio:.3f}")
    print(peaks.drop(columns=["kind", "source"]).round(2).to_string(index=False))


if __name__ == "__main__":
    main()
