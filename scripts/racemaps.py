"""County results maps from Wikipedia election pages (SVG files on Wikimedia Commons).

Older Senate and governor pages give county results only as a map: each county filled with a color that the
infobox caption's legend ties to a candidate and a vote-share band, e.g.
    '''Young''': {{legend0|#7996e2|50–60%}} {{legend0|#6674de|60–70%}}
This module reads the legend and the county fills. It returns no vote counts: only who carried each county
and the band of his share.
"""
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
        lo, hi = (nums[0], nums[1]) if len(nums) >= 2 else ((nums[0], nums[0]) if nums else (None, None))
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


SHAPES = {"path", "polygon", "polyline", "rect", "circle", "ellipse", "use"}


def svg_fills(data):
    """SVG bytes -> list of ([labels], color) for every filled shape; labels are the shape's own id, label and
    title, then those of the groups around it."""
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

    def walk(el, fill, up):
        tag = el.tag.split("}")[-1]
        if tag in ("defs", "clipPath", "mask", "pattern", "symbol", "metadata", "style", "title", "desc"):
            return
        f = _fill(el, css) or fill
        ls = labels(el)
        if tag in SHAPES:
            c = norm(f) if f and f.strip().startswith("#") else None
            if c:
                out.append((ls + up, c))
        for ch in el:
            walk(ch, f, ls + up if tag == "g" else up)

    walk(root, None, [])
    return out


def id_variants(s, state):
    """county name guesses from an SVG id like 'Adams', 'Adams_County', 'Ohio_Adams', 'c39001', 'Saint_Louis_city'."""
    s = s.replace("_", " ").replace("-", " ").strip()
    out = [s]
    st = re.escape(state)
    t = re.sub(r"(?i)^(%s)\s+|\s+(%s)$" % (st, st), "", s)
    out.append(t)
    t2 = re.sub(r"(?i)\s+(county|parish|co\.?)$", "", t)
    out.append(t2)
    out.append(re.sub(r"(?i)\s*\d+$", "", t2))       # inkscape duplicates: "Adams1", "path123" (harmless)
    return [x for x in dict.fromkeys(out) if x]
