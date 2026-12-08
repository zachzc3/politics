"""Alaska's statewide presidential results, 1960-2020: the county returns have no Alaska (it has no counties).

Usage: python -I scripts/add_alaska.py <United_States_presidential_elections_in_Alaska.wiki> <site>
Wikipedia, "United States presidential elections in Alaska" (CC BY-SA 4.0), wikitext. Sets st["Alaska"] = [R, D, other]
in <site>/data/h/<year>.json and adds them to the national popular vote in data/h/index.json.
"""
import json, os, re, sys

wiki, site = sys.argv[1:3]
txt = open(wiki, encoding="utf-8").read()
tb = txt[txt.index('{| class="wikitable sortable"'):]
tb = tb[:tb.index("\n|}")]
res = {}
for block in re.split(r"\n\|-", tb)[1:]:
    y = re.search(r"\{\{anchor\|(\d{4})\}\}", block)
    if not y: continue
    y = int(y.group(1))
    R = D = None; total = None
    for m in re.finditer(r"\(([RD])\)\|[^}]*\}\}[^\n]*\n\|\s*([\d,]+)\s*\n\|\s*\{\{Percentage\|\s*([\d,]+)\s*\|\s*([\d,]+)", block):
        v = int(m.group(2).replace(",", "")); total = int(m.group(4).replace(",", ""))
        if m.group(1) == "R": R = v
        else: D = v
    if R is None or D is None or not total: print("skip", y); continue
    res[y] = [R, D, total - R - D]
ix = json.load(open(os.path.join(site, "data", "h", "index.json")))
for e in ix["years"]:
    y = e["y"]
    if y not in res: continue
    p = os.path.join(site, "data", "h", f"{y}.json"); d = json.load(open(p))
    old = d["st"].get("Alaska")
    d["st"]["Alaska"] = res[y]
    if old is None: e["pv"] = [a + b for a, b in zip(e["pv"], res[y])]
    json.dump(d, open(p, "w"), separators=(",", ":"))
    print(y, res[y], "new" if old is None else "replaced")
json.dump(ix, open(os.path.join(site, "data", "h", "index.json"), "w"), separators=(",", ":"))
