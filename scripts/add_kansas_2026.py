"""Kansas county votes for the 2026 Senate and governor races, from the Secretary of State's official precinct files.

Usage: python -I -X utf8 scripts/add_kansas_2026.py <folder> <site>
  <folder>  2026-General-Election-Governor-Precinct-Level-Results.xlsx and
            2026-General-Election-United-States-Senate-Precinct-Level-Results.xlsx from sos.ks.gov/elections/election-results.html,
            saved as Governor.xlsx and United-States-Senate.xlsx
Run after build_2026_midterms.py, then build_county_trends.py. 101 counties are added up from precincts; Johnson, Sedgwick,
Shawnee and Wyandotte have sheets of their own, whose COUNTY TOTALS row also covers precincts redacted for privacy.
Stops without writing unless all 105 counties are there and every candidate matches the statewide result within 0.5%.
  county race "k": 3 = Kansas Secretary of State; "p": percent of the statewide vote the county figures hold
"""
import collections, json, os, re, sys
import openpyxl

SRC, SITE = sys.argv[1:3]
CONG = os.path.join(SITE, "data", "cong")
geo = json.load(open(os.path.join(SITE, "data", "geo.json"), encoding="utf-8"))
squash = lambda s: re.sub(r"[^a-z]", "", s.lower())
FIPS = {squash(re.sub(r" County$", "", g["properties"]["n"])): g["properties"]["i"]
        for g in geo["objects"]["counties"]["geometries"] if g["properties"]["i"].startswith("20")}

for pre, stem, fn in (("gov", "gov", "Governor.xlsx"), ("sen", "senate", "United-States-Senate.xlsx")):
    h = next(r for r in json.load(open(os.path.join(CONG, stem + ".json"), encoding="utf-8"))["hist"]["2026"] if r["s"] == "KS")
    last = [c[0].split()[-1].lower() for c in h["c"]]
    who = lambda s: next(i for i, n in enumerate(last) if n in s.lower())
    cty = collections.defaultdict(lambda: [0] * (len(last) + 1))
    for n, ws in enumerate(openpyxl.load_workbook(os.path.join(SRC, fn), read_only=True, data_only=True)):
        rows = list(ws.iter_rows(values_only=True))
        if n == 0:
            for r in rows[1:]:
                if r[0]:
                    cty[FIPS[squash(r[0])]][who(r[3])] += int(r[5] or 0)
            continue
        f = FIPS[squash(ws.title)]
        assert f not in cty, ws.title + " is in both places"
        cols = {i: who(v) for i, v in enumerate(rows[1]) if v}
        tot = next(r for r in rows if r[1] == "COUNTY TOTALS")
        for i, c in cols.items():
            cty[f][c] = tot[i]
            seen = sum(r[i] for r in rows[2:] if r is not tot and isinstance(r[i], int))
            print("  %s %s: total %d, precincts shown %d" % (ws.title, last[c], tot[i], seen))
    assert set(cty) == set(FIPS.values()), len(cty)
    for i, c in enumerate(h["c"]):
        s = sum(v[i] for v in cty.values())
        print(pre, c[0], "counties", s, "statewide", c[2])
        assert abs(s / c[2] - 1) < 0.005, c[0]
    path = os.path.join(CONG, pre + "2026.json")
    out = json.load(open(path, encoding="utf-8"))
    out["races"] = [r for r in out["races"] if r["s"] != "KS"] + [
        {"s": "KS", "sp": 0, "ro": 0, "c": [c[:2] for c in h["c"]], "cty": dict(sorted(cty.items())), "k": 3,
         "p": round(100 * sum(map(sum, cty.values())) / h["t"], 1)}]
    out["races"].sort(key=lambda r: (r["s"], r["sp"]))
    json.dump(out, open(path, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
