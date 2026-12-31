"""County-to-county moves for the county panel ("How newcomers' old counties voted").
Usage: python -I build_moves.py <site folder> <state-migration folder>
<state-migration folder> holds countyflows/<state FIPS>.json from https://github.com/zachzc3/state-migration (built there
from the IRS Statistics of Income county-to-county migration files, public domain).
Reads <site>/data/results.json for the counties with 2024 results.
Writes <site>/data/moves/<state FIPS>.json {"y": "2023-24", "c": {county FIPS: {"t": [people in, people out],
  "i": [[origin county, people], ...], "o": [[destination county, people], ...]}}}, largest first.
The totals count every U.S. county; the lists only pairs with at least 20 tax returns. Alaska is left out, as a county and
as an origin or destination: its 2024 results are by state house district, and those codes (02001-02040) are the same as
some of its boroughs' county codes (02020 is both Anchorage and District 20).
"""
import glob, json, os, sys

SITE, SM = sys.argv[1:3]
with open(os.path.join(SITE, "data", "results.json"), encoding="utf8") as f:
    RES = json.load(f)["counties"]
ok = {c for c, r in RES.items() if r.get("T") and not c.startswith("02")}
OUT = os.path.join(SITE, "data", "moves")
os.makedirs(OUT, exist_ok=True)
n = 0
for fn in sorted(glob.glob(os.path.join(SM, "countyflows", "[0-9][0-9].json"))):
    st = os.path.basename(fn)[:2]
    if st == "02":
        continue
    with open(fn, encoding="utf8") as f:
        d = json.load(f)
    C = {}
    for c, v in sorted(d["c"].items()):
        if c in ok:
            C[c] = {"t": v["t"][:2], **{k: [[o, p] for o, p, _ in v[k] if o in ok and o != c and p] for k in "io"}}
    n += len(C)
    with open(os.path.join(OUT, st + ".json"), "w", encoding="utf8") as f:
        json.dump({"y": d["y"], "c": C}, f, separators=(",", ":"))
missing = [c for c in sorted(ok) if not os.path.exists(os.path.join(OUT, c[:2] + ".json"))]
print(n, "counties;", len(ok) - n, "with results but no moves;", len(missing), "in states without a file")
