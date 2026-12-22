"""Add official 2024 presidential primary county votes for MI, WI, NC, GA and PA to data/prim_cty/2024_{R,D}.json.

Usage: python -I -X utf8 scripts/add_pres_counties_2024.py "Politics rebuild files/primaries_pres_states/county_2024" .
Run after upgrade_pres_counties.py. A state is added only if every county is there and each main candidate's counties
add up exactly to the official statewide count in CHECK.
"""
import collections, csv, io, json, os, re, sys, zipfile
import pymupdf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_downballot_primaries as B

SRC, SITE = sys.argv[1], sys.argv[2]
P = lambda f: os.path.join(SRC, f)
po2f, f2po, CTY, CSET, ALIAS, _ = B.build_geo_index(SITE)
KNOWN = {"biden": "Joe Biden", "phillips": "Dean Phillips", "williamson": "Marianne Williamson", "trump": "Donald Trump", "haley": "Nikki Haley",
         "desantis": "Ron DeSantis", "christie": "Chris Christie", "ramaswamy": "Vivek Ramaswamy", "binkley": "Ryan Binkley", "hutchinson": "Asa Hutchinson"}
# official statewide counts (state certifications, as also printed in the Wikipedia state articles)
CHECK = {("MI", "R"): {"Donald Trump": 761163, "Nikki Haley": 297124, "Uncommitted": 33649}, ("MI", "D"): {"Joe Biden": 625221, "Uncommitted": 101623, "Dean Phillips": 20684, "Marianne Williamson": 22865},
         ("WI", "R"): {"Donald Trump": 477103, "Nikki Haley": 76841}, ("WI", "D"): {"Joe Biden": 512379, "Uncommitted": 48373, "Dean Phillips": 17730},
         ("NC", "R"): {"Donald Trump": 793978, "Nikki Haley": 250838, "Ron DeSantis": 14740}, ("NC", "D"): {"Joe Biden": 609680, "Uncommitted": 88900},
         ("GA", "R"): {"Donald Trump": 497594, "Nikki Haley": 77902}, ("GA", "D"): {"Joe Biden": 276141, "Dean Phillips": 5271, "Marianne Williamson": 8673},
         ("PA", "R"): {"Donald Trump": 794048, "Nikki Haley": 158672}, ("PA", "D"): {"Joe Biden": 953916, "Dean Phillips": 69765}}
OUT = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))


def name(s):
    l = s.lower()
    for k, v in KNOWN.items():
        if k in l:
            return v
    return "Uncommitted" if re.search(r"uncommitted|no preference|uninstructed", l) else "Others"


def add(st, p, county, cand, votes):
    f = B.lookup_fips(po2f[st], county.strip().title(), "", CTY, CSET, ALIAS)
    if not f:
        sys.exit(f"unknown county {st} {county}")
    OUT[st, p][f[0]][name(cand)] += votes


num = lambda s: int((s or "0").replace(",", "") or 0)
rows = list(csv.reader(l for l in open(P("mi.csv"), encoding="utf8") if not l.startswith("#")))
for r in rows[1:]:
    for h, v in zip(rows[0][1:], r[1:]):
        add("MI", h[0], r[0], h[2:], num(v))
with zipfile.ZipFile(P("nc.zip")) as z:
    for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf8"), delimiter="\t"):
        m = re.match(r"PRESIDENTIAL PREFERENCE \((REP|DEM)\)", r["Contest Name"])
        if m:
            add("NC", m[1][0], r["County"], r["Choice"], num(r["Total Votes"]))
for r in csv.DictReader(open(P("ga.csv"), encoding="utf8")):
    if r["office"] == "President":
        add("GA", r["party"][0], r["county"], r["candidate"], sum(num(v) for k, v in r.items() if k.endswith("_votes")))
pa = json.loads(json.load(open(P("pa.json"), encoding="utf8")))["Election"]["Statewide"][0]
for county, d in pa.items():
    for grp in d:
        for p, l in grp.items():
            for c in l:
                add("PA", p[0], county, c["CandidateName"], num(c["Votes"]))
WIC = {"D": ["biden", "phillips", "uninstructed", "scattering"], "R": ["christie", "ramaswamy", "desantis", "haley", "trump", "uninstructed", "scattering"]}
WIT = {}
for pg in pymupdf.open(P("wi.pdf")):
    t = pg.get_text()
    p = "D" if "Joe Biden" in t else "R" if "Nikki Haley" in t else None   # the contest title is missing on last pages
    if not p:
        continue
    n = len(WIC[p]) + 1
    for q in re.finditer(r"^([A-Z][A-Z. ]+?) *\n((?:[\d,]+ *\n){%d})" % n, t, re.M):
        v = [num(x) for x in q[2].split()]
        assert sum(v[1:]) == v[0], q[0]
        for c, x in zip(WIC[p], v[1:]):
            add("WI", p, q[1], c, x)
    q = re.search(r"Office Totals: *\n((?:[\d,]+ *\n){%d})" % n, t)
    if q:
        WIT[p] = [num(x) for x in q[1].split()][1:]

FILES = []
for p in "RD":
    fn = os.path.join(SITE, "data", "prim_cty", f"2024_{p}.json")
    d = json.load(open(fn, encoding="utf8"))
    for st in ("MI", "WI", "NC", "GA", "PA"):
        got, tot = OUT[st, p], collections.Counter()
        for c in got.values():
            tot.update(c)
        miss = set(CSET[po2f[st]]) - set(got)
        bad = {k: (tot[k], v) for k, v in CHECK[st, p].items() if tot[k] != v}
        if st == "WI":
            for c, v in zip(WIC[p], WIT[p]):
                if tot[name(c)] != v:
                    bad[c] = (tot[name(c)], v)
        print(st, p, len(got), "counties", dict(tot.most_common(5)), "MISSING" if miss else "", miss or "", "BAD" if bad else "", bad or "")
        if miss or bad:
            sys.exit("not written")
        for f, c in got.items():
            T, top = sum(c.values()), []
            for k, v in c.most_common(4):
                if v:
                    if k not in d["cands"]:
                        d["cands"].append(k)
                    top.append([d["cands"].index(k), v, round(100 * v / T, 1)])
            d["c"][f] = [top[0][0], top[0][2], T, top]
    if "Pennsylvania" not in d["src"]:
        d["src"] = d["src"].rstrip(".") + "; Michigan, Wisconsin, North Carolina, Georgia and Pennsylvania from official state results (Georgia compiled by OpenElections)"
    FILES.append((fn, d))
for fn, d in FILES:   # nothing is written unless every state passed
    with open(fn, "w", encoding="utf8") as h:
        json.dump(d, h, separators=(",", ":"), ensure_ascii=False)
