"""Build historical U.S. House of Representatives election data and district maps (1976-2020).

Extends the existing 2018, 2022, and 2024 House files in data/cong/ back to 1976 (95th-119th Congresses).

Inputs in <raw_dir>:
  1976-2018-house.csv              MEDSL U.S. House constituency returns (CC0 1.0)
  federalelections2020.xlsx        FEC official 2020 federal election results (public domain)
  h2020.wiki                       Wikipedia 2020 House elections wikitext (CC BY-SA 4.0, fallback)
  cb_2013_us_cd113_20m.zip         Census Bureau 113th Congress 20m shapefile (public domain)
  cb_2015_us_cd114_20m.zip         Census Bureau 114th Congress 20m shapefile (public domain)
  cb_2017_us_cd115_20m.zip         Census Bureau 115th Congress 20m shapefile (public domain)
  cb_2020_us_cd116_20m.zip         Census Bureau 116th Congress 20m shapefile (public domain)
  lewis_geojson/*.geojson          Lewis et al. (UCLA) historical district boundaries (Congresses 95-112 & 117 NC)

Outputs in <site_dir>/data/cong/:
  cd95.json .. cd115.json, cd117.json   TopoJSON district maps (object "d", properties {"k": "ST-N"})
  house1976.json .. house2016.json, house2020.json

Usage:
  python scripts/build_house_history.py <raw_dir> <site_dir>
"""
import collections
import csv
import glob
import json
import os
import re
import sys
import tempfile
import zipfile

import openpyxl
import shapefile
import topojson as tp
from shapely.geometry import shape, mapping
from shapely.ops import unary_union

RAW = sys.argv[1]
SITE = sys.argv[2]
OUT = os.path.join(SITE, "data", "cong")
os.makedirs(OUT, exist_ok=True)

STATES = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA",
    "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE", "District of Columbia": "DC",
    "Florida": "FL", "Georgia": "GA", "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL",
    "Indiana": "IN", "Iowa": "IA", "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA",
    "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN",
    "Mississippi": "MS", "Missouri": "MO", "Montana": "MT", "Nebraska": "NE", "Nevada": "NV",
    "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM", "New York": "NY",
    "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK", "Oregon": "OR",
    "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD",
    "Tennessee": "TN", "Texas": "TX", "Utah": "UT", "Vermont": "VT", "Virginia": "VA",
    "Washington": "WA", "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY",
}
FIPS_TO_PO = {
    "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT", "10": "DE",
    "11": "DC", "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN", "19": "IA",
    "20": "KS", "21": "KY", "22": "LA", "23": "ME", "24": "MD", "25": "MA", "26": "MI", "27": "MN",
    "28": "MS", "29": "MO", "30": "MT", "31": "NE", "32": "NV", "33": "NH", "34": "NJ", "35": "NM",
    "36": "NY", "37": "NC", "38": "ND", "39": "OH", "40": "OK", "41": "OR", "42": "PA", "44": "RI",
    "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT", "50": "VT", "51": "VA", "53": "WA",
    "54": "WV", "55": "WI", "56": "WY",
}

# Election year -> Congress number -> TopoJSON map name
YEAR_CD = {
    1976: "cd95", 1978: "cd95", 1980: "cd95",
    1982: "cd98",
    1984: "cd99",
    1986: "cd100", 1988: "cd100", 1990: "cd100",
    1992: "cd103",
    1994: "cd104",
    1996: "cd105",
    1998: "cd106",
    2000: "cd107",
    2002: "cd108",
    2004: "cd109",
    2006: "cd110", 2008: "cd110", 2010: "cd110",
    2012: "cd113",
    2014: "cd114",
    2016: "cd115",
    2018: "cd116",
    2020: "cd117",
    2022: "cd118",
    2024: "cd119",
}


def simplify_geom(geom_dict, tol=0.008):
    g = shape(geom_dict)
    if not g.is_valid:
        g = g.buffer(0)
    gs = g.simplify(tol, preserve_topology=True)
    if gs.is_empty:
        gs = g
    return mapping(gs)


def write_topo(feats, name, toposimp=0.002):
    fc = {"type": "FeatureCollection", "features": feats}
    t = tp.Topology(fc, object_name="d", prequantize=1e5, toposimplify=toposimp, prevent_oversimplify=True)
    j = json.loads(t.to_json())
    out_p = os.path.join(OUT, name + ".json")
    json.dump(j, open(out_p, "w", encoding="utf-8"), separators=(",", ":"))
    keys = {f["properties"]["k"] for f in feats}
    print(f"  {name}: {len(keys)} districts ({os.path.getsize(out_p) // 1024} KB)", flush=True)
    return keys


def build_census_cd(zipname, field, name, replace_state=None):
    """Build TopoJSON from Census 20m shapefile; optionally replace one state (e.g. NC in 117th)."""
    tmp = tempfile.mkdtemp()
    zipfile.ZipFile(os.path.join(RAW, zipname)).extractall(tmp)
    sf = shapefile.Reader(glob.glob(os.path.join(tmp, "*.shp"))[0])
    flds = [f[0] for f in sf.fields[1:]]
    feats = []
    for sr in sf.iterShapeRecords():
        rec = dict(zip(flds, sr.record))
        st = FIPS_TO_PO.get(rec["STATEFP"])
        if st is None:
            continue
        if replace_state and st == replace_state[0]:
            continue
        n = str(rec[field]).strip()
        if n == "ZZ":
            continue
        dk = 0 if n in ("00", "98", "99") else int(n)
        feats.append({"type": "Feature", "properties": {"k": f"{st}-{dk}"}, "geometry": sr.shape.__geo_interface__})
    if replace_state:
        st_po, gj_path = replace_state
        gj = json.load(open(gj_path, encoding="utf-8"))
        for f in gj["features"]:
            dk = int(float(f["properties"]["district"]))
            feats.append({
                "type": "Feature",
                "properties": {"k": f"{st_po}-{dk}"},
                "geometry": simplify_geom(f["geometry"], tol=0.008),
            })
    return write_topo(feats, name, toposimp=0.002)


def build_lewis_cd(cong_num, name):
    """Assemble national TopoJSON for Congress cong_num (95..112) from Lewis state GeoJSON files."""
    geo_dir = os.path.join(RAW, "lewis_geojson")
    # Pick narrowest [start, end] span per state (resolves MT/SD at-large vs 2-district overlaps!)
    best_by_state = {}
    for fn in sorted(glob.glob(os.path.join(geo_dir, "*.geojson"))):
        base = os.path.basename(fn)
        m = re.match(r"^(.+)_(\d{3})_to_(\d{3})\.geojson$", base)
        if not m:
            continue
        sname, c1, c2 = m.group(1), int(m.group(2)), int(m.group(3))
        if not (c1 <= cong_num <= c2):
            continue
        st = STATES.get(sname)
        if not st or st == "DC":
            continue
        span = c2 - c1
        if st not in best_by_state or span < best_by_state[st][0]:
            best_by_state[st] = (span, fn)

    feats = []
    for st, (_, fn) in sorted(best_by_state.items()):
        gj = json.load(open(fn, encoding="utf-8"))
        raw_feats = [
            f for f in gj["features"]
            if int(float(f["properties"].get("startcong", 0))) <= cong_num <= int(float(f["properties"].get("endcong", 999)))
        ]
        st_geoms = []
        dks_seen = set()
        for f in raw_feats:
            dk = int(float(f["properties"]["district"]))
            if len(raw_feats) == 1 and dk == 1:
                dk = 0
            if dk in dks_seen:
                continue
            dks_seen.add(dk)
            tol = 0.04 if st == "AK" else 0.018
            sg = simplify_geom(f["geometry"], tol=tol)
            feats.append({"type": "Feature", "properties": {"k": f"{st}-{dk}"}, "geometry": sg})
            if st == "NY" and 98 <= cong_num <= 102:
                st_geoms.append(shape(sg))
        # Upstream Lewis GeoJSON omits NY-33 (Buffalo/Erie County) in Congresses 98-102:
        # reconstruct it cleanly as the missing interior polygon of NY state from NY_103_to_105.
        if st == "NY" and 98 <= cong_num <= 102 and 33 not in dks_seen:
            ny103 = json.load(open(os.path.join(geo_dir, "New York_103_to_105.geojson"), encoding="utf-8"))
            ny_outline = unary_union([shape(simplify_geom(ff["geometry"], tol=0.018)) for ff in ny103["features"]]).buffer(0)
            ny_have = unary_union(st_geoms).buffer(0)
            diff = ny_outline.difference(ny_have)
            polys = list(diff.geoms) if hasattr(diff, "geoms") else [diff]
            # Keep largest polygon (Buffalo/Erie County, ~0.25 sq deg)
            best_p = max(polys, key=lambda p: p.area)
            feats.append({"type": "Feature", "properties": {"k": "NY-33"}, "geometry": mapping(best_p)})
    return write_topo(feats, name, toposimp=0.008)


# ---------------- 1. Build all needed district TopoJSONs ----------------
REBUILD_MAPS = "--rebuild-maps" in sys.argv[3:]
print("=== Building District TopoJSON Maps ===", flush=True)
SHAPES = {}
for cname in ("cd95", "cd98", "cd99", "cd100", "cd103", "cd104", "cd105", "cd106", "cd107", "cd108", "cd109", "cd110", "cd113", "cd114", "cd115", "cd116", "cd117", "cd118", "cd119"):
    p_cd = os.path.join(OUT, cname + ".json")
    if os.path.exists(p_cd) and (cname in ("cd116", "cd118", "cd119") or not REBUILD_MAPS):
        j = json.load(open(p_cd, encoding="utf-8"))
        SHAPES[cname] = {g["properties"]["k"] for g in j["objects"]["d"]["geometries"]}
        print(f"  {cname}: existing ({len(SHAPES[cname])} districts)", flush=True)

if "cd113" not in SHAPES:
    SHAPES["cd113"] = build_census_cd("cb_2013_us_cd113_20m.zip", "CD113FP", "cd113")
if "cd114" not in SHAPES:
    SHAPES["cd114"] = build_census_cd("cb_2015_us_cd114_20m.zip", "CD114FP", "cd114")
if "cd115" not in SHAPES:
    SHAPES["cd115"] = build_census_cd("cb_2017_us_cd115_20m.zip", "CD115FP", "cd115")
if "cd117" not in SHAPES:
    SHAPES["cd117"] = build_census_cd(
        "cb_2020_us_cd116_20m.zip", "CD116FP", "cd117",
        replace_state=("NC", os.path.join(RAW, "lewis_geojson", "North Carolina_117_to_117.geojson")),
    )

for cnum in (95, 98, 99, 100, 103, 104, 105, 106, 107, 108, 109, 110):
    cname = f"cd{cnum}"
    if cname not in SHAPES:
        SHAPES[cname] = build_lewis_cd(cnum, cname)


# ---------------- 2. Build 1976-2016 House JSONs from MEDSL ----------------
def party_code(p):
    p = (p or "").upper()
    if "DEMOCRAT" in p or "DFL" in p or "DEM-NPL" in p:
        return "D"
    if "REPUBLICAN" in p or "GOP" in p:
        return "R"
    if "LIBERTARIAN" in p:
        return "L"
    return "I"


def clean_name(c):
    c = re.sub(r'[\\"]', "", (c or "")).strip()
    c = re.sub(r"\s+", " ", c)
    if "," in c and not re.search(r",\s*(JR|SR|II|III|IV)\.?$", c, re.I):
        last, first = c.split(",", 1)
        c = first.strip() + " " + last.strip()
    # Title-case only if ALL CAPS
    if c == c.upper():
        c = re.sub(r"\bMc([a-z])", lambda m: "Mc" + m.group(1).upper(), c.title())
    return c


def norm_key(c):
    # Merge fusion rows for same candidate (e.g. "John Smith" on D + WF lines)
    s = re.sub(r"[^a-z]", "", clean_name(c).lower())
    return s


SKIP_CAND = {"BLANK", "BLANK VOTE", "BLANK VOTES", "OVER VOTE", "OVER VOTES", "OVERVOTES",
             "UNDER VOTE", "UNDER VOTES", "UNDERVOTES", "VOID", "SCATTERING", "SCATTER",
             "NO CANDIDATE", "NONE OF THESE CANDIDATES", "WRITEIN", "WRITE-IN", "WRITE-INS",
             "OTHER", "OTHERS", "ALL OTHERS"}

# Known party label overrides where MEDSL has non-standard labels
PARTY_OVERRIDES = {
    "BERNARD SANDERS": "I", "BERNIE SANDERS": "I",
    "VIRGIL H GOODE": "I",  # 2000 VA-5 only (checked by year below)
}


def fix_party_hist(y, st, name, p):
    u = re.sub(r"[^A-Z ]", "", name.upper()).strip()
    if st == "VT" and "SANDERS" in u and 1990 <= y <= 2004:
        return "I"
    if st == "VA" and "GOODE" in u and y == 2000:
        return "I"
    if st == "CO" and "TANCREDO" in u and y == 2002:
        return "R"
    return p


print("\n=== Building 1976-2016 House Results (MEDSL) ===", flush=True)
medsl_by_year = collections.defaultdict(lambda: collections.defaultdict(list))
medsl_sp_by_year = collections.defaultdict(lambda: collections.defaultdict(list))
with open(os.path.join(RAW, "1976-2018-house.csv"), encoding="utf-8", errors="replace") as f:
    for row in csv.DictReader(f):
        y = int(row["year"])
        if y == 2018:
            continue  # preserve existing 2018 MEDSL precinct file
        st = row["state_po"].strip()
        dk = int(float(row["district"] or 0))
        ro = 1 if (row.get("runoff") or "").strip().upper() == "TRUE" else 0
        stg = (row.get("stage") or "").strip().lower()
        sp = (row.get("special") or "").strip().upper() == "TRUE"
        if stg == "gen" and not sp:
            medsl_by_year[y][(st, dk)].append((ro, row))
        elif sp:
            # Court-ordered general-day special open elections (e.g. 1996 TX & 2006 TX)
            medsl_sp_by_year[y][(st, dk)].append((ro, row))

for y in sorted(medsl_by_year):
    cdname = YEAR_CD[y]
    valid_keys = SHAPES[cdname]
    atl_states = {k.split("-")[0] for k in valid_keys if k.endswith("-0")}
    # Merge fallback special-election districts only when no regular general election rows exist
    year_items = dict(medsl_by_year[y])
    for dk_key, rlist in medsl_sp_by_year[y].items():
        if dk_key not in year_items:
            year_items[dk_key] = rlist
    d_out = {}

    for (st, dk), rlist in sorted(year_items.items()):
        if st in atl_states and dk == 1:
            dk = 0
        k = f"{st}-{dk}"
        if k not in valid_keys:
            continue
        # Prefer runoff rows if present (deciding round)
        has_ro = any(ro == 1 for ro, _ in rlist)
        use_rows = [row for ro, row in rlist if (ro == 1 if has_ro else ro == 0)]

        # Aggregate by normalized candidate name (merges NY/CT fusion lines!)
        cand_votes = collections.Counter()
        cand_disp = {}
        cand_party = collections.defaultdict(collections.Counter)
        others = 0
        max_total = 0

        for row in use_rows:
            try:
                v = int(float(row["candidatevotes"] or 0))
            except ValueError:
                v = 0
            try:
                tv = int(float(row["totalvotes"] or 0))
            except ValueError:
                tv = 0
            max_total = max(max_total, tv)
            raw_c = (row.get("candidate") or "").strip()
            wi = (row.get("writein") or "").strip().upper() == "TRUE"
            if wi or not raw_c or raw_c.upper() in SKIP_CAND or "WRITE-IN" in raw_c.upper() or "BLANK" in raw_c.upper() or "SCATTER" in raw_c.upper():
                others += v
                continue
            nk = norm_key(raw_c)
            if not nk:
                others += v
                continue
            cand_votes[nk] += v
            if nk not in cand_disp or len(clean_name(raw_c)) > len(cand_disp[nk]):
                cand_disp[nk] = clean_name(raw_c)
            p = party_code(row.get("party"))
            cand_party[nk][p] += max(v, 1)

        if not cand_votes:
            continue
        ranked = cand_votes.most_common()
        sum_all = sum(cand_votes.values()) + others

        # Detect MEDSL unopposed placeholder (e.g. LA/FL/OK printing 1 vote)
        if len(ranked) == 1 and ranked[0][1] <= 1 and max_total <= 1:
            nk = ranked[0][0]
            pc = cand_party[nk]
            p = "D" if pc.get("D") else "R" if pc.get("R") else pc.most_common(1)[0][0]
            p = fix_party_hist(y, st, cand_disp[nk], p)
            d_out[k] = {"c": [[cand_disp[nk], p, 100.0]], "o": 0, "w": 1}
            continue

        top3 = []
        for nk, v in ranked[:3]:
            pc = cand_party[nk]
            # Prefer major party label on fusion tickets (D or R over Working Families/Conservative/etc.)
            if pc.get("D") or pc.get("R"):
                p = "D" if pc.get("D", 0) >= pc.get("R", 0) else "R"
            else:
                p = pc.most_common(1)[0][0]
            p = fix_party_hist(y, st, cand_disp[nk], p)
            top3.append([cand_disp[nk], p, v])
        rem = sum(v for _, v in ranked[3:]) + others
        if max_total > sum_all and max_total < sum_all * 1.15:
            # Small unallocated write-ins in totalvotes
            rem += (max_total - sum_all)
        d_out[k] = {"c": top3, "o": rem}

    voting_shapes = {k for k in valid_keys if not k.startswith("DC")}
    miss = sorted(voting_shapes - set(d_out))
    json.dump({"d": d_out, "cd": cdname}, open(os.path.join(OUT, f"house{y}.json"), "w", encoding="utf-8"), separators=(",", ":"))
    print(f"  {y} ({cdname}): {len(d_out)}/{len(voting_shapes)} districts (missing={len(miss)}: {miss[:8]})", flush=True)


# ---------------- 3. Build 2020 House JSON from Official FEC Excel + h2020.wiki fallback ----------------
print("\n=== Building 2020 House Results (FEC Official + Wiki fallback) ===", flush=True)
wb = openpyxl.load_workbook(os.path.join(RAW, "federalelections2020.xlsx"), read_only=True, data_only=True)
ws = wb["13. US House Results by State"]
fec_rows = collections.defaultdict(list)
for i, r in enumerate(ws.iter_rows(values_only=True)):
    if i < 2 or not r or not r[1] or not r[3]:
        continue
    st = str(r[1]).strip()
    if st not in FIPS_TO_PO.values():
        continue
    dist_raw = str(r[3]).strip()
    if not re.match(r"^\d{1,2}$", dist_raw):
        continue  # skip "H" state totals or special non-numeric rows
    dk = int(dist_raw)
    # Skip summary rows ("District Votes:", "Party Votes:", "Total Votes:")
    if r[9] is not None and str(r[9]).strip():
        continue
    cand_name = str(r[8] or "").strip()
    if not cand_name:
        continue
    party_raw = str(r[10] or "").strip()
    # Columns: 15=GENERAL VOTES, 17=GE RUNOFF, 19=COMBINED GE PARTY TOTALS, 22=GE WINNER INDICATOR
    gv = r[15]
    ro_v = r[17]
    comb_v = r[19]
    is_win = str(r[22] or "").strip().upper().startswith("W")
    fec_rows[(st, dk)].append((cand_name, party_raw, gv, ro_v, comb_v, is_win))
wb.close()


def fec_party(p):
    p = (p or "").upper().split("/")[0].strip().rstrip("*").strip()
    if p in ("D", "DEM", "DFL", "DNL") or p.startswith("D "):
        return "D"
    if p in ("R", "REP", "GOP") or p.startswith("R "):
        return "R"
    if p in ("L", "LIB", "LBT"):
        return "L"
    return "I"


def to_int(x):
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return int(round(x))
    s = str(x).replace(",", "").strip()
    if s.isdigit():
        return int(s)
    return None


valid_2020 = SHAPES["cd117"]
atl_2020 = {k.split("-")[0] for k in valid_2020 if k.endswith("-0")}
d2020 = {}

for (st, dk), rows in sorted(fec_rows.items()):
    if st in atl_2020 and dk == 1:
        dk = 0
    k = f"{st}-{dk}"
    if k not in valid_2020:
        continue
    # Check if Louisiana/Georgia runoff occurred in this district
    has_ro = any(to_int(ro_v) is not None and to_int(ro_v) > 0 for _, _, _, ro_v, _, _ in rows)
    # Aggregate by normalized candidate name (handles NY/CT fusion lines + Combined row!)
    cands = collections.defaultdict(lambda: {"name": "", "votes": 0, "comb": 0, "parties": collections.Counter(), "win": False, "unopp": False})
    others = 0
    for cname, pr, gv, ro_v, comb_v, is_win in rows:
        if "scattered" in cname.lower() or "write-in" in cname.lower() or "all others" in cname.lower() or cname.lower() in ("blank", "void", "none of these"):
            v = to_int(ro_v) if has_ro else to_int(gv)
            if v:
                others += v
            continue
        nk = norm_key(cname)
        rec = cands[nk]
        if not rec["name"] or len(clean_name(cname)) > len(rec["name"]):
            rec["name"] = clean_name(cname)
        if is_win:
            rec["win"] = True
        p = fec_party(pr)
        if isinstance(gv, str) and "unopposed" in gv.lower():
            rec["unopp"] = True
            rec["parties"][p] += 1
            continue
        if has_ro:
            v = to_int(ro_v)
            if v is not None:
                rec["votes"] += v
                rec["parties"][p] += max(v, 1)
        else:
            cv = to_int(comb_v)
            v = to_int(gv)
            if cv is not None and cv > 0:
                rec["comb"] = max(rec["comb"], cv)
                # Only record party from combined row if it is explicitly D or R (not blank/Combined)
                if p in ("D", "R"):
                    rec["parties"][p] += max(cv, 1)
            elif v is not None and v > 0:
                rec["votes"] += v
                rec["parties"][p] += max(v, 1)
            elif is_win:
                rec["parties"][p] += 1

    # Finalize candidate list
    fin_list = []
    unopp_win = None
    for nk, rec in cands.items():
        v = rec["comb"] if rec["comb"] > 0 else rec["votes"]
        pc = rec["parties"]
        if pc.get("D") or pc.get("R"):
            p = "D" if pc.get("D", 0) >= pc.get("R", 0) else "R"
        elif pc:
            p = pc.most_common(1)[0][0]
        else:
            p = "I"
        if rec["unopp"] and v == 0:
            unopp_win = [rec["name"], p, 100.0]
        elif v > 0:
            fin_list.append((v, rec["name"], p, rec["win"]))

    if not fin_list and unopp_win:
        d2020[k] = {"c": [unopp_win], "o": 0, "w": 1}
        continue
    if not fin_list:
        continue
    fin_list.sort(key=lambda x: -x[0])
    top3 = [[nm, p, v] for v, nm, p, _ in fin_list[:3]]
    rem = sum(v for v, _, _, _ in fin_list[3:]) + others
    win_idx = next((idx for idx, (_, _, _, w) in enumerate(fin_list[:3]) if w), 0)
    entry = {"c": top3, "o": rem}
    if win_idx > 0:
        entry["win"] = win_idx
    d2020[k] = entry

voting_2020 = {k for k in valid_2020 if not k.startswith("DC")}
miss20 = sorted(voting_2020 - set(d2020))
print(f"  2020 FEC: {len(d2020)}/{len(valid_2020)} districts (voting missing={len(miss20)}: {miss20})", flush=True)

# Fill any missing 2020 districts (unopposed states like FL/LA/OK) from h2020.wiki
if miss20 and os.path.exists(os.path.join(RAW, "h2020.wiki")):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    t20 = open(os.path.join(RAW, "h2020.wiki"), encoding="utf-8").read()
    def wparty(w):
        w = w.strip()
        return "D" if w.startswith("Democratic") or w == "DFL" else "R" if w.startswith("Republican") else "L" if w.startswith("Libertarian") else "I"
    for k in miss20:
        st, n = k.split("-")
        pat = r"^!(?: *rowspan=\d+ *\|)? *\{\{ushr\|%s\|%s\|X\}\}(.*?)(?=^\|-|^\|\})" % (st, "AL" if n == "0" else n)
        ms = list(re.finditer(pat, t20, re.S | re.M))
        m = ms[-1] if ms else None
        if not m:
            continue
        def cand(line):
            nm = re.sub(r"\{\{[Ss]ortname\|([^|}]*)\|([^|}]*)[^}]*\}\}", r"\1 \2", line)
            nm = re.sub(r"\{\{[^}]*\}\}|'{2,3}|\[\[(?:[^|\]]*\|)?|\]\]", "", nm)
            nm = re.sub(r"^.*nowrap *\|", "", nm).strip(" *|")
            mm = re.search(r"\(([^()]*)\)\s*([\d.]+)?", nm)
            if not mm: return None
            return [nm.split("(")[0].strip(), wparty(mm.group(1)), float(mm.group(2)) if mm.group(2) else 0.0]
        body = re.split(r"Instant runoff|Second round|nopposed", m.group(1))[0]
        c = [x for x in (cand(l) for l in body.splitlines() if "arty stripe" in l) if x]
        if len(c) == 1 and not c[0][2]:
            c[0][2] = 100.0
        if c:
            d2020[k] = {"c": c, "o": 0, "w": 1}
            print("  2020 wiki fill:", k, c)

miss20_after = sorted(voting_2020 - set(d2020))
print(f"  2020 final: {len(d2020)}/{len(valid_2020)} (voting still missing={len(miss20_after)}: {miss20_after})", flush=True)
json.dump({"d": d2020, "cd": "cd117"}, open(os.path.join(OUT, "house2020.json"), "w", encoding="utf-8"), separators=(",", ":"))
