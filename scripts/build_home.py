"""The front page's data: the 2026 midterms at a glance, and each county's 2024 and 2026 votes for its lookup box.
Usage: python -I build_home.py <site folder> <states-albers-10m.json>
<states-albers-10m.json>: https://cdn.jsdelivr.net/npm/us-atlas@3/states-albers-10m.json (Census shapes, already projected).
Reads <site>/data/results.json and, in data/cong/, senate.json, gov.json, sen2026.json, gov2026.json, house2024.json and
house2026.json. Run it after any of the 2026 scripts.
Writes <site>/data/home.json {"seats": {office: {"now": seats by party, "was": before the election}}, "sen"/"gov": races by
state, "facts": numbers quoted on the page, "shape": {state: SVG path}} and <site>/data/home_cty.json {"r": candidates by
office and state, "c": {county: [name, state, 2024 R-D margin, Senate, governor]}}, where a 2026 result is
[leader's index in the candidates, lead over the runner-up] and margins are in points.
"""
import json, os, sys

SITE, SHAPES = sys.argv[1:3]
def load(*p):
    with open(os.path.join(SITE, "data", *p), encoding="utf8") as f:
        return json.load(f)
def save(name, o):
    with open(os.path.join(SITE, "data", name), "w", encoding="utf8") as f:
        json.dump(o, f, separators=(",", ":"), ensure_ascii=False)

RES = load("results.json")
ST = {v["po"]: v for v in RES["states"].values()}
margin = lambda r: (r["R"] - r["D"]) / r["T"] * 100
HIST = {"sen": load("cong", "senate.json")["hist"], "gov": load("cong", "gov.json")["hist"]}
CTY = {"sen": load("cong", "sen2026.json")["races"], "gov": load("cong", "gov2026.json")["races"]}
# governor count known to be incomplete until Tennessee certifies (see overtonWarn in congress.html)
SKIP = {("gov", "47133")}

def held(office, race):   # the party that won this seat the last time it was regularly up
    if office == "sen":
        years = [2022] if race["sp"] else [2020]       # the 2026 specials (Florida, Ohio) fill seats won in 2022
    else:
        years = [2024, 2022]                           # New Hampshire and Vermont elect governors every two years
    for y in years:
        rs = [r for r in HIST[office].get(str(y), []) if r["s"] == race["s"] and not r["sp"]]
        if rs:
            return max(rs, key=lambda r: r["ro"])["c"][0][1]   # after a runoff, if there was one
    raise SystemExit(f"no earlier {office} race for {race['s']}")

out = {"seats": {}, "facts": {}}
for office in ("sen", "gov"):
    out[office] = {}
    for r in HIST[office]["2026"]:
        a, b = sorted(r["c"], key=lambda c: -c[2])[:2]
        assert a == r["c"][0], r["s"]
        out[office][r["s"]] = {"w": a[:2], "l": b[:2], "m": round((a[2] - b[2]) / r["t"] * 100, 6), "v": a[2] - b[2],
                               "f": int(held(office, r) != a[1]), "sp": r["sp"]}
flips = {o: [s for s, r in out[o].items() if r["f"]] for o in ("sen", "gov")}

# seats after the election, from the site's Congress and governor counts; seats before = after, minus the flips
P = load("power.json")
def two(p): return {"D": dict(p).get("Democratic", 0), "R": dict(p).get("Republican", 0)}
c120 = next(c for c in P["congress"] if c["n"] == "120th")
sen = {**two(c120["s"]["p"]), "I": c120["s"]["o"]}
g27 = next(g for g in P["gov"] if g["y"] == 2027)
gov = {"D": g27["Democrats"], "R": g27["Republicans"], "I": g27.get("Independent", 0)}
def before(now, office):
    was = dict(now)
    for s in flips[office]:
        r = out[office][s]; was[r["w"][1]] -= 1; was[held(office, next(q for q in HIST[office]["2026"] if q["s"] == s))] += 1
    return was
def house(y):
    n = {"D": 0, "R": 0, "I": 0}
    for k, v in load("cong", f"house{y}.json")["d"].items():
        if k == "DC-0": continue   # the non-voting delegate
        n[v["c"][0][1] if v["c"][0][1] in "DR" else "I"] += 1
    assert sum(n.values()) == 435, (y, n)
    return n
out["seats"] = {"house": {"now": house(2026), "was": house(2024)}, "sen": {"now": sen, "was": before(sen, "sen")},
                "gov": {"now": gov, "was": before(gov, "gov")}}
assert out["seats"]["house"]["now"]["D"] == two(c120["h"]["p"])["D"]
assert sum(sen.values()) == 100 and sum(gov.values()) == 50

cands, C = {"sen": {}, "gov": {}}, {}
for f, r in RES["counties"].items():
    if r["T"]:
        C[f] = [r["n"], RES["states"][f[:2]]["po"], round(margin(r), 1), None, None]
shift = weight = trump = trump_d = 0
states = set()
for i, office in ((3, "sen"), (4, "gov")):
    for r in CTY[office]:
        cands[office][r["s"]] = [c[:2] for c in r["c"]]
        parties = [c[1] for c in r["c"]]
        two_way = "R" in parties[:2] and "D" in parties[:2]
        for f, v in r["cty"].items():
            if f not in C or (office, f) in SKIP or not sum(v):
                continue
            n = len(r["c"]); order = sorted(range(n), key=lambda k: -v[k]); T = sum(v)
            C[f][i] = [order[0], round((v[order[0]] - v[order[1]]) / T * 100, 1)]
            if office == "sen" and two_way:
                R, D, t = v[parties.index("R")], v[parties.index("D")], RES["counties"][f]["T"]
                m24 = margin(RES["counties"][f]); states.add(r["s"])
                shift += ((R - D) / T * 100 - m24) * t; weight += t
                trump += m24 > 0; trump_d += m24 > 0 and D > R
won = [s for s, r in out["sen"].items() if r["w"][1] == "D"]
split = [s for s in out["sen"] if s in out["gov"] and out["sen"][s]["w"][1] != out["gov"][s]["w"][1]]
out["facts"] = {"senD": len(won), "senDTrump": sorted(s for s in won if margin(ST[s]) > 0), "shift": round(shift / weight, 1),
                "shiftStates": len(states), "trumpCounties": trump, "trumpCountiesD": trump_d, "split": sorted(split),
                "both": sum(s in out["gov"] for s in out["sen"])}

# state shapes: decode the TopoJSON arcs into SVG paths
with open(SHAPES, encoding="utf8") as f:
    T = json.load(f)
(kx, ky), (tx, ty) = T["transform"]["scale"], T["transform"]["translate"]
arcs = []
for a in T["arcs"]:
    x = y = 0; pts = []
    for dx, dy in a:
        x += dx; y += dy; pts.append((round(x * kx + tx, 1), round(y * ky + ty, 1)))
    arcs.append(pts)
num = lambda v: f"{v:g}"
def ring(ids):
    pts = []
    for i in ids:
        p = arcs[i] if i >= 0 else arcs[~i][::-1]
        pts += p[1:] if pts else p
    keep = [p for k, p in enumerate(pts) if not k or p != pts[k - 1]]
    return "M" + "L".join(f"{num(x)},{num(y)}" for x, y in keep) + "Z" if len(keep) > 3 else ""
out["shape"] = {}
for g in T["objects"]["states"]["geometries"]:
    s = RES["states"].get(g["id"])
    if s:
        polys = g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]]
        out["shape"][s["po"]] = "".join(ring(r) for p in polys for r in p)
out["name"] = {k: v["n"] for k, v in ST.items()}
save("home.json", out); save("home_cty.json", {"r": cands, "c": C})
print({k: v for k, v in out.items() if k in ("seats", "facts")}, "flips", flips, len(C), "counties")
