"""One spelling per person in the House results, full names where a source gave only a surname, and garbled letters repaired.

Usage: python -I -X utf8 scripts/fix_names.py <site>
Run after anything that rewrites data/cong/house*.json or sen*/gov* county files, then build_dhist.py and build_county_trends.py.
Reads scripts/house_names.json:
  "full"    {"year|district|surname": full name}   Texas's 2018, 2022 and 2024 precinct files list surnames only; names from
            Wikipedia's Texas House election pages, matched by district, surname and vote count
  "repair"  {garbled name: name}                   letters lost in the source files
  "same"    [{"st", "to", "from": {spelling: [years]}}]   one person's spellings since 1960. Grouped by state, party, surname,
            compatible first names and nearby years; fathers and sons (Duncan, Ford, Clay, Payne, Hunter...) checked by hand
Only names change: the script stops without writing if any party, vote, winner or order would.
"""
import copy, glob, json, os, re, sys

LEAD = re.compile(r"^(?:title\s*=\s*[^|]*\|+\s*|(?:nowrap|rowspan)[^|]*\|\s*)(?=[A-Z])")


def tidy(n, repair={}):
    n = repair.get(n, n)
    n = re.sub(r"\{\{.*$", "", LEAD.sub("", n))
    n = re.sub(r"(?: \([^()]*\))? [\d,]+ votes?(?: \()?\s*$", "", n)                # "Fisher Ames (Pro-Admin.) 818 votes ("
    n = re.sub("\\b([OD])\ufffd(?:_*\ufffd?)(?=\\w)", r"\1'", n)                    # O?Neill
    n = re.sub(r"\b([OD])\?(?=[A-Z])", r"\1'", n)
    n = re.sub(r"\?\?([^?]+)\?\?", r'"\1"', n).replace(" # ", " ")
    n = re.sub(r"^([A-Z][\w' -]+), ([A-Z][^,]*), (Jr\.|Sr\.|II|III|IV)$", r"\2 \1, \3", n)      # "Payne, Donald M., Jr."
    n = re.sub(r"^(?:Congressman|Congresswoman|Representative) (?=\S+ \S)", "", n)
    return re.sub(r"O'sullivan", "O'Sullivan", " ".join(n.split()))


def bare(o):
    """everything but the names"""
    o = copy.deepcopy(o)
    for v in (o["d"].values() if "d" in o else o["races"]):
        for c in v["c"]:
            c[0] = ""
    return o


def main(site):
    L = json.load(open(os.path.join(site, "scripts", "house_names.json"), encoding="utf-8"))
    same = {(g["st"], n, y): g["to"] for g in L["same"] for n, ys in g["from"].items() for y in ys}
    cong, changed, todo = os.path.join(site, "data", "cong"), 0, []
    for f in sorted(glob.glob(os.path.join(cong, "house*.json"))):
        y = int(re.search(r"house(\d+)", f).group(1))
        raw = open(f, encoding="utf-8").read()
        D = json.loads(raw)
        was, n0 = bare(D), changed
        for k, v in D["d"].items():
            for c in v["c"]:
                n = L["full"].get("%d|%s|%s" % (y, k, c[0]), c[0])
                n = tidy(n, L["repair"])
                n = same.get((k[:2], n, y), n)
                if n and n != c[0]:
                    c[0] = n
                    changed += 1
        assert bare(D) == was, f
        if changed > n0:
            todo.append((f, D, "\\u" in raw))
    # county files that carry only a surname: the full name from that race's statewide result
    for pre, stem in (("sen", "senate"), ("gov", "gov")):
        hist = json.load(open(os.path.join(cong, stem + ".json"), encoding="utf-8"))["hist"]
        for f in sorted(glob.glob(os.path.join(cong, pre + "[12]*.json"))):
            y = re.search(r"(\d{4})\.json$", f).group(1)
            raw = open(f, encoding="utf-8").read()
            D = json.loads(raw)
            was, n0 = bare(D), changed
            for r in D["races"]:
                for c in r["c"]:
                    if " " in c[0]:
                        continue
                    hit = {x[0] for h in hist.get(y, []) if h["s"] == r["s"] for x in h["c"]
                           if " " in x[0] and x[1] == c[1] and re.sub(r",? (Jr|Sr|I+V?)\.?$", "", x[0]).endswith(" " + c[0])}
                    if len(hit) == 1:
                        c[0] = hit.pop()
                        changed += 1
            assert bare(D) == was, f
            if changed > n0:
                todo.append((f, D, "\\u" in raw))
    for f, D, esc in todo:
        json.dump(D, open(f, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=esc)
    print(changed, "names changed in", len(todo), "files")


if __name__ == "__main__":
    main(sys.argv[1])
