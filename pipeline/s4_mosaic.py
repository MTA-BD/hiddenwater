"""Step 7: newest good pixel wins. Writes data/mosaic/{latest,date,frequency}.tif"""
import numpy as np
import rasterio
from common import DATA, profile

def main():
    scenes = []
    for path in (DATA / "classes").glob("*.tif"):
        with rasterio.open(path) as ds:
            scenes.append((ds.tags()["time"], ds.read(1)))
    if not scenes:
        raise SystemExit("No files in data/classes. Run Step 5 first.")
    scenes.sort(key=lambda s: s[0])              # oldest first
    shape = scenes[0][1].shape
    latest = np.zeros(shape, "uint8")
    date = np.zeros(shape, "int32")
    seen = np.zeros(shape, "uint16")
    wet = np.zeros(shape, "uint16")
    for time, c in scenes:                       # newer overwrites older
        ok = c > 0
        latest[ok] = c[ok]
        date[ok] = int(time[:10].replace("-", ""))
        seen[ok] += 1
        wet[(c == 2) | (c == 3)] += 1
    # 1..101 means 0..100 %. 0 means fewer than 2 looks, so no honest percentage.
    freq = np.where(seen >= 2, np.round(100 * wet / np.maximum(seen, 1)) + 1, 0)
    out = DATA / "mosaic"
    out.mkdir(exist_ok=True)
    for name, arr, dtype in (("latest", latest, "uint8"), ("date", date, "int32"),
                             ("frequency", freq, "uint8")):
        with rasterio.open(out / f"{name}.tif", "w", **profile(dtype, 1, 0)) as ds:
            ds.write(arr.astype(dtype), 1)
    print("Mosaic made from", len(scenes), "scenes; dates used:",
          sorted(set(date[date > 0].tolist())))

if __name__ == "__main__":
    main()
