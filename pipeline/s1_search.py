"""Step 3: find NISAR radar files that cover our area. Writes data/search.csv"""
import csv
import earthaccess
from common import CFG, DATA

COLLECTIONS = ["NISAR_L2_GCOV_V1", "NISAR_L2_GCOV_PROVISIONAL_V1"]

def parse_name(url):
    name = url.split("/")[-1]
    p = name.split("_")
    return dict(name=name, start=p[11], track=p[5], direction=p[6], frame=p[7], url=url)

def main():
    DATA.mkdir(exist_ok=True)
    found = {}
    for short_name in COLLECTIONS:
        for g in earthaccess.search_data(short_name=short_name,
                                         bounding_box=tuple(CFG["bbox"]),
                                         temporal=(CFG["start"], CFG["end"])):
            for url in g.data_links(access="external"):
                name = url.split("/")[-1]
                if name.startswith("NISAR_L2_") and "_GCOV_" in name \
                        and name.endswith(".h5") and "STATS" not in name:
                    found[name] = parse_name(url)
    rows = sorted(found.values(), key=lambda r: r["start"], reverse=True)
    if CFG["direction"]:
        rows = [r for r in rows if r["direction"] == CFG["direction"]]
    rows = rows[:CFG["max_scenes"]]
    with open(DATA / "search.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["name", "start", "track", "direction", "frame", "url"])
        w.writeheader()
        w.writerows(rows)
    print(f"Found {len(found)} files, kept {len(rows)}")
    for r in rows:
        print(r["start"], r["direction"], "track", r["track"], "frame", r["frame"])

if __name__ == "__main__":
    main()
