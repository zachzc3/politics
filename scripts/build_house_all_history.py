"""Build historical U.S. House of Representatives election data and district maps (1788-1974).

Extends the site's 1976-2024 House archive back to the 1st Congress (1788-89), covering all 119 Congresses
in American history (1788-2024).

Sources:
  1. Lewis, DeVine, Pitcher & Martis (UCLA), congressional-district-boundaries (Congresses 1-94 GeoJSON)
     -> Deduplicated TopoJSON maps cd001.json .. cd094.json in data/cong/
  2. Bernard Tamas (Valdosta State Univ.), US House Election Results 1840-1974 (Harvard Dataverse
     doi:10.7910/DVN/WAWZWZ, CC0 1.0; from Clerk of the House 1920-1974 and Michael Dubin 1840-1918)
     -> Primary source of actual certified district-level vote totals for 1840-1974 (68 elections)
  3. Mapping Early American Elections / A New Nation Votes (1788-1825, CC BY 4.0)
     -> Enriches early American districts (Congresses 1-19) with exact certified vote counts where matched
  4. Wikipedia U.S. House of Representatives election pages (1788-89 through 1974, CC BY-SA 4.0)
     -> District-by-district candidates, historical parties, and vote percentages for 1788-1838 and any
        districts not in Tamas
  5. Voteview HSall_members.csv (UCLA, Congresses 1-94)
     -> Backfills any remaining empty districts (primarily 1832-1838 Wikipedia stubs) with exact winning
        Representative name & historical party so ~100% of mapped districts are populated.

Usage:
  python scripts/build_house_all_history.py <raw_dir> <site_dir> [--skip-maps]
"""
import collections
import csv
import difflib
import glob
import json
import os
import pathlib
import re
import sys
import unicodedata

import topojson as tp
from shapely.geometry import shape, mapping

RAW = pathlib.Path(sys.argv[1])
SITE = pathlib.Path(sys.argv[2])
SKIP_MAPS = "--skip-maps" in sys.argv[3:]
OUT = SITE / "data" / "cong"
OUT.mkdir(parents=True, exist_ok=True)
WDIR = RAW / "wiki"
GDIR = RAW / "lewis_repo" / "GeoJson"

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
ST_UPPER = {k.upper(): v for k, v in STATES.items() if v != "DC"}
VALID_PO = set(ST_UPPER.values())


# ---------------- 1. Historical District Maps (Congresses 1..94) ----------------
def pick_lewis_files(cong_num):
    """Pick the narrowest [start, end] GeoJSON per state covering cong_num (preferring numbered over wide at-large overlay)."""
    by_st = {}
    for fn in sorted(GDIR.glob("*.geojson")):
        m = re.match(r"^(.+)_(\d{3})_to_(\d{3})\.geojson$", fn.name)
        if not m:
            continue
        sname, c1, c2 = m.group(1), int(m.group(2)), int(m.group(3))
        if not (c1 <= cong_num <= c2):
            continue
        st = STATES.get(sname)
        if not st or st == "DC":
            continue
        span = c2 - c1
        if st not in by_st or span < by_st[st][0]:
            by_st[st] = (span, fn)
    return {st: fn for st, (_, fn) in sorted(by_st.items())}


def simplify_geom(geom_dict, tol=0.022):
    g = shape(geom_dict)
    if not g.is_valid:
        g = g.buffer(0)
    gs = g.simplify(tol, preserve_topology=True)
    if gs.is_empty:
        gs = g
    return mapping(gs)


def build_cd_map(cong_num, files_by_st, cname):
    feats = []
    for st, fn in sorted(files_by_st.items()):
        gj = json.loads(fn.read_text(encoding="utf-8"))
        raw = [
            f for f in gj["features"]
            if int(float(f["properties"].get("startcong", 0))) <= cong_num <= int(float(f["properties"].get("endcong", 999)))
        ]
        if not raw:
            raw = gj["features"]
        # Determine if numbered districts (>0) exist in this file; if so, skip any 0 at-large overlay polygon
        dnums = [int(float(f["properties"].get("district", 0))) for f in raw]
        has_numbered = any(d > 0 for d in dnums)
        # Skip single-district labeled 1 -> normalize to 0 (at-large) ONLY when it's the sole district and not a 1st-of-many
        dks_seen = set()
        for f, dk in zip(raw, dnums):
            if dk < 0:
                continue
            if has_numbered and dk == 0:
                continue
            if len(raw) == 1 and dk == 1:
                dk = 0
            if dk in dks_seen:
                continue
            dks_seen.add(dk)
            tol = 0.045 if st == "AK" else 0.022
            sg = simplify_geom(f["geometry"], tol=tol)
            feats.append({"type": "Feature", "properties": {"k": f"{st}-{dk}"}, "geometry": sg})
    fc = {"type": "FeatureCollection", "features": feats}
    t = tp.Topology(fc, object_name="d", prequantize=1e4, toposimplify=0.008, prevent_oversimplify=True)
    j = json.loads(t.to_json())
    out_p = OUT / f"{cname}.json"
    out_p.write_text(json.dumps(j, separators=(",", ":")), encoding="utf-8")
    keys = {f["properties"]["k"] for f in feats}
    print(f"  {cname} (Cong {cong_num:2d}): {len(keys):3d} polygons ({out_p.stat().st_size // 1024:3d} KB)", flush=True)
    return keys


print("=== 1. Building Historical Congressional District Maps (Congresses 1-94) ===", flush=True)
CONG_TO_CD = {}
SHAPES = {}
sig_to_cd = {}
for cnum in range(1, 95):
    files_by_st = pick_lewis_files(cnum)
    sig = tuple((st, fn.name) for st, fn in sorted(files_by_st.items()))
    if sig in sig_to_cd:
        cname = sig_to_cd[sig]
        CONG_TO_CD[cnum] = cname
        continue
    cname = f"cd{cnum}"
    sig_to_cd[sig] = cname
    CONG_TO_CD[cnum] = cname
    out_p = OUT / f"{cname}.json"
    if SKIP_MAPS and out_p.exists():
        j = json.loads(out_p.read_text(encoding="utf-8"))
        # Prune any negative/unorganized territory polygons (district = -1)
        geoms = j["objects"]["d"]["geometries"]
        clean_g = [g for g in geoms if "--" not in g["properties"]["k"]]
        if len(clean_g) != len(geoms):
            j["objects"]["d"]["geometries"] = clean_g
            out_p.write_text(json.dumps(j, separators=(",", ":")), encoding="utf-8")
        SHAPES[cname] = {g["properties"]["k"] for g in clean_g}
    else:
        SHAPES[cname] = build_cd_map(cnum, files_by_st, cname)

print(f"Unique historical maps for Congresses 1-94: {len(SHAPES)}", flush=True)


# ---------------- 2. Party Normalization ----------------
def map_party(pstr, year):
    s = re.sub(r"\s+", " ", (pstr or "").strip().lower())
    if not s:
        return "I"
    if any(k in s for k in ("pro-administration", "pro-admin", "federalist")):
        return "DR" if "anti-federalist" in s else "F"
    if any(k in s for k in ("anti-administration", "anti-admin", "democratic-republican", "democratic–republican", "anti-federalist", "crawford", "calhoun")):
        return "DR"
    if "national republican" in s or "anti-jackson" in s or "adams-clay" in s or s == "adams":
        return "W"
    if "whig" in s or "anti-masonic" in s:
        return "W"
    if any(k in s for k in ("know nothing", "american", "opposition", "nullifier")):
        return "P" if "american labor" in s else "O"
    if any(k in s for k in ("unconditional union", "constitutional union", "unionist", "national union", "union")):
        if "union labor" in s:
            return "P"
        if "republican" in s:
            return "R"
        return "U"
    if any(k in s for k in ("people's", "peoples")):
        return "R" if 1854 <= year <= 1864 else "P"
    if any(k in s for k in ("populist", "greenback", "farmer-labor", "farmer–labor", "progressive", "free soil", "readjuster", "silver", "nonpartisan league", "socialist", "american labor", "anti-monopoly")):
        return "P"
    if "republican" in s:
        if "liberal republican" in s:
            return "I"
        if year < 1854:
            return "DR" if year < 1824 else "W"
        return "R"
    if "democrat" in s or "jackson" in s or "dfl" in s:
        return "D"
    if "libertarian" in s:
        return "L"
    return "I"


# Voteview ICPSR party_code -> site party code
VV_PARTY = {
    "1": "F",       # Federalist
    "13": "DR",     # Democratic-Republican
    "22": "W",      # Adams / National Republican
    "26": "W",      # Anti-Masonic
    "29": "W",      # Whig
    "37": "U",      # Constitutional Unionist
    "44": "O",      # Nullifier
    "100": "D",     # Democratic
    "108": "D",     # Anti-Lecompton Democrat
    "112": "D",     # Conservative
    "114": "P",     # Readjuster
    "117": "D",     # Readjuster Democrat
    "200": "R",     # Republican
    "202": "U",     # Union Conservative
    "203": "U",     # Unconditional Unionist
    "206": "U",     # Unionist
    "208": "I",     # Liberal Republican
    "213": "P",     # Progressive Republican
    "300": "P",     # Free Soil
    "310": "O",     # American (Know Nothing)
    "326": "P",     # National Greenbacker
    "328": "I",     # Independent
    "329": "I",     # Independent Democrat
    "331": "I",     # Independent Republican
    "340": "P",     # Populist
    "347": "P",     # Prohibitionist
    "354": "P",     # Silver Republican
    "355": "U",     # Union
    "356": "U",     # Union Labor
    "370": "P",     # Progressive
    "380": "P",     # Socialist
    "402": "I",     # Liberal
    "403": "D",     # Law and Order
    "522": "P",     # American Labor
    "537": "P",     # Farmer-Labor
    "555": "D",     # Jacksonian
    "1060": "P",    # Silver
    "1275": "W",    # Anti-Jacksonian
    "1346": "D",    # Jackson Republican (18th Cong)
    "3333": "O",    # Opposition (34th Cong)
    "4000": "DR",   # Anti-Administration
    "5000": "F",    # Pro-Administration
    "7777": "DR",   # Crawford Republican (18th Cong)
    "8888": "W",    # Adams-Clay Republican (18th Cong)
}


def vv_name(bioname):
    """'HUNTINGTON, Benjamin' -> 'Benjamin Huntington'."""
    s = (bioname or "").strip()
    if "," in s:
        last, first = s.split(",", 1)
        last = last.strip()
        first = first.strip()
        # Handle suffixes like Jr., III
        m = re.search(r",\s*(Jr\.?|Sr\.?|II|III|IV)$", first, re.I)
        suf = ""
        if m:
            suf = " " + m.group(1)
            first = first[:m.start()].strip()
        if last == last.upper():
            last = re.sub(r"\bMc([a-z])", lambda mm: "Mc" + mm.group(1).upper(), last.title())
            last = re.sub(r"\bO'([a-z])", lambda mm: "O'" + mm.group(1).upper(), last)
        return f"{first} {last}{suf}".strip()
    return s


# ---------------- 3. Load Voteview Members (Congresses 1..94) ----------------
print("\n=== 2. Loading Voteview Members & MEAE Early Returns ===", flush=True)
VV = collections.defaultdict(lambda: collections.defaultdict(list))  # cong -> (st, dk) -> [(name, party, occupancy, last_means)]
with open(RAW / "HSall_members.csv", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        if r["chamber"] != "House":
            continue
        c = int(r["congress"])
        if c > 94:
            continue
        st = r["state_abbrev"].strip()
        if st not in VALID_PO:
            continue
        dc = int(float(r["district_code"] or 0))
        # Voteview encodes at-large as 98 or 99 or 0
        dk = 0 if dc in (0, 98, 99) else dc
        occ = int(float(r["occupancy"] or 0)) if r["occupancy"] else 0
        lm = int(float(r["last_means"] or 0)) if r["last_means"] else 0
        pc = VV_PARTY.get(r["party_code"].strip(), "I")
        VV[c][(st, dk)].append((vv_name(r["bioname"]), pc, occ, lm))

# ---------------- 4. Load Mapping Early American Elections (1788-1825 exact votes) ----------------
MEAE_ELEC = {}  # election_id -> (cong, st, dk)
with open(RAW / "meae_elections.csv", encoding="utf-8", errors="ignore") as f:
    for r in csv.DictReader(f):
        if r.get("election_type", "").strip().lower() != "general":
            continue
        if not r.get("congress") or r["congress"] == "NA":
            continue
        c = int(r["congress"])
        st = r["state"].strip().upper()
        if st not in VALID_PO:
            continue
        d_raw = (r.get("district") or "").strip().upper()
        dk = 0 if d_raw in ("", "NA", "AT-LARGE", "AL", "0") else int(re.match(r"(\d+)", d_raw).group(1)) if re.match(r"(\d+)", d_raw) else 0
        MEAE_ELEC[r["election_id"]] = (c, st, dk)

MEAE = collections.defaultdict(lambda: collections.defaultdict(list))  # cong -> (st, dk) -> [(name, party, votes, won)]
with open(RAW / "meae_congressional-candidate-totals.csv", encoding="utf-8", errors="ignore") as f:
    for r in csv.DictReader(f):
        eid = r.get("election_id", "")
        if eid not in MEAE_ELEC:
            continue
        c, st, dk = MEAE_ELEC[eid]
        v_raw = (r.get("vote") or "").strip()
        if not v_raw or v_raw == "NA":
            continue
        try:
            v = int(float(v_raw))
        except ValueError:
            continue
        if v <= 0:
            continue
        nm = (r.get("candidate") or "").strip()
        if not nm or nm.lower() in ("scattering", "other", "others", "blank", "void"):
            continue
        yr = 1788 + (c - 1) * 2
        pc = map_party(r.get("party", ""), yr)
        won = (r.get("winner") or "").strip().upper() == "TRUE"
        MEAE[c][(st, dk)].append([nm, pc, v, won])

print(f"Loaded Voteview (Cong 1-94) and MEAE ({sum(len(v) for v in MEAE.values())} early exact-vote districts).", flush=True)

# ---------------- 4b. Load Tamas US House Election Results 1840-1974 (exact vote counts) ----------------
TAMAS_FILE = RAW / "dv_1840_1974" / "US House Election Results 1840-1974.txt"
TAMAS = collections.defaultdict(lambda: collections.defaultdict(list))  # year -> (st, dk) -> [(seats, name, party, votes)]
if TAMAS_FILE.exists():
    with open(TAMAS_FILE, encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            y = int(r["year"])
            st = STATES.get((r["state"] or "").strip())
            if not st or st == "DC":
                continue
            d_int = int(r["district"])
            dk = 0 if d_int == 99 else d_int
            seats = int(r["seats"] or 1)
            nm = re.sub(r"\s+", " ", (r["candidate"] or "").strip())
            if not nm:
                continue
            # Check primary party, then party2..party6 if primary is minor/fusion/blank
            p_raw = (r["party"] or "").strip()
            pc = map_party(p_raw, y)
            if pc == "I":
                for pk in ("party2", "party3", "party4"):
                    alt = (r.get(pk) or "").strip()
                    if alt:
                        apc = map_party(alt, y)
                        if apc != "I":
                            pc = apc
                            break
            vt = int(r["vote"] or 0)
            TAMAS[y][(st, dk)].append([seats, nm, pc, vt])
    print(f"Loaded Tamas 1840-1974 exact votes ({sum(len(v) for v in TAMAS.values()):,} districts across {len(TAMAS)} elections).", flush=True)


# ---------------- 5. Parse All 94 Wikipedia House Election Pages (1788-1974) ----------------
def clean_wiki(s):
    s = re.sub(r"<ref[^>]*>.*?</ref>", "", s, flags=re.S | re.I)
    s = re.sub(r"<ref[^/>]*/\s*>", "", s, flags=re.I)
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"'''?", "", s)
    return s


DIST_TMPL = re.compile(r"\{\{\s*(?:ushr|U\.S\.\s+House\s+of\s+Representatives\s+abbreviation)\s*\|\s*([^|}]+)\|\s*([^|}]+)", re.I)


def parse_dist_key(cell, cur_st):
    m = DIST_TMPL.search(cell)
    if m:
        st_raw = m.group(1).strip()
        d_raw = m.group(2).strip().upper()
        st = st_raw.upper() if st_raw.upper() in VALID_PO else ST_UPPER.get(st_raw.upper())
        if not st:
            return None
        if d_raw in ("AL", "AT-LARGE", "AT LARGE", "0", "00", "AT–LARGE"):
            return (st, 0)
        dm = re.match(r"^(\d+)", d_raw)
        if dm:
            return (st, int(dm.group(1)))
    m = re.search(r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)'s\s+(?:(\d+)(?:st|nd|rd|th)|at[-–]large)\s+congressional district", cell, re.I)
    if m:
        st = ST_UPPER.get(m.group(1).strip().upper())
        if st:
            return (st, int(m.group(2)) if m.group(2) else 0)
    if cur_st:
        plain = clean_wiki(cell).strip()
        if re.search(r"\bat[-– ]large\b", plain, re.I):
            return (cur_st, 0)
        dm = re.search(r"\b(\d+)(?:st|nd|rd|th)?\b", plain)
        if dm and int(dm.group(1)) <= 60:
            return (cur_st, int(dm.group(1)))
    return None


def parse_candidates(cell, year):
    raw = re.sub(r"<ref[^>]*>.*?</ref>", "", cell, flags=re.S | re.I)
    raw = re.sub(r"<ref[^/>]*/\s*>", "", raw, flags=re.I)
    raw = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    raw = re.sub(r"\{\{\s*(?:plainlist|ubl|unbulleted list)\s*\|", "\n", raw, flags=re.I)
    lines = []
    for line in re.split(r"\n|<br\s*/?>", raw, flags=re.I):
        line = line.strip()
        if not line or line in ("}}", "|", "nowrap |"):
            continue
        line = re.sub(r"^(?:nowrap\s*\|\s*|style=[^|]*\|\s*)", "", line, flags=re.I).strip()
        if not line:
            continue
        if line.startswith("*"):
            lines.append(line.lstrip("*").strip())
        elif "{{aye" in line.lower() or "{{party stripe" in line.lower() or re.search(r"\d+\.\d+%", line) or "'''" in line:
            lines.append(line)

    cands = []
    for ln in lines:
        if re.fullmatch(r"[\s\W]*(?:uncontested|unopposed|others?|scattering|write-ins?|none|vacant)[\s\W]*", clean_wiki(ln), re.I):
            continue
        has_aye = bool(re.search(r"\{\{\s*(?:aye|check mark|tick|y)\b|✔|✓", ln, re.I))
        has_bold = "'''" in ln
        p_stripe = re.search(r"\{\{\s*party stripe\s*\|\s*([^|}]+)", ln, re.I)
        s = re.sub(r"\{\{\s*(?:party stripe|aye|check mark|tick|y|sortname)\s*(?:\|[^{}]*)?\}\}", " ", ln, flags=re.I)
        s = re.sub(r"\{\{[^{}]*\}\}", " ", s)
        s = clean_wiki(s).strip()
        pm = re.search(r"(\d+(?:\.\d+)?)\s*%", s)
        pct = float(pm.group(1)) if pm else None
        s_nopct = s[:pm.start()].strip() if pm else s
        par_m = re.search(r"\(([^()]+)\)\s*$", s_nopct)
        if par_m:
            par = par_m.group(1).strip()
            name = s_nopct[:par_m.start()].strip(" ,:-–—•|")
        else:
            par = p_stripe.group(1).strip() if p_stripe else None
            name = s_nopct.strip(" ,:-–—•|")
        name = re.sub(r"\s+", " ", name)
        if not name or len(name) < 2 or name.startswith(("|", "{", "}")) or re.match(r"^(?:others?|scattering|write-ins?|uncontested|unopposed|various|unknown|no candidate|none|blank|void|total|vacant)", name, re.I):
            continue
        cands.append([name, map_party(par or "", year), pct, has_aye, has_bold])

    if not cands:
        return None
    # Determine winners: prefer {{Aye}} markers if any exist, otherwise bold '''...''', otherwise top candidate
    if any(c[3] for c in cands):
        wins = [c[3] for c in cands]
    elif any(c[4] for c in cands):
        wins = [c[4] for c in cands]
    else:
        wins = [i == 0 for i in range(len(cands))]

    out = []
    for c, w in zip(cands, wins):
        out.append([c[0], c[1], c[2], w])

    if len(out) == 1 and out[0][2] is None:
        out[0][2] = 100.0
    elif all(c[2] is None for c in out):
        n_w = sum(1 for c in out if c[3]) or 1
        for c in out:
            c[2] = round(100.0 / n_w, 1) if (c[3] and n_w == len(out)) else (round(60.0 / n_w, 1) if c[3] else round(40.0 / max(1, len(out) - n_w), 1))
    else:
        for c in out:
            if c[2] is None:
                c[2] = 0.0
    return out


def parse_wiki_year(y):
    txt = (WDIR / f"house_{y}.wiki").read_text(encoding="utf-8")
    heads = [(m.start(), len(m.group(1)), m.group(2).strip()) for m in re.finditer(r"^(={2,3})\s*([^=\n]+?)\s*\1\s*$", txt, re.M)]
    dists = {}  # (st, dk) -> list of parsed candidate lists
    for idx, (pos, lv, hname) in enumerate(heads):
        hclean = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", hname).strip()
        st = ST_UPPER.get(hclean.upper())
        if not st:
            continue
        end = next((p for p, l, _ in heads[idx + 1:] if l <= lv), len(txt))
        sec = txt[pos:end]
        sp_cut = re.search(r"^===\s*Special\b", sec, re.M | re.I)
        if sp_cut:
            sec = sec[:sp_cut.start()]
        for tbl_m in re.finditer(r"(?:\{\{\s*USCongressElectionTableHead[^\n]*|\{\|[^\n]*wikitable[^\n]*)(.*?)(?=\n\|\}|\Z)", sec, re.S | re.I):
            tchunk = tbl_m.group(1)
            if not re.search(r"ushr|U\.S\.\s+House|congressional district|at[-–]large|Candidates|Incumbent", tchunk[:1500], re.I):
                continue
            rows = re.split(r"\n\|-[^\n]*\n", tchunk)
            for row in rows:
                if not re.search(r"ushr|U\.S\.\s+House|congressional district|at[-–]large", row[:350], re.I):
                    continue
                cells, cur, depth = [], [], 0
                for ln in row.splitlines():
                    s_ln = ln.strip()
                    if depth == 0 and (s_ln.startswith("|") or s_ln.startswith("!")) and not s_ln.startswith("||"):
                        if cur:
                            cells.append("\n".join(cur))
                        cur = [s_ln[1:].strip()]
                    else:
                        cur.append(ln)
                    depth += ln.count("{{") - ln.count("}}")
                    if depth < 0:
                        depth = 0
                if cur:
                    cells.append("\n".join(cur))
                if len(cells) < 2:
                    continue
                dk = parse_dist_key(cells[0], st)
                if not dk:
                    continue
                cands = parse_candidates(cells[-1], y)
                if not cands:
                    continue
                dists.setdefault(dk, []).append(cands)
    return dists


def surname(n):
    s = unicodedata.normalize("NFKD", n or "").encode("ascii", "ignore").decode()
    w = [x for x in re.sub(r"[^A-Za-z ]", " ", s).upper().split() if x not in ("JR", "SR", "II", "III", "IV")]
    return w[-1] if w else ""


print("\n=== 3. Building house1788.json .. house1974.json ===", flush=True)
tot_tamas, tot_wiki, tot_meae, tot_vv, tot_seats_all = 0, 0, 0, 0, 0
for y in range(1788, 1976, 2):
    cnum = (y - 1788) // 2 + 1
    cdname = CONG_TO_CD[cnum]
    valid_keys = SHAPES[cdname]
    atl_states = {k.split("-")[0] for k in valid_keys if k.endswith("-0")}
    wiki_d = parse_wiki_year(y)
    vv_d = VV[cnum]
    meae_d = MEAE[cnum] if cnum <= 19 else {}
    tamas_d = TAMAS.get(y, {})

    d_out = {}

    # Normalize (st, 1) -> (st, 0) when state is pure at-large on the map
    def norm_pair(st, dk):
        if st in atl_states and dk == 1 and f"{st}-1" not in valid_keys:
            return (st, 0)
        return (st, dk)

    norm_tamas = collections.defaultdict(list)
    for (st, dk), rows in tamas_d.items():
        norm_tamas[norm_pair(st, dk)].extend(rows)

    norm_wiki = collections.defaultdict(list)
    for (st, dk), rlist in wiki_d.items():
        norm_wiki[norm_pair(st, dk)].extend(rlist)

    norm_vv = collections.defaultdict(list)
    for (st, dk), mlist in vv_d.items():
        norm_vv[norm_pair(st, dk)].extend(mlist)

    norm_meae = collections.defaultdict(list)
    for (st, dk), clist in meae_d.items():
        norm_meae[norm_pair(st, dk)].extend(clist)

    target_pairs = set()
    for vk in valid_keys:
        s, n_s = vk.split("-")
        target_pairs.add((s, int(n_s)))
    # Add at-large overlay seats (e.g., CT-0, IL-0, OH-0, TX-0) when a state has both numbered + at-large seats
    for src_map in (norm_tamas, norm_wiki):
        for (s, dk) in src_map:
            if dk == 0 and any(k.startswith(s + "-") for k in valid_keys):
                target_pairs.add((s, 0))

    yr_tamas, yr_wiki, yr_meae, yr_vv = 0, 0, 0, 0
    for st, dk in sorted(target_pairs):
        k = f"{st}-{dk}"
        t_rows = norm_tamas.get((st, dk), [])
        w_rows = norm_wiki.get((st, dk), [])
        m_cands = norm_meae.get((st, dk), [])
        v_mems = norm_vv.get((st, dk), [])

        if t_rows:
            # Merge any rare duplicate candidate rows (fusion) within same district
            n_seats = max(r[0] for r in t_rows)
            merged_t = []
            seen_t = {}
            for _, nm, pc, vt in t_rows:
                nk = re.sub(r"[^a-z]", "", nm.lower())
                if nk in seen_t:
                    merged_t[seen_t[nk]][2] += vt
                else:
                    seen_t[nk] = len(merged_t)
                    merged_t.append([nm, pc, vt])
            merged_t.sort(key=lambda x: -x[2])
            # Unopposed races with unprinted counts are coded as vote <= 1 in Tamas (e.g. 1920 GA)
            if len(merged_t) == 1 and merged_t[0][2] <= 1:
                rec = {"c": [[merged_t[0][0], merged_t[0][1], 100.0]], "o": 0, "w": 1}
                if n_seats > 1:
                    rec["n"] = n_seats
                d_out[k] = rec
            else:
                # Filter out 0-vote noise rows if real vote rows exist
                real_t = [x for x in merged_t if x[2] > 0] or merged_t
                keep_n = max(n_seats + 3, 5)
                keep = real_t[:keep_n]
                oth = sum(x[2] for x in real_t[keep_n:])
                rec = {"c": keep, "o": oth}
                if n_seats > 1:
                    rec["n"] = min(n_seats, len(keep))
                d_out[k] = rec
            yr_tamas += 1
        elif w_rows:
            merged = []
            seen_nm = {}
            for row in w_rows:
                for nm, pc, pct, is_w in row:
                    nk = re.sub(r"[^a-z]", "", nm.lower())
                    if nk in seen_nm:
                        idx_e = seen_nm[nk]
                        if is_w:
                            merged[idx_e][3] = True
                        if pct > merged[idx_e][2]:
                            merged[idx_e][2] = pct
                    else:
                        seen_nm[nk] = len(merged)
                        merged.append([nm, pc, pct, is_w])
            # Sort winners first (by share desc), then losers (by share desc)
            merged.sort(key=lambda x: (0 if x[3] else 1, -x[2]))
            ws = [i for i, x in enumerate(merged) if x[3]] or [0]
            # Try upgrading 1788-1824 single/multi-member districts with exact MEAE vote counts if winner matches!
            used_meae = False
            if m_cands and len(ws) == 1:
                m_sorted = sorted(m_cands, key=lambda x: (0 if x[3] else 1, -x[2]))
                if m_sorted and surname(m_sorted[0][0]) == surname(merged[ws[0]][0]):
                    # Keep top 5 candidates by votes
                    top_m = m_sorted[:5]
                    oth = sum(x[2] for x in m_sorted[5:])
                    # Preserve Wikipedia party if MEAE gave 'I'
                    w_pmap = {surname(x[0]): x[1] for x in merged}
                    c_out = [[x[0], w_pmap.get(surname(x[0]), x[1]) if x[1] == "I" else x[1], x[2]] for x in top_m]
                    d_out[k] = {"c": c_out, "o": oth}
                    used_meae = True
                    yr_meae += 1
            if not used_meae:
                # Keep all winners + up to 4 runners-up
                keep = [merged[i] for i in ws] + [x for i, x in enumerate(merged) if i not in ws][:4]
                c_out = [[x[0], x[1], round(x[2], 2)] for x in keep]
                rec = {"c": c_out, "o": 0, "w": 1}
                if len(ws) > 1:
                    rec["n"] = len(ws)
                d_out[k] = rec
                yr_wiki += 1
        elif m_cands:
            m_sorted = sorted(m_cands, key=lambda x: (0 if x[3] else 1, -x[2]))
            m_wins = [i for i, x in enumerate(m_sorted) if x[3]] or [0]
            keep = [m_sorted[i] for i in m_wins] + [x for i, x in enumerate(m_sorted) if i not in m_wins][:4]
            oth = sum(x[2] for x in m_sorted if x not in keep)
            rec = {"c": [[x[0], x[1], x[2]] for x in keep], "o": oth}
            if len(m_wins) > 1:
                rec["n"] = len(m_wins)
            d_out[k] = rec
            yr_meae += 1
        elif v_mems:
            # Filter Voteview members to original general-election winners (occupancy == 0, last_means == 1) when available
            orig = [m for m in v_mems if m[2] == 0 and m[3] == 1]
            if not orig:
                orig = [m for m in v_mems if m[2] == 0] or v_mems[:1]
            # Deduplicate by name
            uniq = []
            seen_v = set()
            for nm, pc, occ, lm in orig:
                if nm not in seen_v:
                    seen_v.add(nm)
                    uniq.append([nm, pc, round(100.0 / len(orig), 1)])
            rec = {"c": uniq, "o": 0, "w": 2}
            if len(uniq) > 1:
                rec["n"] = len(uniq)
            d_out[k] = rec
            yr_vv += 1

    # Save houseYYYY.json
    out_p = OUT / f"house{y}.json"
    out_p.write_text(json.dumps({"cd": cdname, "d": d_out}, separators=(",", ":")), encoding="utf-8")
    yr_seats = sum(v.get("n", 1) for v in d_out.values())
    tot_tamas += yr_tamas
    tot_wiki += yr_wiki
    tot_meae += yr_meae
    tot_vv += yr_vv
    tot_seats_all += yr_seats
    if y in (1788, 1790, 1800, 1824, 1836, 1840, 1846, 1860, 1876, 1890, 1900, 1912, 1920, 1932, 1948, 1960, 1974):
        print(f"  {y} (Cong {cnum:2d}, {cdname:4s}): dists={len(d_out):3d}/{len(valid_keys):3d} seats={yr_seats:3d} (tamas_exact={yr_tamas}, wiki={yr_wiki}, meae={yr_meae}, vv={yr_vv})", flush=True)

print(f"\nDONE 1788-1974! Total seats={tot_seats_all:,} | dists: tamas_exact={tot_tamas:,}, meae_exact={tot_meae:,}, wiki={tot_wiki:,}, voteview_fill={tot_vv:,}", flush=True)
