"""Build county-level presidential primary JSONs in data/prim_cty/ (16 races, 1968-2024).

Usage: python scripts/build_primaries_counties.py <scratch_dir> <site_dir>
Sources:
  - 2016 D & R: CNN/AP county vote returns (benhamner/2016-us-election) + Wikipedia county SVG backfill
  - 2024 R/D, 2020 D/R, 2012 R/D, 2008 D, 2004 D/R, 2000 D/R, 1976 R, 1972 D, 1968 D:
    Wikipedia / Wikimedia Commons national county primary SVGs (CC BY-SA 4.0 / CC BY 4.0 / CC0)
"""
import colorsys
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter

SCRATCH, SITE = sys.argv[1:3]
SRC = os.path.join(SCRATCH, "county_prim")
OUT_DIR = os.path.join(SITE, "data", "prim_cty")
os.makedirs(OUT_DIR, exist_ok=True)

geo = json.load(open(os.path.join(SITE, "data", "geo.json"), encoding="utf-8"))
VALID_FIPS = {g["properties"]["i"] for g in geo["objects"]["counties"]["geometries"]}

CT_LEGACY_TO_PR = {
    "09003": ["09110"],
    "09001": ["09120", "09190"],
    "09007": ["09130"],
    "09009": ["09140", "09170"],
    "09015": ["09150"],
    "09005": ["09160"],
    "09011": ["09180"],
}
FIPS_REMAP = {"46113": "46102", "51515": "51019"}

ALIAS = {
    "Hillary Clinton": "Hillary Clinton", "Bernie Sanders": "Bernie Sanders", "Martin O'Malley": "Martin O'Malley",
    "Donald Trump": "Donald Trump", "Ted Cruz": "Ted Cruz", "Marco Rubio": "Marco Rubio",
    "John Kasich": "John Kasich", "Ben Carson": "Ben Carson", "Jeb Bush": "Jeb Bush",
    "Rand Paul": "Rand Paul", "Chris Christie": "Chris Christie", "Mike Huckabee": "Mike Huckabee",
    "Carly Fiorina": "Carly Fiorina", "Rick Santorum": "Rick Santorum",
}


def expand_fips(fips):
    fips = FIPS_REMAP.get(fips, fips)
    if fips in CT_LEGACY_TO_PR:
        return [f for f in CT_LEGACY_TO_PR[fips] if f in VALID_FIPS]
    return [fips] if fips in VALID_FIPS else []


def hex_to_rgb(h):
    h = h.strip().lstrip("#").lower()
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return None
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except ValueError:
        return None


def parse_transform(t):
    a, b, c, d, e, f = 1.0, 0.0, 0.0, 1.0, 0.0, 0.0
    if not t:
        return (a, b, c, d, e, f)
    for m in re.finditer(r"(translate|scale|matrix)\s*\(([^)]+)\)", t):
        kind = m.group(1)
        nums = [float(x) for x in re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", m.group(2))]
        if kind == "translate":
            tx, ty = nums[0], (nums[1] if len(nums) > 1 else 0.0)
            na, nb, nc, nd, ne, nf = 1, 0, 0, 1, tx, ty
        elif kind == "scale":
            sx, sy = nums[0], (nums[1] if len(nums) > 1 else nums[0])
            na, nb, nc, nd, ne, nf = sx, 0, 0, sy, 0, 0
        elif kind == "matrix" and len(nums) == 6:
            na, nb, nc, nd, ne, nf = nums
        else:
            continue
        a, b, c, d, e, f = (
            a * na + c * nb, b * na + d * nb,
            a * nc + c * nd, b * nc + d * nd,
            a * ne + c * nf + e, b * ne + d * nf + f,
        )
    return (a, b, c, d, e, f)


def mul_mat(m1, m2):
    a, b, c, d, e, f = m1
    na, nb, nc, nd, ne, nf = m2
    return (
        a * na + c * nb, b * na + d * nb,
        a * nc + c * nd, b * nc + d * nd,
        a * ne + c * nf + e, b * ne + d * nf + f,
    )


def path_centroid_bbox(d, mat):
    tokens = re.findall(r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", d)
    x = y = 0.0
    xs, ys = [], []
    cmd = ""
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if t.isalpha():
            cmd = t; i += 1
            if cmd in ("Z", "z"):
                continue
        if cmd in ("M", "L", "T"):
            x, y = float(tokens[i]), float(tokens[i + 1]); i += 2
            xs.append(x); ys.append(y)
            if cmd == "M": cmd = "L"
        elif cmd in ("m", "l", "t"):
            x += float(tokens[i]); y += float(tokens[i + 1]); i += 2
            xs.append(x); ys.append(y)
            if cmd == "m": cmd = "l"
        elif cmd == "H":
            x = float(tokens[i]); i += 1; xs.append(x); ys.append(y)
        elif cmd == "h":
            x += float(tokens[i]); i += 1; xs.append(x); ys.append(y)
        elif cmd == "V":
            y = float(tokens[i]); i += 1; xs.append(x); ys.append(y)
        elif cmd == "v":
            y += float(tokens[i]); i += 1; xs.append(x); ys.append(y)
        elif cmd in ("C", "c"):
            if cmd == "C": x, y = float(tokens[i + 4]), float(tokens[i + 5])
            else: x += float(tokens[i + 4]); y += float(tokens[i + 5])
            i += 6; xs.append(x); ys.append(y)
        elif cmd in ("S", "s", "Q", "q"):
            if cmd in ("S", "Q"): x, y = float(tokens[i + 2]), float(tokens[i + 3])
            else: x += float(tokens[i + 2]); y += float(tokens[i + 3])
            i += 4; xs.append(x); ys.append(y)
        elif cmd in ("A", "a"):
            if cmd == "A": x, y = float(tokens[i + 5]), float(tokens[i + 6])
            else: x += float(tokens[i + 5]); y += float(tokens[i + 6])
            i += 7; xs.append(x); ys.append(y)
        else:
            i += 1
    if not xs:
        return None
    txs = [mat[0] * px + mat[2] * py + mat[4] for px, py in zip(xs, ys)]
    tys = [mat[1] * px + mat[3] * py + mat[5] for px, py in zip(xs, ys)]
    return ((min(txs) + max(txs)) / 2.0, (min(tys) + max(tys)) / 2.0, max(txs) - min(txs), max(tys) - min(tys))


def extract_svg_paths(svg_path, need_fips=False):
    raw = open(svg_path, encoding="utf-8", errors="ignore").read()
    css = {}
    for m in re.finditer(r"\.([A-Za-z0-9_-]+)\s*\{[^}]*fill\s*:\s*(#[0-9a-fA-F]{3,6})", raw):
        c = m.group(2).lower()
        if len(c) == 4:
            c = "#" + "".join(ch * 2 for ch in c[1:])
        css[m.group(1)] = c

    root = ET.fromstring(raw)
    out = []

    def walk(el, mat, parent_fill):
        m = mul_mat(mat, parse_transform(el.attrib.get("transform", "")))
        st = el.attrib.get("style", "")
        fm = re.search(r"fill\s*:\s*(#[0-9a-fA-F]{3,6})", st)
        fl = (fm.group(1) if fm else el.attrib.get("fill", "")).lower()
        if len(fl) == 4 and fl.startswith("#"):
            fl = "#" + "".join(ch * 2 for ch in fl[1:])
        if not fl.startswith("#"):
            for cls in el.attrib.get("class", "").split():
                if cls in css:
                    fl = css[cls]
                    break
        if not fl.startswith("#"):
            fl = parent_fill
        if el.tag.endswith("path") and el.attrib.get("d"):
            eid = el.attrib.get("id", "")
            if need_fips:
                mm = re.match(r"^(?:c|FIPS_)?(\d{5})$", eid)
                if mm:
                    cb = path_centroid_bbox(el.attrib["d"], m)
                    if cb:
                        out.append((mm.group(1), fl, cb))
            else:
                if fl and fl not in ("#ffffff", "#000000"):
                    cb = path_centroid_bbox(el.attrib["d"], m)
                    if cb and cb[2] < 350 and cb[3] < 350:
                        out.append((eid, fl, cb))
        for ch in el:
            walk(ch, m, fl)

    walk(root, (1, 0, 0, 1, 0, 0), "")
    return out


REF = extract_svg_paths(os.path.join(SRC, "2020_D_cty.svg"), need_fips=True)
RX0 = min(r[2][0] for r in REF); RX1 = max(r[2][0] for r in REF)
RY0 = min(r[2][1] for r in REF); RY1 = max(r[2][1] for r in REF)
REF_NORM = [(fips, (cb[0] - RX0) / (RX1 - RX0), (cb[1] - RY0) / (RY1 - RY0)) for fips, _, cb in REF]


def fit1d(xs, ys):
    mx = sum(xs) / len(xs); my = sum(ys) / len(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = sum((x - mx) ** 2 for x in xs) or 1.0
    a = num / den
    return a, my - a * mx


def match_svg_spatial(svg_file, classify_fn):
    """Spatially align all non-gray county paths in svg_file to REF_NORM FIPS, returning {fips: classify_fn(fl)}."""
    all_pts = extract_svg_paths(os.path.join(SRC, svg_file), need_fips=False)
    # Use ALL county-sized paths (including gray no-primary counties!) for bounding box & affine alignment!
    px0 = min(p[2][0] for p in all_pts); px1 = max(p[2][0] for p in all_pts)
    py0 = min(p[2][1] for p in all_pts); py1 = max(p[2][1] for p in all_pts)
    cur = [((cb[0] - px0) / (px1 - px0), (cb[1] - py0) / (py1 - py0), fl) for _, fl, cb in all_pts]

    for thresh in (0.016, 0.006):
        pairs = []
        for fips, rx, ry in REF_NORM:
            if fips.startswith(("02", "15")):
                continue
            best_d, best_p = 999.0, None
            for nx, ny, fl in cur:
                d = (nx - rx) ** 2 + (ny - ry) ** 2
                if d < best_d:
                    best_d, best_p = d, (nx, ny)
            if best_d < thresh ** 2:
                pairs.append((best_p[0], best_p[1], rx, ry))
        if len(pairs) > 500:
            ax, bx = fit1d([p[0] for p in pairs], [p[2] for p in pairs])
            ay, by = fit1d([p[1] for p in pairs], [p[3] for p in pairs])
            cur = [(ax * nx + bx, ay * ny + by, fl) for nx, ny, fl in cur]

    matched = {}
    for fips, rx, ry in REF_NORM:
        best_d, best_fl = 999.0, None
        for nx, ny, fl in cur:
            d = (nx - rx) ** 2 + (ny - ry) ** 2
            if d < best_d:
                best_d, best_fl = d, fl
        if math.sqrt(best_d) < 0.008 and best_fl:
            res = classify_fn(best_fl)
            if res is not None:
                for vf in expand_fips(fips):
                    matched[vf] = res
    return matched


def save_county_json(key, mode, src, matched):
    cands_idx, cand_to_i = [], {}
    counties = {}
    for vf, val in matched.items():
        if isinstance(val, tuple):
            nm, pct = val
        else:
            nm, pct = val, None
        if nm not in cand_to_i:
            cand_to_i[nm] = len(cands_idx)
            cands_idx.append(nm)
        counties[vf] = [cand_to_i[nm], pct] if pct is not None else [cand_to_i[nm]]
    out = {"mode": mode, "src": src, "cands": cands_idx, "c": counties}
    outp = os.path.join(OUT_DIR, f"{key}.json")
    json.dump(out, open(outp, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
    top = Counter(cands_idx[v[0]] for v in counties.values()).most_common(5)
    print(f"{key:7s}: {len(counties):4d} counties ({os.path.getsize(outp)//1024:3d} KB) | top: {top}")


def build_2016():
    z = zipfile.ZipFile(os.path.join(SRC, "2016_us_election.zip"))
    bf_d = match_svg_spatial("2016_D_cty.svg", lambda fl: {"#d4aa00": "Hillary Clinton", "#228b22": "Bernie Sanders", "#666666": "Tie"}.get(fl))
    bf_r = match_svg_spatial("2016_R_cty.svg", lambda fl: {"#283681": "Donald Trump", "#d4aa00": "Ted Cruz", "#c60e3b": "Marco Rubio", "#29ab87": "John Kasich", "#666666": "Tie"}.get(fl))
    wiki_backfill = {"2016_D": bf_d, "2016_R": bf_r}

    for party_key, suffix in [("2016_D", "_democrat.json"), ("2016_R", "_republican.json")]:
        cands_idx, cand_to_i, counties = [], {}, {}

        def get_ci(nm):
            if nm not in cand_to_i:
                cand_to_i[nm] = len(cands_idx)
                cands_idx.append(nm)
            return cand_to_i[nm]

        for fn in sorted(n for n in z.namelist() if n.endswith(suffix) and "state_results/" in n):
            try:
                d = json.loads(z.read(fn).decode("utf-8"))
            except Exception:
                continue
            for co in d.get("counties", []):
                code = co.get("countycode") or co.get("co_id")
                if not code:
                    continue
                vlist = expand_fips(str(int(code)).zfill(5))
                if not vlist:
                    continue
                cs = (co.get("race") or {}).get("candidates") or []
                rows, tot = [], 0
                for c in cs:
                    votes = int(c.get("votes") or 0)
                    tot += votes
                    nm = f"{c.get('fname','')} {c.get('lname','')}".strip()
                    if not nm or "uncommitted" in nm.lower() or "no preference" in nm.lower():
                        continue
                    nm = ALIAS.get(nm, nm)
                    pct = float(c.get("pctDecimal") or c.get("vpct") or 0)
                    rows.append((get_ci(nm), votes, round(pct, 1)))
                if not rows:
                    continue
                rows.sort(key=lambda x: (x[1], x[2]), reverse=True)
                if rows[0][1] == 0 and rows[0][2] == 0:
                    continue
                for vf in vlist:
                    counties[vf] = [rows[0][0], rows[0][2], tot, [list(x) for x in rows[:3]]]

        bf_added = 0
        for vf, nm in wiki_backfill[party_key].items():
            if vf not in counties:
                counties[vf] = [get_ci(nm)]
                bf_added += 1

        out = {
            "mode": "votes",
            "src": "2016 county primary returns (CNN/AP via benhamner/2016-us-election; caucus & New England states from Wikipedia, CC BY-SA 4.0)",
            "cands": cands_idx, "c": counties,
        }
        outp = os.path.join(OUT_DIR, f"{party_key}.json")
        json.dump(out, open(outp, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
        print(f"{party_key:7s}: {len(counties):4d} counties (+{bf_added} Wikipedia backfill, {os.path.getsize(outp)//1024:3d} KB) | top: {Counter(cands_idx[v[0]] for v in counties.values()).most_common(5)}")


def build_direct_fips(key, svg_file, mode, src, classify_fn):
    pts = extract_svg_paths(os.path.join(SRC, svg_file), need_fips=True)
    matched = {}
    for fips, fl, _ in pts:
        res = classify_fn(fl)
        if res is not None:
            for vf in expand_fips(fips):
                matched[vf] = res
    save_county_json(key, mode, src, matched)


# ---------- Color classifiers for margin-shaded SVGs ----------
def cls_2024_r(fl):
    m = {
        "#02030e": ("Donald Trump", 95), "#03040e": ("Donald Trump", 92), "#04050e": ("Donald Trump", 90),
        "#060710": ("Donald Trump", 88), "#090b19": ("Donald Trump", 85), "#111632": ("Donald Trump", 75),
        "#222b63": ("Donald Trump", 65), "#243179": ("Donald Trump", 60), "#2b367c": ("Donald Trump", 55),
        "#4c5592": ("Donald Trump", 45), "#6d75a8": ("Donald Trump", 38),
        "#bd5623": ("Nikki Haley", 75), "#ec6c2c": ("Nikki Haley", 65),
        "#f2824b": ("Nikki Haley", 55), "#f7996a": ("Nikki Haley", 45),
    }
    if fl in m:
        return m[fl]
    rgb = hex_to_rgb(fl)
    if not rgb:
        return None
    r, g, b = rgb
    if b > r + 15: return ("Donald Trump", 65)
    if r > b + 30 and r > 150: return ("Nikki Haley", 55)
    return None


def cls_2008_d(fl):
    rgb = hex_to_rgb(fl)
    if not rgb:
        return None
    r, g, b = rgb
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    if s < 0.12 or v < 0.15:
        return None
    deg = h * 360
    # Purple/magenta = Hillary Clinton; gold/orange/yellow = Barack Obama; green = John Edwards
    pct = int(max(35, min(90, 35 + (1 - v) * 80 + s * 35)))
    if 260 <= deg <= 340:
        return ("Hillary Clinton", pct)
    if 15 <= deg <= 65:
        return ("Barack Obama", pct)
    if 80 <= deg <= 170:
        return ("John Edwards", pct)
    return None


def cls_2000_r(fl):
    rgb = hex_to_rgb(fl)
    if not rgb:
        return None
    r, g, b = rgb
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    if s < 0.15:
        return None
    deg = h * 360
    pct = int(max(35, min(92, 35 + (1 - v) * 70 + s * 25)))
    if deg < 20 or deg >= 340:
        return ("George W. Bush", pct)
    if 35 <= deg <= 70:
        return ("John McCain", pct)
    if 190 <= deg <= 260:
        return ("Steve Forbes", pct)
    if 85 <= deg <= 165:
        return ("Gary Bauer", pct)
    if 265 <= deg <= 335:
        return ("Alan Keyes", pct)
    return None


def cls_1976_r(fl):
    m = {
        "#b4d0ec": ("Gerald Ford", 45), "#8db8e2": ("Gerald Ford", 55), "#679fd7": ("Gerald Ford", 65),
        "#4187cd": ("Gerald Ford", 75), "#336aa2": ("Gerald Ford", 85), "#244e79": ("Gerald Ford", 90),
        "#fbdedd": ("Ronald Reagan", 35), "#f1b4b2": ("Ronald Reagan", 45), "#ed8783": ("Ronald Reagan", 55),
        "#e55651": ("Ronald Reagan", 65), "#d02923": ("Ronald Reagan", 75), "#b00600": ("Ronald Reagan", 85),
        "#850400": ("Ronald Reagan", 90),
        "#ae8bb1": ("Tie", 50), "#d2b1d9": ("Tie", 45),
    }
    if fl in m:
        return m[fl]
    rgb = hex_to_rgb(fl)
    if not rgb:
        return None
    r, g, b = rgb
    if abs(r - g) < 12 and abs(g - b) < 12:
        return None
    if b > r + 15: return ("Gerald Ford", 60)
    if r > b + 15: return ("Ronald Reagan", 60)
    return None


def cls_1968_d(fl):
    rgb = hex_to_rgb(fl)
    if not rgb:
        return None
    r, g, b = rgb
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    if s < 0.14 or v < 0.12:
        return None
    deg = h * 360
    pct = int(max(35, min(88, 35 + (1 - v) * 65 + s * 30)))
    if 165 <= deg <= 200:
        return ("Robert F. Kennedy", pct)
    if 90 <= deg < 165:
        return ("Eugene McCarthy", pct)
    if 200 < deg <= 255:
        return ("Lyndon B. Johnson", pct)
    if 315 <= deg <= 360:
        return ("Roger Branigin", pct)
    if 260 <= deg < 315:
        return ("Uncommitted", pct)
    if 38 <= deg < 75:
        return ("Hubert Humphrey", pct)
    if 10 <= deg < 38:
        return ("Favorite sons / Others", pct)
    return None


if __name__ == "__main__":
    # Direct FIPS SVGs
    build_direct_fips("2024_R", "2024_R_alt_cty.svg", "shade",
                      "2024 Republican presidential primaries by county (Wikipedia / Wikimedia Commons, CC BY-SA 4.0)", cls_2024_r)
    build_direct_fips("2020_D", "2020_D_cty.svg", "winner",
                      "2020 Democratic presidential primaries by county (Wikipedia / Wikimedia Commons, CC BY-SA 4.0)",
                      lambda fl: {"#224192": "Joe Biden", "#228b22": "Bernie Sanders", "#f2ba42": "Pete Buttigieg",
                                  "#9370db": "Amy Klobuchar", "#43b3ae": "Elizabeth Warren", "#b61b28": "Michael Bloomberg", "#666666": "Tie"}.get(fl))
    build_direct_fips("1972_D", "1972_D_cty.svg", "winner",
                      "1972 Democratic presidential primaries by county (Wikipedia / Wikimedia Commons, CC BY-SA 3.0)",
                      lambda fl: {"#ff0000": "George McGovern", "#0000ff": "Hubert Humphrey", "#008000": "George Wallace",
                                  "#803300": "Edmund Muskie", "#808000": "Shirley Chisholm", "#ff6600": "Terry Sanford",
                                  "#ff00ff": "Henry M. Jackson", "#ffff00": "Uncommitted"}.get(fl))

    # 2016 CNN/AP votes + Wikipedia backfill
    build_2016()

    # Spatially aligned Wikimedia Commons county SVGs
    save_county_json("2024_D", "winner", "2024 Democratic presidential primaries by county (Wikipedia / Wikimedia Commons, CC0)",
                     match_svg_spatial("2024_D_cty.svg", lambda fl: {"#224192": "Joe Biden", "#fe9900": "Jason Palmer", "#55d400": "Dean Phillips", "#9243b7": "Uncommitted"}.get(fl)))
    save_county_json("2020_R", "shade", "2020 Republican presidential primaries by county (Wikipedia / Wikimedia Commons, CC BY-SA 4.0)",
                     match_svg_spatial("2020_R_cty.svg", lambda fl: {"#08142b": ("Donald Trump", 98), "#0b1d41": ("Donald Trump", 92), "#13316d": ("Donald Trump", 85), "#1b4598": ("Donald Trump", 75)}.get(fl)))
    save_county_json("2012_R", "winner", "2012 Republican presidential primaries by county (Wikipedia / Wikimedia Commons, CC BY-SA 4.0)",
                     match_svg_spatial("2012_R_cty.svg", lambda fl: {"#ff6600": "Mitt Romney", "#008000": "Rick Santorum", "#800080": "Newt Gingrich", "#ffcc00": "Ron Paul", "#666666": "Tie"}.get(fl)))
    save_county_json("2012_D", "winner", "2012 Democratic presidential primaries by county (Wikipedia / Wikimedia Commons, CC BY-SA 4.0)",
                     match_svg_spatial("2012_D_cty.svg", lambda fl: {"#1e90ff": "Barack Obama", "#800080": "John Wolfe Jr.", "#ff8c00": "Keith Russell Judd", "#800000": "Randall Terry", "#81f7f3": "Bob Ely", "#fefd07": "Jim Rogers", "#666666": "Tie"}.get(fl)))
    save_county_json("2008_D", "shade", "2008 Democratic presidential primaries by county (Wikipedia / Wikimedia Commons, CC BY-SA 4.0)",
                     match_svg_spatial("2008_D_cty.svg", cls_2008_d))
    save_county_json("2004_D", "winner", "2004 Democratic presidential primaries by county (Wikipedia / Wikimedia Commons, CC BY-SA 4.0)",
                     match_svg_spatial("2004_D_cty.svg", lambda fl: {"#00539f": "John Kerry", "#e50100": "John Edwards", "#039042": "Wesley Clark", "#e7cf1e": "Howard Dean", "#ff69b4": "Dennis Kucinich", "#aa5f2f": "Al Sharpton", "#666666": "Tie"}.get(fl)))
    save_county_json("2004_R", "winner", "2004 Republican presidential primaries by county (Wikipedia / Wikimedia Commons, CC BY-SA 4.0)",
                     match_svg_spatial("2004_R_cty.svg", lambda fl: {"#d30036": "George W. Bush"}.get(fl)))
    save_county_json("2000_D", "winner", "2000 Democratic presidential primaries by county (Wikipedia / Wikimedia Commons, CC BY-SA 4.0)",
                     match_svg_spatial("2000_D_cty.svg", lambda fl: {"#3333ff": "Al Gore", "#fa8320": "Bill Bradley", "#d220fa": "Lyndon LaRouche", "#808080": "Uncommitted"}.get(fl)))
    save_county_json("2000_R", "shade", "2000 Republican presidential primaries by county (Wikipedia / Wikimedia Commons, CC BY 4.0)",
                     match_svg_spatial("2000_R_cty.svg", cls_2000_r))
    save_county_json("1976_R", "shade", "1976 Republican presidential primaries by county (Wikipedia / Wikimedia Commons, CC BY-SA 4.0)",
                     match_svg_spatial("1976_R_cty.svg", cls_1976_r))
    save_county_json("1968_D", "shade", "1968 Democratic presidential primaries by county (Wikipedia / Wikimedia Commons, CC BY-SA 4.0)",
                     match_svg_spatial("1968_D_cty.svg", cls_1968_d))
