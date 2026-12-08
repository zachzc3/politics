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
    m_cp = re.search(r"\bCOUNTY PRECINCT (\d+)$", name.upper())  # New Mexico VTDs: "Luna County Precinct 12"
    if m_cp:
        K["code"].append(str(int(m_cp.group(1))))
    elif len(t) == 1 and t[0].isdigit() and not re.fullmatch(r"[\d\s\-/.]+", name):
        K["code"].append(t[0])  # "PRECINCT 001", "PCT 001"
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
    m_pre = re.match(r"^\d[\dA-Z&]*_(.+)$", name)  # Missouri: "6_GREENTOP"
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
        base = re.sub(r"^\d[\dA-Z&]*_", "", n.strip())
        parts = [x for x in re.split(r"\s*(?:/|,|&|\+|\bAND\b)\s*", base.upper()) if x.strip()]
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
    late_pass(prec, vtds, out, used)
    return out


def _lead(name):
    """Leading precinct code: '06 Green School' -> {'6'}, '12-2 Station Camp' -> {'122', '1202'}, 'A01 Allerton' -> {'A1'}."""
    m = re.match(r"^\s*([A-Z]?\d+[A-Z]?)(?:-(\d+))?(?=\s|$)", name.upper())
    if not m:
        return set()
    a, b = m.group(1), m.group(2)
    if b:
        da = re.sub(r"\D", "", a)
        return {compact(a + b), str(int(da) * 100 + int(b))} if da == a else set()
    return {compact(a)}


def _pair(name):
    """Ward-precinct pairs: "VTD - RC 1-4", "Precinct 1-4" and South Dakota's "Precinct-0104" -> (1, 4)."""
    s = name.strip().upper()
    m = re.search(r"(?<![\d-])(\d{1,2})-(\d{1,2})$", s)
    if m and not re.search(r"\d-\d{1,2}-\d{1,2}$", s):
        return int(m.group(1)), int(m.group(2))
    m = re.search(r"PRECINCT-?\s*(\d{2})(\d{2})$", s)
    return (int(m.group(1)), int(m.group(2))) if m else None


def _abbr_parts(name):
    """('ALDN', (1,)) from 'ALDN 001'; ('ARCADIA', (10,)) from 'Town of Arcadia 10 LD 1' or 'ARCADIA - 10TH'."""
    s = re.sub(r"\bL\.?D\.?:?\s*\d+", " ", name.upper())          # legislative district suffix
    s = re.sub(r"(\d+)(?:ST|ND|RD|TH)\b", r"\1", s)                  # ordinals
    s = re.sub(r"^\s*\d+\s+(?=[A-Z])", "", s)                          # leading county code "0101 DU-01"
    t = loose(toks(s))
    w = "".join(x for x in t if not x.isdigit())
    n = tuple(sorted(int(x) for x in t if x.isdigit()))
    return (w, n) if w and n else None


def _abbrev_of(a, b):
    """a is b with letters dropped (ALDN/ALDEN, AN/ANDES, DU/DUANESBURG), same first letter."""
    if not a or not b or a[0] != b[0] or len(a) > len(b):
        return False
    it = iter(b)
    return all(ch in it for ch in a)


def _adeds(name, is_row):
    if is_row:
        d = name.strip()
        return (int(d[-5:-3]), int(d[-3:])) if re.fullmatch(r"\d{5,6}", d) else None
    m = re.search(r"\bAD\s*(\d+)\s*ED\s*(\d+)", name.upper())
    return (int(m.group(1)), int(m.group(2))) if m else None


GENERIC = {"CHURCH", "CH", "BAPTIST", "BAPT", "BC", "FIRST", "1ST", "COMMUNITY", "COMM", "CTR", "CENTER", "SCHOOL",
           "SCH", "ELEM", "HIGH", "FIRE", "DEPT", "FD", "VFD", "VOL", "HALL", "TOWN", "CITY", "COUNTY", "METHODIST",
           "UMC", "UM", "NEW", "OLD", "MT", "ST", "N", "S", "E", "W_", "W", "LIBRARY", "PARK", "ABSENTEE", "PROVISIONAL",
           "VOTING", "VTG", "HOUSE", "BOX", "BEAT", "ROAD", "RD", "THE", "AND", "OF", "GYM", "UNITED", "CHRISTIAN"}


def _first_words(name, n):
    """Leading distinctive words of a polling-place name: "PREC 1010 - HUFFMAN BAPTIST CH" -> "HUFFMAN"
    (Alabama names precincts after polling places, abbreviated differently in returns and shapes)."""
    s = name.upper()
    if " - " in s and re.match(r"^\s*(PREC|PCT|PRECINCT)?\s*\d+\s+-", s):
        s = s.split(" - ", 1)[1]
    s = re.sub(r"^\s*\d+\s+(?=[A-Z])", "", s)
    w = [x for x in toks(s) if not x.isdigit()]
    if not w or w[0] in GENERIC or len(w[0]) < 4 or len(w) < n:
        return None
    return " ".join(w[:n])


def late_pass(prec, vtds, out, used):
    """Weaker keys, tried only on what the main kinds left, still one-to-one:
    a shared leading code, 'Assembly District + Election District', and abbreviated town + number."""
    for test in ("lead", "aded", "pair", "abbr", "fw2", "fw1"):
        rows = [(i, n) for i, n, _ in prec if i not in out]
        shapes = [(g, n) for g, n, _ in vtds if g not in used]
        cand = {}
        for i, n in rows:
            if test == "lead":
                k = _lead(n)
                cand[i] = {g for g, m in shapes if k & _lead(m)} if k else set()
            elif test == "aded":
                k = _adeds(n, True)
                cand[i] = {g for g, m in shapes if k and _adeds(m, False) == k}
            elif test == "pair":
                k = _pair(n)
                cand[i] = {g for g, m in shapes if k and _pair(m) == k}
            elif test in ("fw2", "fw1"):
                k = _first_words(n, 2 if test == "fw2" else 1)
                cand[i] = {g for g, m in shapes if k and _first_words(m, len(k.split())) == k}
            else:
                k = _abbr_parts(n)
                cand[i] = set()
                if k:
                    for g, m in shapes:
                        q = _abbr_parts(m)
                        if q and q[1] == k[1] and (_abbrev_of(k[0], q[0]) or _abbrev_of(q[0], k[0])):
                            cand[i].add(g)
        back = collections.Counter(g for c in cand.values() for g in c)
        for i, c in cand.items():
            if len(c) == 1:
                g = next(iter(c))
                if back[g] == 1 and g not in used:
                    out[i] = g
                    used.add(g)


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
    if "MCDFIPS" in rec:  # Michigan 2024 shapes already carry readable names
        return n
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
    if st in PREPASS and any(r.get("_official") for r in recs):
        out = PREPASS[st](d, recs)
        done = set()
        for g in out.values():
            done.update(g if isinstance(g, list) else [g])
        for cf in list(byc):
            byc[cf] = [v for v in byc[cf] if v[0] not in done]
        for cf in list(pc):
            pc[cf] = [v for v in pc[cf] if v[0] not in out]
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
            ix[(town, typ, w)].add(rec["GEOID20"])  # typ "" only when the 2020 name gives no C/T/V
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


# ---------- Michigan's own 2024 precinct shapes ----------
TYPE_WORDS = {"CITY": "C", "TWP": "T", "TOWN": "T", "VILLAGE": "V"}


def town_key(name, use_type=True):
    """'Ann Arbor charter township' / 'ANN ARBOR CHARTER TOWNSHIP' -> ('ANN ARBOR', 'T')."""
    t = toks(name)
    typ = ""
    for w in t:
        if w in TYPE_WORDS:
            typ = TYPE_WORDS[w]
    base = " ".join(w for w in t if w not in TYPE_WORDS and w not in ("C", "T", "V"))
    return (base, typ if use_type else "")


MI_ROW = re.compile(r"^(.*?) (\d+) WARD (\d+)([A-Z]*)$")


def mi_row_parts(name):
    m = MI_ROW.match(name.strip().upper())
    if not m:
        return None
    town, prec, ward, suf = m.groups()
    return town_key(town), int(ward), str(int(prec)) + suf


def michigan_2024(d, recs):
    """Match MEDSL rows ('DETROIT CITY 251 Ward 0', 'LIVONIA CITY 1 Ward 0A') to the State of Michigan's 2024 precincts
    (county, township/city code, ward, precinct). Ward first, then without the ward when that is unique."""
    shp1, shp2 = collections.defaultdict(set), collections.defaultdict(set)
    for rec in recs:
        town = COUSUB.get("26" + rec["COUNTYFP20"] + rec["MCDFIPS"])
        if not town:
            continue
        tk = town_key(town)
        pm = re.match(r"0*(\d+)([A-Z]*)$", rec["PRECINCT"].strip().upper())
        if not pm:
            continue
        p = pm.group(1) + pm.group(2)
        shp1[(rec["COUNTYFP20"], tk, int(rec["WARD"] or 0), p)].add(rec["GEOID20"])
        shp2[(rec["COUNTYFP20"], tk, p)].add(rec["GEOID20"])
    rk2 = collections.Counter()
    parts = {}
    for i, x in enumerate(d["rows"]):
        pp = mi_row_parts(x[2])
        if pp:
            parts[i] = pp
            rk2[(x[0][2:], pp[0], pp[2])] += 1
    out, used = {}, set()
    for i, (tk, ward, p) in parts.items():
        cf = d["rows"][i][0][2:]
        c = shp1.get((cf, tk, ward, p), set()) - used
        if len(c) != 1 and rk2[(cf, tk, p)] == 1:
            c = shp2.get((cf, tk, p), set()) - used
        if len(c) == 1:
            out[i] = next(iter(c))
            used |= c
    return out


# ---------- New York City: Board of Elections election districts ----------
def nyc_eds(d, recs):
    """MEDSL NYC rows '001/23' (election district / assembly district) -> ElectDist 23001."""
    ix = {}
    for rec in recs:
        if rec.get("ElectDist") is not None:
            ix[int(rec["ElectDist"])] = rec["GEOID20"]
    out = {}
    for i, x in enumerate(d["rows"]):
        m = re.fullmatch(r"\s*(\d+)\s*/\s*(\d+)\s*", x[2])
        if m and x[0] in ("36005", "36047", "36061", "36081", "36085"):
            g = ix.get(int(m.group(2)) * 1000 + int(m.group(1)))
            if g:
                out[i] = g
    return out


# ---------- Utah: VISTA ballot areas (precinct + subprecinct) ----------
def utah_ballot(d, recs):
    """'ALT001' = precinct ALT001; 'APV01' = precinct 27APV subprecinct 01; a precinct reported whole takes all its
    subprecinct shapes. Matched within the county."""
    k1, k2 = collections.defaultdict(set), collections.defaultdict(set)
    for rec in recs:
        if "PrecinctID" not in rec:
            continue
        pid = re.sub(r"^\d+", "", (rec["PrecinctID"] or "").upper())
        sub = str(rec.get("SubPrecinctID") or "")
        sub = "" if sub in ("None", "") else sub
        c = rec["STATEFP20"] + rec["COUNTYFP20"]
        k1[(c, compact(pid + sub))].add(rec["GEOID20"])
        k2[(c, compact(pid))].add(rec["GEOID20"])
    out, used = {}, set()
    rows = [(i, x[0], compact(x[2])) for i, x in enumerate(d["rows"])]
    for i, c, k in rows:
        s = k1.get((c, k), set()) - used
        if len(s) == 1:
            out[i] = next(iter(s)); used |= s
    for i, c, k in rows:
        if i in out:
            continue
        s = k2.get((c, k), set()) - used
        if s:
            out[i] = sorted(s) if len(s) > 1 else next(iter(s)); used |= s
    return out


PREPASS = {"MI": michigan_2024, "NY": nyc_eds, "UT": utah_ballot}
