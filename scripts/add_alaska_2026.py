"""Alaska's 2026 Senate and governor votes by state house district, from the Division of Elections' precinct file.

Usage: python -I -X utf8 scripts/add_alaska_2026.py <GA_ENR_Precinct_State_of_Alaska.csv> <site>
Run after build_2026_midterms.py, then build_county_trends.py. The site's map draws Alaska as its 40 state house districts
(02001-02040). Each district is its precincts plus its own absentee, early and question ballots. These are first choices.
Federal overseas absentees ("HD99") belong to no district and are left out; write-ins are not in the file.
Stops without writing unless all 40 districts are there and every candidate's total in the file equals the statewide result.
  county race "k": 5 = Alaska Division of Elections; "p": percent of the statewide vote the districts hold
"""
import collections, csv, json, os, re, sys

SRC, SITE = sys.argv[1:3]
CONG = os.path.join(SITE, "data", "cong")
rows = list(csv.DictReader(open(SRC, encoding="utf-8-sig")))
norm = lambda s: re.sub(r"[^a-z]", "", s.lower())


def district(n):
    m = re.match(r"\s*(\d+)-", n) or re.match(r"\s*District (\d+)", n) or re.match(r"HD(99)\b", n)
    return int(m.group(1))


def who(name, cands):
    """'Sullivan, Dan S.' or 'Wilson/Shower' -> index of the statewide candidate"""
    n = name.split("/")[0]
    if "," in n:
        last, first = n.split(",", 1)
        n = first.replace("Jr.", "") + " " + last + (" Jr" if "Jr." in first else "")
    hit = [i for i, c in enumerate(cands) if norm(c[0]) == norm(n)] or [i for i, c in enumerate(cands) if norm(c[0]).endswith(norm(n))]
    assert len(hit) == 1, (name, hit)
    return hit[0]


for pre, stem, title in (("sen", "senate", "U.S. Senator"), ("gov", "gov", "Governor / Lieutenant Governor")):
    h = next(r for r in json.load(open(os.path.join(CONG, stem + ".json"), encoding="utf-8"))["hist"]["2026"] if r["s"] == "AK")
    n = len(h["c"])
    d = collections.defaultdict(lambda: [0] * (n + 1))
    for r in rows:
        if r["Contest_title"] == title:
            d[district(r["Precinct_name"])][who(r["candidate_name"], h["c"])] += int(r["total_votes"])
    for i, c in enumerate(h["c"]):
        got = sum(v[i] for v in d.values())
        print(pre, c[0], "file", got, "statewide", c[2])
        assert got == c[2], c[0]
    away = d.pop(99, [0])
    assert set(d) == set(range(1, 41)), sorted(d)
    path = os.path.join(CONG, pre + "2026.json")
    out = json.load(open(path, encoding="utf-8"))
    p = round(100 * sum(map(sum, d.values())) / h["t"], 1)
    out["races"] = sorted([r for r in out["races"] if r["s"] != "AK"] + [
        {"s": "AK", "sp": h["sp"], "ro": 0, "c": [c[:2] for c in h["c"]], "cty": {"02%03d" % k: d[k] for k in sorted(d)}, "k": 5, "p": p}],
        key=lambda r: (r["s"], r["sp"]))
    json.dump(out, open(path, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
    print("  40 districts, %.1f%% of the statewide vote; overseas ballots in no district: %d" % (p, sum(away)))
