"""Build data/p/<ST>.json from Redistricting Data Hub 2024 general-election precinct files.

Usage: python -I build_rdh.py <dir of RDH zips> <county500.zip> <pres_rows.json> <site dir> [ST ...]

Each RDH file already joins the 2024 presidential vote to the 2024 precinct shapes, so every shape is
its own row: no name matching and no fill groups. The output has the same format as build_precincts.py.
"""
import argparse, collections, glob, json, os, re, sys
import shapefile, shapely
from shapely.geometry import shape, mapping
from shapely.strtree import STRtree
import topojson as tp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rdh

ap = argparse.ArgumentParser()
ap.add_argument("rdh_dir"); ap.add_argument("county_zip"); ap.add_argument("rows"); ap.add_argument("site")
ap.add_argument("states", nargs="*")
A = ap.parse_args()
SOURCE = "Redistricting Data Hub 2024"
GRID = {"CA": 1e-4}
SKIP = {"MO"}  # the Missouri file downloaded covers only the Kansas City area

allrows = json.load(open(A.rows))
FIPS = {st: d["fips"] for st, d in allrows.items()}
cz = shapefile.Reader(A.county_zip)
cn = [f[0] for f in cz.fields[1:]]
counties = collections.defaultdict(list)
for sr in cz.iterShapeRecords():
    rec = dict(zip(cn, sr.record))
    counties[rec["STATEFP"]].append((rec["GEOID"], shape(sr.shape.__geo_interface__)))


def votes(p):
    if "G24PRERTRU" in p:
        R, D = p.get("G24PRERTRU") or 0, p.get("G24PREDHAR") or 0
        O = sum(v or 0 for k, v in p.items() if k.startswith("G24PRE") and k not in ("G24PRERTRU", "G24PREDHAR"))
    else:  # Wisconsin LTSB style
        R, D = p.get("PREREP24") or 0, p.get("PREDEM24") or 0
        O = (p.get("PRETOT24") or 0) - R - D
    return int(round(R)), int(round(D)), int(round(O))


def name_of(st, p):
    if st == "KS":
        return p["precinct"]
    u = str(p.get("UNIQUE_ID") or "")
    parts = u.split("-:-")
    return " ".join(parts[1:]) if len(parts) > 1 else u


summary = {}
files = {os.path.basename(f)[:2].upper(): f for f in glob.glob(os.path.join(A.rdh_dir, "*.zip")) if "national" not in f}
for st in (A.states or sorted(files)):
    if st in SKIP or st not in files:
        continue
    fips = FIPS[st]
    cps = counties[fips]
    keys = {k for k, _ in cps}
    tree = STRtree([g for _, g in cps])

    def county_at(g):
        pt = g.representative_point()
        hit = [cps[int(i)][0] for i in tree.query(pt) if cps[int(i)][1].contains(pt)]
        if hit:
            return hit[0]
        d = [(cps[int(i)][1].distance(pt), cps[int(i)][0]) for i in tree.query(pt.buffer(0.2))]
        return min(d)[1] if d else None

    rows, feats = [], []
    for p, g in rdh.read(files[st]):
        if not g.is_valid:
            g = g.buffer(0)
        if st in GRID:
            g = shapely.set_precision(g, GRID[st])
        if g.is_empty:
            continue
        if st == "AK":  # results and map are by state house district
            c = "02%03d" % int(p["SLDL_DIST"])
        else:
            cf = str(p.get("COUNTYFP") or p.get("COUNTYFP20") or "")
            c = cf if len(cf) == 5 else fips + cf.zfill(3)
            if c not in keys:  # no county code (Kansas) or old Connecticut counties
                c = county_at(g)
        R, D, O = votes(p)
        i = len(rows)
        rows.append([c, name_of(st, p), R, D, O])
        feats.append({"type": "Feature", "properties": {"r": i, "n": rows[-1][1], "c": c, "g": -1}, "geometry": mapping(g)})
    topo = tp.Topology({"type": "FeatureCollection", "features": feats}, prequantize=False,
                       toposimplify=0.0002, topoquantize=1e5, presimplify=False)
    out = {"rows": rows, "groups": [], "topo": json.loads(topo.to_json()), "source": SOURCE}
    fn = os.path.join(A.site, "data", "p", st + ".json")
    json.dump(out, open(fn, "w"), separators=(",", ":"))
    tot = sum(sum(x[2:5]) for x in rows)
    off = sum(sum(x[3:6]) for x in allrows[st]["rows"]) or 1
    summary[st] = {"rows": len(rows), "matched": len(rows), "share": round(min(tot / off, 1), 3), "shapes": len(feats),
                   "filled": 0, "gray": 0, "source": SOURCE}
    print(st, summary[st], "votes %d vs %d" % (tot, off), os.path.getsize(fn) // 1024, "KB", flush=True)

sp = os.path.join(A.site, "data", "p", "index.json")
old = json.load(open(sp)) if os.path.exists(sp) else {}
old.update(summary)
json.dump(old, open(sp, "w"), separators=(",", ":"), sort_keys=True)
