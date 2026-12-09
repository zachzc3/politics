"""Per-state House district histories for congress.html: every district number's results in every election,
and its shape on every map it was drawn on, simplified and stored once per distinct shape.

Usage: python -I scripts/build_dhist.py <site>
Reads <site>/data/cong/house<year>.json (results, and which Congress map each election used) and
<site>/data/cong/cd<n>.json (district maps, TopoJSON in longitude/latitude).
Writes <site>/data/cong/dh/<ST>.json:
  {"ym": {year: map}, "s": [shape, ...], "m": {map: {district: shape index}},
   "r": {district: {year: [[winner indexes], [[name, party, percent or null], ...], seats]}}}
A shape is a list of rings of [lon, lat], simplified (Douglas-Peucker) to about 1/150 of its own size, so small city
districts keep their detail.
"""
import glob
import json
import math
import os
import re
import sys

SITE = sys.argv[1]
CONG = os.path.join(SITE, "data", "cong")
OUT = os.path.join(CONG, "dh")
os.makedirs(OUT, exist_ok=True)


def decode(topo):
    tr = topo.get("transform")
    arcs = []
    for a in topo["arcs"]:
        x = y = 0
        pts = []
        for p in a:
            if tr:
                x += p[0]; y += p[1]
                pts.append((x * tr["scale"][0] + tr["translate"][0], y * tr["scale"][1] + tr["translate"][1]))
            else:
                pts.append((p[0], p[1]))
        arcs.append(pts)

    def ring(ids):
        out = []
        for i in ids:
            a = arcs[i] if i >= 0 else arcs[~i][::-1]
            out.extend(a if not out else a[1:])
        return out

    res = {}
    for g in topo["objects"]["d"]["geometries"]:
        k = g.get("properties", {}).get("k")
        if not k or g["type"] not in ("Polygon", "MultiPolygon"):
            continue
        polys = [g["arcs"]] if g["type"] == "Polygon" else g["arcs"]
        rings = [ring(r) for p in polys for r in p]
        res.setdefault(k, []).extend(rings)
    return res


def area(r):
    return abs(sum(r[i][0] * r[i - 1][1] - r[i - 1][0] * r[i][1] for i in range(len(r)))) / 2


def dp(pts, tol):
    if len(pts) < 4:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = pts[a], pts[b]
        dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy)
        best, bi = -1, -1
        for i in range(a + 1, b):
            x, y = pts[i]
            d = abs(dy * (x - x1) - dx * (y - y1)) / L if L else math.hypot(x - x1, y - y1)
            if d > best:
                best, bi = d, i
        if best > tol:
            keep[bi] = True
            stack += [(a, bi), (bi, b)]
    return [p for p, k in zip(pts, keep) if k]


def simplify(rings):
    xs = [p[0] for r in rings for p in r]
    ys = [p[1] for r in rings for p in r]
    diag = math.hypot(max(xs) - min(xs), max(ys) - min(ys)) or 0.01
    tol = max(diag / 150, 0.0003)
    nd = 4 if diag < 1 else 3
    big = max(area(r) for r in rings)
    out = []
    for r in sorted(rings, key=area, reverse=True):
        if area(r) < big * 0.004 and out:
            continue
        s = dp(r, tol)
        if len(s) >= 4:
            out.append([[round(x, nd), round(y, nd)] for x, y in s])
    return out


def entry(v):
    w = v.get("w", 0)
    n = v.get("n", 1)
    wins = list(range(min(n, len(v["c"])))) if n > 1 else [v.get("win", 0)]
    tot = sum(c[2] for c in v["c"]) + v.get("o", 0)
    cands = []
    for c in v["c"][:5]:
        p = None if w == 2 else round(c[2], 1) if w == 1 else round(100 * c[2] / tot, 1) if tot else None
        cands.append([c[0], c[1], p])
    return [wins, cands, n]


years = {}
for f in glob.glob(os.path.join(CONG, "house*.json")):
    years[int(re.search(r"house(\d+)", f).group(1))] = json.load(open(f, encoding="utf8"))
ym = {str(y): years[y]["cd"] for y in sorted(years)}
maps = sorted(set(ym.values()), key=lambda m: int(m[2:]))

per = {}   # state -> {"s": [], "idx": {}, "m": {}, "r": {}}
for y in sorted(years):
    for k, v in years[y]["d"].items():
        st = k.split("-")[0]
        P = per.setdefault(st, {"s": [], "idx": {}, "m": {}, "r": {}})
        P["r"].setdefault(k, {})[str(y)] = entry(v)
for m in maps:
    shapes = decode(json.load(open(os.path.join(CONG, m + ".json"), encoding="utf8")))
    for k, rings in shapes.items():
        st = k.split("-")[0]
        P = per.setdefault(st, {"s": [], "idx": {}, "m": {}, "r": {}})
        s = simplify(rings)
        if not s:
            continue
        key = json.dumps(s)
        if key not in P["idx"]:
            P["idx"][key] = len(P["s"])
            P["s"].append(s)
        P["m"].setdefault(m, {})[k] = P["idx"][key]
tot = 0
for st, P in per.items():
    p = os.path.join(OUT, st + ".json")
    json.dump({"ym": ym, "s": P["s"], "m": P["m"], "r": P["r"]}, open(p, "w", encoding="utf8"), separators=(",", ":"), ensure_ascii=False)
    tot += os.path.getsize(p)
    print(st, len(P["s"]), "shapes", len(P["r"]), "districts", os.path.getsize(p) // 1024, "KB")
print("total", tot // 1024, "KB")
