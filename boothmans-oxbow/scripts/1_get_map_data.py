"""Download the map data for the site window: lidar terrain, canopy height and provincial map layers.

  data/terrain_1m.tif   bare earth, 2025 (m)
  data/canopy_1m.tif    surface less bare earth, 2025, in quarter metres (trees, and a few buildings)
  data/layers.geojson   park boundary, highway, public roads and rail trail
The files are already in the repository; run this only to rebuild them or for another site.
Sources: LidarBC and the BC Data Catalogue, Province of British Columbia, Open Government Licence - British Columbia.
"""
import json
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import rasterio
from rasterio.merge import merge

sys.path.insert(0, str(Path(__file__).parents[1]))
from model import DATA, load_config

NS = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}
LAYERS = {  # layer: (catalogue table, the field that names a feature)
    "park": ("WHSE_TANTALIS.TA_PARK_ECORES_PA_SVW", "PROTECTED_LANDS_NAME"),
    "road": ("WHSE_BASEMAPPING.DRA_DGTL_ROAD_ATLAS_MPAR_SP", "ROAD_NAME_FULL"),
}


def get(url, **query):
    with urllib.request.urlopen(f"{url}?{urllib.parse.urlencode(query)}", timeout=120) as reply:
        return reply.read()


def lidar(bucket, prefix, window):
    """The tiles that touch the window, merged and cropped to it. Returns the grid (no data as NaN) and a GeoTIFF profile."""
    xmin, ymin, xmax, ymax = window
    listing = ET.fromstring(get(bucket, prefix=prefix))
    if listing.findtext("s3:IsTruncated", namespaces=NS) == "true":
        raise SystemExit(f"more than 1,000 files start with {prefix}: use a longer prefix")
    keys = listing.iterfind(".//s3:Key", NS)
    sources = []
    for key in (k.text for k in keys if k.text.endswith(".tif")):
        src = rasterio.open(f"/vsicurl/{bucket}{key}")  # reads the header only; merge() then reads just the window
        b = src.bounds
        if b.left < xmax and b.right > xmin and b.bottom < ymax and b.top > ymin:
            print("using", key.rsplit("/", 1)[-1])
            sources.append(src)
        else:
            src.close()
    if not sources:
        raise SystemExit(f"no tiles of {prefix} touch the window: check site.toml")
    grid, transform = merge(sources, bounds=(xmin, ymin, xmax, ymax), method="first")
    nodata = sources[0].nodata
    for src in sources:
        src.close()
    profile = dict(driver="GTiff", dtype="float32", count=1, height=grid.shape[1], width=grid.shape[2], crs="EPSG:2955",
                   transform=transform, nodata=nodata, compress="deflate", predictor=3, tiled=True)
    return np.where(grid[0] == nodata, np.nan, grid[0]), profile


def map_layers(window):
    features = []
    for layer, (table, name) in LAYERS.items():
        found = json.loads(get(f"https://openmaps.gov.bc.ca/geo/pub/{table}/ows", service="WFS", version="2.0.0", request="GetFeature",
                               typeNames=f"pub:{table}", outputFormat="json", srsName="EPSG:2955",
                               bbox=",".join(map(str, window)) + ",EPSG:2955"))
        for f in found["features"]:
            label = f["properties"].get(name)
            if layer == "road" and (not label or "driveway" in label):
                continue  # public, named roads and trails only
            features.append({"type": "Feature", "properties": {"layer": layer, "name": str(label)}, "geometry": rounded(f["geometry"])})
    crs = {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::2955"}}
    return {"type": "FeatureCollection", "crs": crs, "features": features}


def rounded(geometry):
    def walk(c):
        return [walk(v) for v in c] if isinstance(c[0], list) else [round(v, 1) for v in c[:2]]
    return {"type": geometry["type"], "coordinates": walk(geometry["coordinates"])}


def main():
    terrain = load_config()["terrain"]
    DATA.mkdir(exist_ok=True)
    ground, profile = lidar(terrain["bucket"], terrain["ground"], terrain["window"])
    with rasterio.open(DATA / "terrain_1m.tif", "w", **profile) as dst:
        dst.write(np.where(np.isnan(ground), profile["nodata"], ground).astype("float32"), 1)

    surface, _ = lidar(terrain["bucket"], terrain["surface"], terrain["window"])
    quarters = np.clip(np.nan_to_num(surface - ground) * 4, 0, 255).round().astype("uint8")
    with rasterio.open(DATA / "canopy_1m.tif", "w", **{**profile, "dtype": "uint8", "nodata": None, "predictor": 2}) as dst:
        dst.write(quarters, 1)
        dst.scales = (0.25,)

    (DATA / "layers.geojson").write_text(json.dumps(map_layers(terrain["window"])))


if __name__ == "__main__":
    main()
