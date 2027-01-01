"""Practice data: two small pretend NISAR files with a river and a flooded forest."""
import sys
from pathlib import Path
import h5py
import numpy as np
from rasterio.warp import transform_bounds

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
from common import CFG, DATA

def db(v):
    return 10 ** (v / 10)

def make(path, time, flood_width):
    w, s, e, n = transform_bounds("EPSG:4326", "EPSG:32645", *CFG["bbox"])
    x = np.arange(w - 500, e + 500, 40.0)
    y = np.arange(n + 500, s - 500, -40.0)
    rng = np.random.default_rng(1)
    hh = np.full((y.size, x.size), db(-9), "float32")     # dry forest
    hv = np.full_like(hh, db(-14))
    mid = x.size // 2
    flood = slice(mid - flood_width, mid + flood_width)
    hh[:, flood], hv[:, flood] = db(-4), db(-14)          # flooded forest
    hh[:, mid - 20:mid + 20], hv[:, mid - 20:mid + 20] = db(-20), db(-28)   # river
    hh *= rng.uniform(0.9, 1.1, hh.shape)
    with h5py.File(path, "w") as f:
        g = f.create_group("science/LSAR/GCOV/grids/frequencyA")
        g["HHHH"], g["HVHV"] = hh, hv
        g["xCoordinates"], g["yCoordinates"] = x, y
        g["projection"] = 32645
        g["mask"] = np.ones(hh.shape, "uint8")
        i = f.create_group("science/LSAR/identification")
        i["zeroDopplerStartTime"] = time
        i["orbitPassDirection"] = "Ascending"

if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    make(DATA / "fake_A.h5", "2026-11-05T12:00:00", 80)
    make(DATA / "fake_B.h5", "2026-11-17T12:00:00", 150)
    print("Made data/fake_A.h5 and data/fake_B.h5")
