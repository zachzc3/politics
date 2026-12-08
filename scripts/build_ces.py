"""State-by-state vote of the swingometer's five groups, from the Cooperative Election Study: data/ces.json.

Usage: python -I scripts/build_ces.py <cumulative_2006-2025.dta> <site dir>

Source: Shiro Kuriwaki, "Cumulative CES Common Content", Harvard Dataverse, doi:10.7910/DVN/II2DB6 (V12, CC0 1.0):
cumulative_2006-2025.dta. Used: the 2016, 2020 and 2024 respondents who took the post-election wave, whose vote was
confirmed in the voter file (vv_turnout_gvm "Voted") and who said whom they voted for (voted_pres_party), weighted
with the post-election weight for validated voters (vvweight_post; 2016 has only weight_post).

Groups (race_h counts anyone with Hispanic origin as Hispanic): white without a four-year degree, white with one
(educ "4-Year" or "Post-Grad"), Black, Hispanic, and everyone else (Asian, Native American, Middle Eastern, mixed,
other).

For each year, group and state: the Democrat's share of the two-party vote and the third-party share of all votes.
Small samples are pulled toward a prior that counts as K respondents (effective sample size of the weighted sample,
Kish), on the log-odds of the shares: for white voters the census division (itself pulled toward the nation), for
Black, Hispanic and other voters the nation. So a group with hundreds of respondents in a state keeps its own number,
and a group with a handful takes mostly its region's or the country's.
build_swing.py uses only how far each state's group differs from the group nationally (on the log-odds); the national
level of each group stays the exit poll's.

Output: {"2024": {"GA": {"wnc": [dem two-party share, third-party share, effective n], ...}, ...}, ...}, plus the
national figure under "US" and each division's under "div:<name>".
"""
import json, math, os, sys
import pandas as pd

DTA, SITE = sys.argv[1], sys.argv[2]
YEARS = [2016, 2020, 2024]
K_DIV, K_ST = 60.0, 60.0
DIVISIONS = {
    "New England": "CT ME MA NH RI VT", "Middle Atlantic": "NJ NY PA", "East North Central": "IL IN MI OH WI",
    "West North Central": "IA KS MN MO NE ND SD", "South Atlantic": "DE DC FL GA MD NC SC VA WV",
    "East South Central": "AL KY MS TN", "West South Central": "AR LA OK TX", "Mountain": "AZ CO ID MT NV NM UT WY",
    "Pacific": "AK CA HI OR WA"}
DIV = {s: d for d, ss in DIVISIONS.items() for s in ss.split()}

cols = ["year", "st", "weight_post", "vvweight_post", "tookpost", "race_h", "educ", "voted_pres_party", "vv_turnout_gvm"]
import warnings
warnings.simplefilter("ignore")          # pandas warns that chunked categoricals may differ between chunks; values are kept as text
parts = []
for ch in pd.read_stata(DTA, columns=cols, chunksize=100000, convert_categoricals=True):
    ch = ch[ch["year"].isin(YEARS)].copy()
    for c in ("st", "race_h", "educ", "voted_pres_party", "vv_turnout_gvm"):
        ch[c] = ch[c].astype(str)
    parts.append(ch)
d = pd.concat(parts)
d = d[(d["vv_turnout_gvm"] == "Voted") & d["voted_pres_party"].isin(["Democratic", "Republican", "Third Party", "Other"])]
d["w"] = d["vvweight_post"].where(d["vvweight_post"].notna() & (d["vvweight_post"] > 0), d["weight_post"])
d = d[d["w"].notna() & (d["w"] > 0)]
col4 = d["educ"].isin(["4-Year", "Post-Grad"])
d["g"] = "ao"
d.loc[(d["race_h"] == "White") & ~col4, "g"] = "wnc"
d.loc[(d["race_h"] == "White") & col4, "g"] = "wc"
d.loc[d["race_h"] == "Black", "g"] = "b"
d.loc[d["race_h"] == "Hispanic", "g"] = "h"
d["D"] = (d["voted_pres_party"] == "Democratic").astype(float)
d["R"] = (d["voted_pres_party"] == "Republican").astype(float)
d["O"] = 1 - d["D"] - d["R"]

lg = lambda p: math.log(p / (1 - p))
sg = lambda x: 1 / (1 + math.exp(-x))


def stats(x):
    w = x["w"]; sw = w.sum()
    if sw <= 0:
        return None
    dem, rep, oth = (w * x["D"]).sum(), (w * x["R"]).sum(), (w * x["O"]).sum()
    n = sw * sw / (w * w).sum()
    two = (dem + 0.5) / (dem + rep + 1.0)          # a half vote each way keeps 0 and 1 off the log-odds scale
    return two, (oth + 0.05) / (sw + 0.1), n


def pool(own, prior, k):
    """own: (two-party share, third share, n) or None; prior: (two, third, n). Weighted on the log-odds."""
    if not own:
        return (prior[0], prior[1], 0.0)
    a = own[2] / (own[2] + k)
    two = sg(a * lg(min(max(own[0], 0.005), 0.995)) + (1 - a) * lg(prior[0]))
    oth = sg(a * lg(min(max(own[1], 0.001), 0.5)) + (1 - a) * lg(prior[1]))
    return (two, oth, own[2])


out = {}
for y in YEARS:
    dy = d[d["year"] == y]
    res = {"US": {}}
    for g, x in dy.groupby("g"):
        res["US"][g] = stats(x)
    divs = {}
    for (dv, g), x in dy.assign(div=dy["st"].map(DIV)).groupby(["div", "g"]):
        divs.setdefault(dv, {})[g] = pool(stats(x), res["US"][g], K_DIV)
    for dv, gs in divs.items():
        res["div:" + dv] = gs
    for st in sorted(DIV):
        res[st] = {}
        for g in ("wnc", "wc", "b", "h", "ao"):
            x = dy[(dy["st"] == st) & (dy["g"] == g)]
            # white voters differ most by region: their prior is the division. Black, Hispanic and other voters
            # differ less, and a division can mislead (Florida's Cuban Americans would set Georgia's Hispanics):
            # their prior is the nation
            prior = divs.get(DIV[st], {}).get(g, res["US"][g]) if g in ("wnc", "wc") else res["US"][g]
            res[st][g] = pool(stats(x) if len(x) else None, prior, K_ST)
    out[str(y)] = {k: {g: [round(float(v[0]), 4), round(float(v[1]), 4), round(float(v[2]), 1)] for g, v in gs.items()} for k, gs in res.items()}
    print(y, "voters", len(dy), "national two-party D:", {g: round(float(v[0]), 3) for g, v in res["US"].items()})

json.dump(out, open(os.path.join(SITE, "data", "ces.json"), "w", encoding="utf8"), separators=(",", ":"))
for st in ("GA", "CA", "AL", "VT", "TX", "PA"):
    print(st, {g: (v[0], float(v[2])) for g, v in out["2024"][st].items()})
