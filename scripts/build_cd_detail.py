"""Detailed House district maps for 2012-2024 (113th-119th Congresses), so city districts hold up when zoomed in.

Usage: python -I scripts/build_cd_detail.py <dl_cd500> <site> [cd119 ...]
<dl_cd500> holds the Census Bureau 1:500,000 cartographic boundary files (public domain):
  cb_2013_us_cd113_500k.zip  cb_2015_us_cd114_500k.zip  cb_2017_us_cd115_500k.zip  cb_2018_us_cd116_500k.zip
  cb_2022_us_cd118_500k.zip  cb_2024_us_cd119_500k.zip
  (www2.census.gov/geo/tiger/GENZ<year>/shp/), and nc117.geojson: North Carolina's 2020 court-ordered map
  (Lewis et al., github.com/JeffreyBLewis/congressional-district-boundaries, "North Carolina_117_to_117.geojson").
Writes <site>/data/cong/cd113.json .. cd119.json (TopoJSON, object "d", properties {"k": "NY-12"}), replacing the
coarser 1:20,000,000 versions.

Shared borders are built once (TopoJSON arcs), then each border is simplified by how small the smallest district on
either side of it is: Manhattan's lines keep detail to a few meters, Montana's are coarse. Coordinates are quantized
finely enough (about 10 m) that small districts don't turn into polygons of a few points.
"""
import glob
import json
import math
import os
import sys
import tempfile
import zipfile

import shapefile
import topojson as tp
from shapely.geometry import shape

RAW, SITE = sys.argv[1], sys.argv[2]
ONLY = set(sys.argv[3:])
OUT = os.path.join(SITE, "data", "cong")
FIPS = {"01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT", "10": "DE", "11": "DC", "12": "FL",
        "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN", "19": "IA", "20": "KS", "21": "KY", "22": "LA", "23": "ME",
        "24": "MD", "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT", "31": "NE", "32": "NV", "33": "NH",
        "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND", "39": "OH", "40": "OK", "41": "OR", "42": "PA", "44": "RI",
        "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT", "50": "VT", "51": "VA", "53": "WA", "54": "WV", "55": "WI",
        "56": "WY"}
MAPS = [("cd113", "cb_2013_us_cd113_500k.zip", "CD113FP", None), ("cd114", "cb_2015_us_cd114_500k.zip", "CD114FP", None),
        ("cd115", "cb_2017_us_cd115_500k.zip", "CD115FP", None), ("cd116", "cb_2018_us_cd116_500k.zip", "CD116FP", None),
        ("cd117", "cb_2018_us_cd116_500k.zip", "CD116FP", ("NC", "nc117.geojson")),
        ("cd118", "cb_2022_us_cd118_500k.zip", "CD118FP", None), ("cd119", "cb_2024_us_cd119_500k.zip", "CD119FP", None)]
Q = 4_000_000   # quantization steps across the bounding box


def features(zipname, field, replace):
    tmp = tempfile.mkdtemp()
    zipfile.ZipFile(os.path.join(RAW, zipname)).extractall(tmp)
    sf = shapefile.Reader(glob.glob(os.path.join(tmp, "*.shp"))[0])
    flds = [f[0] for f in sf.fields[1:]]
    out = []
    for sr in sf.iterShapeRecords():
        rec = dict(zip(flds, sr.record))
        st = FIPS.get(rec["STATEFP"])
        n = str(rec[field]).strip()
        if st is None or n == "ZZ" or (replace and st == replace[0]):
            continue
        out.append(("%s-%d" % (st, 0 if n in ("00", "98", "99") else int(n)), sr.shape.__geo_interface__))
    if replace:
        for f in json.load(open(os.path.join(RAW, replace[1]), encoding="utf8"))["features"]:
            out.append(("%s-%d" % (replace[0], int(float(f["properties"]["district"]))), f["geometry"]))
    return out


def dp(pts, tol):
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = pts[a], pts[b]
        dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy)
        best, bi = -1.0, -1
        for i in range(a + 1, b):
            x, y = pts[i]
            d = abs(dy * (x - x1) - dx * (y - y1)) / L if L else math.hypot(x - x1, y - y1)
            if d > best:
                best, bi = d, i
        if best > tol:
            keep[bi] = True
            stack += [(a, bi), (bi, b)]
    out = [p for p, k in zip(pts, keep) if k]
    if pts[0] == pts[-1] and len(out) < 4:   # a ring made of one arc: keep it a ring
        step = max(1, (len(pts) - 1) // 3)
        out = pts[::step][:3] + [pts[-1]]
    return out


def arc_ids(arcs):
    for a in arcs:
        if isinstance(a, list):
            yield from arc_ids(a)
        else:
            yield a if a >= 0 else ~a


def build(name, zipname, field, replace):
    feats = features(zipname, field, replace)
    area = {}
    for k, g in feats:
        s = shape(g)
        lat = s.centroid.y
        area[k] = area.get(k, 0) + s.area * math.cos(math.radians(lat))
    fc = {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"k": k}, "geometry": g} for k, g in feats]}
    topo = tp.Topology(fc, object_name="d", prequantize=False, toposimplify=False).to_dict()
    arcs = topo["arcs"]
    geoms = topo["objects"]["d"]["geometries"]
    tol = [0.006] * len(arcs)
    for g in geoms:
        if "arcs" not in g:
            continue
        t = min(0.006, max(0.00012, math.sqrt(area[g["properties"]["k"]]) * 0.0035))
        for i in arc_ids(g["arcs"]):
            tol[i] = min(tol[i], t)
    arcs = [dp([tuple(p) for p in a], tol[i]) for i, a in enumerate(arcs)]
    xs = [p[0] for a in arcs for p in a]
    ys = [p[1] for a in arcs for p in a]
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    sx, sy = (x1 - x0) / (Q - 1), (y1 - y0) / (Q - 1)
    enc = []
    for a in arcs:
        px = py = 0
        e = []
        for x, y in a:
            qx, qy = round((x - x0) / sx), round((y - y0) / sy)
            if e and qx == px and qy == py:
                continue
            e.append([qx - px, qy - py])
            px, py = qx, qy
        if len(e) < 2:
            e.append([0, 0])
        enc.append(e)
    out = {"type": "Topology", "bbox": [x0, y0, x1, y1], "transform": {"scale": [sx, sy], "translate": [x0, y0]},
           "objects": {"d": {"type": "GeometryCollection", "geometries": [{k: v for k, v in g.items() if k != "id"} for g in geoms]}},
           "arcs": enc}
    p = os.path.join(OUT, name + ".json")
    json.dump(out, open(p, "w", encoding="utf8"), separators=(",", ":"))
    print(name, len(set(k for k, _ in feats)), "districts", sum(len(a) for a in enc), "points", os.path.getsize(p) // 1024, "KB", flush=True)


for m in MAPS:
    if not ONLY or m[0] in ONLY:
        build(*m)
