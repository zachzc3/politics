"""Build the History tab data: county results for every presidential election 1868-2020.

Usage: python -I build_history.py <returns.Rdata> <ahcb_counties.shp> <ahcb_stateterr.shp> <dl_tiger dir> <site> [YEAR ...]

  returns.Rdata   Algara & Amlani, "Replication Data for: Partisanship & Nationalization in American
                  Elections" county returns 1868-2020 (CC0), doi:10.7910/DVN/DGUMFI
  ahcb_*.shp      Newberry Library, Atlas of Historical County Boundaries (Gen001), boundaries to 2000-12-31
  dl_tiger        county500.zip / state500.zip (Census cartographic boundaries) for 2004-2020

Each county is drawn with the boundary in force on Election Day. 2024 is drawn in the page from the
site's own data (data/geo.json + data/results.json), so it is not written here.

Writes <site>/data/h/<year>.json:
  {y, topo: TopoJSON {c: counties (props n name, s state, f FIPS, v [R, D, other]), s: states/territories (n, t)},
   st: {state: [R, D, other]}}
and <site>/data/h/index.json with one entry per year (nominees, county-sum popular vote, electoral votes).
"""
import datetime, json, os, sys, collections, zipfile, io
import shapefile
from shapely.geometry import shape, mapping
import shapely
import topojson as tp

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rdata

rd_path, ahcb_c, ahcb_s, tiger, site = sys.argv[1:6]
ONLY = {int(y) for y in sys.argv[6:]}
OUT = os.path.join(site, "data", "h")
os.makedirs(OUT, exist_ok=True)

# Electoral votes as cast (R, D, other) and the leading other candidate, from the official counts.
EV = {
    1868: (214, 80, 0, ""), 1872: (286, 0, 66, "Greeley died; his electors split (Hendricks 42, Brown 18, others)"),
    1876: (185, 184, 0, ""), 1880: (214, 155, 0, ""), 1884: (182, 219, 0, ""), 1888: (233, 168, 0, ""),
    1892: (145, 277, 22, "Weaver (Populist)"), 1896: (271, 176, 0, ""), 1900: (292, 155, 0, ""),
    1904: (336, 140, 0, ""), 1908: (321, 162, 0, ""), 1912: (8, 435, 88, "Roosevelt (Progressive)"),
    1916: (254, 277, 0, ""), 1920: (404, 127, 0, ""), 1924: (382, 136, 13, "La Follette (Progressive)"),
    1928: (444, 87, 0, ""), 1932: (59, 472, 0, ""), 1936: (8, 523, 0, ""), 1940: (82, 449, 0, ""),
    1944: (99, 432, 0, ""), 1948: (189, 303, 39, "Thurmond (States' Rights)"), 1952: (442, 89, 0, ""),
    1956: (457, 73, 1, "Jones (faithless elector)"), 1960: (219, 303, 15, "Byrd (unpledged electors)"),
    1964: (52, 486, 0, ""), 1968: (301, 191, 46, "Wallace (American Independent)"),
    1972: (520, 17, 1, "Hospers (faithless elector)"), 1976: (240, 297, 1, "Reagan (faithless elector)"),
    1980: (489, 49, 0, ""), 1984: (525, 13, 0, ""), 1988: (426, 111, 1, "Bentsen (faithless elector)"),
    1992: (168, 370, 0, ""), 1996: (159, 379, 0, ""), 2000: (271, 266, 0, "one D.C. elector abstained"),
    2004: (286, 251, 1, "Edwards (faithless elector)"), 2008: (173, 365, 0, ""), 2012: (206, 332, 0, ""),
    2016: (304, 227, 7, "faithless electors"), 2020: (232, 306, 0, ""),
}
# Who the "other" column mostly is, where a third party carried counties
OTHER = {1892: "Weaver", 1912: "Roosevelt", 1924: "La Follette", 1948: "Thurmond", 1968: "Wallace",
         1860: "", 1980: "Anderson", 1992: "Perot", 1996: "Perot"}


FIX = {"Charles Evan Hughes": "Charles Evans Hughes", "Calvin Cooldige": "Calvin Coolidge", "Thomes E. Dewey": "Thomas E. Dewey", "Herbert H. Humphrey": "Hubert H. Humphrey"}


def eday(y):
    d = datetime.date(y, 11, 2)
    while d.weekday() != 1:
        d += datetime.timedelta(1)
    return d


# ---------- returns ----------
d = rdata.load(rd_path)["pres_elections_release"]
rows = collections.defaultdict(list)
noms = {}
for i in range(len(d["fips"])):
    y = int(d["election_year"][i])
    R = int(d["republican_raw_votes"][i] or 0)
    D = int(d["democratic_raw_votes"][i] or 0)
    T = int(d["raw_county_vote_totals"][i] or 0)
    rows[y].append((d["fips"][i], d["state"][i], d["county_name"][i], R, D, max(0, T - R - D)))
    noms.setdefault(y, tuple(FIX.get(n, n) for n in (d["rep_nominee"][i], d["dem_nominee"][i])))
YEARS = sorted(rows)
print("years", YEARS[0], YEARS[-1], len(YEARS))

# ---------- AHCB ----------
cr = shapefile.Reader(ahcb_c[:-4] if ahcb_c.endswith(".shp") else ahcb_c, encoding="latin-1")
crec = [r.as_dict() for r in cr.records()]
sr = shapefile.Reader(ahcb_s[:-4] if ahcb_s.endswith(".shp") else ahcb_s, encoding="latin-1")
srec = [r.as_dict() for r in sr.records()]
by_fips = collections.defaultdict(list)
for i, r in enumerate(crec):
    if r["FIPS"]:
        by_fips[r["FIPS"]].append(i)
_cache = {}


def geom(reader, i, key):
    k = (key, i)
    if k not in _cache:
        g = shape(reader.shape(i).__geo_interface__)
        if not g.is_valid:
            g = g.buffer(0)
        _cache[k] = trim(g)
    return _cache[k]


def trim(g, min_area=0.002):
    """Drop small islands (keep the largest part) so the national map stays light."""
    if g.geom_type != "MultiPolygon":
        return g
    parts = sorted(g.geoms, key=lambda q: -q.area)
    keep = [q for q in parts if q.area >= min_area] or parts[:1]
    return keep[0] if len(keep) == 1 else shapely.MultiPolygon(keep)


def valid(r, e):
    return r["START_DATE"] <= e <= r["END_DATE"]


# ---------- Census shapes for 2004-2020 ----------
def zshapes(name):
    z = zipfile.ZipFile(os.path.join(tiger, name))
    base = [n[:-4] for n in z.namelist() if n.endswith(".shp")][0]
    r = shapefile.Reader(shp=io.BytesIO(z.read(base + ".shp")), dbf=io.BytesIO(z.read(base + ".dbf")),
                         shx=io.BytesIO(z.read(base + ".shx")))
    names = [f[0] for f in r.fields[1:]]
    return [(dict(zip(names, s.record)), shape(s.shape.__geo_interface__)) for s in r.iterShapeRecords()]


TERR = {"60", "66", "69", "72", "78"}
modern_c = {p["GEOID"]: (p, trim(g)) for p, g in zshapes("county500.zip") if p["STATEFP"] not in TERR}
modern_s = [(p, trim(g)) for p, g in zshapes("state500.zip") if p["STATEFP"] not in TERR]
RENAMED = {"46113": "46102"}  # Shannon County SD became Oglala Lakota County (same land)
ST_NAME = {p["STUSPS"]: p["NAME"] for p, _ in modern_s}


# Rows the source got wrong (Republican votes filed as "other"), from Robinson, The Presidential Vote 1896-1932, as
# listed on Wikipedia's "1920 United States presidential election in Vermont"
FIX_ROWS = {(1920, "50003"): (4172, 1615, 54), (1920, "50013"): (928, 354, 14), (1920, "50015"): (2311, 458, 47)}


# Alabama listed Thurmond as its Democratic nominee. The original party
# columns double count him. County rows in Dewey, Truman, Thurmond, Wallace,
# Watson order from https://en.wikipedia.org/wiki/1948_United_States_presidential_election_in_Alabama
al48 = json.load(open(os.path.join(os.path.dirname(__file__), "alabama1948.json")))

def build(y):
    e = eday(y)
    feats, st = [], collections.defaultdict(lambda: [0, 0, 0])
    res = {}
    for f, s, n, R, D, O in rows[y]:
        if y == 1948 and f in al48:
            R, D, *others = al48[f]
            O = sum(others)
        if (y, f) in FIX_ROWS:
            R, D, O = FIX_ROWS[y, f]
        if f == "29189" and O > 1000 and O == R + D:   # the source repeats the two-party total as "other" (St. Louis County, MO, 1888-2016)
            O = 0
        a = st[s]; a[0] += R; a[1] += D; a[2] += O
        if f:
            res[f] = (s, n, R, D, O)
    used = set()
    if y <= 2000:
        for i, r in enumerate(crec):
            if not valid(r, e):
                continue
            f = r["FIPS"]
            hit = res.get(f) if f else None
            # only attach results to the one polygon that matches this FIPS on Election Day
            if hit and f in used:
                hit = None
            if hit:
                used.add(f)
            p = {"n": r["FULL_NAME"].title() if r["FULL_NAME"] else r["NAME"].title(), "s": r["STATE_TERR"]}
            if f:
                p["f"] = f
            if hit:
                p["v"] = list(hit[2:])
            feats.append({"type": "Feature", "id": "h%d" % r["ID_NUM"], "properties": dict(p, _l="c"),
                          "geometry": mapping(geom(cr, i, "c"))})
        for i, r in enumerate(srec):
            if valid(r, e):
                feats.append({"type": "Feature", "id": r["ID"], "properties": {"n": r["FULL_NAME"], "t": r["TERR_TYPE"], "_l": "s"},
                              "geometry": mapping(geom(sr, i, "s"))})
    else:
        last = datetime.date(2000, 12, 31)
        for f, (s, n, R, D, O) in res.items():
            g = None
            mf = RENAMED.get(f, f)
            if mf in modern_c and not f.startswith("09"):
                p0, g = modern_c[mf]
                name = p0["NAMELSAD"]
            else:  # Connecticut's eight counties and Bedford city, VA: last AHCB boundary
                cand = [i for i in by_fips.get(f, []) if valid(crec[i], last)]
                if cand:
                    g = geom(cr, cand[0], "c"); name = crec[cand[0]]["FULL_NAME"].title()
            if g is None:
                print(y, "no shape for", f, s, n)
                continue
            used.add(mf)
            feats.append({"type": "Feature", "id": f, "properties": {"n": name, "s": ST_NAME.get(s, s), "f": f, "v": [R, D, O], "_l": "c"},
                          "geometry": mapping(g)})
        for mf, (p0, g) in modern_c.items():  # counties without returns (Alaska; Bedford, VA after 2013)
            if mf not in used and not mf.startswith("09") and not (mf == "51019" and y < 2016 and "51515" in res):
                feats.append({"type": "Feature", "id": mf, "properties": {"n": p0["NAMELSAD"], "s": ST_NAME.get(p0["STUSPS"], ""), "f": mf, "_l": "c"},
                              "geometry": mapping(g)})
        for p0, g in modern_s:
            feats.append({"type": "Feature", "id": p0["STUSPS"], "properties": {"n": p0["NAME"], "t": "State", "_l": "s"},
                          "geometry": mapping(g)})
    miss = [(f, v[1]) for f, v in res.items() if f not in used and RENAMED.get(f, f) not in used]
    topo = json.loads(tp.Topology({"type": "FeatureCollection", "features": feats}, prequantize=1e6,
                                  toposimplify=0.008, topoquantize=5e4, presimplify=False).to_json())
    geoms = next(iter(topo["objects"].values()))["geometries"]
    topo["objects"] = {"c": {"type": "GeometryCollection", "geometries": []},
                       "s": {"type": "GeometryCollection", "geometries": []}}
    for g in geoms:
        topo["objects"][g["properties"].pop("_l")]["geometries"].append(g)
    full = {ab: ST_NAME.get(ab, ab) for ab in st}
    out = {"y": y, "topo": topo, "st": {full[k]: v for k, v in st.items()}}
    if y == 1948: out["al48"] = al48
    path = os.path.join(OUT, "%d.json" % y)
    json.dump(out, open(path, "w"), separators=(",", ":"))
    pv = [sum(v[k] for v in st.values()) for k in range(3)]
    print(y, "counties", len(topo["objects"]["c"]["geometries"]), "with votes", len(used), "unmapped", len(miss), miss[:4],
          os.path.getsize(path) // 1024, "KB", flush=True)
    return pv


idx_path = os.path.join(OUT, "index.json")
idx = {e["y"]: e for e in json.load(open(idx_path))["years"]} if os.path.exists(idx_path) else {}
for y in YEARS:
    if ONLY and y not in ONLY:
        continue
    pv = build(y)
    eR, eD, eO, note = EV[y]
    idx[y] = {"y": y, "R": noms[y][0], "D": noms[y][1], "pv": pv, "ev": [eR, eD, eO], "o": OTHER.get(y, ""), "note": note}
json.dump({"source": "Algara & Amlani (CC0); Newberry Library AHCB; U.S. Census Bureau",
           "years": [idx[y] for y in sorted(idx)]}, open(idx_path, "w"), separators=(",", ":"))
