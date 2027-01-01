"""Step 4: cut our area out of each radar file. Writes data/scenes/*.tif
Usage: python pipeline/s2_extract.py            (files listed in data/search.csv)
       python pipeline/s2_extract.py a.h5 b.h5  (local files)"""
import csv, sys
import h5py
import numpy as np
import rasterio
from affine import Affine
from rasterio.warp import Resampling, reproject, transform_bounds
from common import CFG, DATA, grid, profile

GRID = "science/LSAR/GCOV/grids/frequencyA"
ID = "science/LSAR/identification"

def text(v):
    return v.decode() if isinstance(v, bytes) else str(v)

def read_window(f):
    g = f[GRID]
    if "HHHH" not in g or "HVHV" not in g:
        print("  skipped: this file has no HH+HV pair")
        return None
    x, y = g["xCoordinates"][()], g["yCoordinates"][()]
    epsg = int(g["projection"][()])
    w, s, e, n = transform_bounds("EPSG:4326", f"EPSG:{epsg}", *CFG["bbox"])
    cols = np.where((x >= w) & (x <= e))[0]
    rows = np.where((y >= s) & (y <= n))[0]
    if cols.size < 2 or rows.size < 2:
        print("  skipped: file does not cover the area")
        return None
    win = (slice(rows[0], rows[-1] + 1), slice(cols[0], cols[-1] + 1))
    dx, dy = x[1] - x[0], y[1] - y[0]          # dy is negative
    transform = Affine(dx, 0, x[cols[0]] - dx / 2, 0, dy, y[rows[0]] - dy / 2)
    mask = g["mask"][win] if "mask" in g else None
    bands = []
    for term in ("HHHH", "HVHV"):
        a = g[term][win].astype("float32")
        bad = ~np.isfinite(a) | (a <= 0)
        if mask is not None:
            bad |= (mask == 0) | (mask == 255)
        a[bad] = np.nan
        bands.append(a)
    return bands, transform, f"EPSG:{epsg}"

def process(f, scene_id):
    out = read_window(f)
    if out is None:
        return
    bands, src_transform, src_crs = out
    dst_transform, width, height = grid()
    result = []
    for a in bands:
        dst = np.full((height, width), np.nan, "float32")
        reproject(a, dst, src_transform=src_transform, src_crs=src_crs,
                  src_nodata=np.nan, dst_transform=dst_transform,
                  dst_crs="EPSG:3857", dst_nodata=np.nan,
                  resampling=Resampling.average)   # average power, not decibels
        result.append(10 * np.log10(dst))          # power -> decibels
    if not np.isfinite(result[0]).any():
        print("  skipped: no valid pixels in the area")
        return
    (DATA / "scenes").mkdir(parents=True, exist_ok=True)
    with rasterio.open(DATA / "scenes" / f"{scene_id}.tif", "w",
                       **profile("float32", 2, np.nan)) as ds:
        ds.write(np.stack(result).astype("float32"))
        ds.update_tags(time=text(f[ID]["zeroDopplerStartTime"][()])[:19],
                       direction=text(f[ID]["orbitPassDirection"][()]))
    print("  saved", scene_id)

def main():
    if len(sys.argv) > 1:
        for path in sys.argv[1:]:
            print(path)
            with h5py.File(path, "r") as f:
                process(f, path.split("/")[-1][:-3])
        return
    import earthaccess
    earthaccess.login()
    fs = earthaccess.get_fsspec_https_session()
    for r in csv.DictReader(open(DATA / "search.csv")):
        scene_id = r["name"][:-3]
        if (DATA / "scenes" / f"{scene_id}.tif").exists():
            continue
        print(r["name"])
        with fs.open(r["url"], cache_type="background", block_size=16 * 1024 * 1024) as remote:
            with h5py.File(remote, "r") as f:
                process(f, scene_id)

if __name__ == "__main__":
    main()
