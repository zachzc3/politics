"""State legislatures and trifectas: the share of Americans under each party's control, and which states, 1939 on.

Usage: python -I -X utf8 scripts/build_legislatures.py <folder> <site>     (after build_represent.py; needs openpyxl)
  <folder>  klarner/Partisan_Balance_For_Use2011_06_09b.xlsx   Carl Klarner, State Partisan Balance Data 1937-2011
                                                               (Harvard Dataverse, doi:10.7910/DVN/LZHMG3, CC0): 1939-2011
            ballotpedia_1992_2026.txt   control of governor/senate/house by year, from the state tables on Ballotpedia's
                                        "State government trifectas" page, State:GGG/SSS/HHH:35 from 1992: 2012-2026
            us_states.wiki              Wikipedia "Political party strength in U.S. states" (raw): January 2027
Writes <site>/data/legislatures.json. Each year is July 1 (2027: January 31, after the 2026 winners take office).
Governors come from data/represent_states.json, population from data/cty/pop.json.
Chamber codes: D, R, S shared (tied with power-sharing, or run by a cross-party coalition), N elected without party labels
(Nebraska, one chamber, all years; Minnesota through 1972), - not yet a state.
"""
import collections, json, os, re, sys
import openpyxl

SRC, SITE = sys.argv[1:3]
load = lambda *p: json.load(open(os.path.join(SITE, "data", *p), encoding="utf-8"))
ST = load("represent_states.json"); AB = {v["n"]: k for k, v in ST.items()}
Y0, Y1 = 1939, 2027
# where Ballotpedia's yearly letter needs settling (checked against Wikipedia's page for each state): chamber, years, control
FIX = [("AK", "s", 2012, 2012, "S"), ("AK", "h", 2017, 2018, "S"),    # bipartisan coalitions
       ("CT", "s", 2017, 2018, "S"),                                  # 18-18, shared
       ("NY", "s", 2013, 2014, "S"), ("NY", "s", 2017, 2018, "S"),    # Republicans with the Independent Democratic Conference
       ("WA", "s", 2013, 2014, "S"), ("WA", "s", 2017, 2017, "S"),    # Majority Coalition Caucus, Democrats had more seats
       ("VA", "s", 2014, 2014, "R")]                                  # changed hands in June
C = {ab: {"s": {}, "h": {}} for ab in ST}
ws = openpyxl.load_workbook(os.path.join(SRC, "klarner", "Partisan_Balance_For_Use2011_06_09b.xlsx"), read_only=True).worksheets[0]
it = ws.iter_rows(values_only=True); head = {str(h): i for i, h in enumerate(next(it))}
for r in it:
    if not r[0] or not Y0 <= int(r[0]) <= 2011: continue
    for c, col in (("s", "sen_cont_alt"), ("h", "hs_cont_alt")):
        v = r[head[col]]
        if v is not None: C[AB[r[head["state"]]]][c][int(r[0])] = "D" if v == 1 else "R" if v == 0 else "S"
for line in open(os.path.join(SRC, "ballotpedia_1992_2026.txt"), encoding="utf-8"):
    n, v, _ = line.strip().split(":"); v = re.sub(r"\[\d+\]", "", v).upper().split("/")
    for y in range(2012, 2027):
        C[AB[n]]["s"][y], C[AB[n]]["h"][y] = v[1][y - 1992], v[2][y - 1992]
for ab, c, a, b, v in FIX:
    for y in range(a, b + 1): C[ab][c][y] = v
t = open(os.path.join(SRC, "us_states.wiki"), encoding="utf-8").read()
t = t[t.index("party control from Jan 3, 2027"):]; t = t[:t.index("Totals")]; G27 = {}
for b in t.split("|- align=center")[2:]:
    c = [x for x in b.strip().split("\n") if x.startswith("|")]
    n = re.search(r"\|([^|\]]+)\]\]", c[0]) if len(c) > 5 else None
    if not n: continue
    w = [re.sub(r".*?\}\} ?\|", "", x, count=1) for x in c[2:5]]; ab = AB[n[1]]; G27[ab] = w[0][0]
    for k, x in zip("sh", w[1:]): C[ab][k][2027] = {"D": "D", "R": "R", "C": "S"}.get(x[0], "N")
assert len(G27) == 50
for y in range(Y0, Y1 + 1):
    for c in "sh":
        C["NE"][c][y] = "N"
        if y < 1973: C["MN"][c][y] = "N"

def gov(ab, y):
    w = 2027.08 if y == 2027 else y + 0.5
    return next((x[2] for x in ST[ab]["g"] if x[0] <= w < x[1]), "V")
assert all(gov(ab, 2027) == G27[ab] for ab in ST), [ab for ab in ST if gov(ab, 2027) != G27[ab]]
POP = load("cty", "pop.json"); CY = POP["cy"]
def pop(name, y):
    v = POP["s"][name]
    if y >= CY[-1]: return v[-1]
    i = max(k for k in range(len(CY)) if CY[k] <= y); return v[i] + (v[i + 1] - v[i]) * (y - CY[i]) / (CY[i + 1] - CY[i])
out = {ab: {"g": "", "s": "", "h": ""} for ab in ST}; rows = []
for y in range(Y0, Y1 + 1):
    L, T, nl, nt = (collections.Counter() for _ in range(4)); tot = 0
    for ab in list(ST) + ["DC"]:
        p = pop(ST[ab]["n"] if ab != "DC" else "District of Columbia", y); tot += p
        if ab == "DC" or ST[ab]["a"] > y + 0.5:
            L["T"] += p; T["T"] += p
            if ab != "DC":
                for k in "gsh": out[ab][k] += "-"
            continue
        g, s, h = gov(ab, y), C[ab]["s"][y], C[ab]["h"][y]
        for k, v in zip("gsh", (g, s, h)): out[ab][k] += v
        l = "N" if s == "N" else s if s == h and s in "DR" else "S"
        f = "N" if l == "N" else l if l == g else "S"
        L[l] += p; T[f] += p; nl[l] += 1; nt[f] += 1
    pct = lambda c: {k: round(100 * v / tot, 3) for k, v in sorted(c.items())}
    rows.append({"y": y, "l": pct(L), "t": pct(T), "nl": dict(sorted(nl.items())), "nt": dict(sorted(nt.items()))})
json.dump({"y0": Y0, "rows": rows, "st": out}, open(os.path.join(SITE, "data", "legislatures.json"), "w", encoding="utf-8"), separators=(",", ":"))
for r in rows:
    if r["y"] in (1939, 1959, 1977, 1995, 2010, 2017, 2025, 2026, 2027): print(r)
