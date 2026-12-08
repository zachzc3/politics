"""Tipping-point state and the fewest voters who could have flipped each election: data/h/tipping.json.

Usage: python -I scripts/build_tipping.py <site dir>     (after build_history, build_early and build_studio)

For each year, W is the electoral-vote winner and R the runner-up.
- Tipping point: W's states ranked by W's margin over R (share of the state's vote), safest first; the state whose
  electoral votes take W past a majority. States whose electors the legislature chose count as safest.
- Swing: the fewest voters who, by switching from a state's leader to R, give R a majority of electoral votes,
  using only states that chose electors by popular vote and gave them all to one candidate (Maine and Nebraska:
  their two statewide electors; district electors stay as cast). Found exactly by a knapsack over electoral votes.
  In a state led by L, x switchers win it for R when R + x beats L - x and every other candidate.
Votes: 1868-2020 county returns (Algara & Amlani; third parties are one "other"), 1788-1864 statewide returns,
2024 official results. Skipped before 1804 (electors cast two votes) and in 1824 (no majority; the House chose).
"""
import json, os, sys

SITE = sys.argv[1]
out = {}


def votes_needed(v, li, ri):
    """Switchers from leader li to ri so that ri leads outright."""
    others = max([x for i, x in enumerate(v) if i not in (li, ri)] or [0])
    return max((v[li] - v[ri]) // 2 + 1, others - v[ri] + 1)


def solve(y, names, states):
    """states: [name, ev, fixed {cand: ev}, votes or None, leader index or None (for the flippable part)]"""
    tot_ev = [0] * len(names)
    for n, ev, fixed, v, lead in states:
        for i, x in fixed.items():
            tot_ev[i] += x
        if lead is not None:
            tot_ev[lead] += ev
    total = sum(tot_ev)
    need = total // 2 + 1
    w = max(range(len(names)), key=lambda i: tot_ev[i])
    r = max((i for i in range(len(names)) if i != w), key=lambda i: tot_ev[i])
    if tot_ev[w] < need:
        return {"w": w, "r": r, "none": True}
    res = {"w": w, "r": r, "ev": tot_ev, "need": need}
    # tipping point
    def wmargin(s):
        v = s[3]
        return 9 if not v or not sum(v) else (v[w] - v[r]) / sum(v)
    acc = sum(x for s in states for i, x in s[2].items() if i == w)
    for s in sorted([s for s in states if s[4] == w], key=wmargin, reverse=True):
        acc += s[1]
        if acc >= need:
            res["tp"] = {"s": s[0], "m": None if wmargin(s) == 9 else round(wmargin(s), 5), "ev": s[1]}
            break
    # swing: R needs `gap` more electoral votes
    gap = need - tot_ev[r]
    items = []
    for n, ev, fixed, v, lead in states:
        if lead is None or lead == r or not ev or not v or not sum(v):
            continue
        items.append((votes_needed(v, lead, r), ev, n))
    INF = float("inf")
    best = [0] + [INF] * gap               # best[g] = fewest switchers for at least g more electoral votes
    pick = [[] for _ in range(gap + 1)]
    for cost, ev, n in items:
        for g in range(gap, 0, -1):
            prev = max(0, g - ev)
            if best[prev] + cost < best[g]:
                best[g], pick[g] = best[prev] + cost, pick[prev] + [(n, cost, ev)]
    if best[gap] < INF and names[r] != "Other":
        res["sw"] = {"n": best[gap], "st": [[n, c] for n, c, e in sorted(pick[gap], key=lambda t: -t[1])],
                     "ev": sum(e for _, _, e in pick[gap])}
        res["tv"] = sum(sum(s[3]) for s in states if s[3])
    return res


idx = json.load(open(os.path.join(SITE, "data", "h", "index.json")))
for e in idx["years"]:
    y = e["y"]
    if y < 1804 or y == 1824:
        continue
    h = json.load(open(os.path.join(SITE, "data", "h", f"{y}.json")))["st"]
    s = json.load(open(os.path.join(SITE, "data", "studio", f"{y}.json")))
    names = [c["n"] for c in s["c"]]
    states = []
    for n, ab, kind, ev, hs, win, voted, split, *_ in s["st"]:
        if not voted or kind == "T":
            continue
        hv = h.get(n)
        v = hv if isinstance(hv, list) else (hv or {}).get("v")
        if v and not sum(v):
            v = None
        fixed = {}
        if split and "d" in split:                     # Maine / Nebraska: district electors as cast
            for _, x, ci in split["d"]:
                fixed[ci] = fixed.get(ci, 0) + x
            ev -= sum(x for _, x, _ in split["d"])
        elif split:                                    # electors divided: keep the whole state as cast
            fixed = {int(i): x for i, x in split.items()}
            fixed[win] = fixed.get(win, 0) + ev - sum(fixed.values())
            states.append([n, 0, fixed, v, None])
            continue
        if not v:                                      # legislature or no returns: as cast, not flippable
            states.append([n, ev, fixed, None, win])
            continue
        lead = max(range(len(v)), key=lambda i: v[i])
        if win >= 0 and lead != win:      # the returns don't show the elector winner ahead (Wallace on Alabama's
            v = None                      # Democratic line in 1968, fusion tickets): keep the state as cast
        states.append([n, ev, fixed, v, win if win >= 0 else lead])
    r = solve(y, names, states)
    out[y] = r
    print(y, names[r["w"]], "over", names[r["r"]], r.get("tp"), r.get("sw", {}).get("n"), r.get("sw", {}).get("st"), r.get("none", ""))

# 2024 from the official results
res = json.load(open(os.path.join(SITE, "data", "results.json")))
states = []
for st in res["states"].values():
    v = [st["R"], st["D"], st["T"] - st["R"] - st["D"]]
    lead = 0 if st["R"] > st["D"] else 1
    fixed = {}
    ev = st["ev"]
    if st["po"] in ("ME", "NE"):
        fixed = {0: st["evR"] - (2 if lead == 0 else 0), 1: st["evD"] - (2 if lead == 1 else 0)}
        ev = 2
    states.append([st["n"], ev, fixed, v, lead])
r = solve(2024, ["Donald Trump", "Kamala Harris", "Other"], states)
out[2024] = r
print(2024, r.get("tp"), r.get("sw"))
json.dump(out, open(os.path.join(SITE, "data", "h", "tipping.json"), "w"), separators=(",", ":"))
