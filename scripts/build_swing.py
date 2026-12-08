"""Data for the 2024 swingometer (swing.html): data/swing.json.

Usage: python -I scripts/build_swing.py <year: 2024|2020|2016> <CPS Table 4b for that year> <acsdt5y2024-c15002h.dat> <site dir> <CVAP County.csv>

2024 writes data/swing.json, other years data/swing_<year>.json. The notes below describe 2024; 2020 and 2016 differ as listed after them.

Five groups of citizens 18 and over: white (non-Hispanic) without a four-year degree, white with one, Black, Hispanic,
and Asian or other. For each state:
- citizens in each group: Census Bureau, Current Population Survey November 2024 Voting and Registration Supplement,
  Table 4b (https://www2.census.gov/programs-surveys/cps/tables/p20/587/vote04b_2024.xlsx; public domain). "Asian or
  other" is Asian alone plus everyone not in the other four rows. White citizens are split by degree with the share of
  non-Hispanic white adults 25+ holding a bachelor's degree, from the American Community Survey 2020-2024 5-year table
  C15002H (https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/).
- turnout: the CPS group rates, with small groups pulled toward the national rate for that group (scaled by the state's
  overall rate); college whites vote at 1.38 times the rate of other whites (CPS Table 5: 79.1% of citizens with a
  bachelor's degree voted, 57.2% of those without). Then every group in the state is scaled by one factor so the votes
  add up to the state's real 2024 total.
- vote: each group starts from the 2024 national exit poll, moved by how far that group in the state votes from the
  same group nationally in the Cooperative Election Study (data/ces.json, scripts/build_ces.py); the national exit poll (National Election Pool / Edison Research, as published by NBC News, CNN and CBS
  News; Roper Center "How Groups Voted in 2024"): white non-college Harris 32, Trump 66; white college 53/45;
  Black 86/13; Hispanic 51/46; Asian 55/40 and other 41/55 (3% of voters each), combined here as 48/47.5. Each state then
  gets one offset on the log-odds of Harris's two-party share (full strength for white voters, 0.8 for Hispanic and Asian
  or other, 0.4 for Black voters, whose vote varies less from state to state), solved so the state comes out exactly
  as it really voted; third-party shares are scaled the same way to match.
Counties: citizens 18+ by race and Hispanic origin from the Census Bureau's CVAP special tabulation from the ACS
2020-2024 5-year estimates (County.csv in https://www2.census.gov/programs-surveys/decennial/rdo/datasets/2024/2024-cvap/
CVAP_2020-2024_ACS_csv_files.zip; public domain), white citizens split by the county's C15002H degree share. Each county
starts from its state's group turnout and vote, then gets one turnout factor, one third-party factor and one vote offset
(same weights as above) so it comes out exactly as it really voted (county results as on the 2024 page).
Maine's and Nebraska's districts (Wikipedia's state pages, from the Maine Secretary of State and Nebraska Secretary of State
canvasses) move with their state's two-party margin.

2020 and 2016: results, counties and electoral votes from data/h/<year>.json and data/studio/<year>.json (2016 counts every
elector as pledged, 306-232). CPS Table 4b for November 2020 (p20_585_table04b.xlsx) and 2016 (p20_580_table04b.xlsx),
which name the state only on its first row. CVAP from the ACS 2016-2020 and 2012-2016 tabulations (CVAP_2016-2020_ACS_csv_files.zip,
CVAP_2012-2016_ACS_csv_files.zip). White college shares and the college turnout ratio stay at 2024's. Exit polls: 2020 from
NBC News and the Roper Center; 2016 by race from the Roper Center, white voters by education as reported by Pew Research
Center (no share of voters given for those two groups). 2016 districts: Maine's certificate of ascertainment and the
Nebraska Secretary of State's 2016 canvass book.
"""
import json, math, os, sys
import openpyxl

YEAR, CPS, ACS, SITE, CVAP = sys.argv[1:6]
GROUPS = [["wnc", "White, no college degree"], ["wc", "White, college graduate"], ["b", "Black"], ["h", "Hispanic or Latino"], ["ao", "Asian and other"]]
# Democrat, Republican, share of voters (None where the source gives no share)
EXITS = {
    "2024": {"wnc": (0.32, 0.66, 0.38), "wc": (0.53, 0.45, 0.33), "b": (0.86, 0.13, 0.11), "h": (0.51, 0.46, 0.11), "ao": (0.48, 0.475, 0.06)},
    "2020": {"wnc": (0.32, 0.67, 0.35), "wc": (0.51, 0.48, 0.32), "b": (0.87, 0.12, 0.13), "h": (0.65, 0.32, 0.13), "ao": (0.58, 0.375, 0.08)},
    "2016": {"wnc": (0.28, 0.67, None), "wc": (0.45, 0.49, None), "b": (0.89, 0.08, 0.12), "h": (0.66, 0.28, 0.11), "ao": (0.61, 0.31, 0.07)},
}
EXIT = EXITS[YEAR]
# men and women, all races: (Democrat, Republican, share of voters), Roper Center "How Groups Voted" (CBS News exit poll for
# 2024 and 2020, Edison Research / NEP for 2016). No source gives sex within race and education, so every group gets the
# same gap between its men and women (the overall gap, on the log-odds of the two-party share).
SEX = {"2024": {"m": (0.43, 0.55, 0.47), "f": (0.53, 0.45, 0.53)},
       "2020": {"m": (0.45, 0.53, 0.48), "f": (0.57, 0.42, 0.52)},
       "2016": {"m": (0.41, 0.52, 0.48), "f": (0.54, 0.41, 0.52)}}[YEAR]
_lg = lambda x: math.log(x / (1 - x))
GAP = _lg(SEX["f"][0] / (SEX["f"][0] + SEX["f"][1])) - _lg(SEX["m"][0] / (SEX["m"][0] + SEX["m"][1]))
WEIGHT = {"wnc": 1, "wc": 1, "b": 0.4, "h": 0.8, "ao": 0.8}
RATIO = 0.791 / 0.572
DISTRICTS = {   # [state FIPS, name, Democrat, Republican, other]
    "2024": [["23", "ME-1", 258863, 165214, 9632], ["23", "ME-2", 176789, 212763, 8114],
             ["31", "NE-1", 136153, 177666, 6375], ["31", "NE-2", 163541, 148905, 6200], ["31", "NE-3", 70301, 238245, 4796]],
    "2020": [["23", "ME-1", 266376, 164045, 12691], ["23", "ME-2", 168696, 196692, 10961],
             ["31", "NE-1", 132261, 180290, 9335], ["31", "NE-2", 176468, 154377, 8821], ["31", "NE-3", 65854, 222179, 6798]],
    "2016": [["23", "ME-1", 212774, 154384, 26155], ["23", "ME-2", 144817, 181177, 26195],
             ["31", "NE-1", 100132, 158642, 23588], ["31", "NE-2", 131030, 137564, 23086], ["31", "NE-3", 53332, 199755, 17173]],
}[YEAR]
OUT = "swing.json" if YEAR == "2024" else f"swing_{YEAR}.json"
# How far each state's group votes from the same group nationally, from the Cooperative Election Study
# (data/ces.json, built by scripts/build_ces.py): the difference on the log-odds of the Democrat's two-party share.
CES = json.load(open(os.path.join(SITE, "data", "ces.json"), encoding="utf8")).get(YEAR) if os.path.exists(os.path.join(SITE, "data", "ces.json")) else None


def ces_dev(po, g):
    if not CES or po not in CES:
        return 0.0
    lg = lambda p: math.log(p / (1 - p))
    return lg(CES[po][g][0]) - lg(CES["US"][g][0])

if YEAR == "2024":
    RES = json.load(open(os.path.join(SITE, "data", "results.json"), encoding="utf8"))
else:   # the Past Elections data: states by name [R, D, other], counties in the map's properties; EVs from the studio file
    H = json.load(open(os.path.join(SITE, "data", "h", YEAR + ".json"), encoding="utf8"))
    ST = json.load(open(os.path.join(SITE, "data", "studio", YEAR + ".json"), encoding="utf8"))
    GEO = json.load(open(os.path.join(SITE, "data", "geo.json"), encoding="utf8"))
    fips = {g["properties"]["n"]: g["properties"]["i"] for g in GEO["objects"]["states"]["geometries"]}
    ev = {r[0]: (r[1], r[3]) for r in ST["st"]}
    RES = {"states": {}, "counties": {}}
    for n, (r, d, o) in H["st"].items():
        RES["states"][fips[n]] = {"n": n, "po": ev[n][0], "ev": ev[n][1], "R": r, "D": d, "T": r + d + o}
    for g in H["topo"]["objects"]["c"]["geometries"]:
        if "v" not in g["properties"]: continue
        r, d, o = g["properties"]["v"]
        RES["counties"][g["properties"]["f"]] = {"n": g["properties"]["n"], "R": r, "D": d, "T": r + d + o}

name_to_fips = {s["n"].upper(): f for f, s in RES["states"].items()}
name_to_fips["DIST. OF COL."] = "11"; name_to_fips["DISTRICT OF COLUMBIA"] = "11"
cps = {}
ws = openpyxl.load_workbook(CPS, read_only=True, data_only=True).worksheets[0]
st = None
for row in ws.iter_rows(values_only=True):   # 2016/2020 tables name the state only on its first row
    if not row or row[1] is None: continue
    if isinstance(row[0], str) and row[0].strip(): st = row[0].strip().upper()
    if st == "US": st = "UNITED STATES"
    if not st: continue
    k = str(row[1]).strip().replace("Hispanic (of any race)", "Hispanic (any race)")
    if st != "UNITED STATES" and st not in name_to_fips: continue
    cit, voted = row[3], row[9]
    num = lambda x: x if isinstance(x, (int, float)) else 0   # "-" or "B": too few in the sample
    cps.setdefault(st, {})[k] = (num(cit) * 1000, num(voted) * 1000)
missing = [n for n in name_to_fips if n not in cps and n != "DISTRICT OF COLUMBIA"]
assert not [n for n in missing if n != "DIST. OF COL."], missing

col, ccol = {}, {}
for line in open(ACS, encoding="latin1"):
    if line.startswith("0400000US") or line.startswith("0500000US"):
        p = line.split("|")
        if int(p[1]) <= 0: continue
        (col if p[0][:3] == "040" else ccol)[p[0][9:]] = (int(p[11]) + int(p[21])) / int(p[1])   # E006 + E011 over E001


def rows(st):
    d = cps[st]
    tot, wnh, b, h, a = (d[k] for k in ("Total", "White non-Hispanic alone", "Black alone", "Hispanic (any race)", "Asian alone"))
    oth = max(0, tot[0] - wnh[0] - b[0] - h[0] - a[0]), max(0, tot[1] - wnh[1] - b[1] - h[1] - a[1])
    return tot, wnh, b, h, (a[0] + oth[0], a[1] + oth[1])


def sexsplit(st):   # men's share of citizens, and women's turnout rate over men's (CPS Table 4b; national figures if missing)
    d = cps[st] if cps[st].get("Male", (0, 0))[1] > 0 and cps[st].get("Female", (0, 0))[1] > 0 else cps["UNITED STATES"]
    (mc, mv), (fc, fv) = d["Male"], d["Female"]
    return [round(mc / (mc + fc), 4), round((fv / fc) / (mv / mc), 4)]


US = rows("UNITED STATES")
nat_rate = US[0][1] / US[0][0]
nat_g = [x[1] / x[0] for x in US[1:]]   # white NH, Black, Hispanic, Asian+other
sig = lambda x: 1 / (1 + math.exp(-x))
logit = lambda p: math.log(p / (1 - p))

out = {}
for st, f in sorted(name_to_fips.items(), key=lambda x: x[1]):
    if st not in cps or f in out: continue
    s = RES["states"][f]
    tot, *grp = rows(st)
    rate = tot[1] / tot[0]
    t4 = []
    for (c, v), ng in zip(grp, nat_g):
        prior = ng * rate / nat_rate
        w = c / (c + 300000)
        t4.append(w * (v / c if c else prior) + (1 - w) * prior)
    fc = col[f]
    cit = [grp[0][0] * (1 - fc), grp[0][0] * fc, grp[1][0], grp[2][0], grp[3][0]]
    tn = t4[0] / (fc * RATIO + 1 - fc)
    t = [tn, tn * RATIO] + t4[1:]
    T = s["T"]
    for _ in range(20):   # scale turnout to the real total, keeping every rate under 97%
        k = T / sum(c * x for c, x in zip(cit, t))
        t = [min(0.97, x * k) for x in t]
    votes = [c * x for c, x in zip(cit, t)]
    O = T - s["R"] - s["D"]
    o0 = [1 - EXIT[g][0] - EXIT[g][1] for g, _ in GROUPS]
    ko = O / sum(v * o for v, o in zip(votes, o0))
    o = [min(0.5, x * ko) for x in o0]
    L = [logit(EXIT[g][0] / (EXIT[g][0] + EXIT[g][1])) + ces_dev(s["po"], g) for g, _ in GROUPS]
    lo, hi = -6.0, 6.0
    for _ in range(80):   # the state's offset, so Harris's votes come out right
        dlt = (lo + hi) / 2
        H = sum(v * (1 - oo) * sig(l + WEIGHT[g] * dlt) for v, oo, l, (g, _) in zip(votes, o, L, GROUPS))
        lo, hi = (dlt, hi) if H < s["D"] else (lo, dlt)
    hs = [(1 - oo) * sig(l + WEIGHT[g] * dlt) for oo, l, (g, _) in zip(o, L, GROUPS)]
    out[f] = {"po": s["po"], "n": s["n"], "ev": s["ev"], "c": [round(x) for x in cit], "t": [round(x, 4) for x in t],
              "h": [round(x, 4) for x in hs], "o": [round(x, 4) for x in o], "off": round(dlt, 3), "R": s["R"], "D": s["D"], "T": T,
              "sx": sexsplit(st)}
import csv
cv = {}
for r in csv.DictReader(open(CVAP, encoding="latin1")):
    r = {k.lower(): v for k, v in r.items()}
    if r["geoid"][:3] != "050": continue
    cv.setdefault(r["geoid"][-5:], {})[int(r["lnnumber"])] = float(r["cvap_est"] or 0)
cty, skipped = {}, []
for f, c in RES["counties"].items():
    st = out.get(f[:2]); x = cv.get(f)
    if not st or not x or not c.get("T") or f.startswith("02"):   # Alaska reports by house district, not borough
        skipped.append(f); continue
    tot, wnh, blk, hsp = x[1], x[7], x[5], x[13]
    fc = ccol.get(f, col[f[:2]])
    cit = [wnh * (1 - fc), wnh * fc, blk, hsp, max(0, tot - wnh - blk - hsp)]
    T, D, O = c["T"], c["D"], c["T"] - c["R"] - c["D"]
    k = 1.0
    for _ in range(40):
        V = sum(ci * min(0.98, t * k) for ci, t in zip(cit, st["t"]))
        if V <= 0: break
        k = min(50.0, k * T / V)
    votes = [ci * min(0.98, t * k) for ci, t in zip(cit, st["t"])]
    if sum(votes) <= 0:
        skipped.append(f); continue
    base_o = sum(v * o for v, o in zip(votes, st["o"]))
    ko = O / base_o if base_o else 1
    o = [min(0.5, x * ko) for x in st["o"]]
    L = [logit(h / (1 - oo)) for h, oo in zip(st["h"], st["o"])]
    lo, hi = -10.0, 10.0
    for _ in range(80):
        dlt = (lo + hi) / 2
        Hh = sum(v * (1 - oo) * sig(l + WEIGHT[g] * dlt) for v, oo, l, (g, _) in zip(votes, o, L, GROUPS))
        lo, hi = (dlt, hi) if Hh < D else (lo, dlt)
    cty[f] = [round(x) for x in cit] + [round(k, 4), round(ko, 3), round(dlt, 3)]
print("counties", len(cty), "skipped", len(skipped), skipped[:12])
json.dump({"y": int(YEAR), "sex": {"exit": SEX, "gap": round(GAP, 4)}, "groups": [{"k": g, "n": n, "exit": EXIT[g], "w": WEIGHT[g]} for g, n in GROUPS], "states": out, "counties": cty,
           "districts": DISTRICTS}, open(os.path.join(SITE, "data", OUT), "w", encoding="utf8"), separators=(",", ":"))

# check: the baseline reproduces 2024, and how the national groups come out
nat = [[0, 0, 0] for _ in GROUPS]
for f, d in out.items():
    for i in range(5):
        v = d["c"][i] * d["t"][i]; nat[i][0] += v; nat[i][1] += v * d["h"][i]; nat[i][2] += d["c"][i]
    H = sum(d["c"][i] * d["t"][i] * d["h"][i] for i in range(5)); V = sum(d["c"][i] * d["t"][i] for i in range(5))
    if abs(H - d["D"]) > 200 or abs(V - d["T"]) > 200: print("off", d["po"], H - d["D"], V - d["T"])
V = sum(x[0] for x in nat)
for (g, n), (v, h, c) in zip(GROUPS, nat):
    print(f"{n:28s} share of voters {v / V:.3f} (exit {EXIT[g][2]})  Harris {h / v:.3f} (exit {EXIT[g][0]})  turnout {v / c:.3f}")
print(sorted((d["off"], d["po"]) for d in out.values())[:3], sorted((d["off"], d["po"]) for d in out.values())[-3:])
