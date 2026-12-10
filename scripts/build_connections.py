"""How presidents are connected: data/connections.json for connections.html.

Usage: python -I scripts/build_connections.py <dl_pres2> <dl_conn> <site> [<data/primaries.json>]
<dl_pres2>/art/*.wiki + art/index.json   each president's and vice president's Wikipedia article (as for build_pres_extra.py)
<dl_conn>/*.wiki   Wikipedia lists, raw wikitext:
  List_of_secretaries_of_state_of_the_United_States, United_States_Secretary_of_the_Treasury, United_States_Secretary_of_War,
  List_of_secretaries_of_defense_of_the_United_States, United_States_Attorney_General, United_States_Secretary_of_the_Navy,
  United_States_Secretary_of_the_Interior, United_States_Secretary_of_Commerce, United_States_Postmaster_General,
  United_States_Ambassador_to_the_United_Nations, White_House_Chief_of_Staff, List_of_United_States_major_party_presidential_tickets
Ties (edges):
  vp     vice president under a president (the president's infobox and the VP list in data/presidents.json)
  cab    served in a president's cabinet (or as UN ambassador / chief of staff): the officeholder lists, by overlapping dates
  under  any other office held "under" a president, as the person's infobox says (president1 = ... next to an office)
  seat   preceded or succeeded each other in the same office (infobox predecessor / successor)
  run    running mates on a major-party ticket
  rival  opponents in a general election (major-party nominees of the same year)
  prim   rivals in the same party's presidential primaries (from data/primaries.json, when given)
  fam    family (infobox parents, spouse and children, plus a few well-known ties set below)
People who are not presidents or vice presidents are kept when they tie to at least two presidents or vice presidents,
or were a major-party presidential nominee.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from wikibio import infobox, text, date  # noqa: E402

PRES2, CONN, SITE = sys.argv[1:4]
PRIM = sys.argv[4] if len(sys.argv) > 4 else None
P = json.load(open(os.path.join(SITE, "data", "presidents.json"), encoding="utf-8"))
ART = os.path.join(PRES2, "art")
IDX = json.load(open(os.path.join(ART, "index.json"), encoding="utf-8"))


def rd(path):
    t = open(path, encoding="utf-8").read()
    return re.sub(r"<ref[^>/]*/>|<ref[^>]*>.*?</ref>", "", t, flags=re.S)


def norm(t):
    t = re.sub(r"\s+", " ", t.replace("_", " ")).strip()
    return t[:1].upper() + t[1:]


# ---- people ----
nodes = {}   # name -> dict
ALIAS = {"Hillary Rodham": "Hillary Clinton", "Hillary Rodham Clinton": "Hillary Clinton", "Jimmy Carter": "Jimmy Carter",
         "Calvin Coolidge": "Calvin Coolidge", "Gerald R. Ford": "Gerald Ford", "Kamala D. Harris": "Kamala Harris",
         "Al Gore Jr.": "Al Gore", "Eleanor Roosevelt": "Eleanor Roosevelt", "Thomas R. Marshall": "Thomas R. Marshall",
         "George Bush": "George H. W. Bush", "Teddy Roosevelt": "Theodore Roosevelt"}


NOTPERSON = re.compile(r"\b(Amendment|Leader|Secretary|Ambassador|ambassadors|List|Mayor|Court|Governor|Senate|House|Party|party|"
                       r"Committee|Office|office|States|Union|Democrats?|Nothing|Dixiecrat|Constitution|Department|Army|Navy|"
                       r"Council|Convention|Congress|election|Assembly|Legislature|Territory|Commission|Bureau|District|Speaker|"
                       r"President|Vice|Attorney|General|Postmaster|Chief|Minister|Treasurer|Comptroller|vacant|Vacant|Position|position|seat|politician)\b")
ALIAS.update({"Edwin Stanton": "Edwin M. Stanton", "Robert Smith": "Robert Smith", "Gerald R. Ford Jr.": "Gerald Ford"})


def canon(n):
    n = norm(re.sub(r"\s*\([^)]*\)\s*$", "", n))
    return ALIAS.get(n, n)


def is_person(n):
    return bool(n) and not NOTPERSON.search(n) and len(n.split()) >= 2


def node(n, kind="o"):
    n = canon(n)
    e = nodes.setdefault(n, {"n": n, "k": kind})
    if {"p": 0, "v": 1, "c": 2, "o": 3}[kind] < {"p": 0, "v": 1, "c": 2, "o": 3}[e["k"]]:
        e["k"] = kind
    return n


for p in P["p"]:
    n = node(p["n"], "p")
    nodes[n].update(num=p["k"], pa=p["p"], t=p["t"], b=p["b"][0][:4])
for v in P["v"]:
    n = node(v["n"], "v")
    if nodes[n]["k"] == "v":
        nodes[n].update(num=v["k"], pa=v["p"], t=v["t"], b=v["b"][0][:4])
CORE = {n for n, e in nodes.items() if e["k"] in "pv"}

edges = {}   # (a, b, type) -> label list


def tie(a, b, ty, label, year=None):
    a, b = canon(a), canon(b)
    if a == b or not is_person(a) and a not in nodes or not is_person(b) and b not in nodes:
        return
    k = (min(a, b), max(a, b), ty)
    e = edges.setdefault(k, {"l": [], "y": year})
    if label not in e["l"]:
        e["l"].append(label)
    if year and (not e["y"] or year < e["y"]):
        e["y"] = year


def links(v):
    return [canon(m) for m in re.findall(r"\[\[([^\]|#]+)", v)]


def named(v):
    """linked names, plus plain names in list items that match a known person"""
    out = links(v)
    for item in text(v).split(";"):
        c = canon(item.strip())
        if c in nodes and c not in out:
            out.append(c)
    return out


# ---- infoboxes of presidents and vice presidents ----
for name, f in IDX.items():
    me = canon(name)
    if me not in nodes:
        continue
    ib = infobox(rd(os.path.join(ART, f)))
    nums = sorted({re.sub(r"^\D*?(\d*)$", r"\1", k) for k in ib if re.match(r"(office|title|term_start)\d*$", k)}, key=lambda x: int(x or 0))
    for i in nums:
        off = text(ib.get("office" + i) or ib.get("title" + i) or "")
        off = re.sub(r"^\d+(st|nd|rd|th)\s+", "", off) or "an office"
        y = (date(ib.get("term_start" + i)) or "")[:4] or None
        for pres in named(ib.get("president" + i, "")):
            if nodes.get(pres, {}).get("k") == "p" and pres != me and "Vice President" not in off:
                lab = f"{me} served under {pres}" + (f" as {off}" if off != "an office" else "")
                tie(me, pres, "under", lab, y)
        for vp in named(ib.get("vice_president" + i, "") or ib.get("vicepresident" + i, "")):
            if "President of the United States" in off:
                tie(me, vp, "vp", f"{vp} was {me}'s vice president", y)
        for key, verb in (("predecessor", "succeeded"), ("successor", "preceded")):
            for o in links(ib.get(key + i, ""))[:2]:
                if re.search(r"(office|position|seat) (established|abolished)|constituency|district", o, re.I):
                    continue
                if "President of the United States" in off or "Vice President of the United States" in off:
                    continue    # succession in the top two offices is shown by the chain itself
                tie(me, o, "seat", f"{me} {verb} {o} as {off}", y)
    for key, lab in (("parents", "parent"), ("children", "child"), ("spouse", "spouse")):
        for o in links(ib.get(key, "")):
            if re.search(r"family$|^list of", o, re.I):
                continue
            tie(me, o, "fam", f"{o} is {me}'s {lab}" if lab != "spouse" else f"{me} and {o} were married")

# a few ties no infobox lists
for a, b, l in (("William Henry Harrison", "Benjamin Harrison", "Benjamin Harrison was William Henry Harrison's grandson"),
                ("Theodore Roosevelt", "Franklin D. Roosevelt", "fifth cousins; Franklin married Theodore's niece Eleanor"),
                ("Theodore Roosevelt", "Eleanor Roosevelt", "Eleanor Roosevelt was Theodore Roosevelt's niece"),
                ("James Madison", "Zachary Taylor", "second cousins"),
                ("John Adams", "John Quincy Adams", "John Quincy Adams was John Adams's son"),
                ("George H. W. Bush", "George W. Bush", "George W. Bush is George H. W. Bush's son"),
                ("Bill Clinton", "Hillary Clinton", "Bill Clinton and Hillary Clinton are married")):
    node(b)
    tie(a, b, "fam", l)

# ---- vice presidents (from presidents.json: each VP's president by overlapping dates) ----
for v in P["v"]:
    for s, e in v["t"]:
        for p in P["p"]:
            for ps, pe in p["t"]:
                if s < (pe or "2099") and (e or "2099") > ps and canon(v["n"]) != canon(p["n"]):
                    tie(v["n"], p["n"], "vp", f"{canon(v['n'])} was {canon(p['n'])}'s vice president", max(s, ps)[:4])


# ---- cabinet lists ----
def sortname(m):
    f, l, t = m.group(1), m.group(2), m.group(3)
    return (t if t and "=" not in t else f"{f} {l}").strip()


def person(row):
    m = re.search(r"'''\s*\{\{sortname\|([^|}]+)\|([^|}]+)(?:\|([^|}]+))?[^}]*\}\}", row)
    if m:
        return sortname(m)
    m = re.search(r"'''\s*\[\[([^\]|]+)", row)
    if m:
        return m.group(1).strip()
    # plain {{sortname}}: the first one in the row is the officeholder, unless the row's only one is a president
    # (a president column on a continuation row)
    sn = [sortname(m) for m in re.finditer(r"\{\{sortname\|([^|}]+)\|([^|}]+)(?:\|([^|}]+))?[^}]*\}\}", row)]
    if len(sn) >= 2 or (sn and nodes.get(canon(sn[0]), {}).get("k") != "p"):
        return sn[0]
    return None


def row_dates(row):
    out = []
    for m in re.finditer(r"\{\{(?:dts|start date|end date)\|[^}]*\}\}|[A-Z][a-z]+ \d{1,2}, \d{4}|\b(?:Incumbent|present)\b", row):
        s = m.group(0)
        out.append("2099-12-31" if s in ("Incumbent", "present") else date(s))
    return [d for d in out if d]


CAB = {"List_of_secretaries_of_state_of_the_United_States": "Secretary of State",
       "United_States_Secretary_of_the_Treasury": "Secretary of the Treasury", "United_States_Secretary_of_War": "Secretary of War",
       "List_of_secretaries_of_defense_of_the_United_States": "Secretary of Defense", "United_States_Attorney_General": "Attorney General",
       "United_States_Secretary_of_the_Navy": "Secretary of the Navy", "United_States_Secretary_of_the_Interior": "Secretary of the Interior",
       "United_States_Secretary_of_Commerce": "Secretary of Commerce", "United_States_Postmaster_General": "Postmaster General",
       "United_States_Ambassador_to_the_United_Nations": "Ambassador to the United Nations", "White_House_Chief_of_Staff": "White House Chief of Staff"}


def full(d):
    return (d + "-01-01")[:10] if len(d) == 4 else (d + "-01")[:10] if len(d) == 7 else d


for f, office in CAB.items():
    path = os.path.join(CONN, f + ".wiki")
    if not os.path.exists(path):
        print("missing", f)
        continue
    t = rd(path)
    cur, n = None, 0
    for row in re.split(r"\n\|-", t):
        if "{{dts" not in row and "{{start date" not in row and not re.search(r"[A-Z][a-z]+ \d{1,2}, \d{4}", row):
            continue
        if re.search(r"wikitable|^\s*==|\n==|to the present", row):     # headings and table starts, not officeholders
            cur = None
            continue
        nm, ds = person(row), row_dates(row)
        if not nm:     # a row naming someone without the bold or sortname markup (acting officers): not a continuation
            lk = [l for l in re.findall(r"\[\[([^\]|#]+)", row) if not re.match(r"(File|Image):", l) and is_person(canon(l))
                  and nodes.get(canon(l), {}).get("k") != "p"]
            nm = lk[0] if lk else None
            if nm:
                cur = None
                continue
        if nm and not re.match(r"(File|Image):", nm):
            cur = nm
        if not cur or len(ds) < 2 or re.search(r"acting", row[:400], re.I) and len(ds) < 2:
            continue
        s, e = full(ds[0]), full(ds[1])
        if e < s or s < "1789":
            continue
        days = (int(e[:4]) - int(s[:4])) * 365 + (int(e[5:7]) - int(s[5:7])) * 30
        if days < 60:     # acting caretakers
            continue
        for p in P["p"]:
            for ps, pe in p["t"]:
                pe = pe or "2099-12-31"
                if s < pe and e > ps and (min(e, pe) > max(s, ps)):
                    ov = (int(min(e, pe)[:4]) - int(max(s, ps)[:4])) * 365 + (int(min(e, pe)[5:7]) - int(max(s, ps)[5:7])) * 30
                    if ov >= 45:
                        tie(cur, p["n"], "cab", f"{canon(cur)} was {canon(p['n'])}'s {office}", max(s, ps)[:4])
                        n += 1
    print(office, n, "ties")

# ---- tickets: running mates and general-election rivals ----
TK = rd(os.path.join(CONN, "List_of_United_States_major_party_presidential_tickets.wiki"))
tickets = {}
for row in re.split(r"\n\|-", TK):
    m = re.search(r"\[\[(\d{4}) United States presidential election", row)
    if not m:
        continue
    y = int(m.group(1))
    cells = [c for c in re.split(r"\n\|", row)[1:]]
    people = []
    for c in cells:
        for l in re.findall(r"\[\[([^\]|#]+)", c):
            if not is_person(canon(l)) or re.search(r"Whig|Federalist|Democratic|Republican", l):
                continue
            people.append(canon(l))
    if not people:
        continue
    pres_nom, vp_nom = people[0], people[1] if len(people) > 1 else None
    tickets.setdefault(y, []).append((pres_nom, vp_nom))
nom = set()
for y, tl in sorted(tickets.items()):
    for pn, vn in tl:
        node(pn, "c")
        nom.add(canon(pn))
        if vn:
            node(vn)
            tie(pn, vn, "run", f"{pn} and {vn}, running mates in {y}", str(y))
    for i in range(len(tl)):
        for j in range(i + 1, len(tl)):
            tie(tl[i][0], tl[j][0], "rival", f"{tl[i][0]} and {tl[j][0]} ran against each other in {y}", str(y))
print(len(tickets), "elections with tickets,", len(nom), "nominees")

# ---- primaries ----
if PRIM and os.path.exists(PRIM):
    pr = json.load(open(PRIM, encoding="utf-8"))
    for race in pr["races"]:
        top = [c["n"] for c in race["c"] if not c.get("x") and not c.get("late") and ((c.get("del") or 0) >= 20 or (c.get("pct") or 0) >= 10)][:4]
        for i in range(len(top)):
            for j in range(i + 1, len(top)):
                tie(top[i], top[j], "prim", f"{top[i]} and {top[j]} ran in the {race['y']} {race['p']} primaries", str(race["y"]))

# ---- keep the people in between ----
adj = {}
for (a, b, ty) in edges:
    adj.setdefault(a, set()).add(b)
    adj.setdefault(b, set()).add(a)
keep = set(CORE) | {n for n in nom}
keep |= {n for n, nb in adj.items() if len(nb & CORE) >= 2}
for n in keep:
    node(n)
out_nodes = []
for n in sorted(keep):
    e = nodes[n]
    out_nodes.append({k: v for k, v in e.items() if k in ("n", "k", "num", "pa", "t", "b")})
pairs = {}
for (a, b, ty), e in sorted(edges.items()):
    if a in keep and b in keep:
        pairs.setdefault((a, b), []).append([ty, e["l"][0], e["y"]])
ORDER = ["fam", "vp", "run", "cab", "under", "rival", "prim", "seat"]
out_edges = [{"a": a, "b": b, "r": sorted(r, key=lambda x: ORDER.index(x[0]))} for (a, b), r in sorted(pairs.items())]
res = {"note": "Ties between presidents, vice presidents and the people in between, from Wikipedia (each president's and "
               "vice president's infobox; lists of cabinet officers, UN ambassadors and White House chiefs of staff; "
               "List of United States major party presidential tickets; CC BY-SA 4.0) and the site's primaries data.",
       "nodes": out_nodes, "edges": out_edges}
json.dump(res, open(os.path.join(SITE, "data", "connections.json"), "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
from collections import Counter
print(len(out_nodes), "people", Counter(n["k"] for n in out_nodes), len(out_edges), "pairs", Counter(x[0] for e in out_edges for x in e["r"]))
