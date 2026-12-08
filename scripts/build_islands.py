"""Shapes for places that could become states but have no county map here: the U.S. territories, Cuba and Baja California.

Usage: python -I scripts/build_islands.py <ne_10m_admin_0_countries.geojson> <ne_10m_admin_1_states_provinces.geojson> <site>
Natural Earth 1:10m (public domain). Writes <site>/data/studio/islands.json: {id: geometry}, simplified.
"""
import json, os, sys

a0, a1, site = sys.argv[1:4]
WANT0 = {"PR": "PRI", "VI": "VIR", "GU": "GUM", "AS": "ASM", "MP": "MNP", "CU": "CUB"}


def dp(pts, tol):   # Douglas-Peucker
    if len(pts) < 4: return pts
    keep = [False] * len(pts); keep[0] = keep[-1] = True; st = [(0, len(pts) - 1)]
    while st:
        i, j = st.pop(); (x1, y1), (x2, y2) = pts[i], pts[j]; dx, dy = x2 - x1, y2 - y1; L = (dx * dx + dy * dy) or 1e-12
        best, bi = 0, -1
        for k in range(i + 1, j):
            x, y = pts[k]; t = max(0, min(1, ((x - x1) * dx + (y - y1) * dy) / L)); ex, ey = x1 + t * dx - x, y1 + t * dy - y; d = ex * ex + ey * ey
            if d > best: best, bi = d, k
        if bi >= 0 and best > tol * tol: keep[bi] = True; st += [(i, bi), (bi, j)]
    return [p for p, k in zip(pts, keep) if k]


def simp(g, tol):
    def ring(r):
        r = dp(r, tol); r = [[round(x, 3), round(y, 3)] for x, y in r]
        return r if len(r) >= 4 else None
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    out = []
    for p in polys:
        rs = [ring(r) for r in p]
        if rs[0]: out.append([r for r in rs if r])
    return {"type": "MultiPolygon", "coordinates": out}


out = {}
for f in json.load(open(a0, encoding="utf-8"))["features"]:
    p = f["properties"]
    for k, iso in WANT0.items():
        if p.get("ADM0_A3") == iso or p.get("ISO_A3") == iso:
            out[k] = simp(f["geometry"], 0.02 if k == "CU" else 0.004)
for f in json.load(open(a1, encoding="utf-8"))["features"]:
    p = f["properties"]
    if p.get("adm0_a3") == "MEX" and p.get("name") == "Baja California":
        out["BC"] = simp(f["geometry"], 0.02)
for k, g in out.items():
    print(k, len(g["coordinates"]), sum(len(r) for p in g["coordinates"] for r in p))
json.dump(out, open(os.path.join(site, "data", "studio", "islands.json"), "w"), separators=(",", ":"))
