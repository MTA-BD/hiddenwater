import json, math
from pathlib import Path
from rasterio.transform import from_origin
from rasterio.warp import transform_bounds

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CFG = json.loads((ROOT / "config.json").read_text())

def grid():
    """The one shared pixel grid (Web Mercator) that every file uses."""
    res = CFG["resolution_m"]
    w, s, e, n = transform_bounds("EPSG:4326", "EPSG:3857", *CFG["bbox"])
    width, height = math.ceil((e - w) / res), math.ceil((n - s) / res)
    return from_origin(w, n, res, res), width, height

def profile(dtype, count, nodata):
    transform, width, height = grid()
    return dict(driver="GTiff", crs="EPSG:3857", transform=transform, width=width,
                height=height, dtype=dtype, count=count, nodata=nodata,
                compress="deflate")
