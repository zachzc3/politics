"""American Shifts: how groups voted, estimated from county results and county populations (ecological inference).

Usage: python -I scripts/build_shifts.py <nhgis_csv_dir> <relig_cty.json> <site> [<nhgis_origin_csv_dir> [<nhgis_ts_csv_dir>]]
<nhgis_csv_dir>: an IPUMS NHGIS extract (CSV, county level) holding these source tables
  1830 NT13 Race; 1840 NT25 Race/Slave Status; 1850 NT6 Race/Slave Status, NT40 Nativity; 1860 NT6 Race and Slave
  Status, NT8 Nativity by Race; 1870 NT4 Race, NT8 Place of Birth; 1880 NT4 Race, NT51 Place of Birth; 1890 NT6
  Race/Nativity by Sex, NT46 Foreign-born by Country of Birth; 1900 NT4 Nativity by Sex, NT7 Non-White by Race by Sex,
  NT25 Foreign-Born by Country of Birth; 1910 NT8 White by Nativity, NT11 Race by Sex, NT43 Foreign-born White by
  Country of Birth; 1920 NT5 Race/Nativity by Sex, NT32; 1930 NT5, NT28; 1940 NT6, NT17; 1950 NT6, NT26; 1960 NT3
  Foreign Stock by Nation of Origin, NT13 Sex by Race
  and the nominal time series A00 Total Population (1790-2020), B18 Race, A35 Hispanic origin, AT5 Nativity (1970-2020).
<nhgis_origin_csv_dir>: a second NHGIS extract (CSV, county) with the origin tables: 1910 NT44 Native-born White of
  Foreign Parentage by Country of Birth of Parents; 1970 Count 4Pb NT22 Nativity by Country of Origin (foreign stock);
  1980 STF 4Pa NTPA15 Ancestry; 1990 STF 3 NP33 and NP34 (first and second ancestry); 2000 SF 3a NPCT018B (ancestries
  tallied); ACS 5-year B04006 People Reporting Ancestry for 2008-2012, 2012-2016, 2016-2020 and 2020-2024.
  Origin is then: immigrants and their US-born children (counted in 1910, 1960 and 1970; for 1870-1950 the
  immigrants by country, scaled by each county's 1910 ratio of children to immigrants, moving to the national 1960
  ratio); self-reported ancestry, first and second answers (1980 on).
<nhgis_ts_csv_dir>: a third NHGIS extract (CSV, county, time series): AT5 Persons by Nativity and A36 Persons by
  Hispanic or Latino Origin [6], for 1970-2000 and the ACS 5-year periods 2008-2012, 2012-2016, 2016-2020, 2020-2024.
  It gives all immigrants (born abroad) after 1960 and Mexican origin from 1980.
<relig_cty.json>: output of scripts/build_relig_cty.py (ARDA church-membership censuses, 1906-2020).
Writes <site>/data/shifts.json.

Method. For each election (president 1848-2024; Senate and governor 1914-2024, all races of a year pooled), county
Democratic shares of the two-party vote are regressed on county group shares of the population, with a separate
intercept for each state (or race), weighted by votes cast, with a light ridge penalty. A group's estimate is the
fitted Democratic share of an all-group county, averaged over the states where the group lives. Ranges are the 10th-90th
percentile over 40 resamples of states. Two separate models are fitted, because church membership and ancestry overlap:
"race and origin" (Black, Hispanic, Asian, immigrant origins) and "religion" (church families, with Black and Hispanic
shares as controls, so Catholic is roughly white Catholics). Black residents are counted as voters outside the former
Confederacy from 1868, and everywhere from 1868 to 1888 and from 1966 on; elsewhere the other groups' shares are taken
of the non-Black population. Group shares are of all residents, not of voters, and between censuses they are
interpolated by county.
"""
import csv
import glob
import json
import os
import re
import sys

import numpy as np

NH, RELIG, SITE = sys.argv[1:4]
NH2 = sys.argv[4] if len(sys.argv) > 4 else None
NH3 = sys.argv[5] if len(sys.argv) > 5 else None
OUT = os.path.join(SITE, "data", "shifts.json")
SOUTH = {"01", "05", "12", "13", "22", "28", "37", "45", "47", "48", "51"}
ABBR = {}

# ---------- census shares ----------
# origin groups, first match wins (so "Poland (Russian)" is Polish and "Scotch-Irish" is British)
ORIG_RX = [
    ("british", r"scotch-irish|scotchirish|england|english|scotland|scottish|scotch|wales|welsh|united kingdom|great britain|british|cornish|manx|canada \(english\)|canada \(other\)|canada - other|newfoundland|^canada$|canada and newfoundland"),
    ("german", r"german|^prussia|bavaria|baden|hesse|wurtemberg|luxem"),
    ("polish", r"poland|polish"),
    ("irish", r"ireland|irish|eire"),
    ("scand", r"norw|swed|denmark|danish|finland|finnish|scandinavian|iceland"),
    ("italian", r"ital|sicil"),
    ("easteur", r"russia|u\.s\.s\.r|austria|hungar|bohemia|czech|slovak|lithuania|latvia|yugoslav|rumania|romania|serbia|montenegro|bulgaria|ukrain|croatia|sloven|rusyn|carpatho|slavic"),
    ("mexican", r"mexic"),
]
ORIG = {g: rx for g, rx in ORIG_RX}
HSUB = ["cuban", "prican"]    # Hispanic origins besides Mexican, from 1980


def orig_of(name):
    n = name.lower().strip()
    for g, rx in ORIG_RX:
        if re.search(rx, n):
            return g
    return None


def codebook(path):
    """{variable: (table title, label)}"""
    out, table = {}, ""
    for line in open(path, encoding="latin-1"):
        m = re.match(r"\s*Table \d+:\s+(.*)", line)
        if m:
            table = m.group(1).strip()
            continue
        m = re.match(r"\s+([A-Z0-9]{3}[A-Z0-9]*\d{3,4}):\s+(.*)", line)
        if m:
            out[m.group(1)] = (table, m.group(2).strip())
    return out


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


CENSUS = {}  # year -> fips -> dict
for path in sorted(glob.glob(os.path.join(NH, "*_ds*_county.csv"))):
    y = int(re.search(r"_(\d{4})_county\.csv$", path).group(1))
    cb = codebook(path.replace(".csv", "_codebook.txt"))
    rows = CENSUS.setdefault(y, {})
    for r in csv.DictReader(open(path, encoding="latin-1")):
        st, co = r["STATEA"][:2], r["COUNTYA"][:3]
        if not (st.isdigit() and co.isdigit()):
            continue
        f = st + co
        d = rows.setdefault(f, {"pop": 0.0, "white": 0.0, "black": 0.0, "fb": 0.0, "fbo": {}})
        for k, v in r.items():
            if k not in cb:
                continue
            t, lab = cb[k]
            t, l, x = t.lower(), lab.lower(), num(v)
            if t in ("race", "race/slave status", "race and slave status", "race by sex", "sex by race",
                     "race/nativity by sex", "race/nativity", "sex by race/nativity", "non-white population by race by sex"):
                if re.search(r"(^|>> )white", l):
                    d["white"] += x
                    if "foreign-born" in l and y >= 1890:
                        d["fb"] += x
                elif re.search(r"non-?white|free colored|slave|colored|negro|black", l) and not re.search(r"other colored|indian|chinese|japanese|filipino|other races|^other|half breed|asiatic", l):
                    d["black"] += x
                d["pop"] += x
            elif t == "total white population" and y == 1900:
                d["white"] += x
            elif t in ("nativity", "nativity by sex") and y in (1850, 1900) and "out of the country" in l or (t == "nativity by sex" and "foreign" in l):
                d["fb"] += x
            elif t == "nativity by race" and "foreign" in l:
                d["fb"] += x
            elif t == "place of birth" and l.startswith("foreign-born"):
                d["fb"] += x
                o = l.split(":", 1)[1].strip()
                g = orig_of(o)
                if g:
                    d["fbo"][g] = d["fbo"].get(g, 0) + x
            elif "country of birth" in t or "nation of origin" in t:
                if y == 1960 and "not reported" in l:
                    continue
                if y in (1930, 1950, 1960) or y == 1910:
                    pass
                g = orig_of(l)
                if g:
                    d["fbo"][g] = d["fbo"].get(g, 0) + x
                if y == 1960:
                    d["fb"] += x
            elif t == "white population by nativity" and l.startswith("foreign"):
                d["fb"] += x
        if y == 1900:
            d["pop"] = d["white"] + d["pop"]  # non-white table plus whites
# 1970-2020 and total population from the time series
for r in csv.DictReader(open(glob.glob(os.path.join(NH, "*_ts_nominal_county.csv"))[0], encoding="latin-1")):
    st, co = (r.get("STATEFP") or "")[:2], (r.get("COUNTYFP") or "")[:3]
    if not (st.isdigit() and co.isdigit()):
        continue
    f = st + co
    for y in range(1790, 2021, 10):
        p = num(r.get(f"A00AA{y}"))
        if not p:
            continue
        d = CENSUS.setdefault(y, {}).setdefault(f, {"pop": 0.0, "white": 0.0, "black": 0.0, "fb": 0.0, "fbo": {}})
        d["tot"] = p
        if y >= 1970:
            d["black"] = num(r.get(f"B18AB{y}"))
            d["hisp"] = num(r.get(f"A35AA{y}"))
            fb = r.get(f"AT5AB{y}")
            d["fb"] = num(fb) if fb not in (None, "") else None
YEARS = sorted(y for y in CENSUS if y >= 1830)
# shares per census year
SH = {}
for y in YEARS:
    out = SH[y] = {}
    for f, d in CENSUS[y].items():
        p = d.get("tot") or d["pop"]
        if d["black"] > 0.98 * p:      # the race table and the total disagree (or a territory's race table): use the larger
            p = max(p, d["pop"])
        if not p or p < 50:
            continue
        s = {"black": min(0.98, d["black"] / p)}
        if 1850 <= y <= 1960 and d["fb"] is not None:
            s["immig"] = min(1, d["fb"] / p)
        if y >= 1870 and y <= 1960:
            for g in ORIG:
                s[g] = d["fbo"].get(g, 0) / p
        if y >= 1970:
            s["hisp"] = min(1, d["hisp"] / p)
        s["_p"] = p
        out[f] = s
# all immigrants (born abroad), 1850 on: census counts to 2000 (time series AT5 from 1970), then the ACS
NSH = {y: {f: {"fbs": v["immig"]} for f, v in SH[y].items() if "immig" in v} for y in YEARS if 1850 <= y <= 1950}
# (1960 counted immigrants only together with their children: interpolate 1950-1970)
for y in (1970, 1980, 1990, 2000):
    NSH[y] = {f: {"fbs": min(1, d["fb"] / (d.get("tot") or d["pop"]))} for f, d in CENSUS.get(y, {}).items()
              if d.get("fb") is not None and (d.get("tot") or d["pop"])}

for p in glob.glob(os.path.join(SITE, "data", "cty", "[0-9][0-9].json")):
    for f, v in json.load(open(p, encoding="utf8")).items():
        for i, y in enumerate((2000, 2010, 2020)):
            r = v.get("r")
            if r and i < len(r) and r[i] and r[i][0] and f in SH.get(y, {}):
                SH[y][f]["asian"] = (r[i][5] + r[i][6]) / r[i][0]
# ---------- origin: birthplace, parents' birthplace, ancestry ----------
OSH = {y: {f: {g: v[g] for g in ORIG if g in v} for f, v in SH[y].items()} for y in YEARS if 1870 <= y <= 1960}
ACSY = {"20125": 2010, "20165": 2014, "20205": 2018, "20245": 2022}


def load_origin(d):
    counts = {}
    for path in sorted(glob.glob(os.path.join(d, "*_county.csv"))):
        tag = re.search(r"_ds(\d+)_(\d+)_county\.csv$", path)
        ds, yk = tag.group(1), tag.group(2)
        y = ACSY.get(yk, int(yk[:4]))
        if ds == "107":          # 1980 STF 3 has single ancestries only; STF 4Pa (ds110) has the multiple ones too
            continue
        cb = codebook(path.replace(".csv", "_codebook.txt"))
        use = {}
        for k, (t, lab) in cb.items():
            tl, l = t.lower(), lab
            if y >= 2010 and not re.match(r"^[A-Z0-9]{3,4}E\d{3}$", k):
                continue                                   # ACS margins of error
            if y == 1990 and not re.match(r"(first|second) ancestry", l.lower()):
                continue
            if y == 2000 and "tallied" not in tl:
                continue
            l = re.sub(r"\s*\([0-9, -]+\)$", "", l)          # 1990 ancestry codes
            if y == 1980:
                if l.startswith("Ancestry not specified"):
                    continue
                part = l.split(":")[-1].replace("Scotch-Irish", "ScotchIrish").replace("Scotch (or Scottish)", "Scotch")
                gs = {orig_of(x) for x in part.split("-")} - {None}
                if gs:
                    use[k] = gs
                continue
            l = l.split(">>")[-1].split(":")[-1]
            g = orig_of(l)
            if g:
                use[k] = {g}
        tot = None
        if y >= 2010:
            tot = next((k for k, (t, lab) in cb.items() if lab == "Total" and re.match(r"^[A-Z0-9]{3,4}E001$", k)), None)
        for r in csv.DictReader(open(path, encoding="latin-1")):
            st, co = r["STATEA"][:2], r["COUNTYA"][:3]
            if not (st.isdigit() and co.isdigit()):
                continue
            c = counts.setdefault(y, {}).setdefault(st + co, {})
            for k, gs in use.items():
                x = num(r.get(k))
                for g in gs:
                    c[g] = c.get(g, 0) + x
            if tot:
                c["_tot"] = num(r.get(tot))
    return counts


if NH2:
    for y, cty in load_origin(NH2).items():
        if y == 1910:            # add the US-born children of immigrants to the 1910 immigrants
            FB1910 = {f: dict(v) for f, v in OSH[1910].items()}
            for f, c in cty.items():
                if f in OSH[1910] and f in SH[1910]:
                    p = SH[1910][f]["_p"]
                    for g, x in c.items():
                        if g in ORIG:
                            OSH[1910][f][g] = OSH[1910][f].get(g, 0) + x / p
            continue
        out = OSH.setdefault(y, {})
        for f, c in cty.items():
            p = c.get("_tot") or (CENSUS.get(y, {}).get(f, {}).get("tot"))
            if not p:
                near = min(YEARS, key=lambda t: abs(t - y))
                p = SH[near].get(f, {}).get("_p")
            if p:
                out[f] = {g: min(1, x / p) for g, x in c.items() if g in ORIG and (g != "mexican" or y == 1970)}
    # 1980 lists only some combinations of several ancestries, so it undercounts: scale each group to its 1990 share
    if 1980 in OSH and 1990 in OSH:
        def nat(y, g):
            P = {f: SH[y if y in SH else 1990].get(f, {}).get("_p", 0) for f in OSH[y]}
            return sum(v.get(g, 0) * P[f] for f, v in OSH[y].items()) / (sum(P.values()) or 1)
        for g in ORIG:
            a, b = nat(1980, g), nat(1990, g)
            if a and b:
                for v in OSH[1980].values():
                    if g in v:
                        v[g] = min(1, v[g] * b / a)
    # Immigrants and their US-born children ("foreign stock"), 1870-1960. The census counted the children by origin
    # only in 1910 and 1960; other years have the immigrants alone. Scale each county's immigrants by its 1910 ratio of
    # stock to immigrants, moving to the national 1960 ratio by 1960. Without this, origin groups before 1960 are about
    # 1% of residents, too small to estimate.
    def natsum(tab, y, g):
        return sum(v.get(g, 0) * SH[y][f]["_p"] for f, v in tab.items() if f in SH[y])
    SG = [g for g in ORIG if g != "mexican"]
    K10 = {g: natsum(OSH[1910], 1910, g) / (natsum(FB1910, 1910, g) or 1) for g in SG}
    K60 = {g: natsum(OSH[1960], 1960, g) / (natsum(OSH[1950], 1950, g) or 1) for g in SG}
    for g in SG:
        if K10[g] <= 1:            # Polish: no 1910 count (Poland was then split among three empires)
            K10[g] = K60[g]
    print("stock ratios 1910", {g: round(k, 2) for g, k in K10.items()}, "1960", {g: round(k, 2) for g, k in K60.items()})
    for y in (1870, 1880, 1890, 1900, 1920, 1930, 1940, 1950):
        w = 0 if y < 1910 else (y - 1910) / 50
        for f, v in OSH[y].items():
            a = FB1910.get(f, {})
            b = OSH[1910].get(f, {})
            tfb = tst = 0.0
            for g in SG:
                if g not in v:
                    continue
                k = b[g] / a[g] if a.get(g, 0) > 0.002 and g in b else K10[g]
                k = min(4, max(1, k)) * (1 - w) + K60[g] * w
                tfb += v[g]
                v[g] = min(1, v[g] * k)
                tst += v[g]
            sh = SH[y].get(f)
            if sh and "immig" in sh:   # immigrants of other origins, scaled alike
                kb = tst / tfb if tfb else (1 - w) * 1.8 + w * K60.get("italian", 2)
                sh["immig"] = min(1, max(sh["immig"] * kb, tst))
    # 1910: the same for all immigrants
    for f, sh in SH[1910].items():
        a, b = FB1910.get(f, {}), OSH[1910].get(f, {})
        tfb, tst = sum(a.get(g, 0) for g in SG), sum(b.get(g, 0) for g in SG)
        if "immig" in sh:
            sh["immig"] = min(1, max(sh["immig"] * (tst / tfb if tfb else 1.8), tst))
if NH3:
    # Mexican origin (1980 on) replaces Mexican-born; immigrants after 2000 from the ACS
    ts = {"1980": 1980, "1990": 1990, "2000": 2000, "125": 2010, "165": 2014, "205": 2018, "245": 2022}
    for r in csv.DictReader(open(glob.glob(os.path.join(NH3, "*_ts_nominal_county.csv"))[0], encoding="latin-1")):
        st, co = (r.get("STATEFP") or "")[:2], (r.get("COUNTYFP") or "")[:3]
        if not (st.isdigit() and co.isdigit()):
            continue
        f = st + co
        for k, y in ts.items():
            p = num(r.get(f"A36AA{k}")) + num(r.get(f"A36AB{k}"))
            if p:
                o = OSH.setdefault(y, {}).setdefault(f, {})
                o["mexican"] = min(1, num(r.get(f"A36AC{k}")) / p)
                o["prican"] = min(1, num(r.get(f"A36AD{k}")) / p)
                o["cuban"] = min(1, num(r.get(f"A36AE{k}")) / p)
            p = num(r.get(f"AT5AA{k}")) + num(r.get(f"AT5AB{k}"))
            if p:
                NSH.setdefault(y, {})[f] = {"fbs": min(1, num(r.get(f"AT5AB{k}")) / p)}
NYEARS = sorted(NSH)
OYEARS = sorted(OSH)
REL = {int(y): v for y, v in json.load(open(RELIG, encoding="utf8")).items()}
RG = ["catholic", "jewish", "lds", "lutheran", "baptist", "methodist", "oldline", "pente", "orthodox", "muslim", "nocong"]
SMALLR = ["pente", "orthodox", "muslim"]     # thin groups: shrunk like the origin groups
RY = sorted(REL)


def interp(table, years, f, y, keys):
    lo = max([t for t in years if t <= y and f in table[t]], default=None)
    hi = min([t for t in years if t >= y and f in table[t]], default=None)
    if lo is None and hi is None:
        return None
    if lo is None:
        lo = hi
    if hi is None:
        hi = lo
    if hi == lo and abs(y - lo) > 6:
        return None
    a, b = table[lo][f], table[hi][f]
    w = 0 if hi == lo else (y - lo) / (hi - lo)
    out = {}
    for k in keys:
        if k in a and k in b:
            out[k] = a[k] * (1 - w) + b[k] * w
        elif k in a and y - lo <= 6:
            out[k] = a[k]
        elif k in b and hi - y <= 6:
            out[k] = b[k]
    return out


RSH = {y: {f: {g: v[i + 1] / v[0] if v[0] else 0 for i, g in enumerate(RG) if i + 1 < len(v) and v[i + 1] >= 0}
           for f, v in REL[y].items()} for y in RY}    # -1: not counted that year


def shares(f, y):
    c = interp(SH, YEARS, f, y, ["_p", "black", "immig", "hisp", "asian"])
    if c is None:
        return None
    n = interp(NSH, NYEARS, f, y, ["fbs"])
    if n:
        c.update(n)
    o = interp(OSH, OYEARS, f, y, list(ORIG) + HSUB) if y >= 1868 else None
    if o:
        c.update(o)
    if y >= 1902:
        r = interp(RSH, RY, f, max(y, 1906), RG)
        if r:
            c.update(r)
    return c


# ---------- elections ----------
def load_pres():
    idx = {e["y"]: e for e in json.load(open(os.path.join(SITE, "data", "h", "index.json"), encoding="utf8"))["years"]}
    out = {}
    for y in idx:
        p = os.path.join(SITE, "data", "h", f"{y}.json")
        if y < 1828 or not os.path.exists(p):
            continue
        for g in json.load(open(p, encoding="utf8"))["topo"]["objects"]["c"]["geometries"]:
            pr = g.get("properties", {})
            if pr.get("f") and pr.get("v"):
                out.setdefault(y, {})[pr["f"]] = pr["v"]
    for p in glob.glob(os.path.join(SITE, "data", "cty", "[0-9][0-9].json")):
        for f, v in json.load(open(p, encoding="utf8")).items():
            if "2024" in v.get("h", {}):
                out.setdefault(2024, {})[f] = v["h"]["2024"]
    res = {}
    for y, cty in out.items():
        e = idx.get(y)
        if y < 1828:
            continue
        if e and "c" in e:
            ks = [c["k"] for c in e["c"]]
            ps = [c.get("p", "") for c in e["c"]]
            di = [i for i, p in enumerate(ps) if "Democratic" in p and "Republican" not in p]
            ri = [i for i, p in enumerate(ps) if p in ("Whig", "National Republican", "Republican", "National Union (Republican)")]
            if y == 1856:
                ri += [ks.index("KN")]
        else:
            di, ri = [1], [0]
        res[y] = {f: (sum(vv[i] or 0 for i in di if i < len(vv)), sum(vv[i] or 0 for i in ri if i < len(vv))) for f, vv in cty.items()}
    return res


def load_office(kind, max_year=2024):
    res = {}
    for p in sorted(glob.glob(os.path.join(SITE, "data", "cong", f"{kind}[12]*.json"))):
        y = int(re.search(r"(\d{4})\.json$", p).group(1))
        if y > max_year:    # after the last presidential election: scripts/add_shifts_2026.py
            continue
        for i, r in enumerate(json.load(open(p, encoding="utf8"))["races"]):
            parts = [c[1] for c in r["c"]]
            if "D" not in parts or "R" not in parts:
                continue
            di, ri = parts.index("D"), parts.index("R")
            cty = {f: (v[di] or 0, v[ri] or 0) for f, v in r.get("cty", {}).items() if len(v) > max(di, ri)}
            td, tr = sum(a for a, b in cty.values()), sum(b for a, b in cty.values())
            if not td or not tr or min(td, tr) / (td + tr) < 0.1:
                continue
            res.setdefault(y, []).append((r["s"] + str(r.get("sp", 0)), cty))
    return res


MODELS = {
    "origin": ["black", "hisp", "hispo", "asian", "irish", "german", "italian", "polish", "scand", "easteur", "british", "mexican",
               "immig"],
    "nativity": ["black", "fbs"],
    "relig": RG + ["black", "hisp"],
}
LABEL = {"black": "Black", "hisp": "Hispanic", "asian": "Asian American", "irish": "Irish Americans",
         "german": "German Americans", "italian": "Italian Americans", "polish": "Polish Americans",
         "scand": "Scandinavian Americans", "easteur": "Eastern European Americans",
         "british": "British-origin Americans", "mexican": "Mexican Americans", "immig": "Other immigrants", "fbs": "All immigrants", "catholic": "White Catholics", "cathall": "All Catholics", "jewish": "Jewish",
         "lds": "Latter-day Saints", "lutheran": "Lutherans", "baptist": "White Baptists",
         "methodist": "White Methodists", "oldline": "Presbyterians, Episcopalians, Congregationalists",
         "pente": "Pentecostals", "orthodox": "Orthodox Christians", "muslim": "Muslims", "nocong": "In no congregation",
         "cuban": "Cuban Americans", "prican": "Puerto Ricans", "domin": "Dominican Americans", "centam": "Central Americans", "soam": "South Americans",
         "married": "Married voters", "unmarried": "Unmarried voters", "lgbt": "LGBT voters", "wevang": "White evangelicals"}
POLLONLY = ["married", "unmarried", "lgbt", "wevang"]


def black_votes(st, y):
    return y >= 1868 and (st not in SOUTH or y <= 1888 or y >= 1966)


OREF = 0.2    # origin groups smaller than this share of residents are shrunk harder (up to 10x): the smaller the group,
              # the further the fit must extrapolate from counties where it is a few percent to an all-group county
LAM = 0.4     # ridge penalty on group effects, as a share of their average variance (shrinks toward the state's average)


def fit(units, y, model, rng, boot=40, lam=None):
    """units: list of (race id, fips, D, R). Returns {group: [est, lo, hi, share of all residents]}"""
    lam = LAM if lam is None else lam
    rows = []
    for rid, f, d, r in units:
        s = shares(f, y)
        if s is None or d + r <= 0 or not s.get("_p"):
            continue
        pop = s.pop("_p")
        x = dict(s)
        if not black_votes(f[:2], y):
            nb = max(0.1, 1 - x.get("black", 0))
            x = {k: (0 if k == "black" else min(1, v / nb)) for k, v in x.items()}
        if y < 1868:
            for g in ORIG:
                x.pop(g, None)
        if model == "origin" and "mexican" in x and "hisp" in x:   # split Hispanic residents by origin
            x["hispo"] = max(0, x.pop("hisp") - x["mexican"])
        for k_ in HSUB:     # Cuban and Puerto Rican shares only set the mix of Hispanic voters (see hisp_origins)
            x.pop(k_, None)
        if "immig" in x and model == "origin":
            x["immig"] = max(0, x["immig"] - sum(x.get(g, 0) for g in ORIG))
        rows.append((rid, x, d / (d + r), d + r, pop))
    if len(rows) < 50:
        return {}
    tot = sum(r[4] for r in rows)
    gs = [g for g in MODELS[model] if sum(r[1].get(g, 0) * r[4] for r in rows) / tot > (0.0015 if g in SMALLR else 0.003)]
    if y < 1868:
        gs = [g for g in gs if g != "black"]
    if not gs:
        return {}
    rid = np.array([r[0] for r in rows])
    lp = np.log(np.array([r[4] for r in rows]))
    lp = (lp - lp.mean()) / (lp.std() or 1)
    C = np.column_stack([lp, lp ** 2])            # city-versus-countryside controls
    G = np.array([[r[1].get(g, 0) for g in gs] for r in rows])
    X = np.column_stack([G, C])
    Y = np.array([r[2] for r in rows])
    W = np.array([r[3] for r in rows])
    P = np.array([r[4] for r in rows])
    ng, races = len(gs), sorted(set(rid))
    shr = [sum(r[1].get(g, 0) * r[4] for r in rows) / tot for g in gs]
    mult = np.array([min(10, max(1, OREF / s_)) if g in ORIG or g in HSUB or g in SMALLR or g in ("fbs", "immig") else 1 for g, s_ in zip(gs, shr)])
    pos = {r: np.where(rid == r)[0] for r in races}

    def one(sel):
        idx = np.concatenate([pos[r] for r in sel])
        grp = np.concatenate([np.full(len(pos[r]), k) for k, r in enumerate(sel)])
        x, yv, w = X[idx], Y[idx], W[idx]
        xd, yd = x.copy(), yv.copy()
        stats = []
        for k in range(len(sel)):
            m = grp == k
            ww = w[m] / w[m].sum()
            mx, my = ww @ x[m], ww @ yv[m]
            xd[m] -= mx
            yd[m] -= my
            stats.append((m, mx, my))
        sw = np.sqrt(w)
        A, b = xd * sw[:, None], yd * sw
        M = A.T @ A
        pen = np.zeros(X.shape[1])
        pen[:ng] = lam * np.trace(M[:ng, :ng]) / ng * mult
        pen[ng:] = 1e-6 * np.trace(M[ng:, ng:])
        beta = np.linalg.solve(M + np.diag(pen), A.T @ b)
        out = np.zeros(ng)
        for j in range(ng):
            num_ = den = 0.0
            for m, mx, my in stats:
                gp = G[idx][m, j] * P[idx][m]
                if gp.sum() <= 0:
                    continue
                cg = (C[idx][m] * gp[:, None]).sum(0) / gp.sum()       # the group's typical county in the state
                alpha = my - mx @ beta
                num_ += gp.sum() * (alpha + beta[j] + cg @ beta[ng:])
                den += gp.sum()
            out[j] = num_ / den if den else np.nan
        return np.clip(out, 0.01, 0.99)

    est = one(races)
    bs = []
    for _ in range(boot):
        try:
            bs.append(one(list(rng.choice(races, len(races), replace=True))))
        except np.linalg.LinAlgError:
            pass
    bs = np.array(bs)
    lo, hi = (np.nanpercentile(bs, 10, axis=0), np.nanpercentile(bs, 90, axis=0)) if len(bs) else (est, est)
    out = {g: [round(float(est[j]) * 100, 1), round(float(min(lo[j], est[j])) * 100, 1), round(float(max(hi[j], est[j])) * 100, 1), round(shr[j] * 100, 2)]
           for j, g in enumerate(gs)}
    if "hispo" in out:      # all Hispanic residents: Mexican and other, weighted by their numbers
        parts = [out.pop("hispo")] + ([out["mexican"]] if "mexican" in out else [])
        w = sum(p_[3] for p_ in parts)
        out["hisp"] = [round(sum(p_[i] * p_[3] for p_ in parts) / w, 1) for i in range(3)] + [round(w, 2)]
    return out


# ---------- national polls: the county method is matched to them where they exist ----------
# (Democratic %, Republican %) for president, as published.
# Black, Hispanic, Asian: exit polls via Roper Center "How Groups Voted" (CBS News 1976; CBS News/New York Times 1980-88;
#   VRS 1992; VNS 1996-2000; Edison/Mitofsky and Edison for the National Election Pool 2004-16; CBS News 2020-24).
# Jewish: Jewish Virtual Library, "U.S. Presidential Elections: Jewish Voting Record" (compiled polls and estimates).
# White Catholic: 2008 and 2012 exit polls via Pew "How the Faithful Voted" (Republican share printed; Democratic taken
#   as the rest less one point); 2016 exit poll via Pew; 2020 Pew validated voters; 2024 NBC News exit poll.
# All Catholics: 2012 and 2016 exit polls via Pew; 2020 Pew validated voters; 2024 NBC News exit poll.
POLLS = {
    "black": {1976: (83, 17), 1980: (83, 14), 1984: (91, 9), 1988: (89, 11), 1992: (83, 10), 1996: (84, 12), 2000: (90, 9),
              2004: (88, 11), 2008: (95, 4), 2012: (93, 6), 2016: (89, 8), 2020: (87, 12), 2024: (86, 13)},
    "hisp": {1976: (82, 18), 1980: (56, 37), 1984: (66, 34), 1988: (70, 30), 1992: (61, 25), 1996: (73, 21), 2000: (62, 35),
             2004: (53, 44), 2008: (67, 31), 2012: (71, 27), 2016: (66, 28), 2020: (65, 32), 2024: (51, 46)},
    "asian": {1992: (31, 55), 1996: (44, 48), 2000: (55, 41), 2004: (56, 43), 2008: (62, 35), 2012: (73, 26), 2016: (65, 27),
              2020: (61, 34), 2024: (55, 40)},
    "jewish": {1916: (55, 45), 1920: (19, 43), 1924: (51, 27), 1928: (72, 28), 1932: (82, 18), 1936: (85, 15), 1940: (90, 10),
               1944: (90, 10), 1948: (75, 10), 1952: (64, 36), 1956: (60, 40), 1960: (82, 18), 1964: (90, 10), 1968: (81, 17),
               1972: (65, 35), 1976: (71, 27), 1980: (45, 39), 1984: (57, 31), 1988: (64, 35), 1992: (80, 11), 1996: (78, 16),
               2000: (79, 19), 2004: (76, 24), 2008: (78, 22), 2012: (69, 30), 2016: (71, 24), 2020: (68, 30), 2024: (66, 32)},
    "catholic": {2008: (47, 52), 2012: (40, 59), 2016: (37, 60), 2020: (42, 57), 2024: (35, 63)},
    "cathall": {2012: (50, 48), 2016: (45, 52), 2020: (50, 49), 2024: (39, 59)},
    # Religion and other groups: network exit polls as tabulated on Wikipedia's election pages (CNN / Edison for the
    # National Election Pool, 2004-2024); LGBT 1992-2008 via Roper Center; white evangelicals 2016 via Pew Research
    # Center, "How the Faithful Voted" (2016).
    "nocong": {2004: (67, 31), 2008: (75, 23), 2012: (70, 26), 2020: (65, 31), 2024: (71, 27)},    # "no religion"
    "muslim": {2004: (93, 1), 2008: (89, 2), 2012: (85, 4), 2020: (78, 19)},
    "lds": {2012: (21, 78)},
    "married": {2004: (42, 57), 2008: (47, 52), 2012: (42, 56), 2020: (45, 53), 2024: (42, 56)},
    "unmarried": {2004: (58, 40), 2008: (65, 33), 2012: (62, 35), 2020: (58, 40), 2024: (55, 42)},
    "lgbt": {1992: (72, 14), 1996: (69, 23), 2000: (71, 25), 2004: (77, 23), 2008: (70, 27), 2012: (76, 22), 2024: (86, 12)},
    "wevang": {2004: (21, 78), 2008: (24, 74), 2012: (21, 78), 2016: (16, 81), 2020: (24, 76), 2024: (17, 82)},
}
FADE = 24     # years before a group's first poll over which the correction fades out
# Hispanic share of Catholic voters, for "All Catholics" (white Catholics plus Hispanic Catholics); about a quarter by
# 2016-2024 (exit polls: all Catholics 45, white 37, Hispanic 67 in 2016)
HCATH = [(1968, 0.03), (1980, 0.06), (1992, 0.10), (2000, 0.13), (2008, 0.17), (2016, 0.22), (2024, 0.24)]


def lgt(p):
    p = min(0.995, max(0.005, p))
    return np.log(p / (1 - p))


def expit(z):
    return 1 / (1 + np.exp(-z))


def anchor(res, k, also=()):
    """Shift group k (log-odds) so the presidential estimates meet the polls. Poll years match exactly; between polls the
    shift is interpolated, after the last it is held, and before the first it fades out."""
    pts = []
    for y, (d, r) in sorted(POLLS[k].items()):
        e = (res["pres"].get(y) or res["pres"].get(str(y)) or {}).get(k)
        if e:
            pts.append((y, lgt(d / (d + r)) - lgt(e[0] / 100)))
    if not pts:
        return
    ys = [y for y, _ in pts]
    b = [b_ for _, b_ in pts]
    sm = b

    def shift(y):
        if y <= ys[0]:
            return sm[0] * max(0.0, 1 - (ys[0] - y) / FADE)
        if y >= ys[-1]:
            return sm[-1]
        return float(np.interp(y, ys, sm))
    for kind in ("pres",):
        for y, e in res[kind].items():
            for kk in (k,) + tuple(also):
                g = e.get(kk)
                if not g:
                    continue
                z = shift(int(y))
                g[:3] = [round(float(np.clip(expit(lgt(v / 100) + z) * 100, 1, 99)), 1) for v in g[:3]]
    res.setdefault("polls", {})[k] = {y: round(d / (d + r) * 100, 1) for y, (d, r) in POLLS[k].items()}
    if k in CUT:      # no estimate before the first poll
        for y, e in res["pres"].items():
            if int(y) < ys[0]:
                e.pop(k, None)


CUT = ("muslim",)   # Muslim counts start in 2000 and Muslim voters leaned Republican that year (Bush), which a
                    # correction carried back from the 2004 poll would miss


def all_catholics(res):
    for kind in ("pres", "sen", "gov"):
        for y, e in res[kind].items():
            c, hp = e.get("catholic"), e.get("hisp")
            if not c:
                continue
            h = float(np.interp(int(y), *zip(*HCATH))) if hp and int(y) >= HCATH[0][0] else 0.0
            e["cathall"] = [round(c[i] * (1 - h) + (hp[i] * h if h else 0), 1) for i in range(3)] + [c[3]]


COV0, COV1 = 0.35, 0.75   # share of a group's people living where there were races
SKIP = ("us", "n", "pus", "cov")


def offices(res, raw):
    """Senate and governor. A year's races cover only some states (presidential-year governor races: 10-13 small
    states; no California or New York Senate race in 2002, 2008, 2014, 2020), so county estimates alone swing with which
    states vote. For every group, start from its presidential level that year (poll-matched where polls exist; midterms
    between the two elections), add the gap between this office's vote and the presidential vote in the same counties,
    and add up to half of the group's own extra gap from the counties: the full half when the races cover at least COV1
    of the group's people, none at COV0 or below."""
    pys = sorted(int(y) for y in res["pres"])

    def get(src, y):
        return src["pres"].get(y) or src["pres"].get(str(y))

    def plog(src, k, y):
        ys = [p_ for p_ in pys if (get(src, p_) or {}).get(k)]
        if not ys or y < ys[0] - 6 or y > ys[-1] + 6:
            return None
        a = max([p_ for p_ in ys if p_ <= y], default=ys[0])
        b = min([p_ for p_ in ys if p_ >= y], default=ys[-1])
        w = 0 if a == b else (y - a) / (b - a)
        return (1 - w) * lgt(get(src, a)[k][0] / 100) + w * lgt(get(src, b)[k][0] / 100)

    def us(y):
        a = max([p_ for p_ in pys if p_ <= y], default=pys[0])
        b = min([p_ for p_ in pys if p_ >= y], default=pys[-1])
        w = 0 if a == b else (y - a) / (b - a)
        return (1 - w) * lgt(get(res, a)["us"] / 100) + w * lgt(get(res, b)["us"] / 100)
    for kind in ("sen", "gov"):
        for y, e in res[kind].items():
            yy, cov, pus = int(y), e.pop("cov", {}), e.pop("pus", None)
            uo = lgt(e["us"] / 100)
            gap = uo - lgt(pus / 100) if pus else uo - us(yy)
            for k in [k for k in e if k not in SKIP]:
                g = e[k]
                c = cov.get("catholic" if k == "cathall" else k, 1.0)
                pc, pr = plog(res, k, yy), plog(raw, k, yy)
                if pc is None or pr is None or (k in CUT and yy < min(POLLS[k])):
                    e.pop(k)
                    continue
                lam = 0.5 * min(1.0, max(0.0, (c - COV0) / (COV1 - COV0)))
                z = pc + gap + lam * ((lgt(g[0] / 100) - uo) - (pr - us(yy)))
                d = z - lgt(g[0] / 100)
                g[:3] = [round(float(np.clip(expit(lgt(v / 100) + d) * 100, 1, 99)), 1) for v in g[:3]]


# Hispanic voters by origin. The counties can't separate them (Cuban and Puerto Rican residents are under 2% of
# residents each), so the gaps between origins come from surveys, in log-odds of the two-party vote, relative to
# Mexican Americans: UnidosUS 2026 national poll of Latino voters (House vote intention: Mexican 58-21, Puerto Rican
# 50-32, Cuban 36-55, Central American 57-24, South American 49-31); Cubans also from the Florida exit polls via Pew
# Research Center (2012: Cuban 49-47, other Latinos 66-34; 2016: Cuban 41-54, other Latinos 71-26).
# UnidosUS 2024 American Electorate Voter Poll of Latino voters (presidential vote margins: Mexican Harris +27, Puerto
# Rican +30, Cuban Trump +9) is folded in too: the Puerto Rican gap is the average of 2024 (+0.07) and 2026 (-0.57), and
# 2024 is a point on the Cuban gap.
HGAP = {"prican": -0.25, "other": -0.35}
# Dominican and Central American voters, from 1980 (both groups were small before): UnidosUS 2024 American Electorate
# Voter Poll of Latino voters (margins: Mexican Harris +27, Dominican +19, Central American +40) and, for Central
# Americans, the 2026 poll above; the two Central American gaps (+0.29 and -0.15) are averaged. South Americans: 2024
# Harris +14 (gap -0.27) and 2026 49-31 (gap -0.56), averaged.
HGAP2 = {"domin": -0.17, "centam": 0.07, "soam": -0.42}
CUBGAP = [(2012, -0.62), (2016, -1.28), (2024, -0.73), (2026, -1.44)]   # before 2012 the 2016 gap (Cubans long Republican)


def poll_only(res):
    """Groups with no county counts (married, unmarried, LGBT, white evangelical voters): the polls alone, straight
    lines between poll years, with a band of about three points for exit-poll sampling error. Share field -1."""
    for k in POLLONLY:
        pts = sorted((y, d / (d + r) * 100) for y, (d, r) in POLLS[k].items())
        ys, vs = zip(*pts)
        for y, e in res["pres"].items():
            if ys[0] <= int(y) <= ys[-1]:
                v = float(np.interp(int(y), ys, vs))
                e[k] = [round(v, 1), round(v - 3, 1), round(v + 3, 1), -1]
        res.setdefault("polls", {})[k] = {y: round(v, 1) for y, v in pts}


def hisp_subs(res, comps):
    """Cuban Americans and Puerto Ricans from 1964: the Mexican American level plus the survey gaps (all offices)."""
    pys = sorted(comps)
    for kind in ("pres", "sen", "gov"):
        for y, e in res[kind].items():
            yy, m, h = int(y), e.get("mexican"), e.get("hisp")
            if yy < 1964 or not (m and h and pys):
                continue
            c = comps[min(pys, key=lambda p_: abs(p_ - yy))]
            cg = CUBGAP[1][1] if yy < CUBGAP[0][0] else float(np.interp(yy, *zip(*CUBGAP)))
            for k, gp in (("cuban", cg), ("prican", HGAP["prican"])):
                e[k] = [round(float(np.clip(expit(lgt(v / 100) + gp) * 100, 1, 99)), 1) for v in m[:3]] + [round(h[3] * c[k], 2)]
            if yy >= 1980:     # no county counts of these origins: share field -2 (unknown)
                for k, gp in HGAP2.items():
                    e[k] = [round(float(np.clip(expit(lgt(v / 100) + gp) * 100, 1, 99)), 1) for v in m[:3]] + [-2]


def hisp_origins(res):
    """Mexican Americans from 1964 (when the Hispanic count starts): the poll-matched Hispanic vote split by origin. Solve for the Mexican vote so that
    Mexican, Puerto Rican, Cuban and other Hispanic voters, weighted by their shares of Hispanic residents that year
    and kept the survey gaps apart, average to the Hispanic vote."""
    comps = {}
    for y, e in res["pres"].items():
        yy, comp = int(y), e.pop("hcomp", None)
        if comp:
            comps[yy] = comp
        h, m = e.get("hisp"), e.get("mexican")
        if yy < 1964 or not (h and m and comp):
            continue
        cg = CUBGAP[1][1] if yy < CUBGAP[0][0] else float(np.interp(yy, *zip(*CUBGAP)))
        gaps = {"mexican": 0.0, "prican": HGAP["prican"], "cuban": cg, "other": HGAP["other"]}
        out = []
        for v in h[:3]:
            lo_, hi_ = -8.0, 8.0
            for _ in range(60):
                b = (lo_ + hi_) / 2
                avg = sum(comp[k] * expit(b + gaps[k]) for k in gaps)
                lo_, hi_ = (b, hi_) if avg < v / 100 else (lo_, b)
            out.append(round(float(np.clip(expit(b) * 100, 1, 99)), 1))
        m[:3] = out
    for e in res["pres"].values():
        e.pop("hcomp", None)
    return comps


def calibrate(res):
    raw = json.loads(json.dumps(res))
    all_catholics(raw)
    for k in ("black", "asian", "jewish", "catholic", "nocong", "muslim", "lds"):
        anchor(res, k)
    anchor(res, "hisp", also=("mexican",))     # Mexican Americans get the Hispanic correction (to 1960)
    comps = hisp_origins(res)                  # and from 1964 a share of the Hispanic vote
    all_catholics(res)
    anchor(res, "cathall")
    offices(res, raw)
    hisp_subs(res, comps)
    poll_only(res)


def group_pop(fips, y):
    """people in each group living in these counties"""
    out = {}
    for f in fips:
        s = shares(f, y)
        if s:
            if "hisp" in s and "mexican" in s:
                s["hispo"] = max(0, s["hisp"] - s["mexican"])
            for k in s:
                if k == "_p":
                    continue
                out.setdefault(k, 0.0)
                if k != "black" or black_votes(f[:2], y):    # Black residents only where they could vote
                    out[k] += s.get(k, 0) * s["_p"]
    return out


def main():
    rng = np.random.default_rng(7)
    res = {"groups": [{"k": k, "n": v, "m": "relig" if k in RG or k == "cathall" else "poll" if k in POLLONLY else "origin"} for k, v in LABEL.items()], "pres": {}, "sen": {}, "gov": {}}
    pres = load_pres()
    for y in sorted(pres):
        if y < 1848:
            continue
        units = [(f[:2], f, d, r) for f, (d, r) in pres[y].items() if d + r > 0]
        td, tr = sum(u[2] for u in units), sum(u[3] for u in units)
        e = {"us": round(td / (td + tr) * 100, 1)}
        for m in MODELS:
            e.update(fit(units, y, m, rng))
        if y >= 1964:
            gp = group_pop(set(pres[y]), y)
            if gp.get("hisp"):
                c_ = {k_: min(1, gp.get(k_, 0) / gp["hisp"]) for k_ in ("mexican", "prican", "cuban")}
                c_["other"] = max(0, 1 - sum(c_.values()))
                e["hcomp"] = c_
        res["pres"][y] = e
        print("pres", y, e.get("us"), {k: v[0] for k, v in e.items() if k != "us" and k in ("black", "irish", "catholic", "jewish", "hisp", "german")}, flush=True)
    for kind in ("sen", "gov"):
        for y, races in sorted(load_office(kind).items()):
            units = [(rid, f, d, r) for rid, cty in races for f, (d, r) in cty.items() if d + r > 0]
            td, tr = sum(u[2] for u in units), sum(u[3] for u in units)
            if not td:
                continue
            e = {"us": round(td / (td + tr) * 100, 1), "n": len(races)}
            for m in MODELS:
                e.update(fit(units, y, m, rng, boot=25))
            near = min(pres, key=lambda p_: abs(p_ - y))
            fs = {u[1] for u in units}
            inr = group_pop(fs, y)
            nat = group_pop(set(pres[near]), y)
            e["cov"] = {k: round(inr[k] / nat[k], 3) for k in nat if nat[k] > 0}
            # the presidential vote in the same counties (midterms: between the two elections)
            a = max([p_ for p_ in pres if p_ <= y], default=None)
            b = min([p_ for p_ in pres if p_ >= y], default=None)
            parts = []
            for p_ in {a, b} - {None}:
                dd = sum(pres[p_][f][0] for f in fs if f in pres[p_])
                rr = sum(pres[p_][f][1] for f in fs if f in pres[p_])
                if dd + rr:
                    parts.append((p_, lgt(dd / (dd + rr))))
            if parts:
                w = {p_: (1 - abs(y - p_) / max(1, (b or y) - (a or y))) if len(parts) == 2 else 1 for p_, _ in parts}
                e["pus"] = round(float(expit(sum(w[p_] * z for p_, z in parts) / sum(w.values())) * 100), 2)
            res[kind][y] = e
            print(kind, y, len(races), {k: v[0] for k, v in e.items() if k in ("black", "catholic", "jewish")}, flush=True)
    calibrate(res)
    json.dump(res, open(OUT, "w", encoding="utf8"), separators=(",", ":"))


if __name__ == "__main__":
    main()
