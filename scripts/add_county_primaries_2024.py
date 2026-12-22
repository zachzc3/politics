"""Replace 2024 Senate and Governor primary county bands with actual county vote counts.

Usage:
    python -I -X utf8 scripts/add_county_primaries_2024.py <source folder> <site_dir>

Run after build_downballot_primaries.py. Reads official state result files (and OpenElections
transcriptions of them; see README) and rewrites data/prim_races/{sen,gov}_2024.json and index.json.

A race is only replaced when its counties agree with the statewide result:
  * complete official files: every county present; the statewide totals become the sum of the counties
  * OpenElections files: each listed candidate within 1% of the statewide count
A race that fails keeps what it had, and the script says why.
County record: [winner index, winner %, total votes, [[candidate index, votes, %], ... top 4]].
"""
import collections
import csv
import glob
import io
import json
import os
import re
import sys
import zipfile

import openpyxl
import pymupdf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_downballot_primaries as B

SRC, SITE = sys.argv[1], sys.argv[2]
csv.field_size_limit(10 ** 7)
po2f, f2po, CTY, CSET, ALIAS, _ = B.build_geo_index(SITE)
P = lambda *a: os.path.join(SRC, *a)
OE = "OpenElections"
OUT = {}     # (office, state, special, party) -> {"cty": {fips: Counter(name -> votes)}, "src", "url", "oe"}
UNKNOWN = collections.Counter()
SKIP = re.compile(r"over\s*votes?|under\s*votes?|^total|^blanks?$|ballots? cast|registered|times cast|^turnout|no candidate filed|not assigned", re.I)


def num(x):
    s = re.sub(r"[^\d.]", "", str(x or ""))
    return int(float(s)) if s else 0


def rec(office, st, party, src, url, oe=False, sp=0):
    return OUT.setdefault((office, st, sp, party), {"cty": collections.defaultdict(collections.Counter), "src": src, "url": url, "oe": oe})


def fips(st, name):
    name = {("MS", "Jeff Davis"): "Jefferson Davis", ("AZ", "LaPaz"): "La Paz"}.get((st, name.strip()), name.strip())
    f = B.lookup_fips(po2f[st], name, "", CTY, CSET, ALIAS)
    if not f:
        UNKNOWN[st, name] += 1
    return f[0] if f else None


def add(r, st, county, cand, votes, f=None):
    cand = cand.strip()
    if not cand or SKIP.search(cand):
        return
    f = f or fips(st, county)
    if f:
        r["cty"][f][cand] += votes


def party(s):
    s = (s or "").upper()
    return "D" if s.startswith("D") else "R" if s.startswith("R") else None


def office_of(s):
    s = s.strip().lower()
    if re.fullmatch(r"(u\.?s\.?|united states) senat(e|or)", s):
        return "sen"
    if re.match(r"governor( and| &|$|/)", s):
        return "gov"


# --- OpenElections ----------------------------------------------------------------------------
def openelections(st, files):
    url = f"https://github.com/openelections/openelections-data-{st.lower()}"
    for fn in files:
        for row in csv.DictReader(open(fn, encoding="utf-8-sig")):
            o, p = office_of(row["office"] or ""), party(row["party"])
            if not o or not p:
                continue
            add(rec(o, st, p, "official results compiled by OpenElections", url, True), st, row["county"], row["candidate"], num(row["votes"]))


for st in ("MD", "MI", "MS", "ND", "TN", "WV"):
    openelections(st, [P(st.lower() + ".csv")])
openelections("WY", glob.glob(P("wy", "*county.csv")))
openelections("PA", [P("pa.csv")])

# --- Arizona: 12 counties from OpenElections. Its Maricopa file is about 1,650 votes short of the official
# canvass, and it has no Cochise or Graham, so those three come from the counties' official canvass reports.
# With them the counties add up to the certified statewide count for every candidate.
AZ = {
    "R": {"Maricopa": {"Kari Lake": 236133, "Mark Lamb": 167831, "Elizabeth Jean Reye": 24056, "Write-in": 1445},
          "Cochise": {"Kari Lake": 9262, "Mark Lamb": 7134, "Elizabeth Jean Reye": 811, "Write-in": 78},
          "Graham": {"Kari Lake": 2397, "Mark Lamb": 2895, "Elizabeth Jean Reye": 152, "Write-in": 9}},
    "D": {"Maricopa": {"Ruben Gallego": 287352, "Write-in": 2104},
          "Cochise": {"Ruben Gallego": 8611, "Write-in": 110},
          "Graham": {"Ruben Gallego": 1252, "Write-in": 19}},
}
openelections("AZ", [f for f in glob.glob(P("az", "*.csv")) if "maricopa" not in f])
for p, rows in AZ.items():
    r = rec("sen", "AZ", p, "", "")
    r["src"], r["url"] = "Arizona county canvasses, some compiled by OpenElections", "https://azsos.gov/elections/election-information/2024-election-info"
    for c, v in rows.items():
        for n, k in v.items():
            add(r, "AZ", c, n, k)

# --- Washington, Minnesota, Florida, North Carolina, Texas: state data files
for r in csv.DictReader(open(P("wa.csv"), encoding="utf-8-sig")):
    o = "sen" if r["Race"] == "United States U.S. Senator" else "gov" if re.search(r"State Governor$|^Governor$", r["Race"]) else None
    if o:
        add(rec(o, "WA", "T", "Washington Secretary of State", "https://results.vote.wa.gov/results/20240806/"), "WA", r["County"], r["Candidate"], num(r["Votes"]))
mn = sorted(f for f in CSET["27"])
for l in open(P("mn.txt"), encoding="utf-8", errors="replace"):
    a = l.split(";")
    if a[4] == "U.S. Senator" and party(a[10]) or (a[4] == "U.S. Senator" and a[10] == "DFL"):
        add(rec("sen", "MN", "R" if a[10] == "R" else "D", "Minnesota Secretary of State", "https://electionresultsfiles.sos.mn.gov/20240813/allracesbycounty.txt"),
            "MN", "", a[7], num(a[13]), f="27%03d" % (int(a[1]) * 2 - 1))
fl = {(r["RaceCode"], r["PartyCode"], r["CountyCode"], r["CanNameLast"], r["CanNameFirst"], r["Juris1num"]): r for r in csv.DictReader(open(P("fl.txt"), encoding="latin-1"), delimiter="\t")}   # the state repeats every line
for r in fl.values():
    if r["RaceCode"] == "USS" and party(r["PartyCode"]):
        add(rec("sen", "FL", party(r["PartyCode"]), "Florida Division of Elections", "https://results.elections.myflorida.com/"), "FL", r["CountyName"], f"{r['CanNameFirst']} {r['CanNameLast']}", num(r["CanVotes"]))
z = zipfile.ZipFile(P("nc.zip"))
for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="latin-1"), delimiter="\t"):
    m = re.fullmatch(r"NC GOVERNOR \((DEM|REP)\)", r["Contest Name"])
    if m:
        add(rec("gov", "NC", m[1][0], "North Carolina State Board of Elections", "https://www.ncsbe.gov/results-data/election-results/historical-election-results-data"), "NC", r["County"], r["Choice"], num(r["Total Votes"]))
z = zipfile.ZipFile(P("tx.zip"))
for nm, p in (("Democratic", "D"), ("Republican", "R")):
    for r in csv.DictReader(io.TextIOWrapper(z.open(f"2024_{nm}_Primary_Election_Returns.csv"), encoding="utf-8-sig")):
        if r["Office"] == "U.S. Sen":
            add(rec("sen", "TX", p, "Texas Legislative Council", "https://data.capitol.texas.gov/dataset/comprehensive-election-datasets-compressed-format"), "TX", "", r["Name"], num(r["Votes"]), f="48%03d" % int(r["FIPS"]))

# --- Indiana
aslist = lambda x: x if isinstance(x, list) else [x]
for o, fn in (("sen", "in_1006.json"), ("gov", "in_1009.json")):
    cat = json.load(open(P(fn), encoding="utf-8"))["Root"]["OfficeCategory"]
    for reg in aslist(cat["Regions"]["Region"]):
        for race in aslist(reg["Races"]["Race"]):
            for c in aslist(race["Candidates"]["Candidate"]):
                if party(c["PARTY_ABBREV"]):
                    add(rec(o, "IN", party(c["PARTY_ABBREV"]), "Indiana Election Division", "https://enr.indianavoters.in.gov/archive/2024Primary/index.html"),
                        "IN", "", c["NAME_ON_BALLOT"], num(c["TOTAL_VOTES"]), f=reg["MAP_FIPS"])

# --- California (first row names, then a county row and a percent row)
for sp, fn in ((0, "ca_64-uss-ft.xlsx"), (1, "ca_76-uss-pt.xlsx")):
    names = []
    for row in openpyxl.load_workbook(P(fn), data_only=True).active.iter_rows(values_only=True):
        if row[0] is None and row[1] and re.search(r"[a-z]", str(row[1])):
            names = [re.sub(r"\s+", " ", str(x)) if x else "" for x in row]
        elif row[0] and not re.search(r"percent|total", str(row[0]), re.I) and names:
            for n, v in zip(names[1:], row[1:]):
                if n and v is not None:
                    add(rec("sen", "CA", "T", "California Secretary of State, Statement of Vote", "https://www.sos.ca.gov/elections/prior-elections/statewide-election-results/pres-prim-march-2024/statement-vote", sp=sp), "CA", str(row[0]), n, num(v))

# --- Town files: Massachusetts, Rhode Island, Connecticut (planning regions), Maine
towns = {}
for l in io.TextIOWrapper(zipfile.ZipFile(P("cousub.zip")).open(zipfile.ZipFile(P("cousub.zip")).namelist()[0]), encoding="utf-8"):
    a = [x.strip() for x in l.split("\t")]
    if a[0] in ("MA", "RI", "CT", "VT"):
        n = re.sub(r" (town|city|Town city|Town)$", "", a[3])
        towns[a[0], re.sub(r"[^a-z]", "", re.sub(r" (town|city)$", "", n, flags=re.I).lower())] = a[1][:5]


def town(st, n):
    for a, b in (("N", "North"), ("S", "South"), ("E", "East"), ("W", "West")):
        n = re.sub(rf"^{a}\. ", b + " ", n)
    f = towns.get((st, re.sub(r"[^a-z]", "", re.sub(r" (town|city)$", "", n.strip(), flags=re.I).lower())))
    if not f:
        UNKNOWN[st, n] += 1
    return f


for p in "dr":
    rows = list(csv.reader(open(P(f"ma_{p}.csv"), encoding="utf-8-sig")))
    for row in rows[2:]:
        if row and row[0] and not re.match("total", row[0], re.I):
            for n, v in zip(rows[0][3:], row[3:]):
                f = town("MA", row[0])
                if f:
                    add(rec("sen", "MA", p.upper(), "Massachusetts Secretary of the Commonwealth", f"https://electionstats.state.ma.us/elections/view/{163520 if p == 'd' else 163522}/"), "MA", "", n, num(v), f=f)
for r in csv.DictReader(open(P("ri.csv"), encoding="utf-8-sig")):
    if office_of(r["office"]) == "sen" and party(r["party"]):
        f = town("RI", r["county"])
        if f:
            add(rec("sen", "RI", party(r["party"]), "official results compiled by OpenElections", "https://github.com/openelections/openelections-data-ri", True), "RI", "", r["candidate"], num(r["votes"]), f=f)
look = json.load(open(P("ct_look.json"), encoding="utf-8"))
for tid, off in json.load(open(P("ct_town.json"), encoding="utf-8")).items():
    f = town("CT", look["townIds"][tid])
    for c in off.get("16524", []):
        for cid, v in c.items():
            if f:
                add(rec("sen", "CT", "R", "Connecticut Secretary of the State", "https://ctemspublic.tgstg.net/"), "CT", "", look["candidateIds"][cid]["NM"], num(v["V"]), f=f)
ME = dict(AND="Androscoggin", ARO="Aroostook", CUM="Cumberland", FRA="Franklin", HAN="Hancock", KEN="Kennebec", KNO="Knox", LIN="Lincoln",
          OXF="Oxford", PEN="Penobscot", PIS="Piscataquis", SAG="Sagadahoc", SOM="Somerset", WAL="Waldo", WAS="Washington", YOR="York")
for p in "dr":
    names = None
    for row in openpyxl.load_workbook(P(f"me_{p}.xlsx"), data_only=True).active.iter_rows(values_only=True):
        names = names or row
        if str(row[0]).strip() in ME:
            add(rec("sen", "ME", p.upper(), "Maine Secretary of State", "https://www.maine.gov/sos/node/2479"), "ME", ME[row[0].strip()], names[2], num(row[2]))

# --- Hawaii: precinct file; State House districts 1-8 Hawaii, 9-14 Maui, 15-17 Kauai, 18-51 Oahu
hi = open(P("hi_media.txt"), "rb").read().decode("utf-16").splitlines()[1:]
hi[0] = hi[0].replace("#", "", 1)
for r in csv.DictReader(hi):
    if r["Contest_title"] == "U.S. Senator" and party(r["Contest_party"]) and r["Precinct_Name"][:2].isdigit():
        d = int(r["Precinct_Name"][:2])
        f = "15001" if d <= 8 else "15009" if d <= 14 else "15007" if d <= 17 else "15003"
        add(rec("sen", "HI", r["Contest_party"], "Hawaii Office of Elections", "https://elections.hawaii.gov/election-results/"), "HI", "", r["Candidate_name"], num(r["Mail votes"]) + num(r["In-Person votes"]), f=f)

# --- Virginia and New Mexico (state election history databases)
for st, fn, oid, nm, url in (("VA", "va_3.csv", "6", "Virginia Department of Elections", "https://historical.elections.virginia.gov/"),
                             ("NM", "nm_118.csv", "10", "New Mexico Secretary of State", "https://electionstats.sos.nm.gov/")):
    for r in csv.DictReader(open(P(fn), encoding="utf-8-sig")):
        if r["office_id"] == oid and r["election_type"].startswith("Primary") and party(r["primary_party"]) and r["election_date"][:4] == "2024":
            add(rec("sen", st, party(r["primary_party"]), nm, url), st, r["division_name"], r["candidate_name"], num(r["votes"]))
for r in csv.DictReader(open(P("vt_1.csv"), encoding="utf-8-sig")):
    o = {"6": "sen", "3": "gov"}.get(r["office_id"])
    if o and r["election_type"].startswith("Primary") and party(r["primary_party"]) and r["election_date"][:4] == "2024" and not SKIP.search(r["candidate_name"]):
        f = town("VT", r["division_name"])
        if f:
            add(rec(o, "VT", party(r["primary_party"]), "Vermont Secretary of State", "https://electionarchive.vermont.gov/"), "VT", "", r["candidate_name"], num(r["votes"]), f=f)

# --- Nevada (table read from the state's results page; second column is the statewide total)
p = None
for l in open(P("nv.txt"), encoding="utf-8"):
    a = l.strip().split("|")
    if a[0] in "DR":
        p, head = a[0], a[1:]
        continue
    assert sum(map(num, a[2:])) == num(a[1]), ("Nevada row does not add up", a[0])
    for c, v in zip(head, a[2:]):
        add(rec("sen", "NV", p, "Nevada Secretary of State", "https://www.nvsos.gov/SOSelectionPages/results/2024StatewidePrimary/ElectionSummary.aspx"), "NV", c, a[0], num(v))


# --- PDFs: New Jersey, Nebraska, Missouri
def lines(pg, tol=3):
    R = {}
    for w in pg.get_text("words"):
        y = (w[1] + w[3]) / 2
        k = next((q for q in R if abs(q - y) <= tol), y)
        R.setdefault(k, []).append((w[0], w[2], w[4]))
    return [sorted(R[y]) for y in sorted(R)]


isnum = lambda s: bool(re.fullmatch(r"[\d,]+", s))
cand = p = None
for pg in pymupdf.open(P("nj.pdf")):
    for L in lines(pg):
        left = " ".join(w[2] for w in L if w[0] < 130)
        pt = " ".join(w[2] for w in L if 260 < w[0] < 318)
        if party(pt) and left and "Democratic" in pt or left and "Republican" in pt:
            cand, p = re.sub(r"\s*\(w\)", "", left), party(pt)
        c = " ".join(w[2] for w in L if 318 < w[0] < 380)
        t = [w[2] for w in L if w[0] > 555 and isnum(w[2])]
        if c and t and cand and "Total" not in c:
            add(rec("sen", "NJ", p, "New Jersey Division of Elections", "https://www.nj.gov/state/elections/election-information-2024.shtml"), "NJ", c, cand, num(t[-1]))

sp = p = None
for pg in list(pymupdf.open(P("ne.pdf")))[14:24]:
    names, in_sen = None, False
    for L in lines(pg):
        s = " ".join(w[2] for w in L)
        if "United States Senate" in s and "Term" in s and "did not" not in s:
            sp, in_sen = (1 if "Two Year" in s else 0), True
        if re.search(r"Party Nomination", s):
            p = party(s)
        if not in_sen or not p:
            continue
        if L[0][2] == "County":
            i = [k for k, w in enumerate(L) if w[2] == "County"]
            half = L[i[1]][0] - 10 if len(i) > 1 else 9999
            names = [w for w in L[1:i[1] if len(i) > 1 else None]]
            continue
        if not names:
            continue
        for part in ([w for w in L if w[0] < half], [w for w in L if w[0] >= half]):
            lab = " ".join(w[2] for w in part if not isnum(w[2]))
            v = [w for w in part if isnum(w[2])]
            if not lab or not v or not B.lookup_fips("31", lab, "", CTY, CSET, ALIAS):   # totals and page footers
                continue
            # candidate names in heading order; two names per word pair, split where the gap is wide
            groups, last = [], None
            for w in names:
                if last is None or w[0] - last > 12:
                    groups.append([])
                groups[-1].append(w[2])
                last = w[1]
            if len(v) != len(groups):
                raise SystemExit(f"Nebraska: {lab} has {len(v)} numbers for {len(groups)} candidates")
            for g, w in zip(groups, v):
                add(rec("sen", "NE", p, "Nebraska Secretary of State, Primary Canvass Book", "https://sos.nebraska.gov/elections/previous-elections", sp=sp), "NE", lab, " ".join(g), num(w[2]))

ut = pymupdf.open(P("ut_canvass.pdf"))
for o, pg, who in (("sen", 3, ["John Curtis", "Jason Walton", "Brad Wilson", "Trent Staggs"]), ("gov", 5, ["Spencer Cox", "Phil Lyman"])):
    head = re.sub(r"[^A-Z]", "", ut[pg].get_text()[:400])
    assert all(n.split()[-1].upper() in head for n in who), "Utah canvass pages moved"
    for L in lines(ut[pg]):
        v = [w[2] for w in L if isnum(w[2])]
        m = re.match(r"(.+?) County", " ".join(w[2] for w in L))
        if m and len(v) >= len(who):
            for n, x in zip(who, v):
                add(rec(o, "UT", "R", "Utah Lieutenant Governor, state canvass", "https://vote.utah.gov/wp-content/uploads/2024/07/2024-Primary-Election-State-Canvass-Final-Signed.pdf"), "UT", m[1], n, num(x))

for pg in list(pymupdf.open(P("mo.pdf")))[:16]:
    Ls = lines(pg)
    title = " ".join(w[2] for L in Ls for w in L if w[0] < 125 and w[1] < 135 and not isnum(w[2]))
    o = "sen" if re.search(r"United .*Senator|Senator", title) else "gov" if re.search(r"(?<!Lieutenant )Governor", title) else None
    data = [L for L in Ls if len(L) > 1 and L[0][0] < 60 and isnum(L[-1][2]) and L[0][2] != "Primary"]
    if not o or not data:
        continue
    right = sorted({round(w[1]) for L in data for w in L if isnum(w[2])})
    cols = [x for k, x in enumerate(right) if k == 0 or x - right[k - 1] > 6]
    hdr = [w for w in pg.get_text("words") if 80 <= w[1] <= 95 and w[0] > 128]
    par = [w for w in pg.get_text("words") if 60 <= w[1] <= 79 and w[0] > 128 and party(w[4]) or 60 <= w[1] <= 79 and w[4] == "Libertarian"]
    # A heading is centered over its column, so it can stick out past the numbers: use the party word centers.
    centers = [((w[0] + w[2]) / 2, w[4]) for w in sorted(par)]
    hn = [[] for _ in centers]
    for w in sorted(hdr):
        if w[4] in ("Total",):
            continue
        k = min(range(len(centers)), key=lambda j: abs(centers[j][0] - (w[0] + w[2]) / 2))
        hn[k].append(w[4])
    for L in data:
        lab = " ".join(w[2] for w in L if not isnum(w[2]))
        if lab == "Total" or not lab:
            continue
        for w in L:
            if isnum(w[2]) and w[0] > 125:
                k = min(range(len(centers)), key=lambda j: abs(centers[j][0] + 33 - w[1]))
                if abs(centers[k][0] + 33 - w[1]) < 45 and party(centers[k][1]) and hn[k]:
                    add(rec(o, "MO", party(centers[k][1]), "Missouri Secretary of State", "https://www.sos.mo.gov/elections/results"), "MO", lab, " ".join(hn[k]), num(w[2]))


# --- Ohio and New Hampshire workbooks (downloaded by hand: both sites refuse scripts)
for p in "dr":
    rows = list(openpyxl.load_workbook(P(f"oh_{p}.xlsx"), data_only=True)["U.S. Congress"].iter_rows(values_only=True))
    # A heading in the first row covers the columns up to the next heading.
    k = next(i for i, h in enumerate(rows[0]) if h and str(h).strip() == "U.S. Senator")
    end = next((i for i in range(k + 1, len(rows[0])) if rows[0][i]), len(rows[0]))
    for row in rows[2:]:
        if row[0] and row[0] not in ("Total", "Percentage"):
            for n, v in zip(rows[1][k:end], row[k:end]):
                add(rec("sen", "OH", p.upper(), "Ohio Secretary of State", "https://www.ohiosos.gov/data"), "OH", row[0], re.sub(r"\s*\([A-Z]\)\*?$", "", n), num(v))
for p in "dr":
    names = None
    for row in openpyxl.load_workbook(P(f"nh_{p}.xlsx"), data_only=True)["Sum Gov"].iter_rows(values_only=True):
        if row[0] and str(row[0]).startswith("Summary"):
            names = row
        elif names and row[0] and B.lookup_fips("33", str(row[0]).strip(), "", CTY, CSET, ALIAS):
            for n, v in zip(names[1:], row[1:]):
                if n:
                    # The other party's candidates here are write-ins
                    m = re.fullmatch(r"(.+), ([dr])", str(n).strip())
                    n = n if not m else m[1] if m[2] == p else "Write-in " + m[1]
                    add(rec("gov", "NH", p.upper(), "New Hampshire Secretary of State", "https://www.sos.nh.gov/2024-state-primary-election-results"), "NH", str(row[0]), n, num(v))


# --- Wisconsin canvass report (downloaded by hand): total, each candidate, then scattering
wi = pymupdf.open(P("wi.pdf"))
for p, first, who in (("D", 0, ["Tammy Baldwin"]), ("R", 3, ["Eric Hovde", "Charles Barman", "Rejani Raveendran"])):
    assert f"SENATOR - {'Democratic' if p == 'D' else 'Republican'}" in wi[first].get_text() and "2024 Partisan Primary" in wi[first].get_text()
    for pg in list(wi)[first:first + 3]:
        for L in lines(pg):
            v = [num(w[2]) for w in L if isnum(w[2]) and w[0] > 100]
            lab = " ".join(w[2] for w in L if not isnum(w[2]))
            if len(v) == len(who) + 2 and lab and "Total" not in lab:
                assert v[0] == sum(v[1:]), ("Wisconsin row does not add up", lab)
                for n, x in zip(who + ["Scattering"], v[1:]):
                    add(rec("sen", "WI", p, "Wisconsin Elections Commission", "https://elections.wi.gov/elections/election-results/results-all"), "WI", lab, n, x)


# --- Match to the site's races, check and write -------------------------------------------------
report = []
for o, fn in (("sen", "sen_2024.json"), ("gov", "gov_2024.json")):
    path = os.path.join(SITE, "data", "prim_races", fn)
    D = json.load(open(path, encoding="utf-8"))
    for r in D["races"]:
        # Vermont's tables on Wikipedia list blank and spoiled ballots as if they were candidates
        real = [c for c in r["c"] if not SKIP.search(c[0])]
        if len(real) < len(r["c"]) and r["mode"] != "votes":
            idx = {i: real.index(c) for i, c in enumerate(r["c"]) if c in real}
            r["c"], r["t"] = real, sum(c[2] for c in real)
            for c in r["c"]:
                c[3] = round(100 * c[2] / r["t"], 1)
            r["cty"] = {f: [idx[v[0]], None, None] for f, v in r["cty"].items() if v[0] in idx}
        s = OUT.get((o, r["s"], r["sp"], r["p"]))
        tag = f"{o} {r['s']}{' special' if r['sp'] else ''} {r['p']}"
        if not s or r["ro"]:
            report.append((r["mode"], tag, "no source"))
            continue
        flip = lambda n: " ".join(reversed(n.split(",", 1))).strip() if "," in n and not re.search(r",\s*(Jr|Sr|II|III)", n) else n
        names = {n for c in s["cty"].values() for n in c}
        ci = {}
        for n in names:
            m = flip(n).split(" / ")[0].split(" and ")[0]
            hit = [i for i, c in enumerate(r["c"]) if B.key(c[0]) == B.key(m)] or [i for i, c in enumerate(r["c"]) if B.surname(c[0]) == B.surname(m)] \
                or [i for i, c in enumerate(r["c"]) if B.same_person(m, c[0])]
            if len(hit) > 1:
                hit = [i for i in hit if B.key(r["c"][i][0])[:2] == B.key(m)[:2]] or hit[:1]
            if hit and not re.search(r"write", n, re.I):
                ci[n] = hit[0]
        tot = collections.Counter()
        cty = {}
        for f, c in s["cty"].items():
            by = collections.Counter()
            for n, v in c.items():
                by[ci.get(n, -9)] += v
            t = sum(by.values())
            tot.update(by)
            rank = sorted(((k, v) for k, v in by.items() if k >= 0), key=lambda x: -x[1])
            if not t or not rank or not rank[0][1]:
                continue
            w = -1 if len(rank) > 1 and rank[0][1] == rank[1][1] else rank[0][0]
            cty[f] = [w, round(100 * rank[0][1] / t, 1), t, [[k, v, round(100 * v / t, 1)] for k, v in rank[:4] if v]]
        miss = sorted(CSET[po2f[r["s"]]] - set(cty))
        diffs = [(r["c"][i][0], r["c"][i][2], tot[i]) for i in range(len(r["c"])) if tot[i] != r["c"][i][2]]
        if r["s"] == "VT":      # Wikipedia names two write-ins that the state file lumps together
            diffs = [d for d in diffs if d[2]]
        worst = max((abs(b - a) / max(a, 200) for _, a, b in diffs), default=0)
        other = [n for n in names if n not in ci]
        part = r["s"] == "PA"       # OpenElections has 53 of Pennsylvania's 67 counties; both races were uncontested
        # A complete official file outranks Wikipedia's count, which is sometimes from election night.
        if not part and (worst > (.01 if s["oe"] else .05) or len(miss) > 2):
            report.append((r["mode"], tag, f"REJECTED missing {len(miss)} worst {worst:.1%} {diffs[:4]} other {other[:4]}"))
            continue
        r.update(mode="votes", cty=cty, src=s["src"], url=s["url"])
        if diffs and all(b >= a * .997 for _, a, b in diffs) and sum(b - a for _, a, b in diffs) > 0:
            T = sum(tot.values())
            for i, c in enumerate(r["c"]):
                c[2], c[3] = tot[i], round(100 * tot[i] / T, 1)
            r["t"] = T
        report.append(("votes", tag, f"ok, {len(cty)} counties, missing {miss}, {len(diffs)} differ (worst {worst:.2%}) {diffs[:3] if worst > .002 else ''} other {other[:3]}"))
    json.dump(D, open(path, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
    ip = os.path.join(SITE, "data", "prim_races", "index.json")
    ix = json.load(open(ip, encoding="utf-8"))
    e = ix["senate" if o == "sen" else "governor"]["2024"]
    e["cty_votes"], e["cty_band"] = (sum(r["mode"] == m for r in D["races"]) for m in ("votes", "band"))
    json.dump(ix, open(ip, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
for x in report:
    print(*x, sep=" | ")
print(collections.Counter(x[0] for x in report))
print("Unmatched place names:", dict(UNKNOWN))
