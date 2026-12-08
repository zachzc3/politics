"""Build one precinct file per state: data/p/<ST>.json

Usage: python -I build_precincts.py <pres_rows.json> <vtd zip dir> <county500.zip> <site dir> [national_cousub2020.txt] [ST ...]

Each file: {"rows": [[county_fips, precinct, R, D, other], ...],
            "topo": TopoJSON of 2020 Census VTDs, each with properties {"r": row index or -1, "n": VTD name}}
Several VTDs may share one row (combined precincts). A VTD with r = -1 had no 2024 precinct name match; precinct rows without a shape are listed only.
"""
import json, os, sys, collections, re
import shapefile
from shapely.geometry import shape, mapping, Point
from shapely.strtree import STRtree
import topojson as tp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from match_vtd import match_state, load_cousub

rows_path, zdir, county_zip, site = sys.argv[1:5]
want = sys.argv[5:]
if want and want[0].endswith(".txt"):  # Census national_cousub2020.txt (Michigan township/city names)
    load_cousub(want.pop(0))
allrows = json.load(open(rows_path))
out_dir = os.path.join(site, "data", "p")
os.makedirs(out_dir, exist_ok=True)

# County shapes (for Connecticut planning regions, which MEDSL still files under the old counties)
cz = shapefile.Reader(county_zip)
cn = [f[0] for f in cz.fields[1:]]
ct_polys = []
for sr in cz.iterShapeRecords():
    rec = dict(zip(cn, sr.record))
    if rec["STATEFP"] == "09":
        ct_polys.append((rec["GEOID"], shape(sr.shape.__geo_interface__)))

summary = {}
for st in want or sorted(allrows):
    d = allrows[st]
    rows = d["rows"]
    # county each precinct belongs to (matches the county ids in results.json)
    cty = [x[0] for x in rows]
    if st == "AK":  # results are by state house district: "001-600" -> district 1
        cty = ["02" + x[2][:3] if re.match(r"\d{3}-", x[2]) else x[0] for x in rows]
    p = os.path.join(zdir, d["fips"] + ".zip")
    feats = []
    m = {}
    if os.path.exists(p) and os.path.getsize(p) > 100000:
        r = shapefile.Reader(p)
        names = [f[0] for f in r.fields[1:]]
        recs, geoms = [], []
        for sr in r.iterShapeRecords():
            recs.append(dict(zip(names, sr.record)))
            geoms.append(sr.shape.__geo_interface__)
        m = match_state(st, d, recs)
        g2row = {}
        for i, g in m.items():  # one precinct may span several 2020 districts
            for gg in (g if isinstance(g, list) else [g]):
                g2row[gg] = i
        for rec, gj in zip(recs, geoms):
            gid = rec["GEOID20"]
            ri = g2row.get(gid, -1)
            g = shape(gj)
            if not g.is_valid:
                g = g.buffer(0)
            if ri >= 0 and st == "CT":
                pt = g.representative_point()
                for f, poly in ct_polys:
                    if poly.contains(pt):
                        cty[ri] = f
                        break
            feats.append({"type": "Feature", "properties": {"r": ri, "n": rec["NAME20"],
                                                            "c": rec["STATEFP20"] + rec["COUNTYFP20"]},
                          "geometry": mapping(g)})
    if st == "CT":  # unmatched CT precincts: the region most of their town's matched precincts fell in
        town = collections.defaultdict(collections.Counter)
        for i in m:
            town[rows[i][1]][cty[i]] += 1
        for i, x in enumerate(rows):
            if i not in m and town.get(x[1]):
                cty[i] = town[x[1]].most_common(1)[0][0]
    # unmatched VTDs: tag with the county the matched precincts there use (CT regions differ from VTD counties)
    out = {"rows": [[cty[i], x[2], x[3], x[4], x[5]] for i, x in enumerate(rows)]}
    if feats:
        if st == "CT":
            for f in feats:
                if f["properties"]["r"] < 0:
                    pt = shape(f["geometry"]).representative_point()
                    for cf, poly in ct_polys:
                        if poly.contains(pt):
                            f["properties"]["c"] = cf
                            break
                else:
                    f["properties"]["c"] = cty[f["properties"]["r"]]
        if st == "AK":
            for f in feats:
                ri = f["properties"]["r"]
                f["properties"]["c"] = cty[ri] if ri >= 0 else None
        topo = tp.Topology({"type": "FeatureCollection", "features": feats}, prequantize=False,
                           toposimplify=0.0002, topoquantize=1e5, presimplify=False)
        out["topo"] = json.loads(topo.to_json())
    fn = os.path.join(out_dir, st + ".json")
    json.dump(out, open(fn, "w"), separators=(",", ":"))
    tot = sum(sum(x[3:6]) for x in rows) or 1
    got = sum(sum(rows[i][3:6]) for i in m)
    summary[st] = {"rows": len(rows), "matched": len(m), "share": round(got / tot, 3), "shapes": len(feats)}
    print(st, summary[st], os.path.getsize(fn) // 1024, "KB", flush=True)

sp = os.path.join(site, "data", "p", "index.json")
old = json.load(open(sp)) if os.path.exists(sp) else {}
old.update(summary)
json.dump(old, open(sp, "w"), separators=(",", ":"), sort_keys=True)
