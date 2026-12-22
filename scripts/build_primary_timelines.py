"""Primary timelines: when each contest voted, the delegates it gave, and when candidates left the race.

Usage: python -I -X utf8 scripts/build_primary_timelines.py <folder> <site>
  <folder>  2008_D.html, 2008_D_results.html   Wikipedia "2008 Democratic Party presidential primaries" and "Results of the
                                               2008 Democratic Party presidential primaries" (index.php?action=render)
Writes <site>/data/prim_time/2008_D.json. Sample race: other years' articles are laid out differently and need their own reader.
Delegates are the pledged delegates estimated on the night ("Election result"); "end" is the article's final estimate, after
later conventions and switches. Florida and Michigan voted early against party rules; their delegates enter on May 31, 2008,
when the party restored them at half a vote each. The article's own totals count those two states in full, so "end" does too.
"""
import json, os, re, sys
from html.parser import HTMLParser

SRC, SITE = sys.argv[1:3]
class P(HTMLParser):
    """Wikitables as rows of [text, struck-out text removed], with rowspan and colspan filled in."""
    def __init__(s): super().__init__(); s.t = []; s.st = []; s.skip = 0; s.cell = None
    def handle_starttag(s, t, a):
        a = dict(a)
        if t == "br" and s.cell is not None and not s.skip: s.cell["t"] += " "
        if t in ("br", "img", "link", "meta", "hr", "input", "wbr", "col"): return
        k = t in ("sup", "style", "s") or "display:none" in (a.get("style") or "").replace(" ", "")
        s.st.append((t, k)); s.skip += k
        if t == "table": s.t.append([])
        elif t == "tr" and s.t: s.t[-1].append([])
        elif t in ("td", "th") and s.t and s.t[-1]:
            s.cell = {"t": "", "r": int(a.get("rowspan") or 1), "c": int(a.get("colspan") or 1)}; s.t[-1][-1].append(s.cell)
    def handle_endtag(s, t):
        if not any(x[0] == t for x in s.st): return
        while True:
            x, k = s.st.pop(); s.skip -= k
            if x == t: break
        if t in ("td", "th"): s.cell = None
    def handle_data(s, d):
        if s.cell is not None and not s.skip: s.cell["t"] += d
def tables(f):
    p = P(); html = open(os.path.join(SRC, f), encoding="utf-8").read(); p.feed(html); out = []
    for t in p.t:
        g, pend = [], {}
        for r in t:
            row, k, cells = {}, 0, iter(r)
            while True:
                if k in pend: row[k] = pend[k][0]; pend[k][1] -= 1; k += 1; continue
                c = next(cells, None)
                if c is None: break
                v = re.sub(r"\s+", " ", c["t"]).strip()
                for _ in range(c["c"]):
                    row[k] = v
                    if c["r"] > 1: pend[k] = [v, c["r"]]; pend[k][1] -= 1
                    k += 1
            pend = {i: v for i, v in pend.items() if v[1] > 0}
            g.append([row.get(i, "") for i in range(max(row, default=-1) + 1)])
        out.append(g)
    return html, out
MON = "January February March April May June July August September October November December".split()
def iso(s, y=2008):
    m = re.findall(r"(" + "|".join(MON) + r")?\s*(?:\d+–)?(\d{1,2})", s)[-1]; mon = re.search("|".join(MON), s)[0]
    return f"{y}-{MON.index(mon) + 1:02d}-{int(m[1]):02d}"
num = lambda s: float(s.replace(",", "").replace("½", ".5")) if re.match(r"[\d,]*½?$", s) and s else 0.0
AB = {v["n"]: k for k, v in json.load(open(os.path.join(SITE, "data", "represent_states.json"), encoding="utf-8")).items()}; AB["D.C."] = "DC"

html, T = tables("2008_D.html"); contests, end, todate = [], {}, []
for g in T:
    if len(g) < 4 or not g[0] or not g[0][0].startswith("Details"): continue
    h = g[2]; dated = h[0] == "Date"; li = h.index("Election link"); cs = [c for c in ("Obama", "Clinton", "Edwards") if c in h]
    a = {c: h.index(c) for c in cs}; z = {c: len(h) - 1 - h[::-1].index(c) for c in cs}
    for r in g[3:]:
        n = r[li]
        if n == "To date": todate.append({c: num(r[a[c]]) for c in cs}); continue
        if n in ("Total", "At-large vacancies"): continue
        m = re.match(r"(.+?) (caucuses|primary|convention)$", n); d = iso(r[0]) if dated else "2008-02-05"
        contests.append({"d": d, "n": m[1], "k": m[2], "ab": AB.get(m[1]), "del": {c: num(r[a[c]]) for c in cs if num(r[a[c]])}})
        for c in cs: end[c] = end.get(c, 0) + num(r[z[c]])
contests.sort(key=lambda c: c["d"])
# vote shares: the first event listed for each place in the results article
FULL = {"Clinton": "Hillary Clinton", "Obama": "Barack Obama", "Gravel": "Mike Gravel", "Edwards": "John Edwards", "Kucinich": "Dennis Kucinich",
        "Richardson": "Bill Richardson", "Biden": "Joe Biden", "Dodd": "Chris Dodd", "Uncommitted": "Uncommitted"}
_, T = tables("2008_D_results.html"); share = {}
g = next(g for g in T if g and g[0] and g[0][0] == "Event date"); h = [x.split(" ")[-1] for x in g[0]]
for r in g[1:]:
    if len(r) < 5: continue
    place = re.split(r" (?:\(|precinct|local|municipal|unit|caucus|primary|primaries|state|county|district|territorial|convention|Pledged|legislative|commonwealth)", r[1])[0].strip()
    v = {FULL[c]: int(m[1]) for c, x in zip(h[2:], r[2:]) if (m := re.search(r"(\d+)%", x))}
    k = "caucus" in r[1] or "precinct conv" in r[1]      # Texas calls its caucuses precinct conventions
    if v and (place, k) not in share: share[place, k] = v
for c in contests:
    key = {"D.C.": "District of Columbia", "U.S. Virgin Islands": "U.S. Virgin Islands"}.get(c["n"], c["n"])
    v = share.get((key, c["k"] == "caucuses")) or share.get((key, c["k"] != "caucuses"))
    if v: c["p"] = sorted(([k, x] for k, x in v.items() if x), key=lambda t: -t[1])[:5]
    c["del"] = {FULL[k]: x for k, x in c["del"].items()}
    if c["n"] in ("Florida", "Michigan"): c["held"] = "2008-05-31"; c["del"] = {k: x / 2 for k, x in c["del"].items()}
# departures, from the candidates table
ev = []
for last in ("Biden", "Dodd", "Richardson", "Kucinich", "Edwards", "Gravel"):
    m = re.search(re.escape(FULL[last]) + r" 2008 presidential campaign.{0,900}?Withdrew:.{0,60}?((?:January|February|March) \d+), 2008", html, re.S)
    ev.append({"d": iso(m[1]), "t": "out", "w": FULL[last], "x": "withdrew"})
ev += [{"d": "2008-05-14", "t": "note", "w": "John Edwards", "x": "endorsed Obama"},
       {"d": "2008-05-31", "t": "note", "w": "", "x": "The party restored Florida's and Michigan's delegates at half a vote each"},
       {"d": "2008-06-03", "t": "win", "w": "Barack Obama", "x": "passed 2,117 delegates, counting superdelegates, and secured the nomination"},
       {"d": "2008-06-07", "t": "out", "w": "Hillary Clinton", "x": "suspended the campaign and endorsed Obama"}]
ev.sort(key=lambda e: e["d"])
out = {"c": ["Barack Obama", "Hillary Clinton", "John Edwards"], "contests": contests, "ev": ev, "end": {FULL[k]: v for k, v in end.items()},
       "super": {"Barack Obama": 478, "Hillary Clinton": 246.5}, "need": 2117}
os.makedirs(os.path.join(SITE, "data", "prim_time"), exist_ok=True)
json.dump(out, open(os.path.join(SITE, "data", "prim_time", "2008_D.json"), "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
full = lambda c, x: x * (2 if "held" in c else 1)
tot = {k: sum(full(c, c["del"].get(k, 0)) for c in contests) for k in out["c"]}
print(len(contests), "contests;", "first estimates", tot, "article", todate[-1], "final", out["end"]); print("no shares:", [c["n"] for c in contests if "p" not in c]); print(ev)
assert tot["Barack Obama"] == todate[-1]["Obama"] and tot["Hillary Clinton"] == todate[-1]["Clinton"]
