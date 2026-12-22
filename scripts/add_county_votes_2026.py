"""County votes for the 2026 Senate and governor races that build_2026_midterms.py finds none for.

Usage: python -I -X utf8 scripts/add_county_votes_2026.py <counties.csv> <site>
  <counties.csv>  www.callthemap.com/results/data/2026/counties.csv (CC BY 4.0, credit Call the Map; its rows from civicAPI
                  must credit civicAPI too)
Run after build_2026_midterms.py, then build_county_trends.py. Adds races to <site>/data/cong/sen2026.json and gov2026.json;
races already there are left alone, unless their counties hold under 98.5%
of the statewide vote (Colorado governor: Wikipedia's county table leaves out the smaller candidates).
The unofficial November 6 counts (races with "p" but no "k") are replaced too where this file's top two match the statewide
result exactly: those early counts missed whole batches in a few counties (Macon, N.C.; Madison, Iowa). The file names two candidates per race; everyone else is in the last column.
A race is used only if every county adds up, the counties hold 98.5-100.5% of the statewide vote, and each candidate's
total is within 3% of the statewide result (the rules build_2026_midterms.py uses).
  county race "k": 1 = the state's own count, 2 = civicAPI's; "p": percent of the statewide vote the county figures hold
"""
import collections, csv, json, os, re, sys
import unicodedata

SRC, SITE = sys.argv[1:3]
CONG = os.path.join(SITE, "data", "cong")
# sources per race as listed in callthemap.com/results/data/2026/manifest.json
CIVIC = {"SEN-IL", "SEN-KS", "SEN-KY", "SEN-MA", "SEN-OK", "SEN-TN", "GOV-IL", "GOV-KS", "GOV-ME", "GOV-MI", "GOV-NY", "GOV-OK", "GOV-TN"}
NOFIT = {"AK"}      # counted by state house district
SMALL = {"15005"}   # Kalawao, Hawaii: counted with Maui

geo = json.load(open(os.path.join(SITE, "data", "geo.json"), encoding="utf-8"))
COUNTIES = collections.defaultdict(set)
for g in geo["objects"]["counties"]["geometries"]:
    COUNTIES[g["properties"]["i"][:2]].add(g["properties"]["i"])


def surname(n):
    n = unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode()
    return [w for w in re.sub(r"[^A-Za-z ]", " ", n).upper().split() if w not in ("JR", "SR", "II", "III", "IV")][-1]


rows = collections.defaultdict(list)
for r in csv.DictReader(open(SRC, encoding="utf-8-sig")):
    rows[r["race_id"]].append(r)

def exact(k, h):
    """does the file give the two leading candidates exactly their statewide votes?"""
    got = sorted(sum(int(r[x] or 0) for r in rows.get(k, [])) for x in ("votes_a", "votes_b"))
    return got == sorted(c[2] for c in h["c"][:2])


for pre, stem, tag in (("sen", "senate", "SEN-"), ("gov", "gov", "GOV-")):
    path = os.path.join(CONG, pre + "2026.json")
    out = json.load(open(path, encoding="utf-8"))
    hist = json.load(open(os.path.join(CONG, stem + ".json"), encoding="utf-8"))["hist"]["2026"]
    total = {(h["s"], h["sp"]): h["t"] for h in hist}
    have = {(r["s"], r["sp"]) for r in out["races"] if sum(map(sum, r["cty"].values())) >= 0.985 * total[r["s"], r["sp"]]}
    early = {(r["s"], r["sp"]) for r in out["races"] if "p" in r and "k" not in r}
    have -= {(h["s"], h["sp"]) for h in hist if (h["s"], h["sp"]) in early and exact(tag + h["s"], h)}
    for h in hist:
        k = tag + h["s"]
        if (h["s"], h["sp"]) in have or h["s"] in NOFIT:
            continue
        rs, why = rows.get(k, []), []
        if not rs:
            print(k, "not in the file"); continue
        names = {(r["candidate_a"], r["party_a"], r["candidate_b"], r["party_b"]) for r in rs}
        cty = {r["fips"]: [int(r["votes_a"]), int(r["votes_b"]), int(r["votes_other"])] for r in rs}
        need = COUNTIES[rs[0]["fips"][:2]] - SMALL
        if len(names) != 1 or len(cty) != len(rs) or set(cty) != need:
            why.append("counties do not match the map")
        if any(sum(cty[r["fips"]]) != int(r["total_votes"]) for r in rs):
            why.append("a county does not add up")
        a, pa, b, pb = next(iter(names))
        cand = []
        for i, (n, p) in enumerate(((a, pa), (b, pb))):
            c = next((c for c in h["c"] if surname(c[0]) == surname(n) and c[1] == p), None)
            if not c:
                why.append("no statewide match for " + n); continue
            cand.append((c[2], [c[0], c[1]], i))
            off = sum(v[i] for v in cty.values()) / c[2] - 1
            if abs(off) > 0.03:
                why.append("%s off by %.1f%%" % (n, 100 * off))
        share = 100 * sum(map(sum, cty.values())) / h["t"]
        if not 98.5 <= share <= 100.5:
            why.append("holds %.2f%% of the statewide vote" % share)
        if why:
            print(k, "NOT USED:", "; ".join(why)); continue
        cand.sort(key=lambda c: -c[0])
        out["races"] = [r for r in out["races"] if (r["s"], r["sp"]) != (h["s"], h["sp"])]
        out["races"].append({"s": h["s"], "sp": h["sp"], "ro": 0, "c": [c[1] for c in cand],
                             "cty": {f: [v[c[2]] for c in cand] + [v[2]] for f, v in sorted(cty.items())},
                             "k": 2 if k in CIVIC else 1, "p": round(share, 1)})
        print(k, "added:", len(cty), "counties, %.2f%% of the statewide vote" % share)
    out["races"].sort(key=lambda r: (r["s"], r["sp"]))
    json.dump(out, open(path, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
