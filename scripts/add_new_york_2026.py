"""New York county votes for the 2026 governor race, from the State Board of Elections' certified results.

Usage: python -I -X utf8 scripts/add_new_york_2026.py <results.xlsx> <site>
  <results.xlsx>  "2026 GE Accessible Results CERTIFIED 12092026.xlsx" from elections.ny.gov (the site refuses scripts:
                  download it in a browser)
Run after build_2026_midterms.py, then build_county_trends.py. A candidate's party lines are added together; blank and void
ballots are left out. Stops without writing unless all 62 counties are there and every total equals the statewide result.
  county race "k": 4 = New York State Board of Elections
"""
import json, os, re, sys
import openpyxl

SRC, SITE = sys.argv[1:3]
CONG = os.path.join(SITE, "data", "cong")
geo = json.load(open(os.path.join(SITE, "data", "geo.json"), encoding="utf-8"))
squash = lambda s: re.sub(r"[^a-z]", "", s.lower())
FIPS = {squash(g["properties"]["n"]): g["properties"]["i"]
        for g in geo["objects"]["counties"]["geometries"] if g["properties"]["i"].startswith("36")}
h = next(r for r in json.load(open(os.path.join(CONG, "gov.json"), encoding="utf-8"))["hist"]["2026"] if r["s"] == "NY")
last = [c[0].split()[-1] for c in h["c"]]

rows = list(openpyxl.load_workbook(SRC, read_only=True, data_only=True)["Governor"].iter_rows(values_only=True))
head = next(r for r in rows if r[0] == "County")
cols = {}
for i, t in enumerate(head[1:], 1):
    t = str(t or "")
    c = next((n for n, l in enumerate(last) if l in t), len(last) if t.startswith("Scattering") else None)
    if c is not None:
        cols[i] = c
assert len(cols) == 6, head
cty = {}
for r in rows[rows.index(head) + 1:]:
    if not r[0] or r[0].startswith("Total"):
        continue
    assert sum(x or 0 for x in r[1:9]) == r[9], r[0] + "does not add up"
    v = cty[FIPS[squash(r[0])]] = [0] * (len(last) + 1)
    for i, c in cols.items():
        v[c] += r[i] or 0
assert set(cty) == set(FIPS.values()), len(cty)
for i, want in enumerate([c[2] for c in h["c"]] + [h["o"]]):
    got = sum(v[i] for v in cty.values())
    print((last + ["others"])[i], "counties", got, "statewide", want)
    assert got == want
path = os.path.join(CONG, "gov2026.json")
out = json.load(open(path, encoding="utf-8"))
out["races"] = sorted([r for r in out["races"] if r["s"] != "NY"] + [
    {"s": "NY", "sp": 0, "ro": 0, "c": [c[:2] for c in h["c"]], "cty": dict(sorted(cty.items())), "k": 4, "p": 100.0}],
    key=lambda r: (r["s"], r["sp"]))
json.dump(out, open(path, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
print("Nassau", cty["36059"])
