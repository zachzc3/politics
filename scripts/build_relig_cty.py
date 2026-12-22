"""County religious-group shares, 1906-2020, from church-membership censuses, for the American Shifts estimates.

Usage: python -I scripts/build_relig_cty.py <dl_arda> <site> <out.json>
<dl_arda> holds the Association of Religion Data Archives (ARDA, thearda.com) county files as Stata, named by year:
  1906.dta 1916.dta 1926.dta 1936.dta  U.S. Census of Religious Bodies, County Files (1906CENSCT .. 1936CENSCT)
  1952.dta 1971.dta 1980.dta 1990.dta  Churches and Church Membership in the United States (CMS52CNT .. CMS90CNT)
  2000.dta 2010.dta 2020.dta           U.S. Religion Census, Religious Congregations and Membership Study (RCMSCY, RCMSCY10, RCMSCY20)
Writes <out.json>: {year: {county FIPS: [population, catholic, jewish, lds, lutheran, baptist, methodist, oldline, pente,
orthodox, muslim, nocong]}}
(counts of members or adherents; "pente" is Pentecostal churches (Assemblies of God, Church of God and others;
the Black Church of God in Christ is left out), "orthodox" the Eastern and Oriental Orthodox churches (missing 1952-1990, -1), "muslim" the
Muslim estimates (2000 on; -1 before), "nocong" residents in no counted congregation (1971 on, when the counts include
children; -1 before); "baptist" and "methodist" leave out the historically Black denominations, which the
estimates cover through race; "oldline" is Presbyterian, Episcopal and Congregational / United Church of Christ).
1906-1952 count members (Catholics count all baptized, most Protestants only adults), 1971 on count adherents
(members plus their children), so shares are compared within a year, not across years. Jewish counts are missing in
1971-1990 and are carried between 1952 and 2000.
"""
import json
import os
import re
import sys
import warnings

import pandas as pd

warnings.simplefilter("ignore")
RAW, SITE, OUT = sys.argv[1:4]
YEARS = [1906, 1916, 1926, 1936, 1952, 1971, 1980, 1990, 2000, 2010, 2020]
YEARS = [y for y in YEARS if os.path.exists(os.path.join(RAW, f"{y}.dta"))]    # 2000 and 2020 are enough for add_shifts_2026.py
G = ["catholic", "jewish", "lds", "lutheran", "baptist", "methodist", "oldline", "pente", "orthodox", "muslim", "nocong"]
BLACK = r"black baptist|african|colored|negro|national baptist|progressive national|lott carey|zion|union american|black protestant|church of god in christ\b"
FAMILY = r"^\s*(evangelical protestant|mainline protestant|black protestant|catholic|orthodox|other|all denominations|total)\b"


FAMILIES = {"all denominations", "all denominations/groups", "mainline denominations", "evangelical denominations",
            "orthodox denominations", "other denominations", "evangelical protestant", "black protestant", "mainline protestant",
            "catholic", "orthodox", "other", "adjusted rates of adherence per 1000 population"}


def denom(name):
    if re.search(BLACK, name):
        return None
    if re.search(r"jewish|judaism", name):
        return "jewish"
    if re.search(r"muslim|islam", name):
        return "muslim"
    if re.search(r"orthodox(?! presbyterian)|armenian apostolic|armenian church|coptic", name):
        return "orthodox"
    if re.search(r"pentecost|assembl(y|ies) of god|church of god \(cleveland|church of god, cleveland|foursquare|church of god of prophecy", name):
        return "pente"
    if re.search(r"latter[- ]day|latter-d", name) and not re.search(r"reorganized|community of christ", name):
        return "lds"
    if re.search(r"roman catholic|^\s*catholic church|polish national catholic|lithuanian national catholic", name):
        return "catholic"
    if "lutheran" in name:
        return "lutheran"
    if "baptist" in name:
        return "baptist"
    if "methodist" in name:
        return "methodist"
    if re.search(r"presbyterian|protestant episcopal|^\s*(the )?episcopal church|congregational(?!.*(methodist|holiness))|united church of christ", name):
        return "oldline"
    return None


def count_vars(lab, y):
    """{variable: group}. 1906-1990: member / adherent counts ("Number of Members (1971)--CATHOLIC CHURCH--...");
    2000-2020: adherence rates per 1,000 people ("Catholic Church--Rates of adherence ..."), turned into counts."""
    out = {}
    for k, v in lab.items():
        lv = re.sub(r"^[A-Z0-9_]+_20\d\d\s+", "", v).lower()
        if y <= 1990:
            if not (("number of members" in lv) if y <= 1952 else ("number of adherents" in lv)):
                continue
            if "all denominations" in lv or "all members" in lv or "all adherents" in lv or "total" in lv.split("--")[0]:
                continue
            parts = lv.split("--")
            name = parts[1] if len(parts) > 1 else re.sub(r"^.*number of (members|adherents) of (the )?", "", lv)
        else:
            if "rate" not in lv or not re.search("adhere|aherence", lv):
                continue
            name = re.split(r"\s*--\s*|\s*-\s*rates", lv)[0].strip()
            if name in FAMILIES:
                continue
        g = denom(name.strip())
        if g:
            out[k] = g
    return out


def total_var(lab, y):
    """the all-denominations adherent count (1971-1990) or rate (2000-2020)"""
    for k, v in lab.items():
        lv = re.sub(r"^[A-Z0-9_]+_20\d\d\s+", "", v).lower()
        if y <= 1990 and re.search(r"total (number of )?adherents", lv) and re.search(r"all (denominations|adherents)", lv):
            return k
        if y >= 2000 and lv.startswith("all denominations") and "rate" in lv:
            return k
    return None


def norm(n):
    n = n.lower().replace("saint ", "st ").replace("st. ", "st ").replace("ste. ", "ste ")
    n = re.sub(r",.*$", "", n)
    n = re.sub(r"\b(county|parish|borough|city and borough|census area|municipality)\b", "", n)
    return re.sub(r"[^a-z]", "", n)


geo = json.load(open(os.path.join(SITE, "data", "geo.json"), encoding="utf8"))
byname = {}
for g in geo["objects"]["counties"]["geometries"]:
    p = g["properties"]
    byname[(p["i"][:2], norm(p["n"]))] = p["i"]
pop = json.load(open(os.path.join(SITE, "data", "cty", "pop.json"), encoding="utf8"))
CY = pop["cy"]


def pop_at(f, y):
    s = pop["c"].get(f)
    if not s:
        return 0
    for i in range(len(CY) - 1):
        if CY[i] <= y <= CY[i + 1]:
            a, b = s[i] or s[i + 1] or 0, s[i + 1] or s[i] or 0
            return a + (b - a) * (y - CY[i]) / (CY[i + 1] - CY[i])
    return s[-1]


res = {}
for y in YEARS:
    r = pd.io.stata.StataReader(os.path.join(RAW, f"{y}.dta"))
    lab = r.variable_labels()
    d = pd.read_stata(os.path.join(RAW, f"{y}.dta"), convert_categoricals=False)
    cv = count_vars(lab, y)
    tv = total_var(lab, y) if y >= 1971 else None
    cols = {c: d[c] for c in d.columns}
    out, miss = {}, 0
    for i in range(len(d)):
        row = {c: cols[c].iloc[i] for c in ("fipst", "fipcnt", "cntyname", "stcode", "ccode", "cname", "fips", "fip", "totpop", "POP2020", "POP2010", "POP200") if c in cols}
        if y <= 1936:
            st = "%02d" % int(row["fipst"])
            f = byname.get((st, norm(str(row["cntyname"]))))
            if not f and row["fipcnt"] == row["fipcnt"]:
                f = "%s%03d" % (st, 2 * int(row["fipcnt"]) - 1)
        elif y == 1952:
            st = "%02d" % int(row["stcode"])
            f = byname.get((st, norm(str(row["cname"])))) or "%s%03d" % (st, int(row["ccode"]))
        else:
            fv = row.get("fips", row.get("fip"))
            if fv != fv:
                continue
            f = "%05d" % int(fv)
        if f not in pop["c"]:
            miss += 1
            continue
        pp = next((float(v) for v in (row.get("totpop"), row.get("POP%d" % y), row.get("POP200") if y == 2000 else None) if v is not None and v == v and float(v) > 0), None) or pop_at(f, y)
        vals = [0.0] * len(G)
        for k, g in cv.items():
            v = cols[k].iloc[i]
            if v == v:
                vals[G.index(g)] += float(v) * (pp / (100 if y == 2020 else 1000) if y >= 2000 else 1)
        if tv:
            t = cols[tv].iloc[i]
            t = float(t) * (pp / (100 if y == 2020 else 1000) if y >= 2000 else 1) if t == t else 0.0
            vals[G.index("nocong")] = max(0.0, float(pp or 0) - t)
        o = out.setdefault(f, [0.0] * (len(G) + 1))
        o[0] += float(pp or 0)
        for j, v in enumerate(vals):
            o[j + 1] += v
    res[y] = {f: [round(x) for x in v] for f, v in out.items()}
    for v in res[y].values():
        if y < 2000:
            v[1 + G.index("muslim")] = -1
        if y < 1971:
            v[1 + G.index("nocong")] = -1
        if 1952 <= y <= 1990:    # the 1952-1990 counts leave out most Orthodox churches
            v[1 + G.index("orthodox")] = -1
    tot = [sum(v[j] for v in out.values()) for j in range(len(G) + 1)]
    print(y, len(out), "counties,", miss, "unmatched; US shares:", " ".join(f"{g} {t / tot[0] * 100:.1f}" for g, t in zip(G, tot[1:]) if t >= 0), flush=True)
# 1906-1926 counted only Jewish heads of families: keep each county's share of the nation's Jews, scaled to the
# American Jewish Year Book estimates of the Jewish share of the population (1907 2.0%, 1917 3.3%, 1927 3.6%)
for y, sh in ((1906, 0.020), (1916, 0.033), (1926, 0.036)):
    if y not in res:
        continue
    tj = sum(v[2] for v in res[y].values()); tp = sum(v[0] for v in res[y].values())
    for v in res[y].values():
        v[2] = round(v[2] / tj * sh * tp) if tj else 0
# 2010 and 2020 count only synagogue adherents (about a third of Jews): carry the 2000 Jewish Estimate shares forward
for y in (2010, 2020):
    if y not in res:
        continue
    for f, v in res[y].items():
        b = res[2000].get(f)
        v[2] = round(b[2] / b[0] * v[0]) if b and b[0] else v[2]
# Jewish counts missing 1971-1990: carry each county's 1952 and 2000 shares across
for y in (1971, 1980, 1990):
    if y not in res:
        continue
    w = (y - 1952) / (2000 - 1952)
    for f, v in res[y].items():
        a, b = res[1952].get(f), res[2000].get(f)
        sa = a[2] / a[0] if a and a[0] else None
        sb = b[2] / b[0] if b and b[0] else None
        s = sa if sb is None else sb if sa is None else sa + (sb - sa) * w
        v[2] = round((s or 0) * v[0])
json.dump(res, open(OUT, "w", encoding="utf8"), separators=(",", ":"))
