"""Add religion, schooling and prior offices to data/presidents.json, and add the vice presidents.

Usage: python -I scripts/build_pres_extra.py <dir> <site>
<dir> holds Wikipedia wikitext fetched with action=raw:
  List_of_vice_presidents_of_the_United_States.wiki
  Religious_affiliations_of_presidents_of_the_United_States.wiki
  Religious_affiliations_of_vice_presidents_of_the_United_States.wiki
  List_of_presidents_of_the_United_States_by_education.wiki
  art/<Name>.wiki + art/index.json   each president's and vice president's article (index: name -> file)
  places/<Title>.wiki + places/need.json   the article of each birth and death place (for {{coord}})
Offices and their dates come from each article's infobox; military service from its service_years; schools from the
education list (presidents) or the infobox (vice presidents). Years of study come from the SCHOOL_YEARS table below,
taken from the same articles' text. Presidents keep their existing birth, death and term data.
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wikibio import infobox, text, date, offices, military

SRC, SITE = sys.argv[1:3]
rd = lambda f: open(os.path.join(SRC, f), encoding="utf-8").read()
idx = json.load(open(os.path.join(SRC, "art", "index.json")))
PJ = os.path.join(SITE, "data", "presidents.json")
DATA = json.load(open(PJ, encoding="utf-8"))
PRES = DATA["p"]
ALIAS = {"James Garfield": "James A. Garfield", "Richard M. Nixon": "Richard Nixon", "Gerald R. Ford": "Gerald Ford"}
nm = lambda s: ALIAS.get(s.strip(), s.strip())

def strip_refs(s):
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"<ref[^>]*/>", "", s)
    return re.sub(r"<ref[^>]*>.*?</ref>", "", s, flags=re.S)

# ---- religion
REL = {}
for n, r in re.findall(r"^#\s*\[\[([^\]|]+)(?:\|[^\]]*)?\]\]\s*[–-]\s*(.+)$", strip_refs(rd("Religious_affiliations_of_presidents_of_the_United_States.wiki")), re.M):
    REL[nm(n)] = text(re.sub(r"\{\{main\|.*?\}\}", "", r))
vt = strip_refs(rd("Religious_affiliations_of_vice_presidents_of_the_United_States.wiki"))
vt = vt[:vt.find("{|", vt.find("{|") + 2)]
for row in vt.split("\n|-")[1:]:
    cells = [c[1:].strip() for c in row.strip().split("\n") if c.startswith("|")]
    if len(cells) >= 5:
        n = text(cells[2]); r = text(cells[4])
        r = re.split(r"\.\s|;", r)[0].strip()
        REL.setdefault(nm(n), r)

def rel_group(r):
    t = (r or "").lower()
    for k, g in [("catholic", "Catholic"), ("episcopal", "Episcopalian / Anglican"), ("anglican", "Episcopalian / Anglican"), ("presbyterian", "Presbyterian"),
                 ("unitarian", "Unitarian"), ("baptist", "Baptist"), ("methodist", "Methodist"), ("quaker", "Quaker"), ("friends", "Quaker"),
                 ("congregational", "Congregationalist"), ("reformed", "Dutch Reformed"), ("disciples", "Disciples of Christ"), ("deis", "Deist"),
                 ("lutheran", "Lutheran"), ("protestant", "Protestant (unspecified)"), ("christian", "Christian (other)")]:
        if k in t:
            return g
    return "Other / none" if t else None

# ---- schools (presidents: the education list; vice presidents: the infobox)
EDU = {}
et = strip_refs(rd("List_of_presidents_of_the_United_States_by_education.wiki"))
i = et.find("! Presidents")
tbl = et[i:et.find("\n|}", i)]
for row in tbl.split("\n|-")[1:]:
    cells = [c for c in re.split(r"\n\|", "\n" + row.strip()) if c.strip()]
    if len(cells) < 4:
        continue
    n = nm(text(re.sub(r"^\s*nowrap\s*\|", "", cells[0])))
    def items(c):
        c = re.sub(r"''none''", "", c)
        return [x.strip() for x in re.split(r"<br\s*/?>", c) if text(x).strip()]
    EDU[n] = {"hs": [text(x) for x in items(cells[1])], "ug": [text(x) for x in items(cells[2])], "gr": [text(x) for x in items(cells[3])]}

def level(ug, gr, infob=""):
    """Highest education: a degree is assumed unless the entry says withdrew/did not graduate/attended/transferred-only."""
    done = lambda xs: [x for x in xs if not re.search(r"withdrew|did not graduate|attended|auditor|course program|transferred|general course", x, re.I)]
    g, u = [x for x in done(gr) if not re.search(r"staff college|national security|war college|industrial college", x, re.I)], done(ug)
    allx = " ".join(g + ([infob] if infob else []))
    if g or re.search(r"\b(JD|LLB|MBA|MA|AM|PhD|MD|LLM|MS)\b", infob):
        if re.search(r"law|J\.D|LLB|JD", allx, re.I): return "Law degree"
        if re.search(r"Ph\.?D|Johns Hopkins", allx): return "Doctorate"
        if g and re.search(r"staff college|national security|war college", " ".join(g), re.I) and not u: return "Bachelor's"
        return "Master's" if g or re.search(r"\b(MBA|MA|AM|MS)\b", infob) else "Bachelor's"
    if u or re.search(r"\b(BA|AB|BS|BSc)\b", infob): return "Bachelor's"
    if ug or gr or infob: return "Some college"
    return "No college"

# ---- vice presidents: names, parties, numbers
VPT = rd("List_of_vice_presidents_of_the_United_States.wiki")
VPS = []
chunks = re.split(r"'''\{\{sortname\|", VPT)[1:]
PARTY = {"Pro-Administration": "Federalist", "Federalist": "Federalist", "Democratic-Republican": "Democratic-Republican", "Democratic": "Democratic",
         "Whig": "Whig", "Republican": "Republican", "National Union": "National Union"}
for k, ch in enumerate(chunks, 1):
    f, l = ch.split("|")[:2]
    l = l.split("}")[0]
    d = re.search(r"dab=([^|}]*)", ch.split("}}")[0])
    n = f + " " + l + (" (%s)" % d.group(1) if d else "")
    pm = re.search(r"party colou?r\|([^}]+)\}\}", ch)
    p = pm.group(1) if pm else ""
    p = next((v for kk, v in PARTY.items() if p.startswith(kk) or kk in p), "None")
    if "Whig" in p: p = "Whig"
    body = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", ch, flags=re.S)
    while re.search(r"\{\{efn[^{}]*\}\}", body) or re.search(r"\{\{efn", body):
        nb = re.sub(r"\{\{(?!efn)[^{}]*\}\}", "", body); nb = re.sub(r"\{\{efn[^{}]*\}\}", "", nb)
        if nb == body: break
        body = nb
    body = body.replace("&nbsp;", " ").replace("''Incumbent''", "Incumbent")
    terms = re.findall(r"([A-Z][a-z]+ \d{1,2}, \d{4})\s*<br\s*/?>\s*[–-]\s*<br\s*/?>\s*([A-Z][a-z]+ \d{1,2}, \d{4}|Incumbent)", body)
    VPS.append({"k": str(k), "n": n, "p": p, "t": [[date(a), date(b) if b != "Incumbent" else None] for a, b in terms]})

# ---- coordinates of places
need = json.load(open(os.path.join(SRC, "places", "need.json")))
KNOWN = {"Newark, New Jersey": [40.736, -74.172], "Philadelphia": [39.953, -75.164], "New York City": [40.713, -74.006],
         "Danbury, Connecticut": [41.395, -73.454]}   # place articles whose {{coord}} only points at Wikidata


def coord(title):
    if title in KNOWN:
        return KNOWN[title]
    f = os.path.join(SRC, "places", re.sub(r"[^A-Za-z0-9]+", "_", title) + ".wiki")
    if not os.path.exists(f):
        return None
    for m in re.finditer(r"\{\{coord\s*\|([^}]*)\}\}", open(f, encoding="utf-8").read(), re.I):
        ps = [x.strip() for x in m.group(1).split("|") if "=" not in x and ":" not in x and x.strip()]
        if not ps or not re.fullmatch(r"-?[\d.]+", ps[0]):
            continue
        if not any(x in ("N", "S") for x in ps):
            return [round(float(ps[0]), 3), round(float(ps[1]), 3)]
        def take(ps):
            nums = []
            while ps and re.fullmatch(r"-?[\d.]+", ps[0]):
                nums.append(float(ps.pop(0)))
            h = ps.pop(0) if ps and ps[0] in "NSEW" else ""
            v = sum(x / 60 ** i for i, x in enumerate(nums))
            return -v if h in ("S", "W") else v
        lat = take(ps); lon = take(ps)
        return [round(lat, 3), round(lon, 3)]
    return [38.905, -77.016] if "D.C" in title or "Washington" in title else None


def place_text(v):
    t = text(v)
    t = re.sub(r",?\s*(U\.S\.|US|United States|British America|British Empire|Kingdom of Great Britain)\s*$", "", t)
    return re.sub(r",?\s*(U\.S\.|British America)\s*$", "", t).strip(" ,")

# ---- school years (first and last calendar year enrolled), from each person's article text
SCHOOL_YEARS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "school_years.json"), encoding="utf-8"))

PLACE_FIX = {"Richard Mentor Johnson|birth_place": [38.25, -85.66]}   # Beargrass Creek; the infobox links only "Virginia"
ED_FIX = {"John C. Calhoun": "Bachelor's"}   # infobox lists "Yale College" without the degree (graduated 1804)


def jobs_of(n, ib):
    js = [j for j in offices(ib) if j[0] not in ("President", "Vice President")] + military(ib)
    js = [j for j in js if j[2]]
    # merge overlapping military stints of the same branch
    js.sort(key=lambda j: (j[0], j[1], j[2]))
    out = []
    for j in js:
        if out and j[0] == "Military" == out[-1][0] and j[1] == out[-1][1] and out[-1][3] and j[2][:4] <= str(int(out[-1][3][:4]) + 1):
            out[-1][3] = max(out[-1][3], j[3] or out[-1][3]); continue
        out.append(j)
    out.sort(key=lambda j: j[2])
    return out

def vp_terms(ib):
    return [[j[2], j[3]] for j in offices(ib) if j[0] == "Vice President"]

ib_of = {n: infobox(open(os.path.join(SRC, "art", f), encoding="utf-8").read()) for n, f in idx.items()}
pres_by_name = {p["n"]: p for p in PRES}

for p in PRES:
    ib = ib_of[p["n"]]
    p["rel"] = REL.get(p["n"]); p["rg"] = rel_group(p["rel"])
    e = EDU.get(p["n"], {"hs": [], "ug": [], "gr": []})
    p["sch"] = [x for x in e["ug"] + e["gr"]]
    p["ed"] = level(e["ug"], e["gr"])
    p["occ"] = text(ib.get("occupation", "") or ib.get("profession", ""))
    p["jobs"] = jobs_of(p["n"], ib)
    vt = next((v["t"] for v in VPS if v["n"] == p["n"]), None)
    if vt: p["vp"] = vt
    p["sy"] = SCHOOL_YEARS.get(p["n"], [])

V = []
for v in VPS:
    ib = ib_of[v["n"]]
    pr = pres_by_name.get(v["n"])
    rec = {"k": v["k"], "n": re.sub(r" \(vice president\)$", "", v["n"]), "p": v["p"], "t": v["t"]}
    if pr:
        rec.update({"b": pr["b"], "d": pr["d"], "pk": pr["k"]})
    else:
        def pl(k, dk):
            if not ib.get(k) and not ib.get(dk): return None
            t = need.get(v["n"] + "|" + k)
            c = PLACE_FIX.get(v["n"] + "|" + k) or (coord(t) if t else None)
            return [date(ib.get(dk, "")), place_text(ib.get(k, "")), *(c or [None, None])]
        rec["b"] = pl("birth_place", "birth_date"); rec["d"] = pl("death_place", "death_date")
    edu = text(ib.get("education", "") or ib.get("alma_mater", ""))
    rec["sch"] = [x.strip() for x in edu.split(";") if x.strip()]
    rec["ed"] = ED_FIX.get(rec["n"]) or (level([], [], edu) if not pr else pr["ed"])
    if pr: rec["sch"] = pr["sch"]
    rec["rel"] = REL.get(v["n"]) or REL.get(rec["n"]); rec["rg"] = rel_group(rec["rel"])
    rec["occ"] = text(ib.get("occupation", "") or ib.get("profession", ""))
    rec["jobs"] = jobs_of(v["n"], ib) if not pr else pr["jobs"]
    rec["sy"] = SCHOOL_YEARS.get(rec["n"], SCHOOL_YEARS.get(v["n"], []))
    V.append(rec)

DATA["v"] = V
DATA["note"] = DATA["note"].split(" Religion")[0] + (" Religion, schools and offices: Wikipedia (\"Religious affiliations of presidents/vice presidents of the United States\","
    " \"List of presidents of the United States by education\" and each person's infobox; CC BY-SA 4.0). Years of study are approximate.")
json.dump(DATA, open(PJ, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(len(PRES), "presidents,", len(V), "vice presidents")
for v in V:
    if not v["b"] or v["b"][2] is None or (v["d"] and v["d"][2] is None):
        print("  missing place", v["n"], v["b"], v["d"])
    if not v["t"]:
        print("  no VP term", v["n"])
