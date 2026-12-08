"""Past Elections 1788-1864: county results where they exist, statewide results everywhere else.

Usage: python -I build_early.py <early.json> <ahcb_counties.shp> <ahcb_stateterr.shp> <site> [YEAR ...]

  early.json  from early_sources.py (Wikipedia county tables and infoboxes, A New Nation Votes county returns)
  ahcb_*.shp  Newberry Library Atlas of Historical County Boundaries (counties, states and territories by date)

Writes <site>/data/h/<year>.json for 1788-1864 and adds those years to <site>/data/h/index.json.
Each year lists its candidates (CANDS below); a county's "v" holds votes in that order, with "other" last.
States without county returns carry their statewide result ("st"), or only their electoral votes where the
legislature chose the electors.
"""
import datetime, difflib, json, os, re, sys, collections
import shapefile, shapely
from shapely.geometry import shape, mapping
import topojson as tp

src_path, ahcb_c, ahcb_s, site = sys.argv[1:5]
ONLY = {int(y) for y in sys.argv[5:]}
OUT = os.path.join(site, "data", "h")

# Party colours (Republican and Democratic match the rest of the site)
FED, DR, DEM, NR, WHIG, REP = "#d9822b", "#3a9a5b", "#174f97", "#c4704a", "#caa02a", "#b3201c"
# year: [(key, name, party, colour, electoral votes, label patterns)], checked in order; "Other" is added last.
CANDS = {
    1788: [("AF", "Anti-Federalist electors", "Anti-Federalist", DR, 0, r"Anti-Federalist|Clinton"),
           ("W", "George Washington", "Federalist electors", FED, 69, r"Washington|Federalist|both parties")],
    1792: [("AF", "Anti-Federalist electors", "Anti-Federalist", DR, 0, r"Anti-Federalist|Clinton"),
           ("W", "George Washington", "Federalist electors", FED, 132, r"Washington|Federalist|both parties")],
    1796: [("A", "John Adams", "Federalist", FED, 71, r"Adams|Federalist"),
           ("J", "Thomas Jefferson", "Democratic-Republican", DR, 68, r"Jefferson|Republican")],
    1800: [("A", "John Adams", "Federalist", FED, 65, r"^John Adams|Federalist"),
           ("J", "Thomas Jefferson", "Democratic-Republican", DR, 73, r"Jefferson|Republican")],
    1804: [("J", "Thomas Jefferson", "Democratic-Republican", DR, 162, r"Jefferson|Republican"),
           ("P", "Charles C. Pinckney", "Federalist", FED, 14, r"Pinckney|Federalist")],
    1808: [("M", "James Madison", "Democratic-Republican", DR, 122, r"Madison|Republican"),
           ("P", "Charles C. Pinckney", "Federalist", FED, 47, r"Pinckney|Federalist"),
           ("Mo", "James Monroe", "Democratic-Republican (Quids)", "#8fbf5a", 0, r"Monroe")],
    1812: [("M", "James Madison", "Democratic-Republican", DR, 128, r"Madison|Republican"),
           ("C", "DeWitt Clinton", "Federalist / Clintonian", FED, 89, r"Clinton|Federalist")],
    1816: [("Mo", "James Monroe", "Democratic-Republican", DR, 183, r"Monroe|Republican|Caucus"),
           ("K", "Rufus King", "Federalist", FED, 34, r"King|Federalist")],
    1820: [("Mo", "James Monroe", "Democratic-Republican", DR, 231, r"Monroe|Republican"),
           ("F", "Federalist electors", "Federalist", FED, 0, r"Federalist")],
    1824: [("Ja", "Andrew Jackson", "Democratic-Republican (Jackson)", DEM, 99, r"Jackson"),
           ("Ad", "John Quincy Adams", "Democratic-Republican (Adams)", NR, 84, r"Adams"),
           ("Cr", "William H. Crawford", "Democratic-Republican (Crawford)", DR, 41, r"Crawford"),
           ("Cl", "Henry Clay", "Democratic-Republican (Clay)", WHIG, 37, r"Clay")],
    1828: [("D", "Andrew Jackson", "Democratic", DEM, 178, r"Jackson|Democratic"),
           ("NR", "John Quincy Adams", "National Republican", NR, 83, r"Adams|National Republican")],
    1832: [("D", "Andrew Jackson", "Democratic", DEM, 219, r"Jackson|Democratic"),
           ("NR", "Henry Clay", "National Republican", NR, 49, r"Clay|National Republican"),
           ("Fl", "John Floyd", "Nullifier", "#6d4c41", 11, r"Floyd|Nullifier"),
           ("AM", "William Wirt", "Anti-Masonic", "#a45aa0", 7, r"Wirt|Anti-Masonic")],
    1836: [("D", "Martin Van Buren", "Democratic", DEM, 170, r"Van Buren|Democratic"),
           ("Ha", "William Henry Harrison", "Whig", WHIG, 73, r"Harrison"),
           ("Wh", "Hugh Lawson White", "Whig", "#a17a1c", 26, r"White"),
           ("Wb", "Daniel Webster", "Whig", "#e2c56a", 14, r"Webster"),
           ("Mg", "Willie P. Mangum", "Whig", "#8d6e63", 11, r"Mangum")],
    1840: [("W", "William Henry Harrison", "Whig", WHIG, 234, r"Harrison|Whig"),
           ("D", "Martin Van Buren", "Democratic", DEM, 60, r"Van Buren|Democratic"),
           ("L", "James G. Birney", "Liberty", "#7b4fa6", 0, r"Birney|Liberty")],
    1844: [("D", "James K. Polk", "Democratic", DEM, 170, r"Polk|Democratic"),
           ("W", "Henry Clay", "Whig", WHIG, 105, r"Clay|Whig"),
           ("L", "James G. Birney", "Liberty", "#7b4fa6", 0, r"Birney|Liberty")],
    1848: [("W", "Zachary Taylor", "Whig", WHIG, 163, r"Taylor|Whig"),
           ("D", "Lewis Cass", "Democratic", DEM, 127, r"Cass|Democratic"),
           ("FS", "Martin Van Buren", "Free Soil", "#6f9a2e", 0, r"Van Buren|Free Soil")],
    1852: [("D", "Franklin Pierce", "Democratic", DEM, 254, r"Pierce|^Democratic"),
           ("W", "Winfield Scott", "Whig", WHIG, 42, r"Scott|^Whig"),
           ("FS", "John P. Hale", "Free Soil", "#6f9a2e", 0, r"Hale|Free Soil")],
    1856: [("D", "James Buchanan", "Democratic", DEM, 174, r"Buchanan|Democratic"),
           ("R", "John C. Frémont", "Republican", REP, 114, r"Fr.mont|Republican"),
           ("KN", "Millard Fillmore", "American (Know Nothing)", "#b5577e", 8, r"Fillmore|American|Know Nothing")],
    1860: [("R", "Abraham Lincoln", "Republican", REP, 180, r"Lincoln|Republican"),
           ("SD", "John C. Breckinridge", "Southern Democratic", "#2a9fb8", 72, r"^(John C\.? )?Breckinridge|Southern Democratic"),
           ("CU", "John Bell", "Constitutional Union", "#e09a2a", 39, r"^John Bell|Constitutional Union"),
           ("D", "Stephen A. Douglas", "Democratic", DEM, 12, r"^Stephen (A\. )?Douglas(?!.*Fusion)|^Democratic|Northern Democratic")],
    1864: [("R", "Abraham Lincoln", "National Union (Republican)", REP, 212, r"Lincoln|National Union|Union|Republican"),
           ("D", "George B. McClellan", "Democratic", DEM, 21, r"McClellan|Democratic")],
}
NOTES = {
    1788: "Every elector voted for Washington; the county map shows Federalist against Anti-Federalist elector tickets.",
    1792: "Every elector voted for Washington; the county map shows Federalist against Anti-Federalist elector tickets.",
    1796: "Electors cast two votes each; the counts here are first-choice tickets.",
    1800: "Jefferson and Burr tied at 73; the House chose Jefferson.",
    1808: "George Clinton received 6 electoral votes.",
    1820: "One New Hampshire elector voted for John Quincy Adams.",
    1824: "No majority: the House chose John Quincy Adams.",
    1864: "The eleven Confederate states did not vote.",
}
# electoral votes the state infoboxes leave out or misfile, from the national results tables
EV_FIX = {1796: {"North Carolina": {"J": 11, "A": 1}, "Tennessee": {"J": 3}}, 1800: {"Tennessee": {"J": 3}},
          1808: {"New York": {"M": 13, "O": 6}, "Tennessee": {"M": 5}},
          1812: {"Massachusetts": {"C": 22}, "Tennessee": {"M": 8}, "Ohio": {"M": 7}},
          1820: {"New Hampshire": {"Mo": 7, "O": 1}, "Maryland": {"Mo": 11}}, 1832: {"New Jersey": {"D": 8}},
          1860: {"New Jersey": {"R": 4, "D": 3}}}
OTHER_EV = {1808: 6, 1820: 1}
FUSION = re.compile(r"Fusion|Scattering|Various|Write-in|^Other", re.I)


def eday(y):
    if y == 1788:
        return datetime.date(1789, 1, 7)
    if y >= 1848:  # one national Election Day from 1848
        d = datetime.date(y, 11, 2)
        while d.weekday() != 1:
            d += datetime.timedelta(1)
        return d
    return datetime.date(y, 11, 1)


def ckey(y, label):
    if FUSION.search(label):
        return None
    for k, n, p, col, ev, pat in CANDS[y]:
        if re.search(pat, label):
            return k
    return None


src = json.load(open(src_path))
cr = shapefile.Reader(ahcb_c[:-4] if ahcb_c.endswith(".shp") else ahcb_c, encoding="latin-1")
crec = [r.as_dict() for r in cr.records()]
sr = shapefile.Reader(ahcb_s[:-4] if ahcb_s.endswith(".shp") else ahcb_s, encoding="latin-1")
srec = [r.as_dict() for r in sr.records()]
_cache = {}


def trim(g, min_area=0.002):
    if g.geom_type != "MultiPolygon":
        return g
    parts = sorted(g.geoms, key=lambda q: -q.area)
    keep = [q for q in parts if q.area >= min_area] or parts[:1]
    return keep[0] if len(keep) == 1 else shapely.MultiPolygon(keep)


def geom(reader, i, key):
    if (key, i) not in _cache:
        g = shape(reader.shape(i).__geo_interface__)
        _cache[(key, i)] = trim(g if g.is_valid else g.buffer(0))
    return _cache[(key, i)]


def norm(s):
    s = s.upper().replace("SAINT ", "ST ").replace("ST. ", "ST ")
    s = re.sub(r"\b(COUNTY|COUNTIES|PARISH|CO)\b\.?", "", s)
    return re.sub(r"[^A-Z]", "", s)


idx_path = os.path.join(OUT, "index.json")
index = json.load(open(idx_path))
by_year = {e["y"]: e for e in index["years"]}

for y in sorted(CANDS):
    if ONLY and y not in ONLY:
        continue
    e = eday(y)
    cands = CANDS[y]
    keys = [c[0] for c in cands] + ["O"]
    K = len(keys)
    valid_c = [i for i, r in enumerate(crec) if r["START_DATE"] <= e <= r["END_DATE"]]
    by_state = collections.defaultdict(list)
    for i in valid_c:
        by_state[crec[i]["STATE_TERR"]].append(i)
    votes = collections.defaultdict(lambda: [0] * K)   # AHCB index -> votes
    st = {}
    unmatched = []
    states_with_counties = set()
    for k, d in src["county"].items():
        yy, sname = k.split("|")
        if int(yy) != y and not (y == 1788 and yy == "1789"):
            continue
        pool = by_state.get(sname) or by_state.get(sname + " Territory", [])   # Michigan voted in 1836 before statehood
        names = {}
        for i in pool:
            for n in (crec[i]["NAME"], crec[i]["FULL_NAME"] or ""):
                names.setdefault(norm(n), i)
        hit = 0
        for cname, lv in d["rows"].items():
            nn = norm(cname.split("(")[0])
            i = names.get(nn)
            if i is None:
                m = difflib.get_close_matches(nn, list(names), 1, 0.82)
                i = names[m[0]] if m else None
            if i is None:
                unmatched.append((sname, cname)); continue
            hit += 1
            for label, v in lv.items():
                kk = ckey(y, label)
                votes[i][keys.index(kk) if kk else K - 1] += v or 0
        if hit:
            states_with_counties.add(sname)
    # statewide results and electoral votes from the infoboxes
    for k, d in src["state"].items():
        yy, sname = k.split("|")
        if int(yy) != y:
            continue
        v, ev = [0] * K, [0] * K
        anypv = False
        for n, p, pv, evv in d["cands"]:
            kk = ckey(y, n) if n else None    # by name first: DeWitt Clinton was a Democratic-Republican too
            if kk is None and (not n or y >= 1804):   # before 1804 the party would also catch the running mates
                kk = ckey(y, p or "")
            j = keys.index(kk) if kk else K - 1
            if pv:
                v[j] += pv; anypv = True
            if evv and not (y <= 1792 and kk != "W"):   # electors cast two votes; the second was for vice president
                ev[j] += evv
        if sname in EV_FIX.get(y, {}):
            ev = [EV_FIX[y][sname].get(kk, 0) for kk in keys]
        st[sname] = {"v": v if anypv else None, "ev": ev, "leg": not anypv}
    for sname, fx in EV_FIX.get(y, {}).items():   # states with no infobox at all
        if sname not in st:
            st[sname] = {"v": None, "ev": [fx.get(kk, 0) for kk in keys], "leg": False}
    for sname in states_with_counties:   # fill statewide totals from the counties where the infobox has none
        if sname in st and st[sname]["v"] is None:
            tot = [0] * K
            for i in by_state[sname]:
                if i in votes:
                    tot = [a + b for a, b in zip(tot, votes[i])]
            st[sname]["v"], st[sname]["leg"] = tot, False
    feats = []
    for i in valid_c:
        r = crec[i]
        p = {"n": (r["FULL_NAME"] or r["NAME"]).title(), "s": r["STATE_TERR"], "_l": "c"}
        if r["FIPS"]:
            p["f"] = r["FIPS"]
        if i in votes and sum(votes[i]):
            p["v"] = votes[i]
        feats.append({"type": "Feature", "id": "h%d" % r["ID_NUM"], "properties": p, "geometry": mapping(geom(cr, i, "c"))})
    for i, r in enumerate(srec):
        if r["START_DATE"] <= e <= r["END_DATE"]:
            feats.append({"type": "Feature", "id": r["ID"], "properties": {"n": r["FULL_NAME"], "t": r["TERR_TYPE"], "_l": "s"},
                          "geometry": mapping(geom(sr, i, "s"))})
    topo = json.loads(tp.Topology({"type": "FeatureCollection", "features": feats}, prequantize=1e6,
                                  toposimplify=0.008, topoquantize=5e4, presimplify=False).to_json())
    geoms = next(iter(topo["objects"].values()))["geometries"]
    topo["objects"] = {"c": {"type": "GeometryCollection", "geometries": []}, "s": {"type": "GeometryCollection", "geometries": []}}
    for g in geoms:
        topo["objects"][g["properties"].pop("_l")]["geometries"].append(g)
    json.dump({"y": y, "topo": topo, "st": st}, open(os.path.join(OUT, "%d.json" % y), "w"), separators=(",", ":"))
    pv = [sum((s["v"] or [0] * K)[j] for s in st.values()) for j in range(K)]
    ev = [c[4] for c in cands] + [OTHER_EV.get(y, 0)]
    by_year[y] = {"y": y, "c": [{"k": c[0], "n": c[1], "p": c[2], "col": c[3]} for c in cands] + [{"k": "O", "n": "Other", "p": "", "col": "#a9a59c"}],
                  "pv": pv, "ev": ev, "note": NOTES.get(y, ""), "cs": sorted(states_with_counties)}
    stev = [sum(s["ev"][j] for s in st.values()) for j in range(K)]
    if stev != ev:
        print("  EV by state", stev, "vs national", ev, flush=True)
    print(y, "counties", len(valid_c), "with votes", sum(1 for i in votes if sum(votes[i])), "states w/ counties", len(states_with_counties),
          "states", len(st), "unmatched", len(unmatched), unmatched[:6], os.path.getsize(os.path.join(OUT, "%d.json" % y)) // 1024, "KB", flush=True)

index["years"] = [by_year[y] for y in sorted(by_year)]
index["source"] = ("A New Nation Votes (Tufts, CC0); Wikipedia (CC BY-SA 4.0); Algara & Amlani (CC0); "
                   "Newberry Library AHCB; U.S. Census Bureau")
json.dump(index, open(idx_path, "w"), separators=(",", ":"))
