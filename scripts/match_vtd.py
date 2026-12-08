"""Match MEDSL 2024 precinct names to Census 2020 voting districts (VTDs).

Names are turned into keys of several kinds (exact tokens, compact code, loose words + numbers,
numeric codes...). Kinds are tried strongest first; a precinct is matched only when its key is
shared by exactly one unmatched precinct and exactly one unused VTD (one-to-one), so a weak key
never glues many precincts onto one shape. Unmatched precincts keep their results; they are
listed in the county table but have no shape on the map.

Imported by build_precincts.py; run alone to print match rates:
python -I match_vtd.py <pres_rows.json> <vtd zip dir> [ST ...]
"""
import re, json, sys, os, collections

STOP = {"PRECINCT", "PCT", "PREC", "PR", "VOTING", "DISTRICT", "VTD", "ELECTION", "THE", "OF", "NO", "P", "ED", "CHARTER"}
ABBR = {"TOWNSHIP": "TWP", "TWSP": "TWP", "WARD": "W", "WD": "W", "WARDS": "W",
        "NORTH": "N", "SOUTH": "S", "EAST": "E", "WEST": "W_", "SAINT": "ST", "MOUNT": "MT",
        "FORT": "FT", "BOROUGH": "BORO", "CENTER": "CTR", "CENTRE": "CTR"}
NOISE = {"TWP", "TOWN", "CITY", "C", "T", "V", "VILLAGE", "BORO", "W", "D", "CHARTER", "PLANTATION", "GORE", "UT"}
KINDS = ["full", "compact", "sorted", "jur", "loose", "code", "words", "last"]


def toks(s):
    s = s.upper().replace("&", " AND ").replace("_", " ")
    s = re.sub(r"([A-Z])(\d)", r"\1 \2", s) if not re.fullmatch(r"[A-Z]{1,3}\d+[A-Z]?", s.strip()) else s
    out = []
    for t in re.findall(r"[A-Z]+|\d+", s):
        if t in STOP:
            continue
        if t.isdigit():
            t = str(int(t))
        out.append(ABBR.get(t, t))
    return out


def compact(s):
    s = re.sub(r"[^A-Z0-9]", "", s.upper()).lstrip("0")
    return re.sub(r"(?<![0-9])0+(?=[0-9])", "", s)


def loose(t):
    return [x for x in t if x not in NOISE and x != "0" and not (len(x) == 1 and x.isalpha())]


def keys(name, juris=None, vtd_code=None):
    """{kind: [keys]} for one name."""
    K = collections.defaultdict(list)
    name = name.strip()
    t = toks(name)
    if t:
        K["full"].append(" ".join(t))
        K["sorted"].append(" ".join(sorted(t)))
    c = compact(name)
    if c:
        K["compact"].append(c)
    lt = loose(t)
    if lt:
        K["loose"].append(" ".join(lt))
    words = [x for x in lt if not x.isdigit()]
    nums = [x for x in lt if x.isdigit()]
    if words and nums and len(words) <= 4:
        K["words"].append(" ".join(words))
    digits = re.sub(r"\D", "", name)
    if digits and re.fullmatch(r"[\d\s\-/.]+", name):
        K["code"].append(str(int(digits)))
        if len(digits) >= 5:
            K["last"].append(str(int(digits[-3:])))   # Colorado-style long codes
            K["last"].append(str(int(digits[-4:])))   # Texas-style
    if juris:
        jt = loose(toks(juris))
        own = [x for x in lt if x not in jt]
        n2 = [x for x in own if x.isdigit()]
        if re.fullmatch(r".*\b\d{4}$", name):  # Rhode Island "BURRILLVILLE 0301" -> 1
            n2 = [str(int(name[-2:]))]
        K["jur"].append(" ".join(jt + (n2 if n2 else own)))
    m_pre = re.match(r"^\d+_(.+)$", name)  # Missouri: "6_GREENTOP"
    if m_pre:
        for k, v in keys(m_pre.group(1)).items():
            if k in ("full", "compact", "loose", "sorted"):
                K[k] += v
    if " - " in name:
        for part in name.split(" - "):
            for k, v in keys(part).items():
                if k in ("full", "compact", "loose"):
                    K[k] += v
    if vtd_code is not None:
        K["compact"].append(compact(vtd_code))
        if words:
            K["words"].append(" ".join(words))
        d = re.sub(r"\D", "", vtd_code)
        if d and re.fullmatch(r"\d+", vtd_code):
            K["code"].append(str(int(d)))
            K["last"].append(str(int(d[-3:])))
        K["jur"] += K["loose"]
    return K


def match(prec, vtds):
    """prec: [(idx, name, juris)], vtds: [(geoid, name, code)] -> {idx: geoid} (one-to-one)."""
    pk = {i: keys(n, j) for i, n, j in prec}
    vk = {g: keys(n, None, c) for g, n, c in vtds}
    out, used = {}, set()
    for kind in KINDS:
        vix = collections.defaultdict(set)
        for g, K in vk.items():
            if g not in used:
                for k in K.get(kind, []):
                    vix[k].add(g)
        pix = collections.defaultdict(set)
        for i, K in pk.items():
            if i not in out:
                for k in set(K.get(kind, [])):
                    pix[k].add(i)
        for i, K in pk.items():
            if i in out:
                continue
            for k in K.get(kind, []):
                if len(vix.get(k, ())) == 1 and len(pix[k]) == 1:
                    g = next(iter(vix[k]))
                    if g not in used:
                        out[i] = g
                        used.add(g)
                        break
    # Combined precincts ("100_LANCASTER/GLENWOOD", "BROOKFIELD 1 AND 2"): every part must name one unused VTD
    wix = collections.defaultdict(set)
    for g, K in vk.items():
        if g not in used:
            for kind in ("full", "loose"):
                for k in K.get(kind, []):
                    wix[k].add(g)
    for i, n, j in prec:
        if i in out:
            continue
        base = re.sub(r"^\d+_", "", n.strip())
        parts = [x for x in re.split(r"\s*(?:/|,|&|\+|AND)\s*", base.upper()) if x.strip()]
        if len(parts) < 2:
            continue
        gs, prev_words = [], []
        for part in parts:
            t = toks(part)
            if t and all(x.isdigit() for x in t) and prev_words:
                t = prev_words + t
            prev_words = [x for x in t if not x.isdigit()] or prev_words
            cand = set()
            for k in (" ".join(t), " ".join(loose(t))):
                c = wix.get(k, set()) - used
                if len(c) == 1:
                    cand = c
                    break
            if len(cand) != 1:
                gs = None
                break
            gs.append(next(iter(cand)))
        if gs and len(set(gs)) == len(gs):
            out[i] = gs
            used.update(gs)
    return out


TOWN_STATES = ("CT", "MA", "ME", "NH", "RI", "VT", "AK", "WI")


def read_vtds(path):
    import shapefile
    r = shapefile.Reader(path)
    names = [f[0] for f in r.fields[1:]]
    return r, names


COUSUB = {}


def load_cousub(path):
    """Census national_cousub2020.txt -> {state+county+cousub: name}; needed for Michigan."""
    for line in open(path, encoding="utf-8", errors="replace"):
        x = line.rstrip("\r\n").split("|")
        if len(x) > 6 and x[1].isdigit():
            COUSUB[x[1] + x[2] + x[4]] = x[6]


def vtd_name(st, rec):
    n = rec["NAME20"]
    if st == "MI" and re.fullmatch(r"\d{13}", n):  # county(3) cousub(5) ward(2) precinct(3)
        town = COUSUB.get("26" + n[:3] + n[3:8])
        if town:
            return f"{town} {int(n[10:13])} Ward {int(n[8:10])}"
    return n


def match_state(st, d, recs):
    """recs: list of dicts of VTD attributes. Returns {row index: GEOID20 or [GEOID20, ...]}."""
    byc = collections.defaultdict(list)
    for rec in recs:
        rec = dict(rec, NAME20=vtd_name(st, rec))
        cf = "*" if st in TOWN_STATES else rec["STATEFP20"] + rec["COUNTYFP20"]
        byc[cf].append((rec["GEOID20"], rec["NAME20"], rec["VTDST20"]))
    pc = collections.defaultdict(list)
    for i, x in enumerate(d["rows"]):
        if st in TOWN_STATES:
            pc["*"].append((i, x[2], x[1]))
        else:
            pc[x[0]].append((i, x[2], None))
    out = {}
    for cf, pl in pc.items():
        out.update(match(pl, byc.get(cf, [])))
    if st == "WI":
        wisconsin_wards(d, recs, out)
    return out


def wisconsin_wards(d, recs, out):
    """'TOWN OF BARABOO WARDS 1-3,5' -> the 2020 ward shapes 'BARABOO - T 0001' ... (all must exist and be unused)."""
    used = set()
    for v in out.values():
        used.update(v if isinstance(v, list) else [v])
    ix = collections.defaultdict(set)
    for rec in recs:
        m = re.match(r"^(.*?) - ?([CTV])? ?(\d+)$", rec["NAME20"].strip(), re.I)
        if m:
            town, typ, w = " ".join(toks(m.group(1))), (m.group(2) or "").upper(), int(m.group(3))
            ix[(town, typ, w)].add(rec["GEOID20"])
            ix[(town, "", w)].add(rec["GEOID20"])
    for i, x in enumerate(d["rows"]):
        if i in out:
            continue
        m = re.match(r"^(TOWN|VILLAGE|CITY) OF (.+?) WARDS? ([\d,\-& ]+)$", x[2].strip().upper())
        if not m:
            continue
        typ, town = m.group(1)[0], " ".join(toks(m.group(2)))
        wards = []
        for part in re.split(r"[,&]", m.group(3)):
            a = re.findall(r"\d+", part)
            if len(a) == 2 and "-" in part:
                wards += range(int(a[0]), int(a[1]) + 1)
            elif a:
                wards.append(int(a[0]))
        gs = []
        for w in wards:
            c = (ix.get((town, typ, w)) or ix.get((town, "", w)) or set()) - used
            if len(c) != 1:
                gs = None
                break
            gs.append(next(iter(c)))
        if gs:
            out[i] = gs if len(gs) > 1 else gs[0]
            used.update(gs)


if __name__ == "__main__":
    rows = json.load(open(sys.argv[1]))
    zdir = sys.argv[2]
    want = sys.argv[3:]
    if want and want[0].endswith(".txt"):
        load_cousub(want.pop(0))
    want = want or sorted(rows)
    for st in want:
        d = rows[st]
        p = os.path.join(zdir, d["fips"] + ".zip")
        if not os.path.exists(p) or os.path.getsize(p) < 100000:
            print(st, "no VTD file"); continue
        r, names = read_vtds(p)
        recs = [dict(zip(names, x)) for x in r.records()]
        m = match_state(st, d, recs)
        tot = sum(sum(x[3:6]) for x in d["rows"]) or 1
        got = sum(sum(d["rows"][i][3:6]) for i in m)
        print(f"{st} precincts {len(d['rows'])} matched {len(m)} ({got/tot:.0%} of votes); vtds {len(recs)}")
