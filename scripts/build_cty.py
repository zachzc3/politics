"""County and metro histories, demographics and populations for the county panel, the Metros layer and Turnout.
Usage: python -I build_cty.py <site folder> <state-migration folder>
<state-migration folder> holds history.json, demog.json and social_cty.json from https://github.com/zachzc3/state-migration
(built there from Census Bureau tables, public domain, and Schroeder's 1790-1890 county estimates, CC BY 4.0; see its
README): county populations at every census 1790-2020 plus 2024, race and Hispanic origin 2000/2010/2020/2024, and
ACS 2020-2024 sex, median age, schooling and median household income.
Reads <site>/data/h/<year>.json (county votes as drawn on Election Day) and <site>/data/results.json (2024).
Writes <site>/data/cty/<state FIPS>.json {county FIPS: {"h": {year: votes in that year's candidate order},
  "p": population per census year, "r": [[total, Hispanic, White, Black, AIAN, Asian, NHPI, two+] for 2000, 2010, 2020,
  2024], "a": median age, "i": median household income, "e": adults 25+ by schooling (6 groups), "m": [men, women]}},
<site>/data/cty/metros.json {CBSA code: {"h": {year: votes summed over the metro's counties, then how many of its
  counties had returns}}} (today's 2023 metro definitions, counties matched by FIPS code), and
<site>/data/cty/pop.json {"cy": census years, "c": {county FIPS: populations}, "s": {state name: populations}}.
"""
import json, os, sys, glob

SITE, SM = sys.argv[1:3]
H = json.load(open(os.path.join(SM, "history.json"), encoding="utf8"))
DG = json.load(open(os.path.join(SM, "demog.json"), encoding="utf8"))
SOC = json.load(open(os.path.join(SM, "social_cty.json"), encoding="utf8"))
RES = json.load(open(os.path.join(SITE, "data", "results.json"), encoding="utf8"))
SX = dict(am=2, af=20, ma=38, edu=39, inc=45, mi=61)

hist = {}   # fips -> {year: v}
for fn in sorted(glob.glob(os.path.join(SITE, "data", "h", "[0-9]*.json"))):
    y = os.path.basename(fn)[:4]
    d = json.load(open(fn, encoding="utf8"))
    for g in d["topo"]["objects"]["c"]["geometries"]:
        p = g.get("properties") or {}
        f, v = p.get("f"), p.get("v")
        if f and v and sum(v):
            h = hist.setdefault(f, {})
            h[y] = [a + b for a, b in zip(h[y], v)] if y in h else v   # a county drawn in pieces
for f, c in RES["counties"].items():
    if c.get("T"):
        hist.setdefault(f, {})["2024"] = [c["R"], c["D"], max(0, c["T"] - c["R"] - c["D"])]

soc = dict(zip(SOC["f"], SOC["s"]))
out = {}
for f in sorted(set(hist) | set(H["c"]) | set(DG["c"]) | set(soc)):
    o = {}
    if f in hist: o["h"] = hist[f]
    if f in H["c"]: o["p"] = H["c"][f]
    if f in DG["c"]: o["r"] = DG["c"][f]
    s = soc.get(f)
    if s:
        o.update(a=s[SX["ma"]], i=s[SX["mi"]], e=s[SX["edu"]:SX["edu"] + 6], m=[s[0], s[1]])
    out.setdefault(f[:2], {})[f] = o
os.makedirs(os.path.join(SITE, "data", "cty"), exist_ok=True)
for sf, d in out.items():
    json.dump(d, open(os.path.join(SITE, "data", "cty", sf + ".json"), "w", encoding="utf8"), separators=(",", ":"))

mets = {}
for k, m in RES["metros"].items():
    if m["t"] != "metro": continue
    h = {}
    for f in m["c"]:
        for y, v in hist.get(f, {}).items():
            if y in h:
                a = h[y]; h[y] = [x + z for x, z in zip(a[:-1], v)] + [a[-1] + 1]
            else:
                h[y] = list(v) + [1]
    mets[k] = {"h": h}
json.dump(mets, open(os.path.join(SITE, "data", "cty", "metros.json"), "w", encoding="utf8"), separators=(",", ":"))

names = {f: s["n"] for f, s in RES["states"].items()}
pop = {"cy": H["cy"], "c": H["c"], "s": {names[f]: v for f, v in H["sp"].items() if f in names}}
json.dump(pop, open(os.path.join(SITE, "data", "cty", "pop.json"), "w", encoding="utf8"), separators=(",", ":"))
print(len(out), "states,", sum(len(d) for d in out.values()), "counties,", len(mets), "metros")
