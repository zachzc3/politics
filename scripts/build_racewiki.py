"""Senate and governor results from Wikipedia's state election pages: statewide totals and county tables.

Usage: python -I scripts/build_racewiki.py <dl_racewiki> <site> [national_cousub2020.txt|-] [<dl_racemaps>|-] [<Senate maps folder>]
  <dl_racewiki>/links.json   {page title: [kind "s"|"g", year]} from the national "<year> United States Senate elections"
                             and "<year> United States gubernatorial elections" pages
  <dl_racewiki>/p/<title>.wiki   raw wikitext of each page (CC BY-SA 4.0)
Run after build_congress.py. It
  - adds Senate races before 1976 (and any MEDSL lacks) to data/cong/senate.json, marked "w": 1
  - adds county results to data/cong/sen<year>.json for every race MEDSL has no county file for, marked "w": 1
  - where a race has no county table but its infobox has a county results map (<dl_racemaps>/<file>.svg),
    reads who carried each county and the band of his share from the map's colors: "cty": {fips: [i, lo, hi]}, "m": 1
  - for Senate races still without counties, reads the site owner's national county maps (one SVG per year, made
    with an interactive map tool): party and vote-share band per county, placed by position; "u": 1
  - writes data/cong/gov.json (statewide, every year) and data/cong/gov<year>.json (counties)
"""
import json, os, re, sys, glob, collections, unicodedata, difflib, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import racewiki as W
import racemaps as RM

SRC, SITE = sys.argv[1], sys.argv[2]
COUSUB = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "-" else None   # Census national_cousub2020.txt: New England towns -> counties
MAPS = sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] != "-" else None     # county results maps (SVG from Wikimedia Commons), named as on Commons
USER = sys.argv[5] if len(sys.argv) > 5 else None     # the site owner's national Senate county maps: <year>[ Special[ I|II]].svg, Off-Year/<year>.svg
OUT = os.path.join(SITE, "data", "cong")
STATES = {"Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA", "Colorado": "CO", "Connecticut": "CT",
          "Delaware": "DE", "Florida": "FL", "Georgia": "GA", "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA",
          "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA", "Michigan": "MI",
          "Minnesota": "MN", "Mississippi": "MS", "Missouri": "MO", "Montana": "MT", "Nebraska": "NE", "Nevada": "NV", "New Hampshire": "NH",
          "New Jersey": "NJ", "New Mexico": "NM", "New York": "NY", "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK",
          "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD", "Tennessee": "TN",
          "Texas": "TX", "Utah": "UT", "Vermont": "VT", "Virginia": "VA", "Washington": "WA", "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY"}
geo = json.load(open(os.path.join(SITE, "data", "geo.json"), encoding="utf-8"))
SFIPS = {g["properties"]["i"]: g["properties"]["n"] for g in geo["objects"]["states"]["geometries"]}
PO2F = {STATES[n]: f for f, n in SFIPS.items() if n in STATES}


def key(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\bsaint\b", "st", s).replace("ste.", "ste").replace("&", " and ")
    s = re.sub(r"\s+(county|parish|borough|census area|city and borough|municipality|municipio)$", "", s.strip())
    return re.sub(r"[^a-z]", "", s)


CTY = collections.defaultdict(dict)   # state fips -> key -> county fips
for g in geo["objects"]["counties"]["geometries"]:
    f, n = g["properties"]["i"], g["properties"]["n"]
    k = key(n)
    if n.lower().endswith(" city") and not n.lower().endswith("county"):
        CTY[f[:2]][k] = f            # "richmondcity"
        CTY[f[:2]].setdefault(key(n[:-5]) + "@city", f)
    else:
        CTY[f[:2]][k] = f
ALIAS = {"46": {"shannon": "46102"}, "29": {"kansascity": "29095"}, "12": {"dade": "12086"}, "51": {"bedford": "51019",
        # Virginia units merged into today's: Nansemond -> Suffolk, Princess Anne -> Virginia Beach, Warwick -> Newport News,
        # Norfolk County and South Norfolk -> Chesapeake, Elizabeth City County -> Hampton, Clifton Forge -> Alleghany,
        # South Boston -> Halifax
        "nansemond": "51800", "princessanne": "51810", "warwick": "51700", "warwickcity": "51700", "norfolk": "51550",
        "southnorfolk": "51550", "southnorfolkcity": "51550", "elizabethcity": "51650", "cliftonforge": "51005",
        "cliftonforgecity": "51005", "southboston": "51083", "southbostoncity": "51083", "nansemondcity": "51800"}}


TOWN = collections.defaultdict(dict)   # New England tables list towns; add them up into counties (not CT: its counties are gone)
if COUSUB:
    for line in open(COUSUB, encoding="utf-8", errors="replace").read().splitlines()[1:]:
        x = line.split("|")
        if x[1] in ("23", "25", "33", "44", "50"):
            nm = re.sub(r"\s+(town|city|plantation|township|gore|grant|location|purchase|unorganized territory)$", "", x[6], flags=re.I)
            TOWN[x[1]].setdefault(key(nm), x[1] + x[2])


def fips_of(sf, label, link):
    d = CTY.get(sf, {})
    name = link.split(",")[0].strip() if link and "," in link else label
    name = re.sub(r"\s*\(.*\)$", "", name)
    lk = key(name)
    is_city = bool(re.search(r"\bcity\b", label + " " + link, re.I)) or (link and not re.search(r"county|parish|borough|census|municipality", link, re.I) and "," in link)
    if is_city and key(re.sub(r"\s+city$", "", name, flags=re.I)) + "@city" in d:
        return d[key(re.sub(r"\s+city$", "", name, flags=re.I)) + "@city"]
    for k in (lk, key(label), key(re.sub(r"\s+city$", "", label, flags=re.I))):
        if k in d:
            return d[k]
        if k in ALIAS.get(sf, {}):
            return ALIAS[sf][k]
    for k in (lk, key(label)):
        if k in TOWN.get(sf, {}):
            return TOWN[sf][k]
    return None


def title_info(t):
    m = re.match(r"(\d{4}) United States Senate (special )?elections? in (.+)$", t)
    if m:
        return "s", int(m.group(1)), 1 if m.group(2) else 0, STATES.get(m.group(3).strip())
    m = re.match(r"(\d{4}) (.+?) gubernatorial (special )?(?:recall )?election$", t)
    if m:
        return "g", int(m.group(1)), 1 if m.group(3) else 0, STATES.get(m.group(2).strip())
    return None, None, None, None


links = json.load(open(os.path.join(SRC, "links.json"), encoding="utf-8"))
statew = collections.defaultdict(list)    # (kind, year) -> races
county = collections.defaultdict(list)    # (kind, year) -> races with cty
stats = collections.Counter()
unmatched = collections.Counter()
def process(kind, y, sp_t, st, text, t):
    rr = W.race_results(text, t)
    seen = set()
    multi = "elections in" in t     # one page for two races (regular and special)
    for r in rr:
        sp = 1 if sp_t else r["sp"]
        k = (sp, r["ro"])
        if k in seen or (multi and r["src"] == "infobox"):
            continue
        seen.add(k)
        c = [[n, p, v] for n, p, v in r["c"] if n]
        if not c:
            continue
        statew[(kind, y)].append({"s": st, "sp": sp, "ro": r["ro"], "c": c[:4], "o": r["o"] + sum(x[2] for x in c[4:]), "t": r["t"], "w": 1})
    stats[kind + " statewide"] += bool(seen)
    sf = PO2F.get(st)
    for ct in W.county_tables(text):
        sp = 1 if sp_t else ct["sp"]
        cty = {}
        for lab, link, vals in ct["rows"]:
            f = fips_of(sf, lab, link)
            if f:
                if f in cty:
                    cty[f] = [a + b for a, b in zip(cty[f], vals)]
                else:
                    cty[f] = vals
            else:
                unmatched[(st, lab)] += 1
        if len(cty) >= 2:
            county[(kind, y)].append({"s": st, "sp": sp, "ro": ct["ro"], "c": [[re.split(r"\s*/\s*", n)[0], p] for n, p in ct["c"]], "cty": cty, "w": 1})
            stats[kind + " county tables"] += 1


done = set()
for t in sorted(links):
    kind, y, sp_t, st = title_info(t)
    if not st:
        continue
    fn = os.path.join(SRC, "p", re.sub(r'[\\/:*?"<>|]', "_", t) + ".wiki")
    if not os.path.exists(fn):
        continue
    stats[kind + " pages"] += 1
    process(kind, y, sp_t, st, open(fn, encoding="utf-8").read(), t)
    done.add((kind, y, st, sp_t))

# years whose national page holds each state's results in its own section, with no state page
for fn in sorted(glob.glob(os.path.join(SRC, "nat", "*.wiki"))):
    m = re.match(r"(\d{4}) United States (Senate|gubernatorial) elections\.wiki$", os.path.basename(fn))
    if not m:
        continue
    y, kind = int(m.group(1)), "s" if m.group(2) == "Senate" else "g"
    text = open(fn, encoding="utf-8").read()
    heads = [(h.start(), len(h.group(1)), h.group(2).strip()) for h in re.finditer(r"^(={2,4})\s*([^=].*?)\s*\1\s*$", text, re.M)]
    for i, (pos, lv, name) in enumerate(heads):
        nm = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", name)
        mm = re.match(r"^(.+?)(?:\s*\((special|regular|class \d)[^)]*\))?$", nm, re.I)
        st = STATES.get(mm.group(1).strip()) if mm else None
        if not st:
            continue
        sp = 1 if (mm.group(2) or "").lower() == "special" else 0
        if (kind, y, st, sp) in done or (kind, y, st, 0) in done and sp == 0:
            continue
        end = next((p for p, l, _ in heads[i + 1:] if l <= lv), len(text))
        sect = text[pos:end]
        if "Infobox election" not in sect and "Election box" not in sect:
            continue
        stats[kind + " national sections"] += 1
        process(kind, y, sp, st, sect, "")
        done.add((kind, y, st, sp))
print(dict(stats))
print("unmatched county labels:", len(unmatched), unmatched.most_common(40))


def surname(n):
    n = unicodedata.normalize("NFKD", n.split("/")[0]).encode("ascii", "ignore").decode()
    n = re.sub(r"\b(Democratic|Republican|Independent|Libertarian|Party)\b", "", n, flags=re.I)
    w = [x for x in re.sub(r"[^A-Za-z ]", " ", n).upper().split() if x not in ("JR", "SR", "II", "III", "IV")]
    return w[-1] if w else ""


def same(a, b):
    sa, sb = surname(a), surname(b)
    return sa == sb or difflib.SequenceMatcher(None, sa, sb).ratio() >= 0.8 or (len(sa) > 3 and sa in key(b).upper()) or (len(sb) > 3 and sb in key(a).upper())


bad = []


def valid(r, state_races):
    """County table agrees with the statewide result: same leader, and the leader's county votes add up to 85-105% of his statewide votes."""
    sw = next((x for x in state_races if x["s"] == r["s"] and x["sp"] == r["sp"] and x["ro"] == r["ro"]), None)
    if not sw:
        return True
    for c in r["c"]:          # names and parties as in the statewide result (a table's header may give only surnames)
        m = next((x for x in sw["c"] if same(c[0], x[0])), None)
        if m:
            c[0], c[1] = m[0], m[1]
    tot = [sum(v[i] for v in r["cty"].values()) for i in range(len(r["c"]))]
    if not tot or not max(tot):
        return False
    lead = r["c"][max(range(len(tot)), key=lambda i: tot[i])][0]
    win = max(sw["c"], key=lambda c: c[2])
    if not same(lead, win[0]):
        bad.append((r["s"], r["sp"], r["ro"], "leader", lead, win[0])); return False
    ratio = max(tot) / win[2] if win[2] else 1
    if not 0.85 <= ratio <= 1.05:
        bad.append((r["s"], r["sp"], r["ro"], "ratio %.2f" % ratio)); return False
    return True


def dedupe(rs):
    out, seen = [], set()
    for r in rs:
        k = (r["s"], r["sp"], r["ro"])
        if k not in seen:
            seen.add(k); out.append(r)
    return out


# ---- county results maps
SNAME = {v: k for k, v in STATES.items()}
CSET = collections.defaultdict(set)
for g in geo["objects"]["counties"]["geometries"]:
    CSET[g["properties"]["i"][:2]].add(g["properties"]["i"])
mapstat = collections.Counter()


def _county_centres():
    """state fips -> {county fips: (x, y)}: bounding-box centre of each county in an equal-ish flat projection"""
    tr = geo["transform"]; arcs = []
    for a in geo["arcs"]:
        x = y = 0; pts = []
        for dx, dy in a:
            x += dx; y += dy
            pts.append((x * tr["scale"][0] + tr["translate"][0], y * tr["scale"][1] + tr["translate"][1]))
        arcs.append(pts)
    out = collections.defaultdict(dict)
    LL.clear()
    for g in geo["objects"]["counties"]["geometries"]:
        rings = g["arcs"] if g["type"] == "Polygon" else [r for p in g["arcs"] for r in p]
        pts = [p for r in rings for i in r for p in (arcs[i] if i >= 0 else arcs[~i])]
        if not pts:
            continue
        lon = (min(p[0] for p in pts) + max(p[0] for p in pts)) / 2; lat = (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2
        out[g["properties"]["i"][:2]][g["properties"]["i"]] = (lon, lat)
        LL[g["properties"]["i"]] = (lon, lat)
    for sf, d in out.items():
        k = math.cos(math.radians(sum(v[1] for v in d.values()) / len(d)))
        out[sf] = {f: (v[0] * k, v[1]) for f, v in d.items()}
    return out


LL = {}
CENT = _county_centres() if MAPS or USER else {}


def page_maps():
    """(kind, year, state, sp, ro, image, caption) for every infobox map on the race pages"""
    for t in sorted(links):
        kind, y, sp_t, st = title_info(t)
        if not st:
            continue
        fn = os.path.join(SRC, "p", re.sub(r'[\\/:*?"<>|]', "_", t) + ".wiki")
        if not os.path.exists(fn):
            continue
        tx = W.strip_refs(open(fn, encoding="utf-8").read())
        for m in re.finditer(r"\{\{\s*Infobox election", tx, re.I):
            f = W.infobox(tx[m.start():]) or {}
            img = re.sub(r"^\[\[(?:File|Image):([^|\]]+).*", r"\1", (f.get("map_image") or "").strip()).strip()
            if not re.search(r"\.svg$", img, re.I):
                continue
            sec = W.section_at(tx, m.start())
            if re.search(r"primar", sec + " " + img, re.I):
                continue
            named = [n for n in STATES if re.search(r"\b%s\b" % n, img.replace("_", " "))]
            if named and SNAME[st] not in named:
                continue           # another state's map (a page that is really the national list)
            sp = (1 if re.search(r"special", img, re.I) else 0) if re.search(r"senate|gubernatorial|governor", img, re.I) else 1 if (sp_t and not re.search(r"elections in", t)) else 0 if re.search(r"elections in", t) or not sp_t else 1
            ro = 1 if re.search(r"runoff|run-off", sec + " " + img, re.I) else 0
            yield kind, y, st, sp, ro, img, f.get("map_caption", "")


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


PO_OF = {f: s for s, f in PO2F.items()}


def near(c, pal):
    if c in pal:
        return c
    r = [int(c[i:i + 2], 16) for i in (0, 2, 4)]
    best = min(pal, key=lambda q: sum(abs(int(q[i * 2:i * 2 + 2], 16) - r[i]) for i in range(3)))
    return best if sum(abs(int(best[i * 2:i * 2 + 2], 16) - r[i]) for i in range(3)) <= 12 else None


def map_race(kind, y, st, sp, ro, img, cap, races):
    fn = os.path.join(MAPS, re.sub(r'[\\/:*?"<>|]', "_", img))
    if not os.path.exists(fn):
        mapstat["no file"] += 1; return None
    sw = next((r for r in races if r["s"] == st and r["sp"] == sp and r["ro"] == ro), None)
    if not sw:
        mapstat["no statewide race"] += 1
        if os.environ.get("RWDEBUG"): print("nosw", kind, y, st, sp, ro, [(r["s"], r["sp"], r["ro"]) for r in races if r["s"] == st])
        return None
    leg = RM.legend(cap)
    who = {}
    for c, (nm, lo, hi) in leg.items():
        if nm is None:
            who[c] = None; continue
        i = next((i for i, x in enumerate(sw["c"]) if same(nm, x[0])), None)
        who[c] = i
    if sum(1 for v in who.values() if v is not None) < 1:
        mapstat["no legend"] += 1
        if os.environ.get("RWDEBUG"): print("noleg", kind, y, st, sp, img, repr(cap[:200]), who)
        return None
    sf = PO2F[st]
    votes = collections.defaultdict(collections.Counter)
    shapes, loose = 0, []
    for labs, c, at in RM.svg_fills(open(fn, "rb").read()):
        e = RM.resolve(c, leg)
        if not e:
            continue
        shapes += 1
        for lab in labs:
            f = map_fips(sf, lab)
            if f:
                votes[f][e] += 1; break
        else:
            if at:
                loose.append((at, e))
    how = "names"
    if len(votes) < 0.6 * len(CSET[sf]) and len(loose) >= 0.6 * len(CSET[sf]):
        votes.clear()          # counties not named: place them by position
        for i, f in RM.match_by_place([p for p, _ in loose], CENT[sf]).items():
            votes[f][loose[i][1]] += 1
        how = "place"
    cty, unres = {}, 0
    for f, cnt in votes.items():
        nm, lo, hi = cnt.most_common(1)[0][0]
        if nm is None:
            continue           # tie or no vote: leave the county to the statewide shading
        i = next((i for i, x in enumerate(sw["c"]) if same(nm, x[0])), None)
        if i is None:
            unres += 1; continue
        cty[f] = [i, lo, hi]
    n = len(CSET[sf])
    if os.environ.get("RWDEBUG"): print("map", kind, y, st, sp, ro, len(votes), n, len(cty), unres)
    if len(votes) < 0.85 * min(n, shapes) or len(votes) < 0.6 * n:     # old maps can have fewer counties than today
        mapstat["few counties matched"] += 1; return None
    if unres > 0.1 * len(votes):
        mapstat["unknown candidate in legend"] += 1; return None
    win = max(range(len(sw["c"])), key=lambda i: sw["c"][i][2])
    if not any(v[0] == win for v in cty.values()):
        mapstat["winner carries no county"] += 1; return None
    mapstat["used"] += 1
    mapstat["by " + how] += 1
    return {"s": st, "sp": sp, "ro": ro, "c": [[x[0], x[1]] for x in sw["c"]], "cty": cty, "m": 1, "w": 1}


MAPLIST = list(page_maps()) if MAPS else []


def add_maps(kind, y, d, races):
    """add map races to county file d for races it lacks; returns how many"""
    have = {(r["s"], r["sp"], r["ro"]) for r in d["races"]}
    n = 0
    for k, yy, st, sp, ro, img, cap in MAPLIST:
        if k != kind or yy != y or (st, sp, ro) in have:
            continue
        r = map_race(kind, y, st, sp, ro, img, cap, races)
        if r:
            d["races"].append(r); have.add((st, sp, ro)); n += 1
    return n


# ---- the site owner's national Senate county maps
# Races the maps' notes list as having no county data, or as filled in by assumption (unopposed, or every county
# assumed safe), are left out: (year, state, special)
USER_SKIP = {(1910, "NE", 0), (1912, "CO", 1), (1912, "NE", 0), (1918, "GA", 0), (1920, "GA", 0), (1920, "LA", 0),
             (1922, "PA", 1), (1932, "NC", 1), (1936, "LA", 1), (1948, "NC", 1), (1950, "KY", 1), (1964, "NM", 1)}
USERMAPS = []     # (year, sp or None for off-year files, path)
if USER:
    for fn in sorted(glob.glob(os.path.join(USER, "*.svg")) + glob.glob(os.path.join(USER, "Off-Year", "*.svg"))):
        m = re.match(r"(\d{4})( Special)?", os.path.basename(fn))
        if m:
            USERMAPS.append((int(m.group(1)), None if "Off-Year" in fn else (1 if m.group(2) else 0), fn))
userstat = collections.Counter()


def user_cand(label, race):
    if not label or re.match(r"(?i)^(tied?|no data)", label):
        return None
    m = re.match(r"(.+?)\s*\(([A-Z][\w-]*)\)\s*$", label)
    if m:
        return next((i for i, x in enumerate(race["c"]) if same(m.group(1), x[0])), None)
    p = "D" if label == "Democratic" else "R" if label == "Republican" else None
    ix = sorted((i for i, x in enumerate(race["c"]) if (x[1] == p if p else x[1] not in ("D", "R"))), key=lambda i: -race["c"][i][2])
    if len(ix) == 1 or (len(ix) > 1 and race["c"][ix[0]][2] > 2 * race["c"][ix[1]][2]):
        return ix[0]           # the party's only candidate, or one who far outpolled the party's next
    return None


_umatch = {}


def user_match(fn):
    """regions of one map file and {region index: fips}. A file with only a few states (a special election) is
    drawn in the same frame as that year's full map: its shapes take the county of the full map's shape at the same
    spot (the nearest year's full map for off-year files)."""
    if fn in _umatch:
        return _umatch[fn]
    regs = RM.tool_regions(open(fn, encoding="utf-8", errors="replace").read())
    userstat["files"] += 1
    cents = {f: v for f, v in LL.items() if f[:2] not in ("02", "15", "72")}
    if len(regs) > 0.8 * len(cents):
        m, q = RM.match_national([r[2] for r in regs], cents)
    else:
        y = int(re.match(r"(\d{4})", os.path.basename(fn)).group(1))
        full = sorted((u for u in USERMAPS if u[1] == 0), key=lambda u: abs(u[0] - y))
        m, q = {}, 9
        if full:
            fr, fm, fq = user_match(full[0][2])
            pos = {i: fr[i][2] for i in fm}
            for i, r in enumerate(regs):
                j = min(pos, key=lambda j: (pos[j][0] - r[2][0]) ** 2 + (pos[j][1] - r[2][1]) ** 2)
                if (pos[j][0] - r[2][0]) ** 2 + (pos[j][1] - r[2][1]) ** 2 < 4:
                    m[i] = fm[j]
            col = [i for i, r in enumerate(regs) if r[0] is not None]
            q = fq if col and sum(1 for i in col if i in m) > 0.8 * len(col) else 9
    _umatch[fn] = (regs, m, q)
    return _umatch[fn]


def add_user(y, d, races):
    """add races from the owner's maps of year y to county file d; returns how many"""
    have = {(r["s"], r["sp"], r["ro"]) for r in d["races"]}
    n = 0
    for yy, sp_f, fn in USERMAPS:
        if yy != y:
            continue
        regs, m, q = user_match(fn)
        if q > 0.15:
            userstat["poor fit"] += 1
            if os.environ.get("RWDEBUG"): print("user poor fit", fn, len(regs), len(m), q)
            continue
        bystate = collections.defaultdict(list)
        for i, f in m.items():
            if regs[i][0] is not None:
                bystate[PO_OF.get(f[:2])].append((f, regs[i][0], regs[i][1]))
        for st, cs in bystate.items():
            if not st:
                continue
            cand = [r for r in races if r["s"] == st and r["ro"] == 0 and (sp_f is None or r["sp"] == sp_f)]
            cand.sort(key=lambda r: -r["sp"])
            if not cand:
                userstat["no statewide race"] += 1; continue
            race = cand[0]
            if (race["s"], race["sp"], 0) in have:
                continue
            if (y, st, race["sp"]) in USER_SKIP:
                userstat["skipped (notes)"] += 1; continue
            cty, unres = {}, 0
            for f, lab, k in cs:
                if re.match(r"(?i)^(tied?|no data)", lab):
                    continue
                i = user_cand(lab, race)
                if i is None:
                    unres += 1; continue
                lo, hi = RM.TOOL_BANDS.get(k, (None, None))
                cty[f] = [i, lo, hi]
            nst = len(CSET[PO2F[st]])
            win = max(range(len(race["c"])), key=lambda i: race["c"][i][2])
            if len(cty) < 0.6 * nst or unres > 0.1 * len(cs) or not any(v[0] == win for v in cty.values()):
                userstat["rejected"] += 1
                if os.environ.get("RWDEBUG"): print("user rejected", y, st, race["sp"], len(cty), nst, unres, [x[0] for x in race["c"]], collections.Counter(c[1] for c in cs))
                continue
            d["races"].append({"s": st, "sp": race["sp"], "ro": 0, "c": [[x[0], x[1]] for x in race["c"]], "cty": cty, "m": 1, "u": 1})
            have.add((st, race["sp"], 0)); n += 1; userstat["used"] += 1
    return n


# ---- Senate: merge
sen = json.load(open(os.path.join(OUT, "senate.json"), encoding="utf-8"))
hist = sen["hist"]
added = 0
for (kind, y), rs in statew.items():
    if kind != "s":
        continue
    have = {(r["s"], r["sp"], r["ro"]) for r in hist.get(str(y), [])}
    for r in dedupe(rs):
        if (r["s"], r["sp"], r["ro"]) not in have and (y < 1976 or r["ro"]):
            hist.setdefault(str(y), []).append(r); added += 1
for y in hist:
    hist[y].sort(key=lambda r: (r["s"], r["sp"], r["ro"]))
sen["hist"] = dict(sorted(hist.items(), key=lambda kv: int(kv[0])))
json.dump(sen, open(os.path.join(OUT, "senate.json"), "w"), separators=(",", ":"))
print("senate statewide races added from Wikipedia:", added)
cy = []
for y in sorted({y for k, y in county if k == "s"} | {m[1] for m in MAPLIST if m[0] == "s"} | {u[0] for u in USERMAPS}):
    rs = county.get(("s", y), [])
    fn = os.path.join(OUT, "sen%d.json" % y)
    d = json.load(open(fn)) if os.path.exists(fn) else {"races": []}
    have = {(r["s"], r["sp"], r["ro"]) for r in d["races"]}
    n = 0
    for r in dedupe(rs):
        if (r["s"], r["sp"], r["ro"]) not in have and valid(r, hist.get(str(y), [])):
            d["races"].append(r); n += 1
    n += add_maps("s", y, d, hist.get(str(y), []))
    n += add_user(y, d, hist.get(str(y), []))
    if n:
        json.dump(d, open(fn, "w"), separators=(",", ":"))
    cy.append(y)
print("senate county years:", sorted(set(cy)))

# ---- Governors
gh = {}
for (kind, y), rs in sorted(statew.items()):
    if kind == "g":
        gh[str(y)] = sorted(dedupe(rs), key=lambda r: (r["s"], r["sp"], r["ro"]))
gy = []
for y in sorted({y for k, y in county if k == "g"} | {m[1] for m in MAPLIST if m[0] == "g"}):
    if True:
        ok = {"races": [r for r in dedupe(county.get(("g", y), [])) if valid(r, statew[("g", y)])]}
        add_maps("g", y, ok, gh.get(str(y), []))
        ok = ok["races"]
        if ok:
            json.dump({"races": ok}, open(os.path.join(OUT, "gov%d.json" % y), "w"), separators=(",", ":"))
            gy.append(y)
json.dump({"hist": gh, "cy": gy}, open(os.path.join(OUT, "gov.json"), "w"), separators=(",", ":"))
sen["cy"] = sorted({int(os.path.basename(f)[3:7]) for f in glob.glob(os.path.join(OUT, "sen[0-9]*.json"))})
json.dump(sen, open(os.path.join(OUT, "senate.json"), "w"), separators=(",", ":"))
print("governor years:", len(gh), "county years:", gy)
print("county maps:", dict(mapstat))
print("owner's county maps:", dict(userstat))
print("county tables dropped (disagree with statewide):", len(bad), bad[:30])
