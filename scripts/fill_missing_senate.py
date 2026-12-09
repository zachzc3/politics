"""Fill remaining missing U.S. Senate county maps (1914-1990) and fix 7 corrupt/incomplete statewide entries.

Fixes 7 corrupted/duplicate statewide entries in data/cong/senate.json (from Wikipedia national-page redirects
and a duplicate 1957 TX entry), adds 4 exact-vote county races from Algara & Amlani (1916 AR sp, 1916 ME sp,
1918 LA sp, 1990 LA), and parses 38 Wikipedia/Wikimedia Commons SVG county maps (including Solid South
Democratic primaries matching the statewide candidates in senate.json, 1918/1934/1940/1941/1952/1957 specials,
1962/1964/1968 Hawaii, and 1980 Louisiana).

Usage:
  python scripts/fill_missing_senate.py <hunt_dir> <algara_rdata> <site_dir> [--dry-run]
"""
import collections
import difflib
import json
import math
import os
import pathlib
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rdata
import racewiki as W
import racemaps as RM

HUNT = pathlib.Path(sys.argv[1])
ALGARA = pathlib.Path(sys.argv[2])
SITE = pathlib.Path(sys.argv[3])
DRY = "--dry-run" in sys.argv[4:]
SVG_DIR = HUNT / "svgs"
CONG = SITE / "data" / "cong"

geo = json.loads((SITE / "data" / "geo.json").read_text(encoding="utf-8"))
GEO_FIPS = {g["properties"]["i"] for g in geo["objects"]["counties"]["geometries"]}
STATES = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA",
    "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE", "Florida": "FL", "Georgia": "GA",
    "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA",
    "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD",
    "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN", "Mississippi": "MS", "Missouri": "MO",
    "Montana": "MT", "Nebraska": "NE", "Nevada": "NV", "New Hampshire": "NH", "New Jersey": "NJ",
    "New Mexico": "NM", "New York": "NY", "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH",
    "Oklahoma": "OK", "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC",
    "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX", "Utah": "UT", "Vermont": "VT",
    "Virginia": "VA", "Washington": "WA", "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY",
}
SNAME = {v: k for k, v in STATES.items()}
SFIPS = {g["properties"]["i"]: g["properties"]["n"] for g in geo["objects"]["states"]["geometries"]}
PO2F = {STATES[n]: f for f, n in SFIPS.items() if n in STATES}
PO_OF = {f: s for s, f in PO2F.items()}

FIPS_MAP = {
    "46113": "46102", "46133": "46102", "46131": "46071", "46001": "46041",
    "12025": "12086", "32025": "32510", "51123": "51800", "51560": "51005",
    "51129": "51550", "51785": "51550", "51151": "51810", "51515": "51019",
    "51055": "51650", "51189": "51700", "51780": "51083", "13041": "13121", "13203": "13121",
}


def key(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\bsaint\b", "st", s).replace("ste.", "ste").replace("&", " and ")
    s = re.sub(r"\s+(county|parish|borough|census area|city and borough|municipality|municipio)$", "", s.strip())
    return re.sub(r"[^a-z]", "", s)


CTY = collections.defaultdict(dict)
CSET = collections.defaultdict(set)
for g in geo["objects"]["counties"]["geometries"]:
    f, n = g["properties"]["i"], g["properties"]["n"]
    CSET[f[:2]].add(f)
    k = key(n)
    if n.lower().endswith(" city") and not n.lower().endswith("county"):
        CTY[f[:2]][k] = f
        CTY[f[:2]].setdefault(key(n[:-5]) + "@city", f)
    else:
        CTY[f[:2]][k] = f

ALIAS = {
    "46": {"shannon": "46102", "washabaugh": "46071", "armstrong": "46041", "washington": "46102"},
    "12": {"dade": "12086"},
    "13": {"campbell": "13121", "milton": "13121", "dekalb": "13089", "mcduffie": "13189", "mcintosh": "13191"},
    "22": {"lasalle": "22059", "stjohn": "22095", "desoto": "22031"},
    "28": {"desoto": "28033"},
    "15": {"hawaii": "15001", "honolulu": "15003", "kalawao": "15005", "kauai": "15007", "maui": "15009", "oahu": "15003"},
}


def county_centres():
    tr = geo["transform"]
    arcs = []
    for a in geo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in a:
            x += dx
            y += dy
            pts.append((x * tr["scale"][0] + tr["translate"][0], y * tr["scale"][1] + tr["translate"][1]))
        arcs.append(pts)
    out = collections.defaultdict(dict)
    for g in geo["objects"]["counties"]["geometries"]:
        rings = g["arcs"] if g["type"] == "Polygon" else [r for p in g["arcs"] for r in p]
        pts = [p for r in rings for i in r for p in (arcs[i] if i >= 0 else arcs[~i])]
        if not pts:
            continue
        lon = (min(p[0] for p in pts) + max(p[0] for p in pts)) / 2
        lat = (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2
        out[g["properties"]["i"][:2]][g["properties"]["i"]] = (lon, lat)
    for sf, d in out.items():
        k = math.cos(math.radians(sum(v[1] for v in d.values()) / len(d)))
        out[sf] = {f: (v[0] * k, v[1]) for f, v in d.items()}
    return out


CENT = county_centres()


def norm8(c):
    c = c.strip().lower().lstrip("#")
    if len(c) == 8:
        c = c[:6]
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    return c if re.fullmatch(r"[0-9a-f]{6}", c) else None


def legend8(cap):
    cap = W.strip_refs(cap or "")
    out, cur = {}, None
    pat = re.compile(
        r"'''(.*?)'''|\{\{\s*(?:legend0|legend|legend inline|color box)\s*\|\s*(#?[0-9A-Fa-f]{3,8})\s*\|([^{}]*?)\}\}",
        re.I | re.S,
    )
    for m in pat.finditer(cap):
        if m.group(1) is not None:
            nm = W.plain(m.group(1)).strip().rstrip(":").strip()
            if nm and not re.fullmatch(r"[\d\s–\-%<>≥]+", nm):
                cur = nm
            continue
        c = norm8(m.group(2))
        lab = W.plain(m.group(3).split("|")[0])
        if not c:
            continue
        nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", lab)]
        if len(nums) >= 2:
            lo, hi = nums[0], nums[1]
        elif nums and re.search(r"[<≤]|under|less", lab, re.I):
            lo, hi = max(nums[0] - 10, 0), nums[0]
        elif nums:
            lo, hi = nums[0], 100.0 if re.search(r"[>≥+]|over|more", lab, re.I) or nums[0] >= 90 else nums[0]
        else:
            lo = hi = None
        if lo is not None and (lo > 100 or hi > 100):
            lo = hi = None
        who = cur
        rest = re.sub(r"[\d.%–\-<>≥=+]+", " ", lab).strip(" :—-")
        if re.search(r"\btie\b|\bno (vote|data|votes)|\bn/?a\b", lab + " " + (cur or ""), re.I):
            who = None
        elif rest and len(rest) > 2:
            who = rest
        out[c] = (who, lo, hi)
    return out


def surname(n):
    n = unicodedata.normalize("NFKD", n.split("/")[0]).encode("ascii", "ignore").decode()
    n = re.sub(r"\b(Democratic|Republican|Independent|Libertarian|Party)\b", "", n, flags=re.I)
    w = [x for x in re.sub(r"[^A-Za-z ]", " ", n).upper().split() if x not in ("JR", "SR", "II", "III", "IV")]
    return w[-1] if w else ""


def same(a, b):
    sa, sb = surname(a), surname(b)
    return (
        sa == sb
        or difflib.SequenceMatcher(None, sa, sb).ratio() >= 0.78
        or (len(sa) > 3 and sa in key(b).upper())
        or (len(sb) > 3 and sb in key(a).upper())
    )


def map_fips(sf, lab):
    d = CTY.get(sf, {})
    m = re.fullmatch(r"(?i)(?:c|fips|county|cty|id)?[_ -]?(\d{5})", lab.strip())
    if m and m.group(1) in CSET[sf]:
        return m.group(1)
    m = re.fullmatch(r"(?i)(?:c|fips|county|cty)[_ -]?(\d{3})", lab.strip())
    if m and sf + m.group(1) in CSET[sf]:
        return sf + m.group(1)
    if re.fullmatch(r"(?i)(path|g|svg|layer|polygon|rect|use|text|tspan)[_ -]?\d+[-\d]*", lab.strip()):
        return None
    for v in RM.id_variants(lab, SNAME[PO_OF[sf]]):
        k = key(v)
        city = re.search(r"(?i)\bcity$", v)
        if city and key(re.sub(r"(?i)\s+city$", "", v)) + "@city" in d:
            return d[key(re.sub(r"(?i)\s+city$", "", v)) + "@city"]
        if k in d:
            return d[k]
        if k in ALIAS.get(sf, {}):
            return ALIAS[sf][k]
    return None


# ---- 1. Fix 7 broken/duplicate statewide entries in senate.json ----
sen_path = CONG / "senate.json"
sen = json.loads(sen_path.read_text(encoding="utf-8"))

STATEWIDE_FIXES = {
    ("1916", "AR", 1, 0): {
        "c": [["William F. Kirby", "D", 110293], ["Harmon L. Remmel", "R", 48922]],
        "o": 0, "t": 159215, "w": 1,
    },
    ("1916", "ME", 1, 0): {
        "c": [["Bert M. Fernald", "R", 81369], ["Kenneth C. Sills", "D", 68201]],
        "o": 348, "t": 149918, "w": 1,
    },
    ("1918", "LA", 1, 0): {
        "c": [["Edward James Gay Jr.", "D", 44345]],
        "o": 0, "t": 44345, "w": 1,
    },
    ("1918", "NJ", 1, 0): {
        "c": [["David Baird Sr.", "R", 170414], ["Charles O'Connor Hennessy", "D", 154734]],
        "o": 21433, "t": 346581, "w": 1,
    },
    ("1918", "OR", 1, 0): {
        "c": [["Frederick W. Mulkey", "R", 103913], ["Martha Bean", "I", 19014]],
        "o": 0, "t": 122927, "w": 1,
    },
    ("1990", "LA", 0, 0): {
        "c": [["J. Bennett Johnston", "D", 753198], ["David Duke", "R", 607091]],
        "o": 35923, "t": 1396212, "w": 1,
    },
}

sw_fixed = 0
for (yr, st, sp, ro), patch in STATEWIDE_FIXES.items():
    for r in sen["hist"].get(yr, []):
        if r["s"] == st and int(r.get("sp", 0)) == sp and int(r.get("ro", 0)) == ro:
            r.update(patch)
            sw_fixed += 1
            break

# Remove erroneous duplicate 1957 TX sp=0 (only the 1957 TX special election existed)
before_57 = len(sen["hist"].get("1957", []))
sen["hist"]["1957"] = [r for r in sen["hist"].get("1957", []) if not (r["s"] == "TX" and int(r.get("sp", 0)) == 0)]
dup_removed = before_57 - len(sen["hist"].get("1957", []))
print(f"Statewide fixes applied: {sw_fixed}, duplicate 1957 TX sp=0 removed: {dup_removed}")


# Helper to load/save per-year county files
yr_cache = {}


def load_yr(yr):
    if yr not in yr_cache:
        p = CONG / f"sen{yr}.json"
        yr_cache[yr] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"races": []}
    return yr_cache[yr]


def upsert_race(yr, race_obj, replace_if_empty=True):
    d = load_yr(yr)
    for idx, r in enumerate(d["races"]):
        if r["s"] == race_obj["s"] and int(r.get("sp", 0)) == race_obj["sp"] and int(r.get("ro", 0)) == race_obj["ro"]:
            if not r.get("cty") and replace_if_empty:
                d["races"][idx] = race_obj
                return True
            return False
    d["races"].append(race_obj)
    return True


# ---- 2. Fill 4 exact-vote races from Algara & Amlani ----
df = rdata.load(str(ALGARA))
tbl = next(iter(df.values()))
n_alg = len(tbl["election_year"])
alg_by_eid = collections.defaultdict(list)
for i in range(n_alg):
    eid = tbl["election_id"][i]
    if eid in ("1916 AR Class III", "1916 ME Class II", "1918 LA Class III", "1990 LA Class II"):
        alg_by_eid[eid].append(i)

ALG_TARGETS = [
    ("1916", "AR", 1, "1916 AR Class III", [["William F. Kirby", "D"], ["Harmon L. Remmel", "R"]]),
    ("1916", "ME", 1, "1916 ME Class II", [["Bert M. Fernald", "R"], ["Kenneth C. Sills", "D"]]),
    ("1918", "LA", 1, "1918 LA Class III", [["Edward James Gay Jr.", "D"]]),
    ("1990", "LA", 0, "1990 LA Class II", [["J. Bennett Johnston", "D"], ["David Duke", "R"]]),
]

exact_added = 0
for yr, st, sp, eid, cands in ALG_TARGETS:
    idxs = alg_by_eid[eid]
    cty = {}
    for i in idxs:
        f = tbl["fips"][i]
        if f is None:
            continue
        f = str(int(f)).zfill(5)
        f = f if f in GEO_FIPS else FIPS_MAP.get(f)
        if not f:
            continue
        dv = int(round(tbl["democratic_raw_votes"][i] or 0))
        rv = int(round(tbl["republican_raw_votes"][i] or 0))
        tv = int(round(tbl["raw_county_vote_totals"][i] or (dv + rv)))
        vals = []
        for _, party in cands:
            vals.append(dv if party == "D" else rv)
        oth = max(0, tv - sum(vals))
        vals.append(oth)
        if f in cty:
            cty[f] = [a + b for a, b in zip(cty[f], vals)]
        else:
            cty[f] = vals
    race_obj = {"s": st, "sp": sp, "ro": 0, "c": cands, "cty": cty, "a": 1}
    if upsert_race(yr, race_obj):
        exact_added += 1
        print(f"  [ALGARA EXACT] {yr} {st} sp={sp}: {len(cty)} counties")
print(f"Exact county races added from Algara: {exact_added}")


# ---- 3. Fill 38 Wikipedia/Wikimedia Commons SVG county maps ----
SVG_RACES = [
    ("1914", "FL", 0, "1914 United States Senate election in Florida.wiki", r"==\s*Florida\s*==", "1914 United States Senate election in Florida results map by county.svg"),
    ("1918", "MS", 0, "1918 United States Senate election in Mississippi.wiki", None, "1918 United States Senate Democratic primary in Mississippi results map by county.svg"),
    ("1918", "NH", 1, "1918 United States Senate special election in New Hampshire.wiki", None, "1918 United States Senate special election in New Hampshire results map by county.svg"),
    ("1918", "NJ", 1, "1918 United States Senate special election in New Jersey.wiki", r"===\s*New Jersey \(special\)\s*===", "1918 United States Senate special election in New Jersey results map by county.svg"),
    ("1918", "OR", 1, "1918 United States Senate special election in Oregon.wiki", r"===\s*Oregon \(special\)\s*===", "1918 United States Senate special election in Oregon results map by county.svg"),
    ("1920", "SC", 0, "1920 United States Senate election in South Carolina.wiki", None, "1920 United States Senate Democratic primary runoff in South Carolina results map by county.svg"),
    ("1924", "SC", 0, "1924 United States Senate election in South Carolina.wiki", None, "1924 United States Senate Democratic primary runoff in South Carolina results map by county.svg"),
    ("1930", "LA", 0, "1930 United States Senate election in Louisiana.wiki", None, "1930 United States Senate Democratic primary election in Louisiana results map by parish.svg"),
    ("1930", "SC", 0, "1930 United States Senate election in South Carolina.wiki", None, "1930 United States Senate Primary election in South Carolina results map by county.svg"),
    ("1932", "SC", 0, "1932 United States Senate election in South Carolina.wiki", None, "1932 United States Senate Primary election in South Carolina results map by county.svg"),
    ("1934", "FL", 0, "1934 United States Senate election in Florida.wiki", None, "1936_US_Senate_Democratic_Primary_in_Florida.svg"),
    ("1934", "MS", 0, "1934 United States Senate election in Mississippi.wiki", None, "1934 MS US Senate D Primary runoff.svg"),
    ("1934", "TX", 0, "1934 United States Senate election in Texas.wiki", None, "Texas U.S. Senate Democratic primary, 1934.svg"),
    ("1934", "VT", 1, "1934 United States Senate special election in Vermont.wiki", None, "1934 United States Senate special election in Vermont results map by county.svg"),
    ("1936", "GA", 0, "1936 United States Senate election in Georgia.wiki", None, "1936 United States Senate election in Georgia results map by county.svg"),
    ("1936", "LA", 1, "1936 United States Senate special election in Louisiana.wiki", None, "1936 United States Senate special election in Louisiana results map by parish.svg"),
    ("1936", "MS", 0, "1936 United States Senate election in Mississippi.wiki", None, "1936 United States Senate Democratic primary in Mississippi results map by county.svg"),
    ("1938", "AL", 1, "1938 United States Senate special election in Alabama.wiki", None, "1938 United States Senate Primary special election in Alabama results map by county.svg"),
    ("1938", "GA", 0, "1938 United States Senate election in Georgia.wiki", None, "1938 United States Senate primary election in Georgia results map by county.svg"),
    ("1938", "SC", 0, "1938 United States Senate election in South Carolina.wiki", None, "1938 United States Senate Primary election in South Carolina results map by county.svg"),
    ("1940", "MS", 0, "1940 United States Senate election in Mississippi.wiki", None, "1940 United States Senate Primary election in Mississippi results map by county.svg"),
    ("1940", "VT", 1, "1940 United States Senate special election in Vermont.wiki", None, "1940 United States Senate special election in Vermont results map by county.svg"),
    ("1941", "SC", 1, "1941 United States Senate special election in South Carolina.wiki", None, "1941 United States Senate Primary election in South Carolina results map by county.svg"),
    ("1941", "TX", 1, "1941 United States Senate special election in Texas.wiki", None, "1941 United States Senate special election in Texas results map by county.svg"),
    ("1942", "MS", 0, "1942 United States Senate election in Mississippi.wiki", None, "1942 United States Senate Primary election in Mississippi results map by county.svg"),
    ("1942", "SC", 0, "1942 United States Senate election in South Carolina.wiki", None, "1942 United States Senate Primary election in South Carolina results map by county.svg"),
    ("1942", "TX", 0, "1942 United States Senate election in Texas.wiki", None, "Texas U.S. Senate Democratic primary runoff, 1942.svg"),
    ("1944", "SC", 0, "1944 United States Senate election in South Carolina.wiki", None, "1944 United States Senate Primary election in South Carolina results map by county.svg"),
    ("1946", "AL", 1, "1946 United States Senate special election in Alabama.wiki", None, "1946 United States Senate special election primary in Alabama results map by county.svg"),
    ("1946", "MS", 0, "1946 United States Senate election in Mississippi.wiki", None, "1946 United States Senate Primary election in Mississippi results map by county.svg"),
    ("1952", "CT", 1, "1952 United States Senate special election in Connecticut.wiki", None, "1952 United States Senate special election in Connecticut results map by county.svg"),
    ("1954", "LA", 0, "1954 United States Senate election in Louisiana.wiki", None, "1954 United States Senate Democratic primary election in Louisiana results map by parish.svg"),
    ("1954", "MS", 0, "1954 United States Senate election in Mississippi.wiki", None, "1954 United States Senate Primary election in Mississippi results map by county.svg"),
    ("1957", "TX", 1, "1957 United States Senate special election in Texas.wiki", None, "1957 United States Senate special election in Texas results map by county.svg"),
    ("1962", "HI", 0, "1962 United States Senate election in Hawaii.wiki", None, "1962 United States Senate election in Hawaii results map by county.svg"),
    ("1964", "HI", 0, "1964 United States Senate election in Hawaii.wiki", None, "1964 United States Senate election in Hawaii results map by county.svg"),
    ("1968", "HI", 0, "1968 United States Senate election in Hawaii.wiki", None, "1968 United States Senate election in Hawaii results map by county.svg"),
    ("1980", "LA", 0, "1980 United States Senate election in Louisiana.wiki", None, "1980 United States Senate election in Louisiana results map by parish.svg"),
]

# Explicit legends where SVG uses a non-caption shade or Commons-only primary palette
CUSTOM_LEG = {
    ("1936", "LA", 1): {"002b84": ("Long", 90.0, 100.0), "0d0596": ("Long", 90.0, 100.0)},
    ("1938", "AL", 1): {
        "a5b0ff": ("Hill", 40.0, 50.0),
        "7996e2": ("Hill", 50.0, 60.0),
        "6674de": ("Hill", 60.0, 70.0),
        "584cde": ("Hill", 70.0, 80.0),
        "3933e5": ("Hill", 80.0, 90.0),
        "0d0596": ("Hill", 90.0, 100.0),
        "51c2c2": ("Heflin", 50.0, 60.0),
        "2aacac": ("Heflin", 60.0, 70.0),
    },
}

# Hawaii main-island SVG path IDs in Wikimedia's Hawaii county base template
HI_PATH_TO_FIPS = {
    "path1945": "15001",  # Hawaii County (Big Island)
    "path2343": "15003",  # Honolulu County (Oahu)
    "path2271": "15007",  # Kauai County
    "path2119": "15009",  # Maui County
}

# Connecticut legacy counties -> 9 modern planning regions in geo.json
CT_COUNTY_TO_REGIONS = {
    "hartford": ["09110"],
    "litchfield": ["09160"],
    "fairfield": ["09120", "09190"],
    "middlesex": ["09130"],
    "newhaven": ["09140", "09170"],
    "windham": ["09150"],
    "newlondon": ["09180"],
}

svg_added = 0
for yr, st, sp, wfn, hpat, svgname in SVG_RACES:
    sw = next((r for r in sen["hist"][yr] if r["s"] == st and int(r.get("sp", 0)) == sp and int(r.get("ro", 0)) == 0), None)
    assert sw is not None, f"Missing statewide race {yr} {st} sp={sp}"
    cands = sw["c"]
    leg = dict(CUSTOM_LEG.get((yr, st, sp), {}))
    if not leg:
        wp = HUNT / wfn
        tx = wp.read_text(encoding="utf-8", errors="ignore")
        if hpat:
            m = re.search(hpat, tx, re.I)
            if m:
                tx = tx[m.start():m.start() + 3500]
        tx = W.strip_refs(tx)
        cap = ""
        for m in re.finditer(r"\{\{\s*Infobox election", tx, re.I):
            f = W.infobox(tx[m.start():]) or {}
            if f.get("map_caption"):
                cap = f["map_caption"]
                break
        leg = legend8(cap)
    assert leg, f"Empty legend for {yr} {st} sp={sp}"

    sfn = SVG_DIR / re.sub(r'[\\/:*?"<>|]', "_", svgname)
    if not sfn.exists():
        alt = [p for p in SVG_DIR.iterdir() if p.name.lower().replace("_", " ") == svgname.lower().replace("_", " ")]
        sfn = alt[0]
    fills = RM.svg_fills(sfn.read_bytes())
    sf = PO2F[st]
    votes = collections.defaultdict(collections.Counter)

    if st == "HI":
        for labs, c, _ in fills:
            f = HI_PATH_TO_FIPS.get(labs[0] if labs else "")
            if not f:
                continue
            e = RM.resolve(c, leg)
            if e:
                votes[f][e] += 1
        # Kalawao (15005) shares Maui island peninsula in these historical maps
        if "15009" in votes:
            votes["15005"] = votes["15009"]
    elif st == "CT":
        for labs, c, _ in fills:
            e = RM.resolve(c, leg)
            if not e:
                continue
            for lab in labs:
                k = key(lab)
                if k in CT_COUNTY_TO_REGIONS:
                    for reg in CT_COUNTY_TO_REGIONS[k]:
                        votes[reg][e] += 1
                    break
    else:
        loose = []
        for labs, c, at in fills:
            e = RM.resolve(c, leg)
            if not e:
                continue
            for lab in labs:
                f = map_fips(sf, lab)
                if f:
                    votes[f][e] += 1
                    break
            else:
                if at:
                    loose.append((at, e))
        if len(votes) < 0.6 * len(CSET[sf]) and len(loose) >= 0.6 * len(CSET[sf]):
            votes.clear()
            for i, f in RM.match_by_place([p for p, _ in loose], CENT[sf]).items():
                votes[f][loose[i][1]] += 1

    cty = {}
    for f, cnt in votes.items():
        nm, lo, hi = cnt.most_common(1)[0][0]
        if nm is None:
            continue
        i = next((i for i, x in enumerate(cands) if same(nm, x[0])), None)
        if i is None:
            continue
        cty[f] = [i, lo, hi]

    n_exp = len(CSET[sf])
    assert len(cty) >= max(4, int(0.6 * n_exp)), f"Low match {yr} {st} sp={sp}: {len(cty)}/{n_exp}"
    race_obj = {
        "s": st, "sp": sp, "ro": 0,
        "c": [[x[0], x[1]] for x in cands],
        "cty": cty, "m": 1, "w": 1,
    }
    if upsert_race(yr, race_obj):
        svg_added += 1
        print(f"  [WIKI SVG] {yr} {st} sp={sp}: {len(cty)}/{n_exp} counties")

print(f"Wikipedia SVG county maps added: {svg_added}")

# Also drop any bogus sp=0 from sen1957.json if present
if "1957" in yr_cache:
    yr_cache["1957"]["races"] = [r for r in yr_cache["1957"]["races"] if not (r["s"] == "TX" and int(r.get("sp", 0)) == 0)]

# Update sen["cy"] with all years that have senYYYY.json files with >= 1 county race
cy_set = set(sen.get("cy", []))
for yr, d in yr_cache.items():
    if any(r.get("cty") for r in d["races"]):
        cy_set.add(int(yr))
sen["cy"] = sorted(cy_set)

if not DRY:
    sen_path.write_text(json.dumps(sen, separators=(",", ":")), encoding="utf-8")
    for yr, d in sorted(yr_cache.items()):
        (CONG / f"sen{yr}.json").write_text(json.dumps(d, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote senate.json + {len(yr_cache)} year files.")
else:
    print("DRY RUN — no files written.")
