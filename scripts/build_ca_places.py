"""Names the place each California precinct is in; the state's precinct file has only codes.
Usage: python -I build_ca_places.py <site folder> <folder> (needs shapely and pyshp)
The folder holds cb_2024_06_place_500k.zip (Census Bureau cartographic boundaries) and csa/*.json (Los Angeles County's
Community Boundaries (CSA), GeoJSON in degrees, from public.gis.lacounty.gov LACounty_Dynamic/Political_Boundaries layer 23).
Each precinct gets the place holding a point inside its largest piece: in Los Angeles County the county's community (city,
City of Los Angeles neighborhood or unincorporated area), elsewhere the city, town or census-designated place.
Writes <site>/data/p/CA_places.json {"n": [names], "r": [index into n, or -1, for each row of CA.json]}.
"""
import glob, json, os, sys
import shapefile
from shapely.geometry import Polygon, shape
from shapely.strtree import STRtree

SITE, SRC = sys.argv[1:3]
d = json.load(open(os.path.join(SITE, "data", "p", "CA.json"), encoding="utf8"))
T = d["topo"]; (sx, sy), (tx, ty) = T["transform"]["scale"], T["transform"]["translate"]
arcs = []
for a in T["arcs"]:
    x = y = 0; p = []
    for dx, dy in a:
        x += dx; y += dy; p.append((x * sx + tx, y * sy + ty))
    arcs.append(p)
def ring(ix):
    r = []
    for i in ix:
        a = arcs[i] if i >= 0 else arcs[~i][::-1]
        r += a[1:] if r else a
    return r
best = {}
for g in next(iter(T["objects"].values()))["geometries"]:
    r = g["properties"]["r"]
    if r < 0 or not g.get("arcs"): continue
    for poly in ([g["arcs"]] if g["type"] == "Polygon" else g["arcs"]):
        rs = [ring(x) for x in poly]
        if len(rs[0]) < 4: continue
        P = Polygon(rs[0], [h for h in rs[1:] if len(h) > 3]).buffer(0)
        if P.area > best.get(r, (0,))[0]: best[r] = (P.area, P)

def load_la():
    for f in glob.glob(os.path.join(SRC, "csa", "*.json")):
        for x in json.load(open(f, encoding="utf8")).get("features", []):
            l = x["properties"]["LABEL"].strip()
            if l.startswith("City of "): l = l[8:]
            elif l.startswith("Los Angeles - "): l = l[14:] + ", Los Angeles"
            elif l.startswith("Unincorporated - "): l = l[17:]
            yield l, shape(x["geometry"]).buffer(0)
def load_ca():
    z = shapefile.Reader(os.path.join(SRC, "cb_2024_06_place_500k.zip"))
    for s in z.iterShapeRecords():
        yield s.record["NAME"], shape(s.shape.__geo_interface__).buffer(0)
sets = {}
for k, src in (("la", load_la()), ("ca", load_ca())):
    L = list(src); sets[k] = ([n for n, _ in L], [g for _, g in L], STRtree([g for _, g in L]))
names, ix, out = [], {}, []
for i, row in enumerate(d["rows"]):
    n = None
    if i in best:
        nm, gs, tree = sets["la" if row[0] == "06037" else "ca"]
        pt = best[i][1].representative_point()
        n = next((nm[j] for j in tree.query(pt) if gs[j].contains(pt)), None)
    if n is None: out.append(-1); continue
    if n not in ix: ix[n] = len(names); names.append(n)
    out.append(ix[n])
json.dump({"n": names, "r": out}, open(os.path.join(SITE, "data", "p", "CA_places.json"), "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
la = [o for o, r in zip(out, d["rows"]) if r[0] == "06037"]
print(len(out), "rows,", sum(o >= 0 for o in out), "placed; Los Angeles County", len(la), sum(o >= 0 for o in la), "|", len(names), "names")
