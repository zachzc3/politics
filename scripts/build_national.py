"""Build data/p/us.json: every precinct in the country, light enough for one national map.

Usage: python -I build_national.py <site dir> [--tol 0.004] [--q 0.0005]

Reads the per-state files data/p/<ST>.json, simplifies each precinct outline (tolerance in degrees,
about 400 m by default) and snaps it to a grid of q degrees. Output (JSON, so GitHub Pages serves it gzipped):
  "q": grid size, "x0"/"y0": grid origin (degrees),
  "po": state postal codes,
  "f": one entry per precinct: [state index, row index in that state's file (-1: none),
        margin in tenths of a percent ((R - D) / total * 1000, positive = Republican; null = no votes),
        rings...]; each ring is a flat list [x, y, dx, dy, dx, dy, ...] in grid units (first point absolute);
        outer rings run counter-clockwise, holes clockwise (in longitude/latitude).
The page draws it on a canvas and loads the state's own file for names and vote counts on hover.
"""
import argparse, glob, json, os

ap = argparse.ArgumentParser()
ap.add_argument("site")
ap.add_argument("--tol", type=float, default=0.004)
ap.add_argument("--q", type=float, default=0.0005)
A = ap.parse_args()
from shapely.geometry import LineString

PD = os.path.join(A.site, "data", "p")
X0, Y0, q = -180.0, 15.0, A.q


def decode(topo):
    t = topo.get("transform")
    out = []
    for arc in topo["arcs"]:
        if t:
            x = y = 0
            pts = []
            for dx, dy in arc:
                x += dx; y += dy
                pts.append((x * t["scale"][0] + t["translate"][0], y * t["scale"][1] + t["translate"][1]))
        else:
            pts = [tuple(p) for p in arc]
        out.append(pts)
    return out


def ring_pts(arcs, ids):
    pts = []
    for a in ids:
        s = arcs[a] if a >= 0 else arcs[~a][::-1]
        pts.extend(s if not pts else s[1:])
    return pts


def area(r):
    return sum(r[i][0] * r[i + 1][1] - r[i + 1][0] * r[i][1] for i in range(len(r) - 1)) / 2


def snap(pts):
    o = []
    for x, y in pts:
        k = (round((x - X0) / q), round((y - Y0) / q))
        if not o or o[-1] != k:
            o.append(k)
    return o


def encode(pts, outer):
    if len(pts) < 4:
        return None
    s = snap(LineString(pts).simplify(A.tol, preserve_topology=False).coords)
    if len(s) < 4 or area(s) == 0:  # collapsed: keep a few original points
        step = max(1, len(pts) // 6)
        s = snap(pts[::step] + [pts[0]])
    if len(s) < 4 or area(s) == 0:
        return None
    if s[0] != s[-1]:
        s.append(s[0])
    if (area(s) > 0) != outer:
        s.reverse()
    flat = [s[0][0], s[0][1]]
    for i in range(1, len(s) - 1):  # closing point implied
        flat += [s[i][0] - s[i - 1][0], s[i][1] - s[i - 1][1]]
    return flat


POS, F = [], []
npts = 0
for fn in sorted(glob.glob(os.path.join(PD, "*.json"))):
    po = os.path.basename(fn)[:-5]
    if len(po) != 2:
        continue
    d = json.load(open(fn))
    if "topo" not in d:
        continue
    si = len(POS); POS.append(po)
    rows, groups = d["rows"], d.get("groups") or []
    arcs = decode(d["topo"])
    obj = next(iter(d["topo"]["objects"].values()))
    for g in obj["geometries"]:
        if g.get("type") == "Polygon":
            polys = [g["arcs"]]
        elif g.get("type") == "MultiPolygon":
            polys = g["arcs"]
        else:
            continue
        p = g.get("properties", {})
        r = p.get("r", -1)
        if r >= 0:
            x = rows[r]; R, D, T = x[2], x[3], x[2] + x[3] + x[4]
        elif p.get("g", -1) >= 0:
            x = groups[p["g"]]; R, D, T = x[1], x[2], x[1] + x[2] + x[3]
        else:
            T = 0
        m = round((R - D) / T * 1000) if T else None
        rings = []
        for poly in polys:
            for i, ids in enumerate(poly):
                e = encode(ring_pts(arcs, ids), i == 0)
                if e:
                    rings.append(e); npts += len(e) // 2
        if rings:
            F.append([si, r, m] + rings)
    print(po, end=" ", flush=True)

out = {"q": q, "x0": X0, "y0": Y0, "po": POS, "f": F}
fn = os.path.join(PD, "us.json")
json.dump(out, open(fn, "w"), separators=(",", ":"))
print("\nshapes", len(F), "points", npts, os.path.getsize(fn) // 1024, "KB")
