"""County results maps from Wikipedia election pages (SVG files on Wikimedia Commons).

Older Senate and governor pages give county results only as a map: each county filled with a color that the
infobox caption's legend ties to a candidate and a vote-share band, e.g.
    '''Young''': {{legend0|#7996e2|50–60%}} {{legend0|#6674de|60–70%}}
This module reads the legend and the county fills. It returns no vote counts: only who carried each county
and the band of his share.
"""
import collections
import re
import xml.etree.ElementTree as ET

import racewiki as W

HEX = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")


def norm(c):
    c = c.strip().lower().lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    return c if re.fullmatch(r"[0-9a-f]{6}", c) else None


def legend(cap):
    """caption -> {color: (candidate label, band low, band high)}; candidate None for a tie."""
    cap = W.strip_refs(cap or "")
    out, cur = {}, None
    pat = re.compile(r"'''(.*?)'''|\{\{\s*(?:legend0|legend|legend inline|color box)\s*\|\s*(#?[0-9A-Fa-f]{3,6})\s*\|([^{}]*?)\}\}", re.I | re.S)
    for m in pat.finditer(cap):
        if m.group(1) is not None:
            nm = W.plain(m.group(1)).strip().rstrip(":").strip()
            if nm and not re.fullmatch(r"[\d\s–\-%<>≥]+", nm):
                cur = nm
            continue
        c = norm(m.group(2))
        lab = W.plain(m.group(3).split("|")[0])
        if not c:
            continue
        nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", lab)]
        if len(nums) >= 2:
            lo, hi = nums[0], nums[1]
        elif nums and re.search(r"[<≤]|under|less", lab, re.I):
            lo, hi = max(nums[0] - 10, 0), nums[0]
        elif nums:
            lo, hi = nums[0], 100.0 if re.search(r"[>≥+]|over|more", lab, re.I) or nums[0] >= 90 else nums[0]
        else:
            lo = hi = None
        if lo is not None and (lo > 100 or hi > 100):
            lo = hi = None
        who = cur
        rest = re.sub(r"[\d.%–\-<>≥=+]+", " ", lab).strip(" :—-")
        if re.search(r"\btie\b|\bno (vote|data|votes)|\bn/?a\b", lab + " " + (cur or ""), re.I):
            who = None
        elif rest and len(rest) > 2:
            who = rest
        out[c] = (who, lo, hi)
    return out


def _css(root):
    rules = {}
    for st in root.iter():
        if st.tag.split("}")[-1] == "style" and st.text:
            for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", st.text):
                m = re.search(r"fill\s*:\s*([^;]+)", body)
                if m:
                    for s in sel.split(","):
                        rules[s.strip()] = m.group(1).strip()
    return rules


def _fill(el, css):
    st = el.get("style") or ""
    m = re.search(r"(?:^|;)\s*fill\s*:\s*([^;]+)", st)
    if m:
        return m.group(1).strip()
    if el.get("fill"):
        return el.get("fill")
    for c in (el.get("class") or "").split():
        if "." + c in css:
            return css["." + c]
    if el.get("id") and "#" + el.get("id") in css:
        return css["#" + el.get("id")]
    return None


NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def _mat(tr):
    """SVG transform attribute -> affine (a, b, c, d, e, f)"""
    m = (1, 0, 0, 1, 0, 0)
    for name, args in re.findall(r"(\w+)\s*\(([^)]*)\)", tr or ""):
        v = [float(x) for x in NUM.findall(args)]
        if name == "matrix" and len(v) == 6:
            n = tuple(v)
        elif name == "translate" and v:
            n = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0)
        elif name == "scale" and v:
            n = (v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0)
        else:
            continue
        m = _mul(m, n)
    return m


def _mul(m, n):
    a, b, c, d, e, f = m
    A, B, C, D, E, F = n
    return (a * A + c * B, b * A + d * B, a * C + c * D, b * C + d * D, a * E + c * F + e, b * E + d * F + f)


def _points(el, tag):
    """the vertices of a shape (curve control points dropped), in its own coordinates"""
    if tag in ("polygon", "polyline"):
        v = [float(x) for x in NUM.findall(el.get("points") or "")]
        return list(zip(v[0::2], v[1::2]))
    if tag == "rect":
        try:
            x, y, w, h = (float(el.get(k) or 0) for k in ("x", "y", "width", "height"))
        except ValueError:
            return []
        return [(x, y), (x + w, y + h)]
    if tag != "path":
        return []
    pts, cx, cy, sx, sy = [], 0.0, 0.0, 0.0, 0.0
    size = {"m": 2, "l": 2, "t": 2, "h": 1, "v": 1, "c": 6, "s": 4, "q": 4, "a": 7, "z": 0}
    for cmd, args in re.findall(r"([MmLlHhVvCcSsQqTtAaZz])([^MmLlHhVvCcSsQqTtAaZz]*)", el.get("d") or ""):
        k = cmd.lower(); rel = cmd.islower()
        v = [float(x) for x in NUM.findall(args)]
        if k == "z":
            cx, cy = sx, sy; continue
        n = size[k]
        for i in range(0, len(v) - n + 1, n):
            seg = v[i:i + n]
            if k == "h":
                cx = cx + seg[0] if rel else seg[0]
            elif k == "v":
                cy = cy + seg[0] if rel else seg[0]
            else:
                x, y = seg[-2], seg[-1]
                cx, cy = (cx + x, cy + y) if rel else (x, y)
            if k == "m" and i == 0:
                sx, sy = cx, cy
            pts.append((cx, cy))
    return pts


SHAPES = {"path", "polygon", "polyline", "rect", "circle", "ellipse", "use"}


def svg_fills(data):
    """SVG bytes -> list of ([labels], color, (x, y) centre of its bounding box or None) for every filled shape;
    labels are the shape's own id, label and title, then those of the groups around it."""
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return []
    css = _css(root)
    out = []

    def labels(el):
        ls = []
        for k, v in el.attrib.items():
            if k == "id" or k.endswith("}label") or k in ("name", "data-name", "data-county", "data-fips"):
                ls.append(v)
        for ch in el:
            if ch.tag.split("}")[-1] == "title" and ch.text:
                ls.append(ch.text.strip())
        return ls

    def walk(el, fill, up, mt):
        tag = el.tag.split("}")[-1]
        if tag in ("defs", "clipPath", "mask", "pattern", "symbol", "metadata", "style", "title", "desc"):
            return
        f = _fill(el, css) or fill
        ls = labels(el)
        mt = _mul(mt, _mat(el.get("transform")))
        if tag in SHAPES:
            c = norm(f) if f and f.strip().startswith("#") else None
            if c:
                pts = [(mt[0] * x + mt[2] * y + mt[4], mt[1] * x + mt[3] * y + mt[5]) for x, y in _points(el, tag)]
                at = ((min(p[0] for p in pts) + max(p[0] for p in pts)) / 2, (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2) if pts else None
                out.append((ls + up, c, at))
        for ch in el:
            walk(ch, f, ls + up if tag == "g" else up, mt)

    walk(root, None, [], (1, 0, 0, 1, 0, 0))
    return out


# Wikipedia's usual county-map shades and the share band each stands for, used when a map's colors differ
# slightly from its own legend
STD = {"ffc8cd": (30, 40), "ffb2b2": (40, 50), "e27f7f": (50, 60), "d75d5d": (60, 70), "d72f30": (70, 80), "c21b18": (80, 90),
       "a80000": (90, 100), "b9d7ff": (30, 40), "bdd3ff": (30, 40), "a5b0ff": (40, 50), "7996e2": (50, 60), "6674de": (60, 70),
       "584cde": (70, 80), "3933e5": (80, 90), "0d0596": (90, 100)}


def hsv(c):
    import colorsys
    return colorsys.rgb_to_hsv(*(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)))


def resolve(c, leg):
    """map color -> legend entry (name, lo, hi): the legend's own color, or a near one, or failing that the
    one candidate whose legend colors share its hue (band from STD when it is a usual shade)"""
    if c in leg:
        return leg[c]
    rgb = [int(c[i:i + 2], 16) for i in (0, 2, 4)]
    d = lambda q: sum(abs(int(q[i * 2:i * 2 + 2], 16) - rgb[i]) for i in range(3))
    best = min(leg, key=d)
    if d(best) <= 12:
        return leg[best]
    h, s, v = hsv(c)
    if s < 0.12:
        return None                      # white, grey, black: borders, water, no data
    near = {leg[q][0] for q in leg if leg[q][0] and hsv(q)[1] >= 0.12 and min(abs(hsv(q)[0] - h), 1 - abs(hsv(q)[0] - h)) < 0.05}
    if len(near) != 1:
        return None
    lo, hi = STD.get(c, (None, None))
    return (near.pop(), lo, hi)


def match_by_place(shapes, cents):
    """unnamed county shapes -> counties, by where they sit. shapes: [(x, y)] in SVG coordinates (y down);
    cents: {fips: (x, y)} county centres in a flat projection (y up). Fits a scale and offset per axis, first
    from the bounding boxes, then by least squares on nearest neighbours; returns {shape index: fips} for the
    shapes whose nearest county is unambiguous, or {} if the fit is poor."""
    if len(shapes) < 3 or len(cents) < 3:
        return {}
    fs = list(cents)
    X = [cents[f][0] for f in fs]; Y = [cents[f][1] for f in fs]
    sx = [p[0] for p in shapes]; sy = [p[1] for p in shapes]
    def span(v):
        return (max(v) - min(v)) or 1
    a = span(X) / span(sx); b = min(X) - a * min(sx)
    c = -span(Y) / span(sy); d = max(Y) - c * min(sy)
    for _ in range(6):
        near = []
        for i, (x, y) in enumerate(shapes):
            px, py = a * x + b, c * y + d
            j = min(range(len(fs)), key=lambda j: (X[j] - px) ** 2 + (Y[j] - py) ** 2)
            near.append(j)
        def fit(u, v):           # v ~ k*u + m
            n = len(u); mu = sum(u) / n; mv = sum(v) / n
            den = sum((p - mu) ** 2 for p in u) or 1
            k = sum((p - mu) * (q - mv) for p, q in zip(u, v)) / den
            return k, mv - k * mu
        a, b = fit(sx, [X[j] for j in near]); c, d = fit(sy, [Y[j] for j in near])
    # spacing between neighbouring counties, to judge the fit
    sp = sorted(min(((X[i] - X[j]) ** 2 + (Y[i] - Y[j]) ** 2) ** 0.5 for j in range(len(fs)) if j != i) for i in range(len(fs)))[len(fs) // 2]
    out, used, err = {}, collections.Counter(), []
    for i, (x, y) in enumerate(shapes):
        px, py = a * x + b, c * y + d
        ds = sorted(((X[j] - px) ** 2 + (Y[j] - py) ** 2) ** 0.5 for j in range(len(fs)))
        j = min(range(len(fs)), key=lambda j: (X[j] - px) ** 2 + (Y[j] - py) ** 2)
        err.append(ds[0])
        if ds[0] < 0.45 * sp and (len(ds) < 2 or ds[1] > 1.5 * ds[0]):
            out[i] = fs[j]; used[fs[j]] += 1
    if not err or sorted(err)[len(err) // 2] > 0.3 * sp:
        return {}
    return {i: f for i, f in out.items() if used[f] == 1}


def id_variants(s, state):
    """county name guesses from an SVG id like 'Adams', 'Adams_County', 'Ohio_Adams', 'c39001', 'Saint_Louis_city'."""
    s = re.sub(r"^[a-z]{2,3}s?_(?=[a-z])", "", s)      # "nvs_storey-0"
    s = re.sub(r"-\d+$", "", s)
    s = s.replace("_", " ").replace("-", " ").strip()
    out = [s]
    st = re.escape(state)
    t = re.sub(r"(?i)^(%s)\s+|\s+(%s)$" % (st, st), "", s)
    out.append(t)
    t2 = re.sub(r"(?i)\s+(county|parish|co\.?)$", "", t)
    out.append(t2)
    out.append(re.sub(r"(?i)\s*\d+$", "", t2))       # inkscape duplicates: "Adams1", "path123" (harmless)
    return [x for x in dict.fromkeys(out) if x]


# ---------------- county maps made with an interactive map tool (one national SVG per year) ----------------
# Each county is a <path region="N" candidates='[{"candidate": id, "count": 1, "margin": k}]' d="...">, and the
# root <svg candidates="[...]"> names each id (a party, or a candidate when both are of one party) and its shades.
# The shade k is the winner's vote-share band: 0 = 60% or more, 1 = 50-60%, 2 = 40-50%, 3 = under 40%.
TOOL_BANDS = {0: (60, 100), 1: (50, 60), 2: (40, 50), 3: (None, 40)}


def path_points(d):
    class E:
        def get(self, k):
            return d if k == "d" else None
    return _points(E(), "path")


def tool_regions(raw):
    """SVG text -> [(label, band index, (x, y))] for every county shape; label None where it is not coloured
    (all shapes are needed to fit the map's position, not only the states with a race)"""
    import html, json
    m = re.search(r'<svg\b[^>]*?\scandidates="([^"]*)"', raw, re.S)
    names = {c["id"]: c.get("name", "") for c in json.loads(html.unescape(m.group(1)))} if m else {}
    out = []
    for p in re.finditer(r"<path\b([^>]*)>", raw, re.S):
        a = p.group(1)
        cm = re.search(r'\scandidates="([^"]*)"', a); dm = re.search(r'\sd="([^"]*)"', a)
        if not dm or not re.search(r'\sregion="', a):
            continue
        try:
            cs = [c for c in json.loads(html.unescape(cm.group(1))) if c.get("count")] if cm else []
        except ValueError:
            cs = []
        if re.search(r'\sdisabled="true"', a) or len(cs) != 1:
            cs = [None]
        pts = path_points(dm.group(1))
        if not pts:
            continue
        at = ((min(x for x, _ in pts) + max(x for x, _ in pts)) / 2, (min(y for _, y in pts) + max(y for _, y in pts)) / 2)
        out.append((names.get(cs[0]["candidate"], "") if cs[0] else None, cs[0].get("margin", 0) if cs[0] else None, at))
    return out


def albers(lon, lat):
    """Albers equal-area conic for the lower 48 (parallels 29.5 and 45.5, centre 37.5 N 96 W), unit sphere"""
    import math
    p1, p2, p0, l0 = (math.radians(v) for v in (29.5, 45.5, 37.5, -96))
    n = (math.sin(p1) + math.sin(p2)) / 2
    C = math.cos(p1) ** 2 + 2 * n * math.sin(p1)
    r0 = math.sqrt(C - 2 * n * math.sin(p0)) / n
    r = math.sqrt(C - 2 * n * math.sin(math.radians(lat))) / n
    t = n * (math.radians(lon) - l0)
    return r * math.sin(t), r0 - r * math.cos(t)


def match_national(shapes, cents):
    """county shapes on a national map -> counties, by position.
    shapes: [(x, y)] SVG coordinates; cents: {fips: (lon, lat)} for the lower 48.
    Fits an affine map nationally, then again within each state; returns ({shape index: fips}, quality), where
    quality is the median distance to the matched county centre over the median spacing between counties."""
    import numpy as np
    fs = sorted(cents)
    C = np.array([albers(*cents[f]) for f in fs])
    S = np.array(shapes, float); S[:, 1] = -S[:, 1]
    st = np.array([f[:2] for f in fs])

    def nearest(P, Q):
        idx = np.empty(len(P), int); dist = np.empty(len(P))
        for i in range(0, len(P), 400):
            d = ((P[i:i + 400, None, :] - Q[None, :, :]) ** 2).sum(-1)
            idx[i:i + 400] = d.argmin(1); dist[i:i + 400] = np.sqrt(d.min(1))
        return idx, dist

    def terms(P, deg):
        x, y = (P[:, 0] - 500) / 500, (P[:, 1] + 500) / 500
        t = [x, y, np.ones(len(P))]
        if deg >= 2:
            t += [x * x, x * y, y * y]
        if deg >= 3:
            t += [x ** 3, x * x * y, x * y * y, y ** 3]
        return np.stack(t, 1)

    def affine(P, Q, deg=1):
        M, *_ = np.linalg.lstsq(terms(P, deg), Q, rcond=None)
        return (M, deg)

    def apply(M, P):
        return terms(P, M[1]) @ M[0]

    lo_s, hi_s = np.percentile(S, 25, 0), np.percentile(S, 75, 0)       # quartiles: a few inset shapes don't move them
    lo_c, hi_c = np.percentile(C, 25, 0), np.percentile(C, 75, 0)
    sc = (hi_c - lo_c) / (hi_s - lo_s)
    M = affine(np.array([lo_s, hi_s, [lo_s[0], hi_s[1]]]), np.array([lo_c, hi_c, [lo_c[0], hi_c[1]]]))
    for it in range(16):
        idx, dist = nearest(apply(M, S), C)
        keep = dist < (3 if it < 4 else 1.5) * np.median(dist)      # insets (Alaska, Hawaii) and strays drop out
        M = affine(S[keep], C[idx[keep]], 1 if it < 4 else 2 if it < 8 else 3)
    idx, dist = nearest(apply(M, S), C)
    # county spacing: distance to the nearest other county
    dd = np.empty(len(C))
    for i in range(0, len(C), 400):
        d = ((C[i:i + 400, None, :] - C[None, :, :]) ** 2).sum(-1)
        d[np.arange(d.shape[0]), np.arange(i, i + d.shape[0])] = np.inf
        dd[i:i + 400] = np.sqrt(d.min(1))
    # refine state by state (each state is nearly flat in any projection)
    final = idx.copy(); fdist = dist.copy()
    for s in set(st[idx]):
        sel = np.where((st[idx] == s) & (dist < 3 * np.median(dist)))[0]
        cs = np.where(st == s)[0]
        if len(sel) < 6:
            continue
        Ms = M
        for _ in range(4):
            j, dj = nearest(apply(Ms, S[sel]), C[cs])
            keep = dj < 3 * np.median(dj)
            if keep.sum() < 6:
                break
            Ms = affine(S[sel][keep], C[cs][j[keep]])
        j, dj = nearest(apply(Ms, S[sel]), C[cs])
        final[sel] = cs[j]; fdist[sel] = dj
    ok = fdist < 0.5 * dd[final]
    best = {}
    for i in np.where(ok)[0]:
        f = fs[final[i]]
        if f not in best or fdist[i] < fdist[best[f]]:
            best[f] = i
    q = float(np.median(fdist[ok] / dd[final[ok]])) if ok.any() else 9
    return {int(i): f for f, i in best.items()}, q
