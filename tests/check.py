"""Referee for every step:  python tests/check.py 3   (step number 3,4,5,7,8 or 11)"""
import csv, json, sys
from pathlib import Path
import numpy as np
import rasterio

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
from common import DATA, grid

def need(ok, message):
    print(("PASS  " if ok else "FAIL  ") + message)
    if not ok:
        sys.exit(1)

def rasters(folder, bands, dtype):
    files = sorted((DATA / folder).glob("*.tif"))
    need(files, f"data/{folder} contains .tif files")
    transform, width, height = grid()
    for p in files:
        with rasterio.open(p) as ds:
            need((ds.width, ds.height, ds.count, ds.dtypes[0]) == (width, height, bands, dtype)
                 and ds.transform.almost_equals(transform) and ds.crs.to_epsg() == 3857,
                 f"{p.name[:50]}: correct grid, {bands} band(s), {dtype}")
            yield p, ds

def step3():
    rows = list(csv.DictReader(open(DATA / "search.csv")))
    need(rows, "search.csv has at least one file")
    need(set(rows[0]) == {"name", "start", "track", "direction", "frame", "url"}, "columns are correct")
    need(all(r["direction"] in "AD" and len(r["start"]) == 15 for r in rows), "dates and directions look right")

def step4():
    for p, ds in rasters("scenes", 2, "float32"):
        a = ds.read(1)
        v = a[np.isfinite(a)]
        need(v.size and -40 < np.median(v) < 5, "HH is in decibels")
        need({"time", "direction"} <= set(ds.tags()), "date and direction are stored")

def step5():
    for p, ds in rasters("classes", 1, "uint8"):
        a = ds.read(1)
        need(set(np.unique(a).tolist()) <= {0, 1, 2, 3, 4}, "only codes 0-4")
        need((a > 0).any(), "not empty")

def step7():
    for name, dtype in (("latest", "uint8"), ("date", "int32"), ("frequency", "uint8")):
        p = DATA / "mosaic" / f"{name}.tif"
        need(p.exists(), f"{name}.tif exists")
        with rasterio.open(p) as ds:
            need(ds.dtypes[0] == dtype and (ds.width, ds.height) == grid()[1:], f"{name}: type and size")
    with rasterio.open(DATA / "mosaic" / "latest.tif") as a, rasterio.open(DATA / "mosaic" / "date.tif") as b:
        need(((a.read(1) > 0) == (b.read(1) > 0)).all(), "every water/land pixel has a date")

def step8():
    web = ROOT / "docs" / "data"
    meta = json.loads((web / "meta.json").read_text())
    need({"name", "bbox", "minzoom", "maxzoom", "layers", "passes"} <= set(meta), "meta.json is complete")
    for layer in ("latest", "frequency"):
        need(list((web / "tiles" / layer).glob("*/*/*.png")), f"{layer} tiles exist")
    patches = json.loads((web / "patches.geojson").read_text())["features"]
    need(patches and all("date" in f["properties"] for f in patches), "patches have dates")

def step11():
    p = DATA / "mosaic" / "special.tif"
    need(p.exists(), "special.tif exists")
    with rasterio.open(p) as ds:
        need((ds.width, ds.height) == grid()[1:], "correct size")
        need(set(np.unique(ds.read(1)).tolist()) <= {0, 5, 6}, "only codes 0, 5, 6")

if __name__ == "__main__":
    step = sys.argv[1] if len(sys.argv) > 1 else ""
    checks = {"3": step3, "4": step4, "5": step5, "7": step7, "8": step8, "11": step11}
    need(step in checks, "usage: python tests/check.py 3|4|5|7|8|11")
    checks[step]()
    print(f"Step {step} is good.")
