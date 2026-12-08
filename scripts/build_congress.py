"""Build the Senate and House data for congress.html.

Usage:
  python -I scripts/build_congress.py <dl_sen> <dl_medsl> <dl_cd> <dl_hwiki> <site>

Inputs (all MIT Election Data and Science Lab, CC0, or Census, public domain):
  <dl_sen>/senstate.tab     U.S. Senate statewide 1976-2024 (doi:10.7910/DVN/PEJ5QU)
  <dl_sen>/sen2018.zip      2018 Senate precincts (github.com/MEDSL/2018-elections-official)
  <dl_sen>/house2018.zip    2018 House precincts (same repository)
  <dl_sen>/sen2022.tab      2022 Senate precincts (doi:10.7910/DVN/IAD3XR)
  <dl_sen>/house2022.tab    2022 House precincts (doi:10.7910/DVN/EOKNGW)
  <dl_medsl>/x/<st>/<st>24.csv   2024 precincts by state (doi:10.7910/DVN/NYTPDU)
  <dl_cd>/cb_<y>_us_cd<n>_20m.zip   Census cartographic boundary districts
  <dl_hwiki>/h<y>.wiki      Wikipedia "<y> United States House of Representatives elections"
                            (raw wikitext, CC BY-SA), only for districts MEDSL lacks (mostly
                            unopposed races states do not print); those rows carry percentages, "w": 1

Outputs in <site>/data/cong/:
  senate.json        {"hist": {year: [race]}}   statewide results, every year
                     race = {"s": "GA", "sp": 0|1, "ro": 0|1, "c": [[name, party, votes]], "o": others, "t": total}
  sen<y>.json        {"races": [{"s","sp","ro","c": [[name, party]], "cty": {fips: [votes per c..., others]}}]}
  house<y>.json      {"d": {"GA-1": {"c": [[name, party, votes]], "o": others}}, "cd": "cd118"}
  cd116.json, cd118.json, cd119.json   TopoJSON districts, objects.d, properties {"k": "GA-1"}
Party codes: D, R, L (Libertarian), I (everyone else).
"""
import csv, io, json, os, sys, glob, zipfile, collections, re

csv.field_size_limit(10**9)
SEN, MED, CD, WIKI, SITE = sys.argv[1:6]
OUT = os.path.join(SITE, "data", "cong")
os.makedirs(OUT, exist_ok=True)

SKIP = {"OVERVOTES", "UNDERVOTES", "OVER VOTES", "UNDER VOTES", "BLANK", "BLANK VOTES", "SPOILED",
        "REJECTED", "VOID", "OVERVOTE", "UNDERVOTE", "NONE OF THESE CANDIDATES", "SCATTERING"}


def party(p):
    p = (p or "").upper()
    if "DEMOCRAT" in p:      # includes Minnesota's DFL and North Dakota's Dem-NPL
        return "D"
    if "REPUBLICAN" in p:
        return "R"
    return "L" if "LIBERTARIAN" in p else "I"


JUNK = ("BLANK", "VOID", "PUBLIC COUNTER", "ABSENTEE", "AFFIDAVIT", "EMERGENCY", "MANUALLY", "FEDERAL",
        "SCATTER", "MILITARY", "PROVISIONAL")


def skip_cand(c):
    return (not c or c in SKIP or ("VOTES" in c and "WRITE" not in c) or "TOTAL" in c
            or "BALLOTS" in c or "REGISTERED" in c or any(j in c for j in JUNK))


def clean(c):
    return re.sub(r"\s+", " ", re.sub(r'[\\"]', "", c)).strip()


# party labels the source files get wrong (nonpartisan or top-four ballots): (year, state, surname) -> party
PARTY_FIX = {(2008, "MS", "MUSGROVE"): "D", (2020, "WY", "LUMMIS"): "R", (2020, "WY", "BEN DAVID"): "D",
             (2022, "AK", "MURKOWSKI"): "R", (2022, "AK", "TSHIBAKA"): "R", (2022, "AK", "CHESBRO"): "D",
             (2024, "WA", "GARCIA"): "R", (2024, "NE", "OSBORN"): "I"}


def fix_party(y, st, name, p):
    for (fy, fs, sur), fp in PARTY_FIX.items():
        if fy == y and fs == st and sur in name.upper():
            return fp
    return p


def fix_name(c):
    if "," in c and not re.search(r",\s*(JR|SR|II|III|IV)\.?$", c):   # "MURKOWSKI, LISA" -> "LISA MURKOWSKI"
        last, first = c.split(",", 1)
        c = first.strip() + " " + last.strip()
    return c


def title(c):
    return re.sub(r"\bMc([a-z])", lambda m: "Mc" + m.group(1).upper(), fix_name(c).title())


def is_true(x):
    return str(x).strip().upper() == "TRUE"


# ---------------- statewide Senate history ----------------
hist = collections.defaultdict(lambda: collections.defaultdict(lambda: {"c": collections.Counter(), "p": {}, "t": 0}))
for r in csv.DictReader(open(os.path.join(SEN, "senstate.tab"), encoding="utf-8"), delimiter="\t"):
    stg = r["stage"].lower()
    if stg == "pre":
        continue
    y = int(r["year"])
    ro = 1 if "runoff" in stg else 0
    if y % 2:
        y -= 1      # Georgia's January 2021 runoffs belong to the 2020 cycle
    k = (r["state_po"], 1 if is_true(r["special"]) else 0, ro)
    a = hist[y][k]
    a["t"] = max(a["t"], int(float(r["totalvotes"] or 0)))
    c = (r["candidate"] or "").strip().upper()
    v = int(float(r["candidatevotes"] or 0))
    if is_true(r["writein"]) or skip_cand(c):
        c = "OTHERS"
    a["c"][c] += v
    p = party(r["party_detailed"] or r["party_simplified"])
    if c not in a["p"] or p in "DR":
        a["p"][c] = p if c != "OTHERS" else "I"

senate = {}
for y in sorted(hist):
    races = []
    for (s, sp, ro), a in sorted(hist[y].items()):
        cs = [(c, v) for c, v in a["c"].most_common() if c != "OTHERS"]
        top = cs[:4]
        o = sum(v for _, v in cs[4:]) + a["c"].get("OTHERS", 0)
        races.append({"s": s, "sp": sp, "ro": ro, "c": [[title(c), fix_party(y, s, c, a["p"][c]), v] for c, v in top], "o": o,
                      "t": max(a["t"], sum(v for _, v in top) + o)})
    senate[y] = races
json.dump({"hist": senate}, open(os.path.join(OUT, "senate.json"), "w"), separators=(",", ":"))
print("senate history", min(senate), "-", max(senate), sum(len(v) for v in senate.values()), "races")


# ---------------- precinct readers ----------------
def rows_zip(p):
    z = zipfile.ZipFile(p)
    n = [i for i in z.namelist() if i.endswith(".csv") and "MACOSX" not in i][0]
    yield from csv.DictReader(io.TextIOWrapper(z.open(n), encoding="utf-8", errors="replace"))


def rows_tab(p):
    yield from csv.DictReader(open(p, encoding="utf-8", errors="replace", newline=""), delimiter="\t")


def rows_2024(office):
    for f in sorted(glob.glob(os.path.join(MED, "x", "*", "*24.csv"))):
        for r in csv.DictReader(open(f, encoding="utf-8", errors="replace", newline="")):
            if r["office"] == office:
                yield r


def district(r):
    d = (r["district"] or "").strip().upper()
    if d in ("", "STATEWIDE", "AT-LARGE", "AT LARGE"):
        return 0
    try:
        return int(float(d))
    except ValueError:
        return None


def collect(rows, office, year):
    """-> {race_key: {"prec": {pkey: {"T": Counter, "M": Counter, "hasT"}}, "party": {cand: Counter}}}"""
    races = collections.defaultdict(lambda: {"prec": collections.OrderedDict(),
                                             "party": collections.defaultdict(collections.Counter)})
    for r in rows:
        if r["office"] != office:
            continue
        stg = r["stage"].upper()
        if stg not in ("GEN", "GEN RUNOFF", "RUNOFF"):
            continue
        st = r["state_po"]
        c = clean((r["candidate"] or "").upper())
        if skip_cand(c):
            continue
        if is_true(r["writein"]) or "WRITE" in c:
            c = "OTHERS"
        if "COUNTY TOTAL" in (r["precinct"] or "").upper():
            continue
        try:
            v = int(float(r["votes"] or 0))
        except ValueError:
            v = 0
        ro = 1 if "RUNOFF" in stg else 0
        sp = 1 if is_true(r["special"]) else 0
        if office == "US SENATE":
            if year == 2024 and st == "NE" and ("RICKETTS" in c or "LOVE" in c):
                sp = 1          # MEDSL files the NE special under the regular race
            dk = 0
        else:
            dk = district(r)
            if dk is None:
                continue
            if ro:
                continue        # House: November results only
        k = (st, sp, ro, dk)
        R = races[k]
        cf = (r["county_fips"] or "").split(".")[0].zfill(5) if r["county_fips"] else ""
        pk = (cf, r["jurisdiction_name"], r["precinct"])
        a = R["prec"].setdefault(pk, {"T": collections.Counter(), "M": collections.Counter(), "hasT": False})
        if r["mode"].strip().upper() == "TOTAL":
            a["T"][c] += v
            a["hasT"] = True
        else:
            a["M"][c] += v
        R["party"][c][party(r["party_detailed"] or r["party_simplified"])] += max(v, 1)
    out = {}
    for k, R in races.items():
        cty = collections.defaultdict(collections.Counter)
        for pk, a in R["prec"].items():
            cty[pk[0]].update(a["T"] if a["hasT"] else a["M"])
        tot = collections.Counter()
        for x in cty.values():
            tot.update(x)
        if sum(tot.values()) == 0:
            continue
        pty = {}
        for c, pc in R["party"].items():
            pty[c] = (("D" if pc.get("D", 0) >= pc.get("R", 0) else "R") if (pc.get("D") or pc.get("R"))
                      else pc.most_common(1)[0][0])
        out[k] = {"cty": cty, "tot": tot, "pty": pty}
    return out


def sen_year(y, rows):
    res = collect(rows, "US SENATE", y)
    races = []
    for (s, sp, ro, _), a in sorted(res.items()):
        if s == "DC":
            continue            # DC's "shadow senator"
        cs = [c for c, _ in a["tot"].most_common() if c != "OTHERS"][:4]
        cty = {}
        for f, x in a["cty"].items():
            if not f.strip("0"):
                continue
            vals = [x.get(c, 0) for c in cs]
            cty[f] = vals + [sum(x.values()) - sum(vals)]
        races.append({"s": s, "sp": sp, "ro": ro, "c": [[title(c), fix_party(y, s, c, a["pty"][c])] for c in cs], "cty": cty})
        print(y, s, sp, ro, [(c, a["tot"][c]) for c in cs], len(cty), "counties")
    json.dump({"races": races}, open(os.path.join(OUT, "sen%d.json" % y), "w"), separators=(",", ":"))


def wparty(w):
    w = w.strip()
    return "D" if w.startswith("Democratic") or w == "DFL" else "R" if w.startswith("Republican") else "L" if w.startswith("Libertarian") else "I"


def wiki_fill(y, keys, verbose=True):
    """Winners and percentages from Wikipedia's national results table, for districts MEDSL lacks."""
    t = open(os.path.join(WIKI, "h%d.wiki" % y), encoding="utf-8").read()
    out = {}
    for k in keys:
        st, n = k.split("-")
        pat = r"^!(?: *rowspan=\d+ *\|)? *\{\{ushr\|%s\|%s\|X\}\}(.*?)(?=^\|-|^\|\})" % (st, "AL" if n == "0" else n)
        ms = list(re.finditer(pat, t, re.S | re.M))  # specials come first; the main table is last
        m = ms[-1] if ms else None
        if not m:
            if verbose:
                print("  wiki: no row for", k)
            continue
        def cand(line):
            nm = re.sub(r"\{\{[Ss]ortname\|([^|}]*)\|([^|}]*)[^}]*\}\}", r"\1 \2", line)
            nm = re.sub(r"\{\{[^}]*\}\}|'{2,3}|\[\[(?:[^|\]]*\|)?|\]\]", "", nm)
            nm = re.sub(r"^.*nowrap *\|", "", nm).strip(" *|")
            mm = re.search(r"\(([^()]*)\)\s*([\d.]+)?", nm)
            if not mm:
                return None
            return [nm.split("(")[0].strip(), wparty(mm.group(1)), float(mm.group(2)) if mm.group(2) else 0.0]

        body = re.split(r"Instant runoff|Second round|nopposed", m.group(1))[0]  # first round only
        c = [x for x in (cand(l) for l in body.splitlines() if "arty stripe" in l) if x]
        if len(c) == 1 and not c[0][2]:
            c[0][2] = 100.0
        aye = [cand(l) for l in m.group(1).splitlines() if "{{Aye}}" in l]
        win = next((i for i, x in enumerate(c) if aye and aye[-1] and x[0] == aye[-1][0]), 0)
        if c:
            out[k] = {"c": c, "o": 0, "w": 1}
            if win:
                out[k]["win"] = win     # ranked-choice: the first-round leader lost
            if verbose:
                print("  wiki", k, c)
    return out


def check_winners(y, d):
    """Compare each district's top vote-getter with the winner Wikipedia marks."""
    wk = wiki_fill(y, sorted(d), verbose=False)
    for k, v in sorted(d.items()):
        if v.get("w") or k not in wk:
            continue
        w = wk[k]["c"][wk[k].get("win", 0)]
        if v["c"][0][1] != w[1]:
            print("  winner differs", y, k, "MEDSL:", v["c"][:2], "Wikipedia:", w)
            # same person, different party label in MEDSL: trust the party Wikipedia gives
            last = w[0].split()[-1].upper()
            for c in v["c"]:
                if c[0].upper().endswith(last):
                    c[1] = w[1]
            if v["c"][0][1] != w[1]:
                print("    -> using Wikipedia's row instead")
                d[k] = wk[k]
                continue
        # incomplete precinct files: the winner's share is off by more than 3 points
        tot = sum(c[2] for c in v["c"]) + v["o"]
        top = wk[k]["c"][0]
        mine = [c for c in v["c"] if c[0].upper().split()[-1:] == top[0].upper().split()[-1:]]
        if tot and top[2] and top[2] < 100 and mine and abs(100.0 * mine[0][2] / tot - top[2]) > 3:
            print("  share differs", y, k, "MEDSL %.1f%%" % (100.0 * mine[0][2] / tot), "Wikipedia", top,
                  "-> using Wikipedia's row")
            d[k] = wk[k]


def house_year(y, rows, cdname, shapes):
    res = collect(rows, "US HOUSE", y)
    atl = {k.split("-")[0] for k in shapes if k.endswith("-0")}
    d = {}
    for (s, sp, ro, dk), a in sorted(res.items()):
        if sp or (dk == 0 and s not in atl) or ("%s-%d" % (s, dk)) not in shapes:
            continue
        cs = [(c, v) for c, v in a["tot"].most_common() if c != "OTHERS"]
        top = cs[:3]
        d["%s-%d" % (s, dk)] = {"c": [[title(c), a["pty"][c], v] for c, v in top],
                                "o": sum(v for _, v in cs[3:]) + a["tot"].get("OTHERS", 0)}
    print(y, "house districts with votes:", len(d))
    check_winners(y, d)
    d.update(wiki_fill(y, sorted(shapes - set(d))))
    json.dump({"d": d, "cd": cdname}, open(os.path.join(OUT, "house%d.json" % y), "w"), separators=(",", ":"))
    return d


# ---------------- district shapes ----------------
FIPS = {}
for r in csv.DictReader(open(os.path.join(SEN, "senstate.tab"), encoding="utf-8"), delimiter="\t"):
    FIPS[r["state_fips"].split(".")[0].zfill(2)] = r["state_po"]
FIPS.update({"11": "DC", "72": "PR", "60": "AS", "66": "GU", "69": "MP", "78": "VI"})


def cd_topo(zipname, field, name):
    import shapefile, tempfile
    import topojson as tp
    from shapely.geometry import shape
    tmp = tempfile.mkdtemp()
    zipfile.ZipFile(os.path.join(CD, zipname)).extractall(tmp)
    sf = shapefile.Reader(glob.glob(os.path.join(tmp, "*.shp"))[0])
    flds = [f[0] for f in sf.fields[1:]]
    feats = []
    for sr in sf.iterShapeRecords():
        rec = dict(zip(flds, sr.record))
        st = FIPS.get(rec["STATEFP"])
        if st in (None, "PR", "AS", "GU", "MP", "VI"):
            continue
        n = rec[field]
        if n == "ZZ":
            continue
        dk = 0 if n in ("00", "98") else int(n)
        feats.append({"type": "Feature", "properties": {"k": "%s-%d" % (st, dk)},
                      "geometry": sr.shape.__geo_interface__})
    fc = {"type": "FeatureCollection", "features": feats}
    t = tp.Topology(fc, object_name="d", prequantize=1e5, toposimplify=0.002, prevent_oversimplify=True)
    j = json.loads(t.to_json())
    json.dump(j, open(os.path.join(OUT, name + ".json"), "w"), separators=(",", ":"))
    print(name, len(feats), "districts", os.path.getsize(os.path.join(OUT, name + ".json")) // 1024, "KB")
    return {f["properties"]["k"] for f in feats}


if __name__ == "__main__":
    shapes = {
        "cd116": cd_topo("cb_2018_us_cd116_20m.zip", "CD116FP", "cd116"),
        "cd118": cd_topo("cb_2022_us_cd118_20m.zip", "CD118FP", "cd118"),
        "cd119": cd_topo("cb_2024_us_cd119_20m.zip", "CD119FP", "cd119"),
    }
    sen_year(2018, rows_zip(os.path.join(SEN, "sen2018.zip")))
    sen_year(2022, rows_tab(os.path.join(SEN, "sen2022.tab")))
    sen_year(2024, rows_2024("US SENATE"))
    # races missing from the statewide file (Connecticut 2022): add them up from the county files
    for y in (2018, 2022, 2024):
        have = {(r["s"], r["sp"], r["ro"]) for r in senate[y]}
        for r in json.load(open(os.path.join(OUT, "sen%d.json" % y)))["races"]:
            if (r["s"], r["sp"], r["ro"]) in have:
                continue
            tot = [sum(v[i] for v in r["cty"].values()) for i in range(len(r["c"]) + 1)]
            senate[y].append({"s": r["s"], "sp": r["sp"], "ro": r["ro"], "c": [c + [v] for c, v in zip(r["c"], tot)],
                              "o": tot[-1], "t": sum(tot), "cty": 1})
            print("statewide from counties:", y, r["s"], senate[y][-1]["c"][:2])
        senate[y].sort(key=lambda r: (r["s"], r["sp"], r["ro"]))
    json.dump({"hist": senate}, open(os.path.join(OUT, "senate.json"), "w"), separators=(",", ":"))
    for y, rows, cd in ((2018, rows_zip(os.path.join(SEN, "house2018.zip")), "cd116"),
                        (2022, rows_tab(os.path.join(SEN, "house2022.tab")), "cd118"),
                        (2024, rows_2024("US HOUSE"), "cd119")):
        d = house_year(y, rows, cd, shapes[cd])
        miss = sorted(shapes[cd] - set(d))
        extra = sorted(set(d) - shapes[cd])
        print(y, "districts with no votes listed:", len(miss), miss)
        print(y, "results with no shape:", extra)
