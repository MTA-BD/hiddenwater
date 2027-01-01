"""Step 8: cut the mosaic into small web map tiles inside docs/data/"""
import json, math, shutil
import numpy as np
import rasterio
from PIL import Image
from rasterio.features import shapes, sieve
from rasterio.transform import from_bounds
from rasterio.warp import Resampling, reproject, transform_geom
from common import CFG, DATA, ROOT

WEB = ROOT / "docs" / "data"
MINZ, MAXZ = 8, 12
HALF = 20037508.342789244

def tile_range(z):
    w, s, e, n = CFG["bbox"]
    k = 2 ** z
    def tx(lon): return int((lon + 180) / 360 * k)
    def ty(lat): return int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * k)
    return range(tx(w), tx(e) + 1), range(ty(n), ty(s) + 1)

def write_tiles(layer, src):
    with rasterio.open(src) as ds:
        arr, transform = ds.read(1), ds.transform
    for z in range(MINZ, MAXZ + 1):
        size = 2 * HALF / 2 ** z
        xs, ys = tile_range(z)
        for x in xs:
            for y in ys:
                west, north = -HALF + x * size, HALF - y * size
                tile = np.zeros((256, 256), "uint8")
                reproject(arr, tile, src_transform=transform, src_crs="EPSG:3857",
                          src_nodata=0, dst_nodata=0, dst_crs="EPSG:3857",
                          dst_transform=from_bounds(west, north - size, west + size, north, 256, 256),
                          resampling=Resampling.nearest if z == MAXZ else Resampling.mode)
                if not tile.any():
                    continue
                rgba = np.zeros((256, 256, 4), "uint8")
                rgba[..., 0] = tile                  # red channel carries the code
                rgba[..., 3] = np.where(tile > 0, 255, 0)
                out = WEB / "tiles" / layer / str(z) / str(x)
                out.mkdir(parents=True, exist_ok=True)
                Image.fromarray(rgba, "RGBA").save(out / f"{y}.png", optimize=True)

def write_patches():
    """One outline per acquisition date, so the map can label each patch."""
    with rasterio.open(DATA / "mosaic" / "date.tif") as ds:
        date, transform = ds.read(1), ds.transform
    date = sieve(date, size=200)                     # drop tiny specks
    features = []
    for geom, value in shapes(date, mask=date > 0, transform=transform):
        d = str(int(value))
        features.append({"type": "Feature",
                         "properties": {"date": f"{d[:4]}-{d[4:6]}-{d[6:]}"},
                         "geometry": transform_geom("EPSG:3857", "EPSG:4326", geom)})
    (WEB / "patches.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": features}))

def main():
    shutil.rmtree(WEB, ignore_errors=True)
    WEB.mkdir(parents=True)
    layers = []
    for name in ("latest", "frequency", "special"):
        src = DATA / "mosaic" / f"{name}.tif"
        if src.exists():
            write_tiles(name, src)
            layers.append(name)
    write_patches()
    times = []
    for p in (DATA / "classes").glob("*.tif"):
        with rasterio.open(p) as ds:
            times.append(ds.tags()["time"] + " UTC")
    (WEB / "meta.json").write_text(json.dumps({"name": CFG["name"], "bbox": CFG["bbox"],
        "minzoom": MINZ, "maxzoom": MAXZ, "layers": layers, "passes": sorted(times)}))
    print("Web data written to docs/data:", layers)

if __name__ == "__main__":
    main()
