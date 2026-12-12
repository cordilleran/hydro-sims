"""Build `data/flows_daily.csv`: daily mean flow of the Granby River plus the Kettle River, from public gauges.

  Granby River at Grand Forks, WSC 08NN002: Environment and Climate Change Canada, GeoMet (approved data, to 2024).
  Kettle River near Ferry, USGS 12401500: US Geological Survey, NWIS (recent values are provisional).
  Granby since May 2025: daily means of WSC real-time data, kept in `data/granby_realtime_daily.csv`. WSC serves
  real-time values for a limited time only, so that file cannot be downloaded again.
The table is already in the repository; run this to refresh it.
"""
import io
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parents[1]))
from model import DATA

FIRST, LAST = "1967-01-01", "2026-12-04"  # the Granby record is continuous from 1967
CUBIC_FEET = 0.0283168


def get(url, **query):
    with urllib.request.urlopen(f"{url}?{urllib.parse.urlencode(query)}", timeout=180) as reply:
        return reply.read().decode()


def granby():
    parts = []
    for start in range(1967, 2025, 20):  # the service returns at most 10,000 rows a request
        text = get("https://api.weather.gc.ca/collections/hydrometric-daily-mean/items", STATION_NUMBER="08NN002", f="csv",
                   limit=10000, datetime=f"{start}-01-01/{min(start + 19, 2024)}-12-31")
        parts.append(pd.read_csv(io.StringIO(text), usecols=["DATE", "DISCHARGE"]))
    approved = pd.concat(parts).rename(columns={"DATE": "date", "DISCHARGE": "granby_m3s"})
    recent = pd.read_csv(DATA / "granby_realtime_daily.csv")
    both = pd.concat([approved.assign(granby_status="approved"), recent.assign(granby_status="provisional")])
    return both.dropna(subset="granby_m3s").drop_duplicates("date").set_index("date").sort_index()


def kettle():
    text = get("https://waterservices.usgs.gov/nwis/dv/", sites="12401500", parameterCd="00060", statCd="00003",
               startDT=FIRST, endDT=LAST, format="rdb")
    rows = pd.read_csv(io.StringIO(text), sep="\t", comment="#", dtype=str)
    rows = rows[rows.agency_cd == "USGS"]
    value = next(c for c in rows if c.endswith("_00060_00003"))
    flow = pd.to_numeric(rows[value], errors="coerce") * CUBIC_FEET
    status = rows[value + "_cd"].str[0].map({"A": "approved", "P": "provisional"})
    return pd.DataFrame({"kettle_m3s": flow.values, "kettle_status": status.values}, index=rows.datetime).dropna(subset="kettle_m3s")


def main():
    table = granby().join(kettle(), how="inner").loc[FIRST:LAST]
    table.insert(0, "flow_m3s", table.granby_m3s + table.kettle_m3s)
    table.index.name = "date"
    table.round(1).to_csv(DATA / "flows_daily.csv")
    print(len(table), "days,", table.index[0], "to", table.index[-1])


if __name__ == "__main__":
    main()
