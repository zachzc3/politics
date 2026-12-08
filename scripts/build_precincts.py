"""Build one precinct file per state: data/p/<ST>.json

Usage: python -I build_precincts.py <pres_rows.json> <vtd zip dir> <county500.zip> <site dir>
           [--cousub national_cousub2020.txt] [--cousub-shp <dir of cb_2024_SS_cousub_500k.zip>]
           [--mi2024 <dir of Michigan 2024 Voting Precincts GeoJSON pages>] [ST ...]

Each file: {"rows": [[county_fips, precinct, R, D, other], ...],
            "groups": [[town label or "", R, D, other, n rows], ...],
            "topo": TopoJSON of precinct shapes, properties {"r": row index or -1, "n": shape name, "c": county, "g": group}}
Shapes are Michigan's own 2024 precincts where given, else the Census 2020 voting districts (VTDs).
Several shapes may share one row (combined precincts). A shape with r = -1 had no 2024 match; if "g" >= 0 the page
fills it with group g: the combined result of the unmatched reporting units in the same town (Michigan, Wisconsin,
New England) or else the same county.
"""
import argparse, glob, json, os, sys, collections, re
import shapefile
import shapely
from shapely.geometry import shape, mapping
from shapely.strtree import STRtree
import topojson as tp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import match_vtd
from match_vtd import match_state, load_cousub, town_key, mi_row_parts, COUSUB

ap = argparse.ArgumentParser()
ap.add_argument("rows"); ap.add_argument("vtd_dir"); ap.add_argument("county_zip"); ap.add_argument("site")
ap.add_argument("--cousub"); ap.add_argument("--cousub-shp"); ap.add_argument("--mi2024")
ap.add_argument("--nyc-ed", help="dir of NYC election district GeoJSON pages (DCP)")
ap.add_argument("--ut-vista", help="dir of Utah VISTA ballot area GeoJSON pages (UGRC)")
ap.add_argument("--nys-ed", help="dir of New York State election district GeoJSON pages (no license stated)")
ap.add_argument("--ia-prec", help="dir of Iowa precinct GeoJSON pages (no license stated)")
ap.add_argument("--tn-prec", help="dir of Tennessee Nov 2024 precinct GeoJSON pages (no license stated)")
ap.add_argument("--layer", action="append", default=[], metavar="ST=PATH",
                help="a state's own precinct layer: CA (dir of SWDB srprec_<ccc>.zip), WA (SoS zip), HI/ID/IN/AR/MT/OR (dirs of GeoJSON pages)")
ap.add_argument("--king", help="King County Elections' Nov 2024 final precinct results CSV (data.kingcounty.gov uuda-pmuy)")
ap.add_argument("states", nargs="*")
A = ap.parse_args()
LAYER = dict(x.split("=", 1) for x in A.layer)
if A.cousub:
    load_cousub(A.cousub)
allrows = json.load(open(A.rows))
out_dir = os.path.join(A.site, "data", "p")
os.makedirs(out_dir, exist_ok=True)

TOWN_FILL = {"MI", "WI", "CT", "MA", "ME", "NH", "RI", "VT"}
GRID = {"CA": 1e-4}
TYPED = {"MI", "WI"}  # town names carry city/town/village type and are unique only within a county

# County shapes (for Connecticut planning regions, which MEDSL still files under the old counties)
cz = shapefile.Reader(A.county_zip)
cn = [f[0] for f in cz.fields[1:]]
ct_polys = []
county_polys = collections.defaultdict(list)  # state fips -> [(county fips, polygon)]
for sr in cz.iterShapeRecords():
    rec = dict(zip(cn, sr.record))
    if rec["STATEFP"] in ("09", "16", "19", "36", "38", "47", "49"):
        g = shape(sr.shape.__geo_interface__)
        county_polys[rec["STATEFP"]].append((rec["GEOID"], g))
        if rec["STATEFP"] == "09":
            ct_polys.append((rec["GEOID"], g))


def county_at(sf, g):
    pt = g.representative_point()
    for f, poly in county_polys[sf]:
        if poly.contains(pt):
            return f
    return None


def geojson_pages(dirpath):
    for p in sorted(glob.glob(os.path.join(dirpath, "p*.json"))):
        for f in json.load(open(p))["features"]:
            if f.get("geometry"):
                yield f


def region_of(g):
    pt = g.representative_point()
    for f, poly in ct_polys:
        if poly.contains(pt):
            return f
    return None


def cousub_index(fips):
    """[(county fips, town key, polygon)] from cb_2024_<fips>_cousub_500k.zip, plus an STRtree."""
    if not A.cousub_shp:
        return None
    p = os.path.join(A.cousub_shp, fips + ".zip")
    if not os.path.exists(p):
        return None
    r = shapefile.Reader(p)
    names = [f[0] for f in r.fields[1:]]
    items = []
    for sr in r.iterShapeRecords():
        rec = dict(zip(names, sr.record))
        items.append((rec["STATEFP"] + rec["COUNTYFP"], rec["NAMELSAD"], shape(sr.shape.__geo_interface__)))
    return items, STRtree([g for _, _, g in items])


def read_shapes(st, fips, vtd_only=False):
    """-> (records, geojson geometries) from Michigan's 2024 file or the Census 2020 VTD zip."""
    if st == "MI" and A.mi2024:
        recs, geoms = [], []
        for p in sorted(glob.glob(os.path.join(A.mi2024, "p*.json"))):
            for f in json.load(open(p))["features"]:
                q = f["properties"]
                if not f.get("geometry"):
                    continue
                recs.append({"GEOID20": q["PRECINCTID"], "NAME20": q["Precinct_Long_Name"] or q["NAME"],
                             "STATEFP20": "26", "COUNTYFP20": q["COUNTYFIPS"], "VTDST20": q["NAME"],
                             "MCDFIPS": q["MCDFIPS"], "WARD": q["WARD"], "PRECINCT": q["PRECINCT"], "_official": 1})
                geoms.append(f["geometry"])
        return recs, geoms, "Michigan 2024"
    if st == "UT" and A.ut_vista:
        recs, geoms = [], []
        for f in geojson_pages(A.ut_vista):
            q = f["properties"]
            c = county_at("49", shape(f["geometry"]))
            if not c:
                continue
            nm = (q["PrecinctID"] or "") + (f":{q['SubPrecinctID']}" if q.get("SubPrecinctID") not in (None, "None") else "")
            recs.append({"GEOID20": "UT" + q["VistaID"] + str(len(recs)), "NAME20": nm, "STATEFP20": "49",
                         "COUNTYFP20": c[2:], "VTDST20": q["PrecinctID"] or "", "PrecinctID": q["PrecinctID"],
                         "SubPrecinctID": q.get("SubPrecinctID"), "_official": 1})
            geoms.append(f["geometry"])
        return recs, geoms, "Utah VISTA"
    if st == "ME" and A.cousub_shp and not vtd_only:  # Maine reports by town: Census town shapes
        recs, geoms = [], []
        r = shapefile.Reader(os.path.join(A.cousub_shp, "23.zip"))
        names = [f[0] for f in r.fields[1:]]
        for sr in r.iterShapeRecords():
            q = dict(zip(names, sr.record))
            if sr.shape.points and q["NAME"] != "County subdivisions not defined":
                recs.append({"GEOID20": "ME" + q["GEOID"], "NAME20": q["NAME"], "STATEFP20": "23",
                             "COUNTYFP20": q["COUNTYFP"], "VTDST20": ""})
                geoms.append(sr.shape.__geo_interface__)
        return recs, geoms, "Census towns"
    if st in LAYER and not vtd_only:
        return read_layer(st, fips, LAYER[st])
    if st in ("IA", "TN") and (A.ia_prec if st == "IA" else A.tn_prec):
        recs, geoms = [], []
        for f in geojson_pages(A.ia_prec if st == "IA" else A.tn_prec):
            q = f["properties"]
            c = county_at(fips, shape(f["geometry"]))
            if not c:
                continue
            if st == "IA":
                nm, code = q.get("PctNameOfficial") or q.get("Label") or "", (q.get("PCTID_TXT") or "").split("-")[-1]
            else:
                nm = q.get("VOTINGPRECINCT") or ""
                code = nm.split(" ")[0]
            recs.append({"GEOID20": st + str(len(recs)), "NAME20": nm, "STATEFP20": fips,
                         "COUNTYFP20": c[2:], "VTDST20": code})
            geoms.append(f["geometry"])
        return recs, geoms, "Iowa precincts" if st == "IA" else "Tennessee 2024"
    p = os.path.join(A.vtd_dir, fips + ".zip")
    if not (os.path.exists(p) and os.path.getsize(p) > 100000):
        return [], [], None
    r = shapefile.Reader(p)
    names = [f[0] for f in r.fields[1:]]
    recs, geoms = [], []
    NYC = ("36005", "36047", "36061", "36081", "36085")
    for sr in r.iterShapeRecords():
        rec = dict(zip(names, sr.record))
        if st == "NY" and A.nys_ed:
            continue  # upstate: the State's election districts; NYC: below
        if st == "NY" and A.nyc_ed and rec["STATEFP20"] + rec["COUNTYFP20"] in NYC:
            continue  # New York City: the Board of Elections' election districts instead
        recs.append(rec)
        geoms.append(sr.shape.__geo_interface__)
    if st == "NY" and A.nyc_ed:
        for f in geojson_pages(A.nyc_ed):
            ed = int(f["properties"]["ElectDist"])
            c = county_at("36", shape(f["geometry"]))
            if not c:
                continue
            recs.append({"GEOID20": f"NYC{ed}", "NAME20": f"Election District {ed % 1000}, Assembly District {ed // 1000}",
                         "STATEFP20": "36", "COUNTYFP20": c[2:], "VTDST20": str(ed), "ElectDist": ed, "_official": 1})
            geoms.append(f["geometry"])
        if A.nys_ed:
            for f in geojson_pages(A.nys_ed):
                q = f["properties"]
                if q.get("County") in ("Kings", "Queens", "Bronx", "New York", "Richmond"):
                    continue
                c = county_at("36", shape(f["geometry"]))
                if not c or c in NYC:
                    continue
                nm = q.get("Election_District") or ""
                recs.append({"GEOID20": "NYS" + str(len(recs)), "NAME20": nm, "STATEFP20": "36",
                             "COUNTYFP20": c[2:], "VTDST20": (re.findall(r"\d+", nm) or [""])[-1]})
                geoms.append(f["geometry"])
            return recs, geoms, "New York State + NYC"
        return recs, geoms, "Census 2020 + NYC"
    return recs, geoms, "Census 2020"


HI_COUNTY = {"HAWAII": "15001", "OAHU": "15003", "HONOLULU": "15003", "KALAWAO": "15005", "KAUAI": "15007", "MAUI": "15009"}
LAYER_SOURCE = {"CA": "California SWDB 2024", "WA": "Washington SoS 2024", "HI": "Hawaii 2024",
                "ID": "Idaho SoS", "IN": "Indiana 2024", "AR": "Arkansas GIS", "MT": "Montana State Library", "OR": "Oregon counties",
                "AK": "Alaska Division of Elections", "ND": "North Dakota SoS"}


def read_layer(st, fips, path):
    """State precinct layers -> (records, geometries, source). Names and codes as the state files them."""
    recs, geoms = [], []

    def add(c, name, code, geom):
        recs.append({"GEOID20": st + str(len(recs)), "NAME20": str(name or ""), "STATEFP20": fips,
                     "COUNTYFP20": c[2:], "VTDST20": str(code or "")})
        geoms.append(geom)
    if st == "CA":
        import zipfile
        for zp in sorted(glob.glob(os.path.join(path, "srprec_*.zip"))):
            z = zipfile.ZipFile(zp)
            for f in json.loads(z.read([n for n in z.namelist() if n.endswith("json")][0]))["features"]:
                if f.get("geometry"):
                    add("06" + zp[-7:-4], f["properties"]["srprec"], f["properties"]["srprec"], f["geometry"])
    elif st == "WA":
        r = shapefile.Reader(path)
        names = [f[0] for f in r.fields[1:]]
        for sr in r.iterShapeRecords():
            q = dict(zip(names, sr.record))
            if sr.shape.points:
                add(q["County"], q["PrecinctNa"], q["PrecinctNu"], sr.shape.__geo_interface__)
    else:
        for f in geojson_pages(path):
            q = f["properties"]
            if st == "HI":
                c, nm, code = HI_COUNTY.get((q["county"] or "").upper()), q["dp"], q["dp"]
            elif st == "ID":
                c, nm, code = county_at("16", shape(f["geometry"])), q["PCNCT_NME"], q["CNTY_PR_ID"]
            elif st == "OR":  # Metro (Multnomah/Washington/Clackamas), Marion, Jackson, Deschutes county layers
                if "PRECINCTID" in q:
                    c, nm = {"M": "41051", "W": "41067", "C": "41005"}.get(q["COUNTY"]), q["PRECINCT"]
                elif "PrecinctNumber" in q:
                    c, nm = "41029", q["PrecinctNumber"]
                elif "HOUSE" in q:
                    c, nm = "41017", q["PRECINCT"]
                else:
                    c, nm = "41047", q["Precinct"]
                code = nm
            elif st == "AK":  # "08-035 Bear Creek" -> district 8, as the returns file it: "008-035"
                m_ak = re.match(r"^(\d+)-(\d+)", q["Precinct_Name"] or "")
                c = "02" + str(q["HouseDistrict"]).zfill(3)
                nm = q["Precinct_Name"]
                code = "%03d-%s" % (int(m_ak.group(1)), m_ak.group(2)) if m_ak else ""
            elif st == "ND":  # precinct parts "092201.03" -> precinct "092201" (county no., district, precinct)
                c, nm = county_at("38", shape(f["geometry"])), q["Precinct"]
                code = nm
            elif st == "MT":
                c, nm, code = "30" + str(q["COUNTYFP20"] or "").zfill(3), q["SOSPRECINCT"] or q["NAME"], q["NUMBER"]
            elif st == "IN":
                c, nm, code = "18" + q["county"], q["p24"], q["p24county"]
            else:  # AR
                c, nm, code = "05" + str(q["county_fips"]).zfill(3)[-3:], q["precinct"], q["precinct_code_1"]
            if c:
                add(c, nm, code, f["geometry"])
    if st in ("OR", "ND"):  # files that split some precincts into several pieces: one shape per precinct
        from shapely.ops import unary_union
        by = collections.OrderedDict()
        for r, g in zip(recs, geoms):
            by.setdefault((r["COUNTYFP20"], r["NAME20"]), []).append((r, g))
        recs, geoms = [], []
        for parts in by.values():
            r = dict(parts[0][0], GEOID20=st + str(len(recs)))
            g = parts[0][1] if len(parts) == 1 else mapping(unary_union([shape(x[1]).buffer(0) for x in parts]))
            recs.append(r); geoms.append(g)
    return recs, geoms, LAYER_SOURCE[st]


def king_rows(d):
    """MEDSL files all of King County, WA as one row ("9917"); use King County Elections' own precinct results."""
    import csv
    race = "President and Vice President of the United States President and Vice President of the United States"
    skip = {"Registered Voters", "Times Counted", "Times Under Voted", "Times Over Voted"}
    v = collections.OrderedDict()
    for r in csv.DictReader(open(A.king, encoding="utf-8-sig")):
        if r["Race"] != race or r["CounterType"] in skip:
            continue
        x = v.setdefault(r["Precinct"], [0, 0, 0])
        n = int(r["SumOfCount"] or 0)
        x[0 if r["CounterType"].startswith("Donald J. Trump") else 1 if r["CounterType"].startswith("Kamala D. Harris") else 2] += n
    old = [x for x in d["rows"] if x[0] == "53033"]
    new = [["53033", "KING", k, a, b, c] for k, (a, b, c) in v.items() if a + b + c]
    print("King County: %d MEDSL row(s) -> %d precincts; R %d/%d, D %d/%d" % (
        len(old), len(new), sum(x[3] for x in new), sum(x[3] for x in old), sum(x[4] for x in new), sum(x[4] for x in old)))
    d["rows"] = [x for x in d["rows"] if x[0] != "53033"] + new


def merge_rows(st, d, recs):
    """California files mail ballots as "<precinct>A" (LA "<precinct>A" after a letter, Alpine "_A") and Hawaii
    its voter service centers as "<precinct> VSC": fold them into the reporting precinct the shapes use."""
    if st not in ("CA", "HI") or not recs:
        return
    have = collections.defaultdict(set)
    for r in recs:
        have[r["STATEFP20"] + r["COUNTYFP20"]].add(r["NAME20"])
    out, at = [], {}
    for x in d["rows"]:
        n = x[2].strip()
        cands = [n, re.sub(r"\s*VSC$", "", n)] if st == "HI" else             [n, n[:-1], n[:-2] if n.endswith("_A") else None, re.sub(r"[A-Z]+$", "", n)]
        base = next((k for k in cands if k and k in have[x[0]]), n)
        key = (x[0], base)
        if key in at:
            y = out[at[key]]
            y[3] += x[3]; y[4] += x[4]; y[5] += x[5]
        else:
            at[key] = len(out)
            out.append([x[0], x[1], base, x[3], x[4], x[5]])
    d["rows"] = out


def best_per_county(st, d, recs, geoms):
    """Where a county's own numbering changed after the state file (Washington's Snohomish and Pierce), the 2020
    Census districts can match more of its 2024 returns: keep whichever matches more votes, county by county."""
    vrecs, vgeoms, _ = read_shapes(st, d["fips"], vtd_only=True)
    if not vrecs:
        return recs, geoms
    def share(rs):
        m = match_state(st, d, rs)
        got, tot = collections.Counter(), collections.Counter()
        for i, x in enumerate(d["rows"]):
            v = x[3] + x[4] + x[5]
            tot[x[0]] += v
            if i in m:
                got[x[0]] += v
        return {c: got[c] / tot[c] for c in tot if tot[c]}
    a, b = share(recs), share(vrecs)
    swap = {c for c in b if b[c] > a.get(c, 0) + 0.02}
    if not swap:
        return recs, geoms
    print(st, "2020 districts used instead in", sorted(swap))
    keep = [(r, g) for r, g in zip(recs, geoms) if r["STATEFP20"] + r["COUNTYFP20"] not in swap]
    keep += [(dict(r, _vtd=1), g) for r, g in zip(vrecs, vgeoms) if r["STATEFP20"] + r["COUNTYFP20"] in swap]
    return [r for r, _ in keep], [g for _, g in keep]


def row_town(st, x):
    """Town of a MEDSL row, as (scope, name, type) or None."""
    if st == "MI":
        pp = mi_row_parts(x[2])
        if pp:
            return (x[0], pp[0][0], pp[0][1])
        m = re.match(r"^(.*?(?:CITY|TOWNSHIP))\b", x[2].upper())
        return (x[0],) + town_key(m.group(1)) if m else None
    if st == "WI":
        return (x[0],) + town_key(x[1]) if x[1] else None
    if st == "MA":  # jurisdiction is the county; the town leads the precinct name: "ACTON_ward0_precinct1"
        m = re.match(r"^(.*?)_WARD", x[2].upper())
        return ("*",) + town_key(m.group(1).replace("_", " "), False) if m else None
    if st in TOWN_FILL:
        return ("*",) + town_key(x[1], False) if x[1] else None
    return None


summary = {}
for st in A.states or sorted(allrows):
    d = allrows[st]
    recs, geoms, source = read_shapes(st, d["fips"])
    merge_rows(st, d, recs)
    if st == "WA" and A.king:
        king_rows(d)
    if st in LAYER:
        recs, geoms = best_per_county(st, d, recs, geoms)
    rows = d["rows"]
    cty = [x[0] for x in rows]  # county of each row, as in results.json
    if st == "AK":  # results are by state house district: "001-600" -> district 1
        cty = ["02" + x[2][:3] if re.match(r"\d{3}-", x[2]) else
               "02%03d" % int(re.match(r"District (\d+)", x[2]).group(1)) if re.match(r"District \d+", x[2]) else x[0]
               for x in rows]
    feats, m = [], {}
    if recs:
        m = match_state(st, d, recs)
        g2row = {}
        for i, g in m.items():  # one precinct may span several shapes
            for gg in (g if isinstance(g, list) else [g]):
                g2row[gg] = i
        cs = cousub_index(d["fips"]) if st in TOWN_FILL and st != "MI" else None
        for rec, gj in zip(recs, geoms):
            ri = g2row.get(rec["GEOID20"], -1)
            g = shape(gj)
            if not g.is_valid:
                g = g.buffer(0)
            if st in GRID:  # very detailed files: snap to a ~10 m grid first (shared borders snap alike)
                g = shapely.set_precision(g, GRID[st])
                if g.is_empty:
                    continue
            c = rec["STATEFP20"] + rec["COUNTYFP20"]
            if st == "CT":
                c = region_of(g) or c
                if ri >= 0:
                    cty[ri] = c
            town = None
            if st == "MI" and "MCDFIPS" in rec:
                nm = COUSUB.get("26" + rec["COUNTYFP20"] + rec["MCDFIPS"])
                town = (c,) + town_key(nm) if nm else None
            elif cs:
                items, tree = cs
                pt = g.representative_point()
                for k in tree.query(pt):
                    cf, nm, poly = items[int(k)]
                    if poly.contains(pt):
                        town = ((cf,) + town_key(nm)) if st in TYPED else (("*",) + town_key(nm, False))
                        break
            props = {"r": ri, "n": rec["NAME20"], "c": c}
            if rec.get("_vtd"):
                props["v"] = 1  # a 2020 Census district standing in for a state file that did not match here
            feats.append({"type": "Feature", "properties": props,
                          "geometry": mapping(g), "_town": town})
    if st == "CT":  # unmatched CT precincts: the region most of their town's matched precincts fell in
        town = collections.defaultdict(collections.Counter)
        for i in m:
            town[rows[i][1]][cty[i]] += 1
        for i, x in enumerate(rows):
            if i not in m and town.get(x[1]):
                cty[i] = town[x[1]].most_common(1)[0][0]
    # ----- fill groups for shapes without a 2024 match -----
    groups, gidx = [], {}

    def add(key, label, x):
        if key not in gidx:
            gidx[key] = len(groups)
            groups.append([label, 0, 0, 0, 0])
        gr = groups[gidx[key]]
        gr[1] += x[3]; gr[2] += x[4]; gr[3] += x[5]; gr[4] += 1

    for i, x in enumerate(rows):
        if i in m or sum(x[3:6]) == 0:
            continue
        t = row_town(st, x) if st in TOWN_FILL else None
        if t and t[1]:
            add(("T",) + t, t[1].title(), x)
        else:
            add(("C", cty[i]), "", x)
    ak_layer = st == "AK" and source == LAYER_SOURCE["AK"]  # official precincts carry their district
    for f in feats:
        f["properties"]["g"] = -1
        if f["properties"]["r"] >= 0:
            if st == "AK" and not ak_layer:
                f["properties"]["c"] = cty[f["properties"]["r"]]
            continue
        t = f.pop("_town", None)
        if t:  # town known: only that town's unmatched votes (a town with none stays gray)
            f["properties"]["g"] = gidx.get(("T",) + t, -1)
        elif st != "AK" or ak_layer:
            f["properties"]["g"] = gidx.get(("C", f["properties"]["c"]), -1)
        if st == "AK" and not ak_layer:
            f["properties"]["c"] = None
    for f in feats:
        f.pop("_town", None)
    out = {"rows": [[cty[i], x[2], x[3], x[4], x[5]] for i, x in enumerate(rows)], "groups": groups}
    if feats:
        topo = tp.Topology({"type": "FeatureCollection", "features": feats}, prequantize=False,
                           toposimplify=0.0002, topoquantize=1e5, presimplify=False)
        out["topo"] = json.loads(topo.to_json())
        out["source"] = source
    fn = os.path.join(out_dir, st + ".json")
    json.dump(out, open(fn, "w"), separators=(",", ":"))
    tot = sum(sum(x[3:6]) for x in rows) or 1
    got = sum(sum(rows[i][3:6]) for i in m)
    filled = sum(1 for f in feats if f["properties"]["g"] >= 0)
    gray = sum(1 for f in feats if f["properties"]["r"] < 0)
    summary[st] = {"rows": len(rows), "matched": len(m), "share": round(got / tot, 3), "shapes": len(feats),
                   "filled": filled, "gray": gray - filled, "source": source}
    print(st, summary[st], os.path.getsize(fn) // 1024, "KB", flush=True)

sp = os.path.join(A.site, "data", "p", "index.json")
old = json.load(open(sp)) if os.path.exists(sp) else {}
old.update(summary)
json.dump(old, open(sp, "w"), separators=(",", ":"), sort_keys=True)
