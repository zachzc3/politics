"""2026 midterms for congress.html: vote counts from Wikipedia's state election pages, 2026 district lines from Census.

Usage: python -I scripts/build_2026_midterms.py <pages dir> <county feed dir> <cd120 zips dir> <site>
  <pages dir>        raw wikitext: house_<ST>.wiki (California: houseCA_a/_b.wiki), sen_<ST>.wiki, gov_<ST>.wiki (CC BY-SA 4.0)
  <county feed dir>  <st>.csv from github.com/pushbuild/us-2026-election-results (CC0; unofficial counts of Nov. 6, 2026)
  <cd120 zips dir>   <FIPS>.zip = Census TIGER/Line 2026 tl_2026_<FIPS>_cd120.zip (public domain)
Writes in <site>/data/cong/: house2026.json, cd120.json, sen2026.json, gov2026.json, and the 2026 entries of senate.json and
gov.json. Run build_dhist.py afterwards.
  House "ro": 1   votes are from the December 12 runoff (Louisiana 5 and 6)
  House "rcv": 1  votes are the ranked-choice first round
  county race "p": share of the final statewide vote the unofficial November 6 county figures hold (percent)
"""
import collections, csv, glob, io, json, os, re, sys, tempfile, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import racewiki as W

PAGES, FEED, CDZ, SITE = sys.argv[1:5]
OUT = os.path.join(SITE, "data", "cong")

# county-name matching is build_racewiki's: run just its helper section
src = open(os.path.join(HERE, "build_racewiki.py"), encoding="utf-8").read()
B = {"__file__": os.path.join(HERE, "build_racewiki.py"), "__name__": "helpers"}
argv, sys.argv = sys.argv, ["x", PAGES, SITE]
exec(src[:src.index("def title_info")], B)
sys.argv = argv
key, fips_of, PO2F, CTY = B["key"], B["fips_of"], B["PO2F"], B["CTY"]


# ---------------- election boxes ----------------
def spans(t):
    """Each {{Election box ...}}, found directly so an unclosed brace elsewhere on the page can't hide it."""
    for m in re.finditer(r"\{\{\s*Election box", t, re.I):
        d, j = 0, m.start()
        while j < min(len(t), m.start() + 5000):
            if t.startswith("{{", j):
                d += 1; j += 2
            elif t.startswith("}}", j):
                d -= 1; j += 2
                if not d:
                    break
            else:
                j += 1
        yield m.start(), t[m.start():j]


def fields(s):
    parts, d, cur, k = [], 0, "", 0
    s = s[2:-2]
    while k < len(s):
        two = s[k:k + 2]
        if two in ("{{", "[[", "}}", "]]"):
            d += 1 if two in ("{{", "[[") else -1
            cur += two; k += 2
        elif s[k] == "|" and not d:
            parts.append(cur); cur = ""; k += 1
        else:
            cur += s[k]; k += 1
    parts.append(cur)
    return parts[0].strip().lower(), {a.strip().lower(): b.strip() for a, b in (p.split("=", 1) for p in parts[1:] if "=" in p)}


def person(s):
    s = re.sub(r"\{\{\s*(?:efn|refn|sfn|notetag|ref label|dagger)\b.*?\}\}", "", s, flags=re.I | re.S)
    s = re.sub(r"\{\{\s*(?:ubl|unbulleted list|plainlist)\s*\|", "", s, flags=re.I)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"<br\s*/?>|\n|/", "|", re.sub(r"\{\{\s*(?:nowrap|small)\s*\|([^{}]*)\}\}", r"\1", s))
    s = W.plain(s.split("|")[0])          # a governor's running mate follows the bar
    s = re.sub(r"\s*\([^)]*\)|†", "", s)
    return re.sub(r"\s+", " ", s).strip(" *'\"{}")


def votes(s):
    m = re.search(r"\d[\d,]*", W.plain(s or ""))
    return int(m.group().replace(",", "")) if m else 0


def boxes(text):
    """-> [(position, {"title", "c": [[name, party, votes]], "o", "t", "win"})]; fusion lines are added up per person"""
    out, cur = [], None
    for pos, s in spans(text):
        nm, f = fields(W.strip_refs(s))
        if "begin" in nm:
            cur = {"title": W.plain(f.get("title", "")), "c": [], "o": 0, "t": 0, "win": None}
            out.append((pos, cur))
        elif cur is None:
            continue
        elif "write-in" in nm:
            cur["o"] += votes(f.get("votes"))
        elif "candidate" in nm:
            c, p, v = person(f.get("candidate", "")), W.plain(f.get("party", "")), votes(f.get("votes"))
            if not c or p.lower().startswith("total"):
                continue
            if re.match(r"write-?ins?\b|others?\b|none of these|scatter|blank|various", c, re.I):
                cur["o"] += v
                continue
            code = W.pcode(p)
            e = next((x for x in cur["c"] if key(x[0]) == key(c)), None)
            if e:
                e[2] += v
                if code in "DR" and e[1] not in "DR":
                    e[1] = code
            else:
                e = [c, code, v]
                cur["c"].append(e)
            if "winning" in nm:
                cur["win"] = e[0]
        elif "total" in nm:
            cur["t"] = votes(f.get("votes"))
    for _, b in out:
        b["c"].sort(key=lambda x: -x[2])
    return out


SKIP = re.compile(r"primary|convention|caucus|special election results", re.I)
problems = []


def check(k, b):
    s = sum(c[2] for c in b["c"]) + b["o"]
    if b["t"] and abs(s - b["t"]) > max(5, b["t"] * 0.0005):
        problems.append("%s: candidates add up to %d, stated total %d" % (k, s, b["t"]))
    if b["t"] > s:
        b["o"] += b["t"] - s
    if b["win"] and b["c"] and b["win"] != b["c"][0][0]:
        problems.append("%s: marked winner %s, most votes %s" % (k, b["win"], b["c"][0][0]))


# ---------------- House ----------------
old = json.load(open(os.path.join(OUT, "cd119.json"), encoding="utf-8"))
KEYS = {g["properties"]["k"] for g in old["objects"]["d"]["geometries"]} - {"DC-0"}
house = {}
for fn in sorted(glob.glob(os.path.join(PAGES, "house*_*.wiki"))):
    b = os.path.basename(fn)
    st = "CA" if b.startswith("houseCA_") else b[6:8]
    t = open(fn, encoding="utf-8").read()
    heads = [(m.start(), int(m.group(1))) for m in re.finditer(r"^==\s*District (\d+)\s*==", t, re.M)]
    for pos, x in boxes(t):
        if SKIP.search(x["title"]) or not x["c"]:
            continue
        # the section heading decides: some boxes carry a neighbour's number in their title
        k = "%s-%d" % (st, next((n for p, n in reversed(heads) if p < pos), 0))
        m = re.search(r"(\d+)(?:st|nd|rd|th) congressional", x["title"])
        if m and k != "%s-%s" % (st, m.group(1)):
            problems.append("%s: box is titled %r" % (k, x["title"]))
        check(k, x)
        ro = "runoff" in x["title"].lower()
        if k in house and not ro:
            problems.append("%s: second box %r" % (k, x["title"]))
        c = x["c"][:4]
        house[k] = {"c": c, "o": x["o"] + sum(y[2] for y in x["c"][4:])}
        if ro:
            house[k]["ro"] = 1
# ranked-choice races are in tables of their own, not boxes: first choices, as in the site's other years
house["AK-0"] = {"c": [["Nick Begich III", "R", 136402], ["Bill Hill", "I", 119899], ["Eric Hafner", "D", 22734], ["Jim McDermott", "L", 7544]],
                 "o": 439, "rcv": 1}
house["ME-2"] = {"c": [["Paul LePage", "R", 170419], ["Matthew Dunlap", "D", 164889]], "o": 125, "rcv": 1}
missing = sorted(KEYS - set(house))
print("House:", len(house), "districts; missing", missing, "; not on the map", sorted(set(house) - KEYS))
print("  seats", collections.Counter(v["c"][0][1] for v in house.values()))
# cross-check every winner's party with the national page's own list
nat = os.path.join(PAGES, "..", "2026_United_States_House_of_Representatives_elections.wiki")
if os.path.exists(nat):
    seen = {}
    for m in re.finditer(r"\{\{ushr\|([A-Z]{2})\|(\d+|AL)\|X\}\}(.*?)(?=\n\|-|\n\|\})", open(nat, encoding="utf-8").read(), re.S):
        a = [l for l in m.group(3).splitlines() if "{{aye}}" in l.lower()]
        if a:
            p = re.findall(r"\(([^()]*)\)\s*'*\s*[\d.]*%?", W.plain(W.strip_refs(a[-1])))
            seen["%s-%d" % (m.group(1), 0 if m.group(2) == "AL" else int(m.group(2)))] = (W.pcode(p[-1]) if p else "?", W.plain(a[-1])[:60])
    print("  national list marks", len(seen), "winners")
    for k, v in sorted(house.items()):
        if k in seen and seen[k][0] != v["c"][0][1]:
            problems.append("%s: national page has %s, state page %s" % (k, seen[k], v["c"][0]))

# ---------------- Senate and governors ----------------
SP = {("s", "FL"), ("s", "OH")}      # special elections for unexpired terms


def surname(n):
    w = [x for x in re.sub(r"[^A-Za-z ]", " ", n).upper().split() if x not in ("JR", "SR", "II", "III", "IV")]
    return w[-1] if w else ""


def feed(kind, st, race):
    """county votes from the unofficial feed, or None"""
    p = os.path.join(FEED, st.lower() + ".csv")
    if not os.path.exists(p):
        return None
    cty, names = collections.defaultdict(collections.Counter), [surname(c[0]) for c in race["c"]]
    for r in csv.DictReader(open(p, encoding="utf-8")):
        c = r["contest"].lower()
        hit = ("senat" in c and re.search(r"u\.? ?s\.?\b|united states", c)) if kind == "s" else re.match(r"governor(?! of)", c)
        if r["level"] != "county" or not hit:
            continue
        f = fips_of(PO2F[st], r["county"], "")
        if not f:
            continue
        cand = key(re.split(r"\s*/\s*|\s+and\s+", r["candidate"])[0]).upper()
        i = next((i for i, n in enumerate(names) if n and re.sub(r"[^A-Z]", "", n) in cand), len(names))
        if kind == "s" and st == "AK":
            return None
        cty[f][i] += int(float(r["votes"] or 0))
    if len(cty) < 0.98 * len(CTY[PO2F[st]]) and len(cty) < len({v for v in CTY[PO2F[st]].values()}):
        return None
    out = {f: [v.get(i, 0) for i in range(len(names) + 1)] for f, v in cty.items()}
    share = 100 * sum(sum(v) for v in out.values()) / race["t"]
    return (out, round(share, 1)) if 98.5 <= share <= 100.5 else None


def table(text, race, sf):
    """county votes from the page's own table, if they agree with the statewide result"""
    # a period typed for the thousands comma ("24.945" votes) would drop the whole row
    text = re.sub(r"(\|\s*'*\d{1,3})\.(\d{3})(?='*\s*(?:\n|\|\|))", r"\1,\2", text)
    text = re.sub(r"(\]\])\|\|\|(?=\d)", r"\1||", text)      # a stray third pipe hides Sagadahoc on Maine's page
    for ct in W.county_tables(text):
        cty = {}
        for lab, link, v in ct["rows"]:
            f = fips_of(sf, lab, link)
            if f:
                cty[f] = [a + b for a, b in zip(cty[f], v)] if f in cty else v
        names = [surname(re.split(r"\s*/\s*", n)[0]) for n, _ in ct["c"]]
        idx = []
        for n in names:            # two candidates can share a surname (Nevada's Fords): columns run in order of votes
            idx.append(next((j for j, c in enumerate(race["c"]) if surname(c[0]) == n and j not in idx), None))
        if len(cty) < 0.95 * len({v for v in CTY[sf].values()}) or None in idx[:2]:
            continue
        ok = [i for i, j in enumerate(idx) if j is not None]
        res = {f: [v[i] for i in ok] + [sum(v) - sum(v[i] for i in ok)] for f, v in cty.items()}
        lead = [abs(sum(v[n] for v in res.values()) / race["c"][idx[i]][2] - 1) for n, i in enumerate(ok[:2])]
        if max(lead) < 0.03:
            return [race["c"][idx[i]][:2] for i in ok], res
        problems.append("%s county table off by %.1f%%: not used" % (race["s"], 100 * max(lead)))
    return None


for kind, pre, stem in (("s", "sen_", "senate"), ("g", "gov_", "gov")):
    races, county = [], []
    for fn in sorted(glob.glob(os.path.join(PAGES, pre + "??.wiki"))):
        st = os.path.basename(fn)[4:6]
        t = open(fn, encoding="utf-8").read()
        g = [x for _, x in boxes(t) if x["c"] and not SKIP.search(x["title"]) and "runoff" not in x["title"].lower()]
        if not g:
            problems.append("%s%s: no result box" % (pre, st)); continue
        x = g[-1]
        check(pre + st, x)
        c = x["c"][:4]
        o = x["o"] + sum(y[2] for y in x["c"][4:])
        r = {"s": st, "sp": int((kind, st) in SP), "ro": 0, "c": c, "o": o, "t": sum(y[2] for y in c) + o, "w": 1}
        races.append(r)
        tb = table(t, r, PO2F[st])
        if tb:
            county.append({"s": st, "sp": r["sp"], "ro": 0, "c": tb[0], "cty": tb[1], "w": 1})
        else:
            fd = feed(kind, st, r)
            if fd:
                county.append({"s": st, "sp": r["sp"], "ro": 0, "c": [y[:2] for y in c], "cty": fd[0], "p": fd[1]})
    want = 35 if kind == "s" else 36      # seats up in 2026; a page that was never downloaded leaves no other trace
    if len(races) != want:
        problems.append("%s: %d races, %d expected" % (stem, len(races), want))
    print(stem, len(races), "races", collections.Counter(r["c"][0][1] for r in races))
    print("  counties:", len(county), [(r["s"], r.get("p", "wiki")) for r in county])
    p = os.path.join(OUT, stem + ".json")
    j = json.load(open(p, encoding="utf-8"))
    j["hist"]["2026"] = races
    j["cy"] = sorted(set(j.get("cy", [])) | {2026})
    json.dump(j, open(p, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
    json.dump({"races": county}, open(os.path.join(OUT, ("sen" if kind == "s" else "gov") + "2026.json"), "w", encoding="utf-8"),
              separators=(",", ":"), ensure_ascii=False)

# ---------------- district lines ----------------
import shapefile, topojson as tp
from shapely import set_precision
from shapely.geometry import shape, mapping
from shapely.ops import unary_union
from concurrent.futures import ThreadPoolExecutor
F2PO = {f: s for s, f in PO2F.items()}
tr = old["transform"]
arcs = []
for a in old["arcs"]:
    x = y = 0; pts = []
    for p in a:
        x += p[0]; y += p[1]
        pts.append((x * tr["scale"][0] + tr["translate"][0], y * tr["scale"][1] + tr["translate"][1]))
    arcs.append(pts)


def ring(ids):
    out = []
    for i in ids:
        a = arcs[i] if i >= 0 else arcs[~i][::-1]
        out.extend(a if not out else a[1:])
    return out


prev = {}
for g in old["objects"]["d"]["geometries"]:
    ps = [g["arcs"]] if g["type"] == "Polygon" else g["arcs"]
    prev[g["properties"]["k"]] = shape({"type": "MultiPolygon", "coordinates": [[ring(r) for r in p] for p in ps]}).buffer(0)


def state(fn):
    st = F2PO.get(os.path.basename(fn)[:2])
    if not st:
        return {}, None
    z = zipfile.ZipFile(fn)
    n = next(i for i in z.namelist() if i.endswith(".shp"))[:-4]
    sf = shapefile.Reader(shp=io.BytesIO(z.read(n + ".shp")), shx=io.BytesIO(z.read(n + ".shx")), dbf=io.BytesIO(z.read(n + ".dbf")))
    new = {}
    for sr in sf.iterShapeRecords():
        d = sr.record["CD120FP"]
        if d != "ZZ":
            new["%s-%d" % (st, 0 if d in ("00", "98") else int(d))] = shape(sr.shape.__geo_interface__).simplify(0.0015).buffer(0)
    mine = {k: v for k, v in prev.items() if k.startswith(st + "-")}
    land = unary_union(list(mine.values())).buffer(0)      # Census's detailed files run out into the water: keep to last map's land
    new = {k: v.intersection(land) for k, v in new.items()}
    assert set(new) == set(mine), (st, set(new) ^ set(mine))
    low = min(new[k].intersection(mine[k]).area / new[k].union(mine[k]).area for k in new)
    return (new, (st, round(low, 2))) if low < 0.93 else (mine, None)


res = list(ThreadPoolExecutor(6).map(state, sorted(glob.glob(os.path.join(CDZ, "*.zip")))))
print("redrawn since 2024 (smallest overlap):", [r[1] for r in res if r[1]])
feats = [{"type": "Feature", "properties": {"k": k}, "geometry": mapping(g)} for r in res for k, g in sorted(r[0].items())]
if not any(f["properties"]["k"] == "DC-0" for f in feats) and "DC-0" in prev:
    feats.append({"type": "Feature", "properties": {"k": "DC-0"}, "geometry": mapping(prev["DC-0"])})
topo = tp.Topology({"type": "FeatureCollection", "features": feats}, object_name="d", prequantize=1e5, toposimplify=0.002, prevent_oversimplify=True)
json.dump(json.loads(topo.to_json()), open(os.path.join(OUT, "cd120.json"), "w"), separators=(",", ":"))
print("cd120", len(feats), "districts", os.path.getsize(os.path.join(OUT, "cd120.json")) // 1024, "KB; cd119",
      os.path.getsize(os.path.join(OUT, "cd119.json")) // 1024, "KB")
json.dump({"d": {k: house[k] for k in sorted(house)}, "cd": "cd120"}, open(os.path.join(OUT, "house2026.json"), "w", encoding="utf-8"),
          separators=(",", ":"), ensure_ascii=False)
print("\n".join(["problems:"] + problems))
