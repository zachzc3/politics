"""Final 2026 county votes for Illinois (Senate, governor) and Michigan (governor), from the states' official results.

Usage: python -I -X utf8 scripts/add_illinois_michigan_2026.py <illinois.pdf> <michigan.txt> <site>
  <illinois.pdf>  2026GEOfficialVote.pdf, the State Board of Elections' Official Canvass (elections.il.gov, Download Vote Totals)
  <michigan.txt>  2026STATE_GENERAL_MI_CENR_BY_COUNTY.txt (mvic.sos.state.mi.us/votehistory, Data tab; download it in a browser)
Run after add_county_votes_2026.py, whose unofficial counts these replace, then build_county_trends.py.
Stops without writing unless every county is there and every candidate and the "others" equal the statewide result.
  county race "k": 6 = Illinois State Board of Elections, 7 = Michigan Department of State
"""
import collections, csv, json, os, re, sys
import pypdf

PDF, TXT, SITE = sys.argv[1:4]
CONG = os.path.join(SITE, "data", "cong")
geo = json.load(open(os.path.join(SITE, "data", "geo.json"), encoding="utf-8"))
squash = lambda s: re.sub(r"[^a-z]", "", s.lower().replace("saint ", "st "))


def fips(st):
    return {squash(re.sub(r" County$", "", g["properties"]["n"])): g["properties"]["i"]
            for g in geo["objects"]["counties"]["geometries"] if g["properties"]["i"].startswith(st)}


def hist(stem, st):
    return next(r for r in json.load(open(os.path.join(CONG, stem + ".json"), encoding="utf-8"))["hist"]["2026"] if r["s"] == st)


def save(pre, st, h, cty, want, k):
    assert set(cty) == set(want.values()), (st, len(cty))
    for i, t in enumerate([c[2] for c in h["c"]] + [h["o"]]):
        got = sum(v[i] for v in cty.values())
        print(st, pre, (h["c"] + [["others"]])[i][0], "counties", got, "statewide", t)
        assert got == t
    path = os.path.join(CONG, pre + "2026.json")
    out = json.load(open(path, encoding="utf-8"))
    out["races"] = sorted([r for r in out["races"] if r["s"] != st] + [
        {"s": st, "sp": h["sp"], "ro": 0, "c": [c[:2] for c in h["c"]], "cty": dict(sorted(cty.items())), "k": k, "p": 100.0}],
        key=lambda r: (r["s"], r["sp"]))
    json.dump(out, open(path, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)


# Illinois: the PDF's text runs the last column and the winner's lead together ("0168(REP)" = 0 votes, lead 168) and breaks
# some names and numbers across lines. The lead is known from the first block, so it can be cut off the end again.
IL = fips("17")
pages = [p.extract_text() for p in pypdf.PdfReader(PDF).pages]
listed = re.findall(r"^([A-Za-z. ]+?)  [\d,]+$", pages[2], re.M)
NAMES = sorted({n.strip() for n in listed if squash(n) in IL}, key=len, reverse=True)
assert len(NAMES) == 102, len(NAMES)
ROW = re.compile(r"(?:(?<=COUNTY)|(?<=\))|(?<=[\da-z]))\s*(" + "|".join(map(re.escape, NAMES)) + r")(?=\s+\d)")
num = lambda s: int(s.replace(",", ""))
for pre, stem, title in (("sen", "senate", "UNITED STATES SENATOR"), ("gov", "gov", "GOVERNOR AND LIEUTENANT GOVERNOR")):
    h, cty, lead = hist(stem, "IL"), {}, {}
    for t in pages[4:]:
        if not t.startswith(title):
            continue
        t = re.sub(r"(?<=[\d)])\n\d+\s*$", "", t.rstrip()).replace("\n", "")
        hits = list(ROW.finditer(t))
        for a, b in zip(hits, hits[1:] + [None]):
            f, s = IL[squash(a.group(1))], t[a.end():b.start() if b else len(t)]
            s = re.split(r"[A-Z][a-z]|[A-Z]{4,}", s)[0]             # the next block's heading
            m = re.match(r"\s*([\d,]+)\([A-Z]+\)\s+(.*)$", s)
            if m:                                                   # first row of a page: the lead comes first
                v = [num(x) for x in m.group(2).split()]
                led = num(m.group(1))
            else:
                x = re.match(r"\s*([\d, ]+)\([A-Z]+\)", s).group(1).split()
                led = lead.get(f) or abs(num(x[0]) - num(x[1]))
                tail = "{:,}".format(led)
                assert x[-1].endswith(tail), (a.group(1), x, tail)
                v = [num(y) for y in x[:-1]] + [num(x[-1][:-len(tail)])]
            if f not in cty:
                assert abs(v[0] - v[1]) == led, (a.group(1), v, led)
                cty[f], lead[f] = v[:3] + [sum(v[3:])], led
            else:
                assert led == lead[f], (a.group(1), led)
                cty[f][3] += sum(v)
    assert [c[1] for c in h["c"]][:2] == ["D", "R"] and len(h["c"]) == 3
    save(pre, "IL", h, cty, IL, 6)

MI = fips("26")
h, cty = hist("gov", "MI"), collections.defaultdict(lambda: [0] * 5)
last = [squash(c[0].split()[-1]) for c in h["c"]]
lines = open(TXT, encoding="utf-8-sig").read().splitlines()
for r in csv.DictReader(lines[1:], delimiter="\t"):
    if (r["OfficeDescription"] or "").startswith("GOVERNOR AND LIEUTENANT"):
        n = squash(r["CandidateLastName"])
        f = MI[squash(r["CountyName"].replace("GD.", "GRAND").replace("GD ", "GRAND "))]
        cty[f][last.index(n) if n in last else 4] += int(r["CandidateVotes"] or 0)
save("gov", "MI", h, cty, MI, 7)
