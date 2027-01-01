"""Step 11 (bonus): compare radar water with 37 years of optical water maps (JRC).
Writes data/mosaic/special.tif:
5 = water the optical record rarely shows (hidden water)
6 = usually water, but radar no longer sees open water (check: floating plants?)"""
import math
import numpy as np
import rasterio
from rasterio.warp import Resampling, reproject
from common import CFG, DATA, grid, profile

URL = ("https://storage.googleapis.com/global-surface-water/downloads2021/"
       "occurrence/occurrence_{lon}_{lat}v1_4_2021.tif")

def jrc_urls():
    w, s, e, n = CFG["bbox"]
    for x in range(math.floor(w / 10) * 10, math.floor(e / 10) * 10 + 1, 10):
        for y in range(math.floor(s / 10) * 10 + 10, math.floor(n / 10) * 10 + 11, 10):
            lon = f"{abs(x)}{'E' if x >= 0 else 'W'}"
            lat = f"{abs(y)}{'N' if y >= 0 else 'S'}"   # tiles are named by top edge
            yield URL.format(lon=lon, lat=lat)

def load_occurrence(sources):
    transform, width, height = grid()
    total = np.full((height, width), 255, "uint8")      # 255 = unknown
    for src in sources:
        with rasterio.open(src) as ds:
            part = np.full((height, width), 255, "uint8")
            reproject(rasterio.band(ds, 1), part, dst_transform=transform,
                      dst_crs="EPSG:3857", dst_nodata=255, resampling=Resampling.nearest)
        total = np.where(part != 255, part, total)
    return total

def main(sources=None):
    occ = load_occurrence(sources or jrc_urls())
    with rasterio.open(DATA / "mosaic" / "latest.tif") as ds:
        radar = ds.read(1)
    known = occ != 255
    special = np.zeros(radar.shape, "uint8")
    special[((radar == 2) | (radar == 3)) & known & (occ < 10)] = 5
    special[((radar == 1) | (radar == 4)) & known & (occ > 75)] = 6
    with rasterio.open(DATA / "mosaic" / "special.tif", "w", **profile("uint8", 1, 0)) as ds:
        ds.write(special, 1)
    print("hidden-water pixels:", int((special == 5).sum()),
          " check-for-plants pixels:", int((special == 6).sum()))

if __name__ == "__main__":
    main()
