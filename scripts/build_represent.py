"""Who represents Americans: the share of the population under each party's governor, senators and House members.

Usage: python -I -X utf8 scripts/build_represent.py <folder> <site>
  <folder>  legislators-historical.json, legislators-current.json   unitedstates.github.io/congress-legislators (CC0)
            governors/<State>.html   Wikipedia "List of governors of <State>", api.php action=parse (CC BY-SA 4.0)
Writes <site>/data/represent.json and <site>/data/represent_states.json (each state's officeholders with dates). One snapshot per year, December 31, 1790 on; the last row ("next") is January 2027, after
the 2026 winners take office. Population: data/cty/pop.json (everyone counted by the census in what are now the 50 states
and D.C.), straight lines between censuses, 2024 figures after 2024.
House members: a state's people are divided equally among its members (true by law only since the 1960s).
Parties: D Democratic (and Jacksonian), R Republican, J Democratic-Republican / Anti-Administration, F Federalist /
Pro-Administration, W Whig / National Republican / Anti-Jacksonian, O any other or none, V office empty, seceded or under
appointed rule, N territory or D.C. (no such office); for senators also S = one each from two parties.
"""
import collections, glob, json, os, re, sys
from html.parser import HTMLParser

SRC, SITE = sys.argv[1:3]
load = lambda *p: json.load(open(os.path.join(*p), encoding="utf-8"))
AB=dict(zip('Alabama,Alaska,Arizona,Arkansas,California,Colorado,Connecticut,Delaware,Florida,Georgia,Hawaii,Idaho,Illinois,Indiana,Iowa,Kansas,Kentucky,Louisiana,Maine,Maryland,Massachusetts,Michigan,Minnesota,Mississippi,Missouri,Montana,Nebraska,Nevada,New Hampshire,New Jersey,New Mexico,New York,North Carolina,North Dakota,Ohio,Oklahoma,Oregon,Pennsylvania,Rhode Island,South Carolina,South Dakota,Tennessee,Texas,Utah,Vermont,Virginia,Washington,West Virginia,Wisconsin,Wyoming'.split(','),'AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split()))
VOID={'br','img','link','meta','hr','input','wbr','col'}
class P(HTMLParser):
    def __init__(s):
        super().__init__(convert_charrefs=True); s.out=[];s.tab=[];s.skip=0;s.stk=[];s.h='';s.inh=0
    def handle_starttag(s,t,a):
        a=dict(a); cl=a.get('class') or ''
        if t in VOID:
            if t=='br' and not s.skip: s.handle_data(' ')
            return
        sk=t in('sup','style','script') or 'reference' in cl.split() or 'display:none' in (a.get('style') or '').replace(' ','')
        s.stk.append((t,sk)); s.skip+=sk
        if t in('h2','h3','h4'): s.inh=1;s.h=''
        if t=='table': s.tab.append({'c':cl,'h':s.h,'rows':[],'cap':'','incap':0})
        elif s.tab:
            T=s.tab[-1]
            if t=='caption': T['incap']=1
            elif t=='tr': T['rows'].append([])
            elif t in('td','th'):
                if not T['rows']: T['rows'].append([])
                g=lambda k:int(re.match(r'\d+',a.get(k) or '1').group()) if re.match(r'\d+',a.get(k) or '1') else 1
                T['rows'][-1].append({'t':'','rs':g('rowspan'),'cs':g('colspan')})
    def handle_endtag(s,t):
        if t in VOID or not any(x[0]==t for x in s.stk): return
        while s.stk:
            x,sk=s.stk.pop(); s.skip-=sk
            if x==t: break
        if t in('h2','h3','h4'): s.inh=0
        if t=='caption' and s.tab: s.tab[-1]['incap']=0
        if t=='table' and s.tab:
            T=s.tab.pop()
            if 'wikitable' in T['c']: s.out.append(T)
    def handle_data(s,d):
        if s.skip: return
        if s.inh: s.h+=d
        if s.tab:
            T=s.tab[-1]
            if T['incap']: T['cap']+=d
            elif T['rows'] and T['rows'][-1]: T['rows'][-1][-1]['t']+=d
def grid(rows):
    out=[];pend={}
    for i,r in enumerate(rows):
        row={};k=0
        for c in r:
            while k in pend: row[k]=pend[k][0]; k+=1
            v=[re.sub(r'\s+',' ',c['t']).strip(),i]
            for _ in range(min(c['cs'],20)):
                row[k]=v
                if c['rs']>1: pend[k]=[v,c['rs']]
                k+=1
        for q in pend: row.setdefault(q,pend[q][0])
        for q in list(pend):
            pend[q][1]-=1
            if pend[q][1]<=0: del pend[q]
        out.append([row.get(j,['',i]) for j in range(max(row,default=-1)+1)])
    return out

# --- governors
MON = {m: i + 1 for i, m in enumerate("January February March April May June July August September October November December".split())}
DT = re.compile(r"(?:(" + "|".join(MON) + r")\s+(\d{1,2}),?\s+)?(1[78]\d\d|19\d\d|20\d\d)")
iso = lambda m: f"{m[2]}-{MON.get(m[0], 1):02d}-{int(m[1] or 1):02d}"
# party changes in office (the lists give the party at election): state, name, date, new party
SWITCH = [("WV", "Jim Justice", "2017-08-03", "R"), ("RI", "Lincoln Chafee", "2013-05-30", "D"), ("FL", "Charlie Crist", "2010-04-30", "O"),
          ("LA", "Buddy Roemer", "1991-03-11", "R"), ("CA", "Hiram Johnson", "1915-01-05", "O"), ("WA", "John Rankin Rogers", "1901-01-16", "D"),
          ("WV", "John J. Jacob", "1873-03-04", "O"), ("VT", "Stephen Royce", "1855-10-12", "R"), ("IN", "Oliver P. Morton", "1865-01-09", "O"),
          ("IN", "Conrad Baker", "1869-01-11", "R"), ("MA", "Levi Lincoln Jr.", "1828-05-28", "W"), ("CT", "Oliver Wolcott Jr.", "1820-05-03", "J"),
          ("CT", "Gideon Tomlinson", "1828-05-07", "W"), ("PA", "John Andrew Shulze", "1828-12-31", "D"), ("ND", "Walter Maddock", "1928-08-28", "R"),
          ("LA", "Henry Clay Warmoth", "1868-07-13", "R"), ("VA", "Gilbert C. Walker", "1870-01-01", "R"), ("RI", "John Brown Francis", "1833-05-01", "D"),
          ("MA", "Samuel Adams", "1793-10-08", "O"), ("PA", "Thomas Mifflin", "1799-01-01", "J"), ("NY", "George Clinton", "1789-01-01", "J")]


def party(p):
    q = re.sub(r"\s+", " ", p.replace("\u2013", "-")).replace("- ", "-")
    if re.search(r"provisional|military|vacated|chaos|secretary of state", q, re.I): return "V"
    if q == "Toleration" or q in ("Country", "Anti-Federalist"): return "J"
    if "Federalist" in q: return "F"
    if "Democratic-Republican" in q: return "J"
    if q in ("Whig", "National Republican", "Anti-Jacksonian", "Adams Republican", "State Rights (Whig)", "Whig/ Free Soil (fusion)"): return "W"
    if "(Republican)" in q or q.startswith("Republican") or q == "Independent-Republican": return "R"
    if q in ("Jacksonian", "Jackson Democrat") or ("Democratic" in q and "Independent" not in q): return "D"
    return "O"


GOV, other = {}, collections.Counter()
for name, ab in AB.items():
    p = P(); p.feed(open(os.path.join(SRC, "governors", name + ".html"), encoding="utf-8").read())
    g = [grid(t["rows"]) for t in p.out if len(t["rows"]) > 2]
    g = [t for t in g if any(c[0] == "Party" for c in t[0]) and any("Term in office" in c[0] for c in t[0])]
    assert len(g) == 1, name
    g = g[0]; h = [c[0] for c in g[0]]
    ti, pi = next(i for i, x in enumerate(h) if "Term in office" in x), h.index("Party")
    gi = [i for i, x in enumerate(h) if x == "Governor"]
    out, last = [], None
    for r in g[1:]:
        if len(r) <= pi: continue
        tx = r[ti][0]; nm = next((r[i][0] for i in reversed(gi) if re.search("[a-z]", r[i][0])), "")
        ms = DT.findall(tx)
        if not ms or (tx, nm) == last: continue
        last = (tx, nm); nm = re.sub(r"\s*\(.*", "", nm)
        end = "9999" if re.search("Incumbent|present|takes office", tx) or len(ms) < 2 else iso(ms[1])
        pc = party(r[pi][0]); raw = re.sub(r"\s+", " ", r[pi][0]).replace("- ", "-"); out.append([iso(ms[0]), end, pc, nm, raw])
        if pc == "O": other[r[pi][0]] += 1
    for st, n, when, new in SWITCH:
        if st != ab: continue
        hit = [t for t in out if t[3] == n and t[0] <= when < t[1]]
        assert len(hit) == 1, (st, n, [t for t in out if n.split()[-1] in t[3]])
        t = hit[0]; end = t[1]
        raw = {"Charlie Crist": "Independent", "Hiram Johnson": "Progressive", "John J. Jacob": "People's Independent", "Oliver P. Morton": "Union", "Samuel Adams": "No parties"}.get(n, "")
        if when > t[0]: t[1] = when; out.append([when, end, new, n, raw])
        else: t[2], t[4] = new, raw
    GOV[ab] = out
print("governors counted as other:", dict(other))

# --- Congress
SEN, HOU = collections.defaultdict(list), collections.defaultdict(list)
def cparty(p, start):
    p = (p or "").replace("-", " ").lower(); y = int(start[:4])
    if p in ("anti administration", "democratic republican", "jeffersonian republican"): return "J"
    if p in ("pro administration", "federalist"): return "F"
    if p in ("republican", "ind. republican democrat", "democrat", "ind. democrat", "crawford republican") and y < 1825: return "J"
    if p == "jackson republican" and y < 1825: return "J"
    if p in ("jackson", "jacksonian", "jackson republican", "jacksonian republican", "democrat", "ind. democrat", "independent democrat", "union democrat",
             "anti lecompton democrat", "readjuster democrat", "democrat liberal", "crawford republican"): return "D"
    if p in ("adams", "adams democrat", "adams clay republican", "adams clay federalist", "anti jacksonian", "anti jackson", "whig", "ind. whig", "national republican"): return "W"
    if p == "adams republican" or (p in ("federalist",) and y >= 1825): return "W"
    if p in ("republican", "ind. republican", "conservative republican", "progressive republican", "republican conservative") and y >= 1854: return "R"
    return "O"
unk = collections.Counter(); CAUCUS = {}   # the side an independent senator sat with, where the source says (1971 on)
for L in load(SRC, "legislators-historical.json") + load(SRC, "legislators-current.json"):
    nm = L["name"].get("official_full") or L["name"]["first"] + " " + L["name"]["last"]
    for t in L["terms"]:
        for a in t.get("party_affiliations") or [t]:
            c = cparty(a.get("party"), a["start"])
            if c == "O": unk[(a.get("party"), a["start"][:3] + "0s")] += 1
            if c == "O" and t["type"] == "sen" and a.get("caucus"): CAUCUS[t["state"], a["start"], t["class"]] = a["caucus"][0]
            (SEN if t["type"] == "sen" else HOU)[t["state"]].append((a["start"], a["end"], c, nm, t.get("class") if t["type"] == "sen" else t.get("district"), a.get("party") or "no party recorded"))
print("Congress terms counted as other:", unk.most_common(25))

# --- population and statehood
POP = load(SITE, "data", "cty", "pop.json"); CY = POP["cy"]
def pop(state, when):
    v = POP["s"][state]
    if when >= CY[-1]: return v[-1]
    i = max(k for k in range(len(CY)) if CY[k] <= when); a, b = v[i], v[i + 1]
    if a is None: return 0
    return a + (b - a) * (when - CY[i]) / (CY[i + 1] - CY[i])
ADM = dict(VT="1791-03-04", KY="1792-06-01", TN="1796-06-01", OH="1803-03-01", LA="1812-04-30", IN="1816-12-11", MS="1817-12-10", IL="1818-12-03",
  AL="1819-12-14", ME="1820-03-15", MO="1821-08-10", AR="1836-06-15", MI="1837-01-26", FL="1845-03-03", TX="1845-12-29", IA="1846-12-28", WI="1848-05-29",
  CA="1850-09-09", MN="1858-05-11", OR="1859-02-14", KS="1861-01-29", WV="1863-06-20", NV="1864-10-31", NE="1867-03-01", CO="1876-08-01", ND="1889-11-02",
  SD="1889-11-02", MT="1889-11-08", WA="1889-11-11", ID="1890-07-03", WY="1890-07-10", UT="1896-01-04", OK="1907-11-16", NM="1912-01-06", AZ="1912-02-14",
  AK="1959-01-03", HI="1959-08-21")
PARENT = dict(KY="VA", ME="MA", WV="VA")   # counted with the state they were then part of
CSA = set("SC MS FL AL GA LA TX VA AR NC TN".split())   # governors 1861-64: seceded or under military rule


def snapshot(y, when, govs, sens, reps):
    """Shares of the population by party for one date, and seat counts."""
    tot, G, Se, H = 0, collections.Counter(), collections.Counter(), collections.Counter()
    n = {k: collections.Counter() for k in "gsh"}; one, half = collections.Counter(), collections.Counter(); per = {}
    extra = collections.Counter()
    for name, ab in AB.items():
        if when < ADM.get(ab, "0") and ab in PARENT: extra[PARENT[ab]] += pop(name, y)
    for name, ab in list(AB.items()) + [("District of Columbia", "DC")]:
        p = pop(name, y)
        if ab == "DC" or when < ADM.get(ab, "0"):
            if ab not in PARENT: tot += p; G["N"] += p; Se["N"] += p; H["N"] += p; half["N"] += p
            continue
        p += extra[ab]; tot += p
        g = govs(ab); s = sens(ab); r = reps(ab)
        G[g] += p; n["g"][g] += 1
        for q in s: n["s"][q] += 1; half[q] += p / 2
        half["V"] += p * (2 - len(s)) / 2
        Se["V" if not s else s[0] if len(set(s)) == 1 else "S"] += p
        for q in set(s): one[q] += p
        for q in r: n["h"][q] += 1; H[q] += p / len(r)
        if not r: H["V"] += p
        per[ab] = [round(p), g, "".join(sorted(s)), {k: r.count(k) for k in sorted(set(r))}]
    pct = lambda c: {k: round(100 * v / tot, 2) for k, v in sorted(c.items()) if v}
    return {"y": y, "pop": round(tot), "g": pct(G), "s": pct(Se), "s1": pct(one), "sh": pct(half), "h": pct(H),
            "n": {k: dict(sorted(v.items())) for k, v in n.items()}}, per


BACK = dict(TN="1866-07-24", AR="1868-06-22", FL="1868-06-25", NC="1868-07-04", SC="1868-07-09", LA="1868-07-09", AL="1868-07-13",
  VA="1870-01-26", MS="1870-02-23", TX="1870-03-30", GA="1870-07-15")   # readmitted to Congress
out_of_union = lambda ab, when: "1865-04" < when < BACK.get(ab, "0")
# seats per district and Congress: members whose term began when that Congress did
SIZE = collections.Counter()
for ab, L in HOU.items():
    first = {}
    for t in L:
        c = (int(t[0][:4]) - 1789) // 2; first.setdefault(c, collections.Counter())[t[0]] += 1
    for t in L:
        c = (int(t[0][:4]) - 1789) // 2
        if t[0] == min(first[c]): SIZE[ab, t[4], c] += 1


def at(L, when, last=False): return [t for t in L if t[0] <= when and (when < t[1] or last and when == t[1])]
def gov_on(when):
    def f(ab):
        if ab in CSA and "1861-06" < when < "1865-05": return "V"
        t = at(GOV[ab], when, True); return max(t)[2] if t else "V"
    return f
# before March 1825 the Adams, Jackson and Crawford men were factions of one party
early = lambda c, when: "J" if c in "DW" and when < "1825-03-04" else c
def sen_on(when):
    def f(ab):
        if out_of_union(ab, when): return []
        best = {}
        for t in sorted(at(SEN[ab], when)): best[t[4]] = early(t[2], when)
        assert len(best) <= 2, (ab, when, at(SEN[ab], when)); return list(best.values())
    return f
def rep_on(when):
    """Members on one date. The source gives many members who died or resigned a full term, so a later arrival in the same
    district replaces an earlier one (in multi-member districts, one of the same party if there is one)."""
    def f(ab):
        if out_of_union(ab, when): return []
        L = sorted({(t[3], t[4]): t for t in at(HOU[ab], when)}.values()); D = collections.defaultdict(list)
        if not L: return []
        for t in L: D[t[4]].append(t)
        res = []
        for d, m in D.items():
            size = max(1, SIZE[ab, d, (int(when[:4]) - 1789) // 2]) if d < 1 or when < "1843" else 1   # single-member by law from 1843
            while len(m) > size:
                # same start date for both: the one with no later term is taken to be the one who left
                m.sort(key=lambda t: (t[0], any(u[3] == t[3] and u[0] > t[0] for u in HOU[ab])))
                new = m[-1]; old = [t for t in m[:-1] if t[0] < new[0]] or m[:-1]
                m.remove(next((t for t in old if t[2] == new[2]), old[0]))
            res += [early(t[2], when) for t in m]
        return res
    return f


rows, STATE = [], {}
for y in range(1790, 2027):
    w = f"{y}-12-31" if y < 2026 else "2026-12-20"
    row, STATE[y] = snapshot(y, w, gov_on(w), sen_on(w), rep_on(w)); rows.append(row)

# January 2027: governors from the lists, 2026 winners in Congress, other senators unchanged
L26 = lambda k: load(SITE, "data", "cong", k + "2026.json")
let = lambda x: x if x in "DR" else "O"
win = {}
# statewide results: the county file (sen2026.json) does not always list the winner first
for r in load(SITE, "data", "cong", "senate.json")["hist"]["2026"]:
    w = max(r["c"], key=lambda c: c[2]); win.setdefault(r["s"], []).append((r["sp"], let(w[1]), w[0]))
print("Class 2 seats with no 2026 result in senate.json (senator kept):", [ab for ab in SEN if ab not in win and any(t[4] == 2 for t in at(SEN[ab], "2026-12-20"))])
def sen27(ab):
    keep = [t for t in at(SEN[ab], "2026-12-20")]
    for sp, pt, _ in win.get(ab, []):
        cls = 2 if not sp else {"FL": 3, "OH": 3}[ab]
        keep = [t for t in keep if t[4] != cls] + [(0, 0, pt, "", cls)]
    return [t[2] for t in keep]
H26 = L26("house")["d"]
rep27 = lambda ab: [let(v["c"][0][1]) for k, v in H26.items() if k[:2] == ab]
nxt, STATE[2027] = snapshot(2027, "2027-01-31", gov_on("2027-01-31"), sen27, rep27)
rows.append(nxt)

# --- checks against data/power.json and the site's governor races
PW = load(SITE, "data", "power.json"); by = {r["y"]: r for r in rows}
print("\nCongress: seats here (Dec 31 of the first year) against data/power.json (start of Congress), D and R differing by 4+ House or 2+ Senate seats")
for c in PW["congress"]:
    if c["y0"] < 1857 or c["y0"] not in by: continue
    for ch, lim in (("s", 2), ("h", 5)):
        P0 = dict(c[ch]["p"]); n = by[c["y0"]]["n"][ch]
        d = [(k, n.get(k, 0), P0.get(nm, 0)) for k, nm in (("D", "Democratic"), ("R", "Republican")) if abs(n.get(k, 0) - P0.get(nm, 0)) >= lim]
        if d: print("  ", c["y0"], ch, d)
print("House members counted, largest excess over the chamber's size:", sorted(((sum(by[c["y0"]]["n"]["h"].values()) - c["h"]["tot"], c["y0"]) for c in PW["congress"] if c["y0"] in by), reverse=True)[:6])
print("Governors: D/R here (Dec 31 of the year before) against data/power.json, differing by 2+")
for g in PW["gov"]:
    if "Democrats" not in g: continue
    r = by.get(g["y"] - 1) if g["y"] < 2027 else by[2027]; r0 = by.get(g["y"])
    a = [(r["n"]["g"].get("D", 0), r["n"]["g"].get("R", 0)), (r0["n"]["g"].get("D", 0), r0["n"]["g"].get("R", 0))]; b = (g["Democrats"], g["Republicans"])
    if min(abs(x[0] - b[0]) + abs(x[1] - b[1]) for x in a) >= 2: print("  ", g["y"], "here", a, "there", b)
miss = tot = 0; bad = []
for y, races in load(SITE, "data", "cong", "gov.json")["hist"].items():
    for r in races:
        if r["ro"] or not r["c"] or int(y) >= 2026: continue
        wn = r["c"][0]; when = f"{int(y) + 1}-12-31" if int(y) < 2025 else "2026-12-20"; t = at(GOV[r["s"]], when, True); tot += 1
        if not t: bad.append((y, r["s"], wn, None)); continue
        t = max(t)
        if let(wn[1]) != (t[2] if t[2] in "DR" else "O"): bad.append((y, r["s"], wn[0], wn[1], t[3], t[2]))
print("Governor races 1914-2025:", tot, "winner's party differs from the holder a year later:", len(bad))
for b in bad: print("  ", b)
# Senate seats against people, by side: [seats, % of the people in states whose seats were filled, each senator given half
# the state]. From 1871, when every seceded state was back; independents are counted with the side they sat with.
def side(ab, y, codes):
    when = "2026-12-20" if y >= 2026 else f"{y}-12-31"
    ind = [CAUCUS.get((ab, t[0], t[4]), "O") for t in {t[4]: t for t in sorted(at(SEN[ab], when))}.values() if t[2] == "O"]
    if codes.count("O") != len(ind): raise SystemExit(f"independents in {ab} {y}: {codes} {ind}")
    return [c for c in codes if c != "O"] + ind
for r in rows:
    if r["y"] < 1871: continue
    c, p = collections.Counter(), collections.Counter()
    for ab, v in STATE[r["y"]].items():
        for q in side(ab, r["y"], v[2]): c[q] += 1; p[q] += v[0] / 2
    r["sv"] = {k: [c[k], round(100 * p[k] / sum(p.values()), 3)] for k in sorted(c)}
json.dump({"rows": rows}, open(os.path.join(SITE, "data", "represent.json"), "w", encoding="utf-8"), separators=(",", ":"))
if len(sys.argv) > 3: json.dump(STATE, open(sys.argv[3], "w"))

# --- each state's officeholders: [start, end, party, name, the source's own label if the party is "other"], years as decimals
def dec(d):
    if d == "9999": return 2028
    y, m, k = map(int, d.split("-")); return round(y + (m - 1) / 12 + (k - 1) / 365, 2)
def timeline(L, lo, hi="2028-01-01"):
    """One holder at a time: where terms overlap, the later arrival; the same person's back-to-back terms are joined."""
    L = [t for t in L if t[1] > lo and t[0] < hi]; cuts = sorted({max(t[0], lo) for t in L} | {min(t[1], hi) for t in L}); out = []
    for a, b in zip(cuts, cuts[1:]):
        now = [t for t in L if t[0] <= a and t[1] >= b]
        if not now: continue
        t = max(now); seg = [dec(a), dec(b), t[2], t[3], t[4] if t[2] == "O" else ""]
        if out and out[-1][2:] == seg[2:] and seg[0] - out[-1][1] < 0.35: out[-1][1] = seg[1]
        elif seg[1] - seg[0] >= 0.01: out.append(seg)
    return out
leaving = {(ab, t[3].split()[-1]): t[0] for ab, L in GOV.items() for t in L if t[0] > "2026-12-20"}   # senators elected governor
# Southern senators the source ends on a placeholder December 31, 1861: when they withdrew, or were expelled (July 11)
LEFT = dict(AL="1861-01-21", MS="1861-01-21", GA="1861-01-28", LA="1861-02-04", TX="1861-07-11", AR="1861-07-11", NC="1861-07-11", TN="1861-07-11", VA="1861-07-11")
SD = {}
for name, ab in AB.items():
    lo = ADM.get(ab, "1789-03-04"); G = []
    for t in GOV[ab]:
        if ab in CSA and t[0] < "1865-05-01" and t[1] > "1861-06-01":   # seceded or under military rule, as in the national chart
            for a, b, p in ((t[0], min(t[1], "1861-06-01"), t[2]), (max(t[0], "1861-06-01"), min(t[1], "1865-05-01"), "V"), (max(t[0], "1865-05-01"), t[1], t[2])):
                if a < b: G.append([a, b, p, t[3], t[4]])
        else: G.append(t)
    sen = {}
    for cls in sorted({t[4] for t in SEN[ab]}):
        L = []
        for t in SEN[ab]:
            if t[4] != cls: continue
            if ab in LEFT and t[1] == "1861-12-31": t = (t[0], LEFT[ab]) + t[2:]
            if t[0] < "1825-03-04" < t[1]: L += [[t[0], "1825-03-04", early(t[2], t[0]), t[3], t[5]], ["1825-03-04", t[1], t[2], t[3], t[5]]]
            else: L.append([t[0], t[1], early(t[2], t[0]), t[3], t[5]])
        if ab in BACK: L = [[max(t[0], BACK[ab]) if t[1] > BACK[ab] and t[0] > "1865-04" else t[0]] + t[1:] for t in L if not ("1865-04" < t[0] and t[1] <= BACK[ab])]
        for sp, pt, who in win.get(ab, []):
            if (2 if not sp else 3) == cls:
                last = max(L)
                if last[3].split()[-1] == who.split()[-1]: who = last[3]
                L = [t if t[1] <= "2027-01-03" else [t[0], "2027-01-03"] + t[2:] for t in L] + [["2027-01-03", "2033-01-03", pt, who, "Independent"]]
        # the source often starts a term when the Congress first met (December), not on March 4: close that gap
        ends = {t[1] for t in L}
        for t in L:
            y = t[0][:4]
            out_then = "1861" <= y <= BACK.get(ab, "0")[:4]
            if y + "-03-04" < t[0] < "1935" and {y + "-03-03", y + "-03-04"} & ends and not out_then: t[0] = y + "-03-04"
        last = max(L); go = leaving.get((ab, last[3].split()[-1]))
        if go: L = [t for t in L if t is not last] + [[last[0], go] + last[2:], [go, "2033-01-03", last[2], "Successor not yet named", ""]]
        sen[cls] = timeline(L, lo)
    SD[ab] = {"n": name, "a": dec(lo) if ab in ADM else 1789, "g": timeline(G, lo), "s": [sen[c] for c in sen],
              "h": {y: STATE[y][ab][3] for y in STATE if ab in STATE[y]}}
json.dump(SD, open(os.path.join(SITE, "data", "represent_states.json"), "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
print("states", len(SD), "governors", sum(len(s["g"]) for s in SD.values()), "senators", sum(len(x) for s in SD.values() for x in s["s"]))
# the timelines must agree with the national chart, every state and year
bad, edge = [], 0
for y in STATE:
    w = 2027.08 if y == 2027 else 2026.96 if y == 2026 else y + 0.995
    for ab, v in STATE[y].items():
        on = lambda L: next((t[2] for t in L if t[0] <= w < t[1]), "V")
        # a handover within days of December 31 can fall on either side of the snapshot
        if any(abs(e - (y + 1)) < 0.02 for L in [SD[ab]["g"]] + SD[ab]["s"] for t in L for e in t[:2]): edge += 1; continue
        if on(SD[ab]["g"]) != v[1]: bad.append((y, ab, "governor", on(SD[ab]["g"]), v[1]))
        s = "".join(sorted(p for p in map(on, SD[ab]["s"]) if p != "V"))
        if s != v[2]: bad.append((y, ab, "senators", s, v[2]))
print("state-years checked", sum(map(len, STATE.values())), "skipped at a year-end handover", edge, "disagreeing", len(bad), bad[:30])
