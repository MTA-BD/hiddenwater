"""Step 5: decide what each pixel is. Writes data/classes/*.tif
0 no data, 1 dry land, 2 open water, 3 water under vegetation, 4 uncertain"""
import numpy as np
import rasterio
from scipy.ndimage import median_filter
from common import DATA, profile

# Starting values only. Tune them in Step 6 using places you know.
WATER_HH, WATER_HV = -15.0, -22.0   # open water is darker than both
FLOOD_HH, FLOOD_RATIO = -7.0, 7.0   # flooded trees: bright HH, big HH minus HV
MARGIN = 1.5                        # this close to a limit = "uncertain"

def smooth(db):
    """3x3 median to reduce radar speckle, keeping no-data holes."""
    hole = ~np.isfinite(db)
    out = median_filter(np.where(hole, 0.0, db), size=3)
    out[hole] = np.nan
    return out

def classify(hh, hv):
    ratio = hh - hv
    out = np.ones(hh.shape, "uint8")
    near_water = (hh < WATER_HH + MARGIN) & (hv < WATER_HV + MARGIN)
    near_flood = (hh > FLOOD_HH - MARGIN) & (ratio > FLOOD_RATIO - MARGIN)
    out[near_water | near_flood] = 4
    out[(hh < WATER_HH) & (hv < WATER_HV)] = 2
    out[(hh > FLOOD_HH) & (ratio > FLOOD_RATIO)] = 3
    out[~np.isfinite(hh) | ~np.isfinite(hv)] = 0
    return out

def main():
    (DATA / "classes").mkdir(parents=True, exist_ok=True)
    for path in sorted((DATA / "scenes").glob("*.tif")):
        with rasterio.open(path) as ds:
            hh, hv = ds.read(1), ds.read(2)
            tags = ds.tags()
        out = classify(smooth(hh), smooth(hv))
        with rasterio.open(DATA / "classes" / path.name, "w", **profile("uint8", 1, 0)) as ds:
            ds.write(out, 1)
            ds.update_tags(**tags)
        total = max((out > 0).sum(), 1)
        print(path.name[:40], tags["time"][:10],
              f"water {100*(out==2).sum()/total:.1f}%  under-vegetation {100*(out==3).sum()/total:.1f}%")

if __name__ == "__main__":
    main()
