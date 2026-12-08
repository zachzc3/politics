"""Build the Map Studio year files: data/studio/<year>.json and data/studio/index.json.

Usage: python -I scripts/build_studio.py <apport.json> <site dir> [natev.json]

Each year file holds that year's state and territory shapes (the "s" object of data/h/<year>.json,
or the 2024 states from data/geo.json) and one row per shape:
  [name, abbr or "", kind ("S" state, "T" territory, "D" District of Columbia), EVs, House seats,
   winner index or -1, voted 0/1, splits {candidate index: EVs} or null]
The winner is the real result: electoral votes as cast where the year file has them (1788-1864, 2024),
otherwise the state's popular-vote leader. EVs are the votes cast where known, otherwise House seats + 2.
House seats come from the census apportionment in force that year (apport.json, parsed from Wikipedia's
"United States congressional apportionment" table: {"census": [1789, 1790, ...], "seats": {abbr: [...]}}).
"""
import json, os, sys

APPORT, SITE = sys.argv[1:3]
# 1868-2020 electoral votes by state {year: {state: {"R", "D", "O"}}}, parsed from Wikipedia's national "Results by state"
# tables (CC BY-SA 4.0); where a year or state is missing, the state's popular-vote leader takes all its votes
NATEV = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else {}
# rows those tables split up or leave out: Michigan's 1892 district electors, faithless electors, the 2000 D.C. abstention
for _y, _fix in {"1892": {"Michigan": {"R": 9, "D": 5, "O": 0}}, "1956": {"Alabama": {"R": 0, "D": 10, "O": 1}},
                 "1976": {"Washington": {"R": 8, "D": 0, "O": 1}}, "1988": {"West Virginia": {"R": 0, "D": 5, "O": 1}},
                 "2000": {"District of Columbia": {"R": 0, "D": 2, "O": 0}}, "2004": {"Minnesota": {"R": 0, "D": 9, "O": 1}}}.items():
    if NATEV:
        NATEV.setdefault(_y, {}).update(_fix)
AP = json.load(open(APPORT))
CENSUS, SEATS = AP["census"], AP["seats"]

ABBR = {"Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA", "Colorado": "CO",
        "Connecticut": "CT", "Delaware": "DE", "District of Columbia": "DC", "Florida": "FL", "Georgia": "GA",
        "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA", "Kansas": "KS", "Kentucky": "KY",
        "Louisiana": "LA", "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN",
        "Mississippi": "MS", "Missouri": "MO", "Montana": "MT", "Nebraska": "NE", "Nevada": "NV", "New Hampshire": "NH",
        "New Jersey": "NJ", "New Mexico": "NM", "New York": "NY", "North Carolina": "NC", "North Dakota": "ND",
        "Ohio": "OH", "Oklahoma": "OK", "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI",
        "South Carolina": "SC", "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX", "Utah": "UT", "Vermont": "VT",
        "Virginia": "VA", "Washington": "WA", "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY"}

# Maine and Nebraska congressional districts that went against their state (1972 on); index into [R, D, O]
DISTRICT_SPLITS = {2008: {"Nebraska": [("NE-2", 1)]}, 2016: {"Maine": [("ME-2", 0)]},
                   2020: {"Maine": [("ME-2", 0)], "Nebraska": [("NE-2", 1)]}}
ME_NE = {"Maine": 2, "Nebraska": 3}

# 2024 Senate by state [D, R, I], from the site owner's Electoral Map Studio
SENATE24 = {"AL": [0, 2, 0], "AK": [0, 2, 0], "AZ": [2, 0, 0], "AR": [0, 2, 0], "CA": [2, 0, 0], "CO": [2, 0, 0], "CT": [2, 0, 0],
            "DE": [2, 0, 0], "FL": [0, 2, 0], "GA": [2, 0, 0], "HI": [2, 0, 0], "ID": [0, 2, 0], "IL": [2, 0, 0], "IN": [0, 2, 0],
            "IA": [0, 2, 0], "KS": [0, 2, 0], "KY": [0, 2, 0], "LA": [0, 2, 0], "ME": [0, 1, 1], "MD": [2, 0, 0], "MA": [2, 0, 0],
            "MI": [2, 0, 0], "MN": [2, 0, 0], "MS": [0, 2, 0], "MO": [0, 2, 0], "MT": [0, 2, 0], "NE": [0, 2, 0], "NV": [2, 0, 0],
            "NH": [2, 0, 0], "NJ": [2, 0, 0], "NM": [2, 0, 0], "NY": [2, 0, 0], "NC": [0, 2, 0], "ND": [0, 2, 0], "OH": [0, 2, 0],
            "OK": [0, 2, 0], "OR": [2, 0, 0], "PA": [1, 1, 0], "RI": [2, 0, 0], "SC": [0, 2, 0], "SD": [0, 2, 0], "TN": [0, 2, 0],
            "TX": [0, 2, 0], "UT": [0, 2, 0], "VT": [1, 0, 1], "VA": [2, 0, 0], "WA": [2, 0, 0], "WV": [0, 2, 0], "WI": [1, 1, 0],
            "WY": [0, 2, 0]}


# states the county returns leave out: (winner index into [R, D, O], EVs or None for House seats + 2)
EXTRA = {1868: {"Florida": (0, 3)}, 1876: {"Colorado": (0, 3)}, 1960: {"Alaska": (0, None)}, 1964: {"Alaska": (1, None)}}
for _y in range(1968, 2021, 4):
    EXTRA[_y] = {"Alaska": (0, None)}
for _y in range(1964, 2021, 4):
    EXTRA.setdefault(_y, {})["District of Columbia"] = (1, 3)
# elector counts the census rule gets wrong (states admitted between censuses)
EV_SET = {(1796, "Tennessee"): 3, (1800, "Tennessee"): 3, (1908, "Oklahoma"): 7}


def seats(abbr, y):
    """House seats in force for the election held in year y."""
    v = SEATS.get(abbr)
    if not v:
        return 0
    i = 0 if y < 1790 else max(k for k, c in enumerate(CENSUS) if 1789 < c <= y - 1)
    for x in v[i:]:              # admitted after that census: take its first apportionment
        if x:
            return x
    return 0


def sub_topology(topo, obj):
    """A topology holding only one object, with only the arcs it uses."""
    o = topo["objects"][obj]
    used, remap = [], {}

    def walk(a):
        if isinstance(a, int):
            i = ~a if a < 0 else a
            if i not in remap:
                remap[i] = len(used); used.append(i)
            return ~remap[i] if a < 0 else remap[i]
        return [walk(x) for x in a]
    geoms = [dict(g, arcs=walk(g["arcs"])) if "arcs" in g else g for g in o["geometries"]]
    t = {"type": "Topology", "objects": {"s": dict(o, geometries=geoms)}, "arcs": [topo["arcs"][i] for i in used]}
    if "transform" in topo:
        t["transform"] = topo["transform"]
    return t


def argmax(v):
    return max(range(len(v)), key=lambda i: v[i])


def main():
    out = os.path.join(SITE, "data", "studio")
    os.makedirs(out, exist_ok=True)
    idx = json.load(open(os.path.join(SITE, "data", "h", "index.json")))
    years = []
    for e in idx["years"]:
        y = e["y"]
        d = json.load(open(os.path.join(SITE, "data", "h", f"{y}.json")))
        if "c" in e:
            cands = [dict(c) for c in e["c"]]
        else:
            cands = [{"k": "R", "n": e["R"], "p": "Republican", "col": "#b3201c"},
                     {"k": "D", "n": e["D"], "p": "Democratic", "col": "#174f97"},
                     {"k": "O", "n": e.get("o") or "Other", "p": "Other" if not e.get("o") else (e.get("note") or "").split("(")[-1].rstrip(")") or "Other", "col": "#5b2c86" if e.get("o") else "#a9a59c"}]
        for i, c in enumerate(cands):
            c["pv"] = e["pv"][i] if e.get("pv") and i < len(e["pv"]) else None
            c["evr"] = e["ev"][i] if i < len(e["ev"]) else 0
        rows = []
        state_names = {g["properties"]["n"] for g in d["topo"]["objects"]["s"]["geometries"] if g["properties"]["t"] == "State"}
        for g in d["topo"]["objects"]["s"]["geometries"]:
            n, t = g["properties"]["n"], g["properties"]["t"]
            kind = "D" if n == "District of Columbia" else "S" if t == "State" else "T"
            ab = ABBR.get(n, "") if kind != "T" else ""
            s = d["st"].get(n)
            if s is None and kind == "T" and n.endswith(" Territory") and n[:-10] in d["st"] and n[:-10] not in state_names:
                n, kind = n[:-10], "S"            # voted just before statehood (Indiana 1816, Missouri 1820, Michigan 1836)
                ab, s = ABBR.get(n, ""), d["st"][n]
                g["properties"]["n"] = n
            hs = seats(ab, y) if kind == "S" else 0
            ev = hs + 2 if kind == "S" else (3 if kind == "D" and y >= 1964 else 0)
            win, voted, split = -1, 0, None
            nv = NATEV.get(str(y), {}).get(n)
            if (n == "Maine" and y >= 1972) or (n == "Nebraska" and y >= 1992):
                nv = None                                # district electors are listed apart; see DISTRICT_SPLITS
            if nv and sum(nv.values()):
                evs = [nv["R"], nv["D"], nv["O"]]
                if kind == "S" and sum(evs) != hs + 2:
                    print("   ", y, n, "EV", evs, "apportioned", hs + 2)
                ev, win, voted = sum(evs), argmax(evs), 1
                split = {i: x for i, x in enumerate(evs) if x and i != win} or None
            elif isinstance(s, list):                    # 1868-2020: [R, D, O] votes
                if sum(s):
                    win, voted = argmax(s), 1
            elif isinstance(s, dict):                    # 1788-1864: votes and electoral votes by candidate
                evs = s.get("ev") or []
                if sum(evs):
                    main = evs[:-1] if y < 1804 else evs   # before 1804 "Other" holds each elector's second vote
                    ev, win, voted = sum(evs), argmax(main), 1
                    others = {i: x for i, x in enumerate(main) if x and i != win}
                    split = others or None
                elif s.get("v") and sum(s["v"]):
                    win, voted = argmax(s["v"]), 1
            if 1796 <= y < 1804 and voted:                       # two votes per elector: count electors, not votes
                ev = hs + 2
            if n in EXTRA.get(y, {}) and not nv:
                win, voted = EXTRA[y][n][0], 1
                ev = EXTRA[y][n][1] or ev
            ev = EV_SET.get((y, n), ev)
            if voted and y in DISTRICT_SPLITS and n in DISTRICT_SPLITS[y]:
                split = {"d": [[dn, 1, ci] for dn, ci in DISTRICT_SPLITS[y][n]]}
            rows.append([n, ab, kind, ev, hs, win, voted, split])
        rows.sort(key=lambda r: r[0])
        ys = {"y": y, "c": cands, "note": e.get("note", ""), "st": rows, "topo": sub_topology(d["topo"], "s")}
        json.dump(ys, open(os.path.join(out, f"{y}.json"), "w"), separators=(",", ":"))
        w = max(cands, key=lambda c: c["evr"])
        years.append({"y": y, "w": [w["n"], w["p"]]})
        print(y, len(rows), "EV", sum(r[3] for r in rows if r[6]), "real", sum(e["ev"]),
              os.path.getsize(os.path.join(out, f"{y}.json")) // 1024, "KB")

    # 2024 from the site's own results and shapes
    res = json.load(open(os.path.join(SITE, "data", "results.json")))
    topo = sub_topology(json.load(open(os.path.join(SITE, "data", "h", "2020.json")))["topo"], "s")   # same lines as 2024
    rows, pv = [], [0, 0, 0]
    for r in sorted(res["states"].values(), key=lambda r: r["n"]):
        ab = r["po"]
        kind = "D" if ab == "DC" else "S"
        win = 0 if r["evR"] >= r["evD"] else 1
        split = None
        if r["n"] in ME_NE:
            split = {"d": [["ME-2", 1, 0]]} if ab == "ME" else {"d": [["NE-2", 1, 1]]}
        rows.append([r["n"], ab, kind, r["ev"], seats(ab, 2024) if kind == "S" else 0, win, 1, split, SENATE24.get(ab)])
        pv[0] += r["R"]; pv[1] += r["D"]; pv[2] += r["T"] - r["R"] - r["D"]
    evR = sum(r["evR"] for r in res["states"].values()); evD = sum(r["evD"] for r in res["states"].values())
    cands = [{"k": "R", "n": "Donald Trump", "p": "Republican", "col": "#d03f3a", "pv": pv[0], "evr": evR, "vp": "JD Vance", "home": "Florida"},
             {"k": "D", "n": "Kamala Harris", "p": "Democratic", "col": "#2f6db5", "pv": pv[1], "evr": evD, "vp": "Tim Walz", "home": "California"},
             {"k": "O", "n": "Other", "p": "Independent", "col": "#7b4fa6", "pv": pv[2], "evr": 0}]
    json.dump({"y": 2024, "c": cands, "note": "", "st": rows, "topo": topo}, open(os.path.join(out, "2024.json"), "w"), separators=(",", ":"))
    years.append({"y": 2024, "w": ["Donald Trump", "Republican"]})
    print(2024, len(rows), "EV", sum(r[3] for r in rows), os.path.getsize(os.path.join(out, "2024.json")) // 1024, "KB")
    json.dump({"years": years}, open(os.path.join(out, "index.json"), "w"), separators=(",", ":"))


main()
