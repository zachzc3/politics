"""Official 2026 county votes for Maine and Ohio (Senate, governor), Kentucky (Senate) and Tennessee (Senate).

Usage: python -I -X utf8 scripts/add_official_2026.py <folder> <site>
  <folder> holds these files, downloaded in a browser (the state sites refuse scripts):
    US Senate - FINAL.xlsx, Governor - FINAL.xlsx            maine.gov/sos (by town, with county totals)
    statewide-races-summary.xlsx                             data.ohiosos.gov, November 3, 2026 general, by county
    2026 General Certification of Vote Totals Final.pdf      elect.ky.gov
    20261103ResultsbyCounty.pdf                              sos.tn.gov/elections/results (no governor until January 2027)
Run after add_county_votes_2026.py, then build_county_trends.py and add_shifts_2026.py.
Stops without writing unless every county is there and every candidate equals the statewide result. Maine reports overseas and
military (UOCAVA) ballots only statewide, so there the counties plus that row must equal it.
  county race "k": 8 = Maine, 9 = Ohio, 10 = Kentucky, 11 = Tennessee
"""
import json, os, re, sys
import openpyxl, pypdf

SRC, SITE = sys.argv[1:3]
CONG = os.path.join(SITE, "data", "cong")
load = lambda f: json.load(open(os.path.join(CONG, f), encoding="utf-8"))
geo = json.load(open(os.path.join(SITE, "data", "geo.json"), encoding="utf-8"))
squash = lambda s: re.sub(r"[^a-z]", "", s.lower())
num = lambda s: int(str(s).replace(",", ""))
book = lambda f: openpyxl.load_workbook(os.path.join(SRC, f), data_only=True)
out = {k: load(k + "2026.json") for k in ("sen", "gov")}


def fips(st):
    return {squash(re.sub(r" County$", "", g["properties"]["n"])): g["properties"]["i"]
            for g in geo["objects"]["counties"]["geometries"] if g["properties"]["i"].startswith(st)}


def hist(pre, st):
    return next(r for r in load({"sen": "senate", "gov": "gov"}[pre] + ".json")["hist"]["2026"] if r["s"] == st)


def order(h, heads):
    """column index of each statewide candidate, matched by surname"""
    ix = []
    for c in h["c"]:
        hit = [i for i, x in enumerate(heads) if x and squash(c[0].split()[-1]) in squash(x)]
        assert len(hit) == 1, (c[0], hit)
        ix.append(hit[0])
    return ix


def pick(ix, v):
    v = [num(x or 0) for x in v]
    return [v[i] for i in ix] + [sum(v) - sum(v[i] for i in ix)]


def save(pre, st, h, cty, F, k, extra=None):
    assert set(cty) == set(F.values()), (st, len(cty), len(F))
    want = [c[2] for c in h["c"]] + [h["o"]]
    got = [sum(v[i] for v in cty.values()) for i in range(len(want))]
    full = [a + b for a, b in zip(got, extra)] if extra else got
    print(st, pre, len(cty), "counties", got, "+ overseas %s" % extra if extra else "", "statewide", want)
    assert full == want
    races = out[pre]["races"]
    races[:] = [r for r in races if (r["s"], r["sp"]) != (st, h["sp"])] + [
        {"s": st, "sp": h["sp"], "ro": 0, "c": [c[:2] for c in h["c"]], "cty": dict(sorted(cty.items())), "k": k,
         "p": round(100 * sum(got) / sum(want), 1)}]
    races.sort(key=lambda r: (r["s"], r["sp"]))


# Maine: town rows carry a county code; each county also has a totals row, used as a check
F = fips("23")
CODE = {n[:3].upper(): f for n, f in F.items()}
assert len(CODE) == 16
for pre, name in (("sen", "US Senate - FINAL.xlsx"), ("gov", "Governor - FINAL.xlsx")):
    h, rows = hist(pre, "ME"), list(book(name).worksheets[0].iter_rows(values_only=True))
    stop = rows[0].index("BLANK")
    ix = order(h, rows[0][2:stop])
    cty, total, over, last = {}, {}, None, None
    for r in rows[1:]:
        label = str(r[1] or "").strip()
        m = re.match(r"([A-Z]{3}) totals?$", label, re.I)
        if m:
            total[CODE[m.group(1).upper()]] = pick(ix, r[2:stop])
        elif label == "STATE UOCAVA":
            over = pick(ix, r[2:stop])
        elif label != "Statewide Total" and isinstance(r[2], int):
            last = r[0] or last                       # Woodstock has no county code in the Senate file; it is listed under Oxford
            old = cty.setdefault(CODE[last], [0] * (len(ix) + 1))
            cty[CODE[last]] = [a + b for a, b in zip(old, pick(ix, r[2:stop]))]
    assert cty == total, "town rows do not add up to the county totals"
    save(pre, "ME", h, cty, F, 8, over)

# Ohio: one sheet per group of offices, candidates across the second row
F, wb = fips("39"), book("statewide-races-summary.xlsx")
for pre, sheet, office in (("sen", "U.S. Congress", "U.S. Senator"), ("gov", "Statewide Offices", "Governor and Lieutenant")):
    h, rows = hist(pre, "OH"), list(wb[sheet].iter_rows(values_only=True))
    a = next(i for i, x in enumerate(rows[0]) if x and str(x).startswith(office))
    b = next(i for i in range(a + 1, len(rows[0])) if rows[0][i])
    ix = order(h, [re.split(r" and ", x)[0] for x in rows[1][a:b]])
    cty = {F[squash(r[0])]: pick(ix, r[a:b]) for r in rows[2:] if r[0] and squash(str(r[0])) in F}
    save(pre, "OH", h, cty, F, 9)

# Kentucky: Senate pages come first; name then one number per candidate
F, h, cty = fips("21"), hist("sen", "KY"), {}
pages = pypdf.PdfReader(os.path.join(SRC, "2026 General Certification of Vote Totals Final.pdf")).pages
assert "United States Senator" in pages[1].extract_text()
for p in pages[1:]:
    t = p.extract_text()
    for n, v in re.findall(r"^([A-Za-z. ]+?) ((?:[\d,]+ ){3}[\d,]+)\s*$", t, re.M):
        if squash(n) in F:
            assert F[squash(n)] not in cty, n
            cty[F[squash(n)]] = [num(x) for x in v.split()]
    if "Total Votes" in t:
        break
save("sen", "KY", h, cty, F, 10)

# Tennessee: columns are numbered; the numbers' names are listed above the table. Write-ins are on their own pages
F, h, cty = fips("47"), hist("sen", "TN"), {}
for p in pypdf.PdfReader(os.path.join(SRC, "20261103ResultsbyCounty.pdf")).pages:
    plain = p.extract_text()
    if "United States Senate" not in plain:
        continue
    t = p.extract_text(extraction_mode="layout")
    for n, v in re.findall(r"^\s*([A-Za-z. ]+?)\s{2,}([\d,]+(?:\s+[\d,]+)*)\s*$", t, re.M):
        if squash(n) in F:
            v = [num(x) for x in v.split()]
            if len(v) == 10:
                c = cty.setdefault(F[squash(n)], [0] * 5)
                # column 1 Hagerty, 2 Bradshaw, 3 Chandler, 6 Jones (checked against the statewide totals below)
                q = [v[0], v[1], v[5], v[2]]
                cty[F[squash(n)]] = [a + b for a, b in zip(c, q + [sum(v) - sum(q)])]
            else:
                assert len(v) == 1, (n, v)
                cty.setdefault(F[squash(n)], [0] * 5)[4] += v[0]
assert [c[0].split()[-1] for c in h["c"]] == ["Hagerty", "Bradshaw", "Jones", "Chandler"]
save("sen", "TN", h, cty, F, 11)

for k, d in out.items():
    json.dump(d, open(os.path.join(CONG, k + "2026.json"), "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
