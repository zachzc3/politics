"""Records for the Winners & Losers page (records.html): data/records.json.

Usage: python -I scripts/build_records.py <site dir>

Everything comes from the site's own data: data/studio/<year>.json (candidates with national popular and electoral
votes, each state's winner), data/h/<year>.json (each state's votes, 1788-2020), data/results.json (2024 states) and
data/presidents.json (birth states). Third-party candidates the studio files only carry as a surname under "Other"
(Roosevelt 1912, Perot 1992, ...) get their full name; their popular vote there includes every other minor candidate,
so it is left out of the popular-vote records and kept for electoral votes only.
"""
import glob, json, os, sys

SITE = sys.argv[1]
J = lambda *p: json.load(open(os.path.join(SITE, *p), encoding="utf8"))
ALIAS = {"Barack H. Obama": "Barack Obama", "Franklin Delano Roosevelt": "Franklin D. Roosevelt", "George H.W. Bush": "George H. W. Bush",
         "Richard M. Nixon": "Richard Nixon", "Hillary Rodham Clinton": "Hillary Clinton", "George S. McGovern": "George McGovern",
         "John F. Kerry": "John Kerry", "Hubert H. Humphrey": "Hubert Humphrey", "Adlai Stevenson II": "Adlai Stevenson II"}
SURNAME = {(1912, "Roosevelt"): "Theodore Roosevelt", (1992, "Perot"): "Ross Perot", (1996, "Perot"): "Ross Perot",
           (1948, "Wallace"): "Henry A. Wallace", (1968, "Wallace"): "George Wallace", (1948, "Thurmond"): "Strom Thurmond",
           (1980, "Anderson"): "John B. Anderson", (1924, "La Follette"): "Robert M. La Follette", (1892, "Weaver"): "James B. Weaver"}
TICKETS = {"Anti-Federalist electors", "Federalist electors", "Other"}
WINNER = {1824: "John Quincy Adams"}   # chosen by the House; every other year the electoral-vote leader won

P = J("data", "presidents.json")["p"]
pres_names = {p["n"] for p in P}
born = {}
for p in P:
    st = p["b"][1].split(", ")[-1]
    born.setdefault({"Carolinas": "South Carolina"}.get(st, st), []).append(p["n"])   # Jackson: Waxhaws, claimed by both Carolinas
res24 = J("data", "results.json")["states"]

cands, states = [], {}
for f in sorted(glob.glob(os.path.join(SITE, "data", "studio", "[0-9]*.json"))):
    S = json.load(open(f, encoding="utf8")); y = S["y"]
    H = J("data", "h", f"{y}.json") if y < 2024 else None
    C = S["c"]
    tpv = sum(c["pv"] for c in C); tev = sum(c["evr"] for c in C)
    lead = max(C, key=lambda c: c["evr"])
    win = WINNER.get(y) or ALIAS.get(lead["n"], lead["n"])
    named = []
    for c in C:
        n = ALIAS.get(c["n"], c["n"]); n = SURNAME.get((y, n), n)
        named.append(n)
        if n in TICKETS: continue
        partial = c["k"] == "O" or c["n"] != n and (y, c["n"]) in SURNAME
        cands.append({"y": y, "n": n, "p": c["p"], "pv": None if partial or tpv == 0 else c["pv"], "sh": None if partial or tpv == 0 else round(c["pv"] / tpv, 5),
                      "ev": c["evr"], "evs": round(c["evr"] / tev, 5), "won": n == win, "tev": tev})
    # popular-vote winner (among named candidates with a full count)
    yc = [c for c in cands if c["y"] == y and c["pv"]]
    if yc and tpv:
        top = max(yc, key=lambda c: c["pv"])
        for c in yc: c["pw"] = c is top
    # states
    hst = H["st"] if H else None
    for r in S["st"]:
        name, ab, kind, ev, _, wi = r[:6]
        if kind not in ("S", "D") or wi is None or wi < 0: continue
        d = states.setdefault(name, {"n": name, "ab": ab, "e": [], "votes": {}, "best": None})
        wname = named[wi]
        d["e"].append([y, wname, wname == win])
        # votes cast in the state, and the biggest single candidate total there
        v = None
        if y == 2024:
            x = next((s for s in res24.values() if s["n"] == name), None)
            if x: v = x["T"]; cand = [(x["R"], "Donald Trump"), (x["D"], "Kamala Harris")]
        elif hst and name in hst:
            x = hst[name]
            if isinstance(x, dict):
                vv = x.get("v") or []; v = sum(vv) if vv and not x.get("leg") else None
                cand = [(vv[i], named[i]) for i in range(min(len(vv), len(named)))]
            else:
                v = sum(x); kk = [c["k"] for c in C]
                cand = [(x[0], named[kk.index("R")]) if "R" in kk else (0, ""), (x[1], named[kk.index("D")]) if "D" in kk else (0, "")]
        if v:
            d["votes"][y] = v
            for cv, cn in cand:
                if cn and cn not in TICKETS and (d["best"] is None or cv > d["best"][0]): d["best"] = [cv, cn, y]

out_states = []
for name, d in states.items():
    e = sorted(d["e"]); w = [x[2] for x in e]
    cur = 0
    for ok in reversed(w):
        if not ok: break
        cur += 1
    run = best = 0
    for ok in w:
        run = run + 1 if ok else 0; best = max(best, run)
    vs = d["votes"]
    out_states.append({"n": name, "ab": d["ab"], "el": len(e), "won": sum(w), "streak": cur, "lstreak": best,
                       "miss": [x[0] for x in e if not x[2]][-6:], "tv": sum(vs.values()), "maxv": max(vs.values()) if vs else 0,
                       "maxy": max(vs, key=vs.get) if vs else None, "v24": vs.get(2024), "best": d["best"], "born": born.get(name, [])})
careers = {}
for c in cands:
    k = careers.setdefault(c["n"], {"n": c["n"], "runs": 0, "wins": 0, "pv": 0, "ev": 0, "yrs": [], "pres": c["n"] in pres_names})
    k["runs"] += 1; k["wins"] += c["won"]; k["pv"] += c["pv"] or 0; k["ev"] += c["ev"]; k["yrs"].append(c["y"])
json.dump({"c": cands, "careers": sorted(careers.values(), key=lambda k: -k["pv"]), "states": sorted(out_states, key=lambda s: s["n"])},
          open(os.path.join(SITE, "data", "records.json"), "w", encoding="utf8"), separators=(",", ":"), ensure_ascii=False)
print(len(cands), "candidacies", len(careers), "people", len(out_states), "states")
for k in ("pv", "sh", "ev", "evs"):
    print(k, [(c["y"], c["n"], c[k]) for c in sorted((c for c in cands if c[k] is not None), key=lambda c: -c[k])[:4]])
print("lost with most EV", [(c["y"], c["n"], c["ev"]) for c in sorted((c for c in cands if not c["won"]), key=lambda c: -c["ev"])[:4]])
print("bellwethers", [(s["n"], s["won"], s["el"]) for s in sorted(out_states, key=lambda s: -s["won"] / s["el"])[:6]])
print("most votes, no president born", [(s["n"], s["tv"]) for s in sorted(out_states, key=lambda s: -s["tv"]) if not s["born"]][:5])
