"""Primary timelines: when each contest voted, the delegates it gave, and when candidates left the race.

Usage: python -I -X utf8 scripts/build_primary_timelines.py <folder> <site>
  <folder>  <race>.html and <race>_results.html for 2008_D, 2016_D, 2016_R and 2020_D: Wikipedia "<year> <party> Party
            presidential primaries" and "Results of the ..." (index.php?action=render)
Writes <site>/data/prim_time/<race>.json. Each article is laid out differently, so each race has its own reader.
Delegates are pledged (bound) delegates as each contest gave them:
  2008 D  estimates from the night. Florida and Michigan voted early against party rules; their delegates enter on May 31,
          2008, when the party restored them at half a vote each. The article counts those two states in full.
  2016 D  the results table's estimates, without superdelegates.
  2016 R  the results table, including unbound delegates who later backed a candidate.
  2020 D  each contest's own table in the results article, before withdrawn candidates' delegates were reassigned.
2008 D, 2016 D and 2016 R are checked against the totals their articles print, and the script stops if they don't match
(2016 R: the article's rows and header differ by 1 for Kasich, 2 for Carson and 1 for Paul). 2020 D must add up to all 3,979 pledged delegates.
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
            rm = re.search(r"\d+", a.get("rowspan") or "1"); cm = re.search(r"\d+", a.get("colspan") or "1")
            s.cell = {"t": "", "r": int(rm.group()) if rm else 1, "c": int(cm.group()) if cm else 1}; s.t[-1][-1].append(s.cell)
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

def race_2008_D():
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
           "need": 2117, "note": NOTE08}
    full = lambda c, x: x * (2 if "held" in c else 1)
    tot = {k: sum(full(c, c["del"].get(k, 0)) for c in contests) for k in out["c"]}
    print("2008_D", len(contests), "contests;", "first estimates", tot, "article", todate[-1], "final", out["end"]); print("no shares:", [c["n"] for c in contests if "p" not in c]); 
    assert tot["Barack Obama"] == todate[-1]["Obama"] and tot["Hillary Clinton"] == todate[-1]["Clinton"]
    return out

NOTE08 = ("Delegates are pledged delegates as estimated on the night, without superdelegates. Florida and Michigan voted early against "
          "party rules, and their delegates count from May 31, at half a vote each. The source's final estimate, after later conventions "
          "and switches and with both states' delegates counted in full, was Obama 1,823½, Clinton 1,726½.")
AB["District of Columbia"] = "DC"
def left(rows, di=None):
    """[name, date, endorsement] from a candidates table."""
    h = rows[0]; di = h.index("Campaign suspended"); o = []
    for r in rows[1:]:
        if len(r) <= di: continue
        m = re.match(r"(\w+ \d+), (\d{4})(?: ?\((.*?)\))?", r[di])
        if not m: continue
        e = next((x.strip() for x in re.split(r"[;,] (?=(?:co-)?endorsed)|; ", m[3] or "") if re.match("(co-)?endorsed", x.strip())), "")
        e = re.sub(r" (?:as presumptive nominee|as nominee|who later chose.*|but rescinded.*|, then no endorsement)", "", e)
        o.append([r[0], iso(m[1], int(m[2])), e])
    return sorted(o, key=lambda x: x[1])
outs = lambda L: [{"d": d, "t": "out", "w": n, "x": "withdrew" + (f" ({e})" if e else "")} for n, d, e in L]
def finish(c):
    """Winner by vote (None for a tie); a contest with no recorded vote goes to whoever took the most delegates."""
    if c.get("w"): return c
    p = c.get("p") or []
    if p: c["w"] = None if len(p) > 1 and p[0][1] == p[1][1] else p[0][0]
    elif c["del"]: c["w"] = max(c["del"], key=c["del"].get)
    return c
def check(k, contests, want):
    got = {n: sum(c["del"].get(n, 0) for c in contests) for n in want}
    print(k, len(contests), "contests;", got); assert got == want, (k, want)
kind = lambda s: "convention" if re.search("onvention", s) and "caucus" not in s.lower() else "caucuses" if "caucus" in s.lower() else "primary"

def race_2016_D():
    _, T = tables("2016_D.html"); C = "Hillary Clinton"; B = "Bernie Sanders"; cs = []
    g = next(g for g in T if g and g[0][0] == "Date" and len(g[0]) == 17); tot = next(r for r in g if r[0] == "Total")
    for r in g[3:]:
        m = re.match(r"[A-Z][a-z]{2} ", r[0])
        if not m: continue
        d = "2016-%02d-%02d" % ([x[:3] for x in MON].index(r[0][:3]) + 1, int(re.findall(r"\d+", r[0])[-1]))
        nb = "Non-binding" in r[8]; p = [[n, round(float(re.search(r"\(([\d.]+)%", x)[1]), 1)] for n, x in ((C, r[6]), (B, r[7]))]
        c = {"d": d, "n": r[1], "k": kind(r[5]), "ab": AB.get(r[1]), "del": {} if nb else {n: num(x) for n, x in ((C, r[8]), (B, r[11])) if num(x)},
             "p": sorted(p, key=lambda t: -t[1])}
        if nb: c["nb"] = 1
        cs.append(finish(c))
    check("2016_D", cs, {C: num(tot[8]), B: num(tot[11])})
    cand = [left(g) for g in T if g and "Campaign suspended" in g[0]]; L = [x for l in cand for x in l]
    ev = outs([x for x in L if "2016-01-31" < x[1] < "2016-06-30"]) + [
        {"d": "2016-06-06", "t": "win", "w": C, "x": "reached a majority of delegates, counting superdelegates, by the Associated Press's count"},
        {"d": "2016-07-12", "t": "out", "w": B, "x": "endorsed Clinton"}]
    return {"c": [C, B], "contests": cs, "ev": ev, "early": [x for x in L if x[1] < "2016-02-01"], "need": 2382,
            "note": "Delegates are estimated pledged delegates from each contest, without superdelegates. Nebraska and Washington also held primaries "
                    "that gave no delegates; the map shows who won their caucuses. ✕ for Sanders marks the Clinton endorsement; the campaign formally ended at the July convention."}

def race_2016_R():
    _, T = tables("2016_R_results.html"); g = next(g for g in T if g and g[0][0] == "Dates"); names = g[0][2:14]; cs = []
    want = {n: float(re.search(r"/ ([\d,]+)\)", x)[1].replace(",", "")) for n, x in zip(names, g[1][2:14])}
    for r in g[3:]:
        m = re.match(r"([A-Z][a-z]{2}) (\d+), 2016", r[0])
        if not m: continue
        end = re.search(r"\(Apr .*?(\d+)\)", r[1]); nm = re.split(r" (?:Binding|Territorial|State|District and|Convention)", r[1])[0]
        d = "2016-%02d-%02d" % ([x[:3] for x in MON].index(m[1]) + 1, int(end[1] if end else m[2]))
        dl, v = {}, {}
        for n, x in zip(names, r[2:14]):
            if a := re.search(r"\((\d+) delegate", x): dl[n] = float(a[1])
            if a := re.search(r"\(([\d,]+) votes", x): v[n] = int(a[1].replace(",", ""))
        c = {"d": d, "n": nm.replace("US Virgin", "U.S. Virgin"), "k": kind(r[1]), "ab": AB.get(nm), "del": {n: x for n, x in dl.items() if x}}
        t = re.search(r"\(([\d,]+) votes", r[14]); t = int(t[1].replace(",", "")) if t else 0
        if t:
            v["Uncommitted or other"] = t - sum(v.values())
            c["p"] = [[n, round(x / t * 100, 1)] for n, x in sorted(v.items(), key=lambda q: -q[1]) if x / t >= (.1 if n[0] == "U" else .01)][:5]
        cs.append(finish(c))
    cs.sort(key=lambda c: c["d"])
    want.update({"John Kasich": want["John Kasich"] + 1, "Ben Carson": want["Ben Carson"] + 2, "Rand Paul": want["Rand Paul"] - 1})   # the article's rows and header disagree by these
    check("2016_R", cs, want)
    _, T = tables("2016_R.html"); L = [x for g in T if g and "Campaign suspended" in g[0] for x in left(g)]
    ev = outs([x for x in L if x[1] > "2016-01-31"]) + [
        {"d": "2016-05-03", "t": "note", "w": "Donald Trump", "x": "was called the presumptive nominee by the party chairman"},
        {"d": "2016-05-26", "t": "win", "w": "Donald Trump", "x": "passed the 1,237 delegates needed, with help from unbound delegates"}]
    return {"c": ["Donald Trump", "Ted Cruz", "Marco Rubio", "John Kasich"], "contests": cs, "ev": ev, "early": [x for x in L if x[1] < "2016-02-01"], "need": 1237,
            "note": "Delegates are counted on the day of each contest, including unbound delegates who only later backed a candidate (in Pennsylvania, North Dakota, "
                    "Guam, American Samoa and the U.S. Virgin Islands, for example). So the running count can differ from the counts reported at the time: on May 26, when Trump passed 1,237, it stands at 1,234. The source's own totals differ by one or two delegates for Kasich, Carson and Paul. "
                    "Colorado, North Dakota and Wyoming's second round chose delegates at conventions, with no public vote."}

def race_2020_D():
    html, T = tables("2020_D_results.html"); _, M = tables("2020_D.html"); cs = []
    sched = [r for r in next(g for g in M if g and g[0][0].startswith("Date (daily")) [3:] if not r[0].startswith("Total")]
    res = [g for g in T if g and any(r and r[0] == "Candidate" and "%" in r for r in g[:3])]
    assert len(sched) == len(res), (len(sched), len(res))
    moved = {r[0]: (r[1], r[2]) for r in next(g for g in M if g and g[0][0] == "Primary")[1:]}
    cap = dict((re.sub(r"^U\.S\. ", "", n), k) for n, k in re.findall(r"2020 ([A-Z][\w. ]+?) (?:Democratic )?(?:presidential )?(primary|caucuses|caucus|firehouse|party-run)", re.sub(r"<.*?>", "", html)))
    for s, g in zip(sched, res):
        nm = re.sub(r" [\d,]+$", "", s[2]); i = max(k for k, r in enumerate(g[:3]) if r[0] == "Candidate"); h = g[i]
        vc = 3 if any("inal alignment" in x for r in g[:i + 1] for x in r) and len(h) > 5 else 1
        rows = [(re.sub(r"\s*\((?:withdrawn|.*?)\)", "", r[0]).strip(), r) for r in g[i + 1:] if re.match(r"[\d,]+$", r[vc] if len(r) > vc else "")]
        biden = next(r for n, r in rows if n == "Joe Biden"); assert biden[vc] in s[3], (nm, s[3], biden)      # the two articles list the same contest
        p = sorted(([n, round(float(r[vc + 1]), 1)] for n, r in rows if n != "Total" and re.match(r"[\d.]+$", r[vc + 1])), key=lambda t: -t[1])
        v = {n: int(r[vc].replace(",", "")) for n, r in rows}; p.sort(key=lambda t: -v[t[0]])
        c = {"d": iso(re.sub(r"\(.*", "", s[0]), 2020), "n": nm, "k": kind(cap.get(re.sub(r"^U\.S\. ", "", nm), "primary")), "ab": AB.get(nm),
             "del": {n: num(r[-1]) for n, r in rows if n != "Total" and num(r[-1])}, "p": [x for x in p if x[1] >= 1 and not re.search(r"votes|ballots|write-in|^other", x[0], re.I)][:5]}   # blank and inactive ballots aren't candidates
        if nm in moved and moved[nm][0] != moved[nm][1]: c["was"] = iso(moved[nm][0], 2020)
        cs.append(finish(c))
    print("2020_D", len(cs), "contests;", {n: sum(c["del"].get(n, 0) for c in cs) for n in sorted({n for c in cs for n in c["del"]})})
    assert sum(sum(c["del"].values()) for c in cs) == 3979      # every pledged delegate, including Kentucky's 2 uncommitted
    L = [x for g in M if g and "Campaign suspended" in g[0] for x in left(g)]
    ev = outs([x for x in L if x[1] > "2020-02-02"]) + [
        {"d": "2020-06-05", "t": "win", "w": "Joe Biden", "x": "passed the 1,991 delegates needed for the nomination"}]
    return {"c": ["Joe Biden", "Bernie Sanders", "Elizabeth Warren", "Michael Bloomberg", "Pete Buttigieg"], "contests": cs, "ev": ev,
            "early": [x for x in L if x[1] < "2020-02-03"], "need": 1991,
            "note": "Delegates are pledged delegates as each contest first gave them. After Sanders and others withdrew, some were reassigned, mostly to Biden, "
                    "and the source's final count was Biden 2,720, Sanders 1,114, Warren 61, Bloomberg 49, Buttigieg 24. Many contests moved to later dates because of COVID-19; "
                    "each one shows its original date. In Iowa, Sanders won the final vote and Buttigieg won the most delegates. On June 5, when Biden passed 1,991, this count stands at 1,968; counts differ by source."}

def _short_iso(s, y):
    m = re.search(r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z.]*\s*(?:\d+[–-])?(\d{1,2})", s)
    if not m: return None
    mi = [x[:3] for x in MON].index(m.group(1)) + 1
    return f"{y}-{mi:02d}-{int(m.group(2)):02d}"

def race_2008_R():
    _, T = tables("2008_R_results.html")
    g = next(g for g in T if g and g[0] and g[0][0] == "Dates" and "John McCain" in g[0])
    names = g[0][2:10]
    cs = []
    for r in g[1:]:
        d = _short_iso(r[0], 2008)
        if not d or len(r) < 4: continue
        raw_nm = r[1]
        nm = re.split(r" (?:Nonbinding|Binding|Territorial|State|District|Convention|Closed|Open|Modified|Primary|Caucus)", raw_nm)[0].strip()
        nm = nm.replace("US Virgin", "U.S. Virgin")
        dl, v, pcts = {}, {}, {}
        for n, x in zip(names, r[2:10]):
            if a := re.search(r"\((\d+) delegate", x):
                if int(a[1]): dl[n] = float(a[1])
            if a := re.search(r"\(([\d,]+) vote", x):
                v[n] = int(a[1].replace(",", ""))
            if a := re.search(r"([\d.]+)%", x):
                pcts[n] = round(float(a[1]), 1)
        c = {"d": d, "n": nm, "k": kind(raw_nm), "ab": AB.get(nm), "del": dl}
        if v:
            tot = sum(v.values())
            if tot > 0:
                sv = sorted(v.items(), key=lambda q: -q[1])
                c["p"] = [[n, round(x / tot * 100, 1)] for n, x in sv if x / tot >= 0.01][:5]
                if len(sv) == 1 or sv[0][1] > sv[1][1]: c["w"] = sv[0][0]
        elif pcts:
            c["p"] = [[n, x] for n, x in sorted(pcts.items(), key=lambda q: -q[1]) if x >= 1][:5]
        cs.append(finish(c))
    cs.sort(key=lambda c: c["d"])
    print("2008_R", len(cs), "contests;", {n: sum(c["del"].get(n, 0) for c in cs) for n in ("John McCain", "Mitt Romney", "Mike Huckabee", "Ron Paul")})
    ev = [
        {"d": "2008-01-19", "t": "out", "w": "Duncan Hunter", "x": "withdrew"},
        {"d": "2008-01-22", "t": "out", "w": "Fred Thompson", "x": "withdrew"},
        {"d": "2008-01-30", "t": "out", "w": "Rudy Giuliani", "x": "withdrew (endorsed McCain)"},
        {"d": "2008-02-07", "t": "out", "w": "Mitt Romney", "x": "suspended campaign (endorsed McCain Feb 14)"},
        {"d": "2008-03-04", "t": "win", "w": "John McCain", "x": "swept Texas, Ohio, Rhode Island and Vermont to clinch the nomination"},
        {"d": "2008-03-04", "t": "out", "w": "Mike Huckabee", "x": "withdrew (endorsed McCain)"},
        {"d": "2008-06-12", "t": "out", "w": "Ron Paul", "x": "suspended campaign"},
    ]
    return {"c": ["John McCain", "Mitt Romney", "Mike Huckabee", "Ron Paul"], "contests": cs, "ev": ev, "need": 1191,
            "note": "Delegates are bound delegates awarded by each contest in Wikipedia's results table. Several caucus states (Iowa, Nevada, Maine, Colorado, Minnesota, Montana, North Dakota, Washington) held nonbinding precinct caucuses whose delegates were chosen later at state conventions."}

def race_2012_R():
    _, T = tables("2012_R_results.html")
    g = next(g for g in T if g and g[0] and g[0][0] == "Candidates" and "Mitt Romney" in g[0])
    start_c = g[0].index("Mitt Romney")
    names = g[0][start_c:start_c + 7]
    cs = []
    for r in g[5:]:
        d = _short_iso(r[0], 2012)
        if not d or len(r) < start_c + 2: continue
        raw_nm = r[1]
        nm = re.split(r" (?:Nonbinding|Binding|Territorial|State|District|Convention|Closed|Open|Modified|Primary|Caucus)", raw_nm)[0].strip()
        nm = nm.replace("US Virgin", "U.S. Virgin")
        dl, v, pcts = {}, {}, {}
        for n, x in zip(names, r[start_c:start_c + 7]):
            if a := re.search(r"\((\d+) delegate", x):
                if int(a[1]): dl[n] = float(a[1])
            if a := re.search(r"\(([\d,]+) vote", x):
                v[n] = int(a[1].replace(",", ""))
            if a := re.search(r"([\d.]+)%", x):
                pcts[n] = round(float(a[1]), 1)
        c = {"d": d, "n": nm, "k": kind(raw_nm), "ab": AB.get(nm), "del": dl}
        if v:
            tot = sum(v.values())
            if tot > 0:
                sv = sorted(v.items(), key=lambda q: -q[1])
                c["p"] = [[n, round(x / tot * 100, 1)] for n, x in sv if x / tot >= 0.01][:5]
                if len(sv) == 1 or sv[0][1] > sv[1][1]: c["w"] = sv[0][0]
        elif pcts:
            c["p"] = [[n, x] for n, x in sorted(pcts.items(), key=lambda q: -q[1]) if x >= 1][:5]
        cs.append(finish(c))
    cs.sort(key=lambda c: c["d"])
    print("2012_R", len(cs), "contests;", {n: sum(c["del"].get(n, 0) for c in cs) for n in ("Mitt Romney", "Rick Santorum", "Newt Gingrich", "Ron Paul")})
    ev = [
        {"d": "2012-01-04", "t": "out", "w": "Michele Bachmann", "x": "withdrew"},
        {"d": "2012-01-16", "t": "out", "w": "Jon Huntsman", "x": "withdrew (endorsed Romney)"},
        {"d": "2012-01-19", "t": "out", "w": "Rick Perry", "x": "withdrew (endorsed Gingrich)"},
        {"d": "2012-04-10", "t": "out", "w": "Rick Santorum", "x": "suspended campaign"},
        {"d": "2012-05-02", "t": "out", "w": "Newt Gingrich", "x": "suspended campaign (endorsed Romney)"},
        {"d": "2012-05-29", "t": "win", "w": "Mitt Romney", "x": "won Texas and passed the 1,144 delegates needed for the nomination"},
    ]
    return {"c": ["Mitt Romney", "Rick Santorum", "Newt Gingrich", "Ron Paul"], "contests": cs, "ev": ev, "need": 1144,
            "note": "Delegates are projected bound and unbound delegates per contest from Wikipedia's results table (including state convention outcomes for nonbinding caucuses such as Iowa, Colorado and Minnesota)."}

def race_2024_R():
    _, T = tables("2024_R_results.html")
    g = next(g for g in T if g and g[0] and g[0][0].startswith("Date") and any("Donald Trump" in x for x in g[0]))
    names = [re.sub(r"\s*\([^)]*\)", "", x).strip() for x in g[0][3:9]]
    cs = []
    for r in g[1:]:
        if r[0].startswith("Total") or r[0].startswith("Cancelled") or len(r) < 5: continue
        d = _short_iso(r[0], 2024)
        if not d: continue
        raw_nm = r[2]
        # Skip Nevada's non-delegate state-run primary so Nevada maps to its delegate-awarding caucus
        if "(primary)" in raw_nm.lower() and "nevada" in raw_nm.lower(): continue
        nm = re.sub(r"\s*\([^)]*\)", "", raw_nm).strip().replace("Virgin Islands", "U.S. Virgin Islands").replace("U.S. U.S.", "U.S.")
        dl, v, pcts = {}, {}, {}
        for n, x in zip(names, r[3:9]):
            if a := re.search(r"(\d+)\s+delegate", x):
                if int(a[1]): dl[n] = float(a[1])
            if a := re.search(r"([\d,]+)\s+vote", x):
                v[n] = int(a[1].replace(",", ""))
            if a := re.search(r"([\d.]+)%", x):
                pcts[n] = round(float(a[1]), 1)
        c = {"d": d, "n": nm, "k": kind(raw_nm if ("caucus" in raw_nm.lower() or "convention" in raw_nm.lower()) else "primary"),
             "ab": AB.get(nm), "del": dl}
        if pcts:
            c["p"] = [[n, x] for n, x in sorted(pcts.items(), key=lambda q: -q[1]) if x >= 0.5][:5]
        elif v:
            tot = sum(v.values())
            if tot > 0:
                c["p"] = [[n, round(x / tot * 100, 1)] for n, x in sorted(v.items(), key=lambda q: -q[1]) if x / tot >= 0.01][:5]
        cs.append(finish(c))
    cs.sort(key=lambda c: c["d"])
    print("2024_R", len(cs), "contests;", {n: sum(c["del"].get(n, 0) for c in cs) for n in ("Donald Trump", "Nikki Haley", "Ron DeSantis", "Vivek Ramaswamy")})
    ev = [
        {"d": "2024-01-15", "t": "out", "w": "Vivek Ramaswamy", "x": "suspended campaign (endorsed Trump)"},
        {"d": "2024-01-16", "t": "out", "w": "Asa Hutchinson", "x": "suspended campaign"},
        {"d": "2024-01-21", "t": "out", "w": "Ron DeSantis", "x": "suspended campaign (endorsed Trump)"},
        {"d": "2024-02-27", "t": "out", "w": "Ryan Binkley", "x": "suspended campaign (endorsed Trump)"},
        {"d": "2024-03-06", "t": "out", "w": "Nikki Haley", "x": "suspended campaign after Super Tuesday"},
        {"d": "2024-03-12", "t": "win", "w": "Donald Trump", "x": "passed the 1,215 delegates needed to clinch the nomination"},
    ]
    early = [
        ["Mike Pence", "2023-10-28", ""], ["Tim Scott", "2023-11-12", "endorsed Trump"],
        ["Doug Burgum", "2023-12-04", "endorsed Trump"], ["Chris Christie", "2024-01-10", ""],
    ]
    return {"c": ["Donald Trump", "Nikki Haley", "Ron DeSantis", "Vivek Ramaswamy"], "contests": cs, "ev": ev, "early": early, "need": 1215,
            "note": "Delegates are bound delegates awarded per contest from Wikipedia's results table (excluding cancelled primaries in Delaware and South Dakota, whose 45 delegates were awarded directly to Trump). Nevada's map shows its delegate-awarding February 8 caucus."}

os.makedirs(os.path.join(SITE, "data", "prim_time"), exist_ok=True)
for k, f in (("2008_D", race_2008_D), ("2008_R", race_2008_R), ("2012_R", race_2012_R), ("2016_D", race_2016_D), ("2016_R", race_2016_R), ("2020_D", race_2020_D), ("2024_R", race_2024_R)):
    out = f(); [finish(c) for c in out["contests"]]; out["ev"].sort(key=lambda e: e["d"])
    json.dump(out, open(os.path.join(SITE, "data", "prim_time", k + ".json"), "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
