"""Build the national data: shapes (states, counties, metros) and results.

Usage: python -I build_base.py <dl dir> <pres_rows.json> <site dir>
  <dl dir>/dl_tiger: cb_2024 state/county 500k, cb_2024_02_sldl_500k (Alaska), cb_2023 CBSA, list1_2023.xlsx
  <dl dir>/dl_tonmcg: c24.csv, c20.csv (county results)
  <dl dir>/dl_medsl/pres_state.csv (official state totals)
Writes <site>/data/geo.json (TopoJSON) and <site>/data/results.json.
"""
import csv, json, os, sys, collections
import shapefile, shapely
from shapely.geometry import shape, mapping
import topojson as tp
import openpyxl

dl, rows_path, site = sys.argv[1:4]
T = os.path.join(dl, "dl_tiger")
os.makedirs(os.path.join(site, "data"), exist_ok=True)

# 2024 electoral votes (Maine and Nebraska split; see SPLITS)
EV = dict(AL=9, AK=3, AZ=11, AR=6, CA=54, CO=10, CT=7, DE=3, DC=3, FL=30, GA=16, HI=4, ID=4, IL=19, IN=11, IA=6,
          KS=6, KY=8, LA=8, ME=4, MD=10, MA=11, MI=15, MN=10, MS=6, MO=10, MT=4, NE=5, NV=6, NH=4, NJ=14, NM=5,
          NY=28, NC=16, ND=3, OH=17, OK=7, OR=8, PA=19, RI=4, SC=9, SD=3, TN=11, TX=40, UT=6, VT=3, VA=13, WA=12,
          WV=4, WI=10, WY=3)
SPLITS = {"ME": {"D": 3, "R": 1}, "NE": {"R": 4, "D": 1}}


def read(path, keyf, filt=lambda r: True, simplify=None):
    r = shapefile.Reader(path)
    names = [f[0] for f in r.fields[1:]]
    out = []
    for sr in r.iterShapeRecords():
        rec = dict(zip(names, sr.record))
        if not filt(rec):
            continue
        g = shape(sr.shape.__geo_interface__)
        if not g.is_valid:
            g = g.buffer(0)
        out.append((keyf(rec), rec, g))
    return out


TERR = {"60", "66", "69", "72", "78"}
states = read(os.path.join(T, "state500.zip"), lambda r: r["STATEFP"], lambda r: r["STATEFP"] not in TERR)
counties = read(os.path.join(T, "county500.zip"), lambda r: r["GEOID"],
                lambda r: r["STATEFP"] not in TERR and r["STATEFP"] != "02")
akd = read(os.path.join(T, "ak_sldl.zip"), lambda r: "02" + r["SLDLST"].zfill(3))
cbsa = read(os.path.join(T, "cbsa.zip"), lambda r: r["CBSAFP"])
# Clip Alaska districts to the state's land outline (500k state file)
ak = [g for k, _, g in states if k == "02"][0]
akd = [(k, r, g.intersection(ak)) for k, r, g in akd]
print("shapes", len(states), len(counties), len(akd), len(cbsa))


def fc(items, props):
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "id": k, "properties": props(k, r), "geometry": mapping(g)} for k, r, g in items]}


# One topology for all layers (shared borders simplify together), then split by layer.
layers = [("states", states, lambda k, r: {"n": r["NAME"], "a": r["STUSPS"]}),
          ("counties", counties + akd, lambda k, r: {"n": r.get("NAMELSAD") or r["NAME"]}),
          ("metros", cbsa, lambda k, r: {"n": r["NAME"], "t": r["LSAD"]})]
feats = []
for lname, items, props in layers:
    for f in fc(items, props)["features"]:
        f["properties"]["_l"] = lname
        f["properties"]["i"] = f["id"]
        feats.append(f)
topo = json.loads(tp.Topology({"type": "FeatureCollection", "features": feats}, prequantize=False,
                              toposimplify=0.003, topoquantize=1e6, presimplify=False).to_json())
geoms = next(iter(topo["objects"].values()))["geometries"]
topo["objects"] = {ln: {"type": "GeometryCollection", "geometries": []} for ln, _, _ in layers}
for g in geoms:
    ln = g["properties"].pop("_l")
    topo["objects"][ln]["geometries"].append(g)
json.dump(topo, open(os.path.join(site, "data", "geo.json"), "w"), separators=(",", ":"))
print("geo.json", os.path.getsize(os.path.join(site, "data", "geo.json")) // 1024, "KB")

# ---------- results ----------
st_fips = {r["STUSPS"]: k for k, r, _ in states}
st_name = {k: r["NAME"] for k, r, _ in states}
po_of = {v: k for k, v in st_fips.items()}

S = {}
for r in csv.DictReader(open(os.path.join(dl, "dl_medsl", "pres_state.csv"))):
    if r["office"] != "US PRESIDENT":
        continue
    po = r["state_po"]
    s = S.setdefault(st_fips[po], {"po": po, "n": st_name[st_fips[po]], "R": 0, "D": 0, "T": int(r["totalvotes"]), "ev": EV[po]})
    c = r["candidate"].upper()
    if "TRUMP" in c:
        s["R"] += int(r["votes"])
    elif "HARRIS" in c:
        s["D"] += int(r["votes"])
for f, s in S.items():
    w = "R" if s["R"] > s["D"] else "D"
    s["evR"], s["evD"] = (SPLITS[s["po"]]["R"], SPLITS[s["po"]]["D"]) if s["po"] in SPLITS else (
        (s["ev"], 0) if w == "R" else (0, s["ev"]))


def tonmcg(path):
    out = {}
    for r in csv.DictReader(open(os.path.join(dl, "dl_tonmcg", path))):
        f = r["county_fips"].zfill(5)
        if f.startswith("11"):  # D.C. is reported by ward: fold into one
            f = "11001"
        a = out.setdefault(f, [0, 0, 0, "District of Columbia" if f == "11001" else r["county_name"]])
        a[0] += int(r["votes_gop"]); a[1] += int(r["votes_dem"]); a[2] += int(r["total_votes"])
    return out


C24, C20 = tonmcg("c24.csv"), tonmcg("c20.csv")
geo_c = {k: (r.get("NAMELSAD") or r["NAME"]) for k, r, _ in counties + akd}
C = {}
for f, (R, D, Tt, n) in C24.items():
    if f not in geo_c:
        print("county without shape:", f, n)
    e = {"n": geo_c.get(f, n), "R": R, "D": D, "T": Tt}
    if f in C20 and f[:2] not in ("02", "09"):
        R0, D0, T0, _ = C20[f]
        e["p"] = [R0, D0, T0]
    C[f] = e
missing = [k for k in geo_c if k not in C]
print("counties w/o results:", missing[:20], len(missing))

# 2020 state totals (from tonmcg 2020 counties) for the shift view
S20 = collections.defaultdict(lambda: [0, 0, 0])
for f, (R, D, Tt, n) in C20.items():
    a = S20[f[:2]]; a[0] += R; a[1] += D; a[2] += Tt
for f, s in S.items():
    s["p"] = S20[f]

# Metros: CBSA delineation (2023) -> counties; Alaska boroughs summed from MEDSL precincts
wb = openpyxl.load_workbook(os.path.join(T, "delin.xlsx"), read_only=True)
ws = wb.active
hdr = None
M = {}
for row in ws.iter_rows(values_only=True):
    if hdr is None:
        if row and row[0] == "CBSA Code":
            hdr = list(row)
        continue
    if not row or not row[0] or not str(row[0]).isdigit():
        continue
    d = dict(zip(hdr, row))
    code = str(d["CBSA Code"])
    if str(d["FIPS State Code"]).zfill(2) == "72":
        continue  # Puerto Rico has no presidential vote
    f = str(d["FIPS State Code"]).zfill(2) + str(d["FIPS County Code"]).zfill(3)
    m = M.setdefault(code, {"n": d["CBSA Title"], "t": "metro" if "Metro" in d["Metropolitan/Micropolitan Statistical Area"] else "micro",
                            "c": [], "R": 0, "D": 0, "T": 0})
    m["c"].append(f)

prows = json.load(open(rows_path))
akb = collections.defaultdict(lambda: [0, 0, 0])
for x in prows["AK"]["rows"]:
    a = akb[x[0]]; a[0] += x[3]; a[1] += x[4]; a[2] += x[3] + x[4] + x[5]
for code, m in M.items():
    for f in m["c"]:
        if f[:2] == "02":
            R, D, Tt = akb.get(f, [0, 0, 0])
        elif f in C:
            R, D, Tt = C[f]["R"], C[f]["D"], C[f]["T"]
        else:
            print("metro county without results", code, f); continue
        m["R"] += R; m["D"] += D; m["T"] += Tt
print("metros", len(M))
json.dump({"states": S, "counties": C, "metros": M}, open(os.path.join(site, "data", "results.json"), "w"), separators=(",", ":"))
print("results.json", os.path.getsize(os.path.join(site, "data", "results.json")) // 1024, "KB")
print("US", sum(s["R"] for s in S.values()), sum(s["D"] for s in S.values()), sum(s["evR"] for s in S.values()), sum(s["evD"] for s in S.values()))
