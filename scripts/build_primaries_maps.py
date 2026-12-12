"""Build data/primaries_maps.json: state-level primary & convention maps for 1912-2024.

Usage: python scripts/build_primaries_maps.py <scratch_dir> <site_dir>
Reads:
  <scratch_dir>/wiki_prim/*.wiki    Wikipedia primary & convention wikitext
  <scratch_dir>/wiki_html/*.html    Wikipedia rendered HTML for template-transcluded tables (2008 D, 2016 D, etc.)
  <scratch_dir>/wiki_svg/*.svg      Wikimedia Commons convention roll-call SVGs (1912-1968)
Writes:
  <site_dir>/data/primaries_maps.json
"""
import html as html_mod
from html.parser import HTMLParser
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET

SCRATCH, SITE = sys.argv[1:3]
WIKI_DIR = os.path.join(SCRATCH, "wiki_prim")
HTML_DIR = os.path.join(SCRATCH, "wiki_html")
SVG_DIR = os.path.join(SCRATCH, "wiki_svg")
PRIM_JSON = os.path.join(SITE, "data", "primaries.json")

STATES = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA",
    "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE", "District of Columbia": "DC",
    "Washington, D.C.": "DC", "D.C.": "DC", "Florida": "FL", "Georgia": "GA", "Hawaii": "HI",
    "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA", "Kansas": "KS",
    "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA",
    "Michigan": "MI", "Minnesota": "MN", "Mississippi": "MS", "Missouri": "MO", "Montana": "MT",
    "Nebraska": "NE", "Nevada": "NV", "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM",
    "New York": "NY", "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK",
    "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC",
    "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX", "Utah": "UT", "Vermont": "VT",
    "Virginia": "VA", "Washington": "WA", "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY",
}
STATE_ABBRS = set(STATES.values())
STATE_NAMES_SORTED = sorted(STATES.keys(), key=len, reverse=True)

# High-contrast fallback candidate color palette
PALETTE = [
    "#2f6db5", "#d95f02", "#1b9e77", "#7570b3", "#e7298a",
    "#66a61e", "#e6ab02", "#a6761d", "#2b8cbe", "#de2d26", "#8c564b", "#999999"
]


def clean_wiki(s):
    if not s:
        return ""
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"<ref[^>]*>.*?</ref>", "", s, flags=re.S | re.I)
    s = re.sub(r"<ref[^/>]*/>", "", s, flags=re.I)
    s = re.sub(r"\[\[(?:File|Image):[^\]]+\]\]", " ", s, flags=re.I)
    s = re.sub(r"\{\{(?:efn|sfn|note|refn|cite[^{}]*)[^{}]*\}\}", "", s, flags=re.I)
    s = re.sub(r"\{\{sortname\|([^|{}]+)\|([^|{}]+)(?:\|[^{}]*)?\}\}", r"\1 \2", s, flags=re.I)
    s = re.sub(r"\{\{(?:vert header|small|nowrap|nowraplinks|abbr|tooltip)\|([^{}|]+)(?:\|[^{}]*)?\}\}", r"\1", s, flags=re.I)
    for _ in range(3):
        s = re.sub(r"\{\{[^{}]*\}\}", " ", s)
    s = re.sub(r"\[\[[^\]|]+\|([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"\[\[([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html_mod.unescape(s).replace("\xa0", " ").replace("–", "-").replace("—", "-")
    s = re.sub(r"'{2,}", "", s)
    return re.sub(r"\s+", " ", s).strip()


def extract_tables(txt):
    tables = []
    pos = 0
    while True:
        start = txt.find("{|", pos)
        if start < 0:
            break
        depth = 0
        i = start
        while i < len(txt):
            if txt[i:i+2] == "{|":
                depth += 1; i += 2
            elif txt[i:i+2] == "|}":
                depth -= 1; i += 2
                if depth == 0:
                    tables.append(txt[start:i])
                    pos = i
                    break
            else:
                i += 1
        else:
            break
    return tables


def parse_wiki_grid(tb):
    lines = tb.splitlines()
    raw_rows, cur = [], []
    for ln in lines[1:]:
        s = ln.strip()
        if s.startswith("|}"):
            break
        if s.startswith("|-"):
            if cur:
                raw_rows.append(cur); cur = []
        elif s.startswith("|+"):
            continue
        elif s.startswith("!") or s.startswith("|"):
            cur.append(s)
        elif cur:
            cur[-1] += "\n" + s
    if cur:
        raw_rows.append(cur)

    grid, span_map = [], {}
    for r_idx, row_lines in enumerate(raw_rows):
        cells = []
        for ln in row_lines:
            is_hdr = ln.startswith("!")
            body = ln[1:]
            sep = "!!" if is_hdr else "||"
            parts, buf, d_br, d_cu, i = [], [], 0, 0, 0
            while i < len(body):
                ch2 = body[i:i+2]
                if ch2 == "[[": d_br += 1; buf.append(ch2); i += 2
                elif ch2 == "]]" and d_br > 0: d_br -= 1; buf.append(ch2); i += 2
                elif ch2 == "{{": d_cu += 1; buf.append(ch2); i += 2
                elif ch2 == "}}" and d_cu > 0: d_cu -= 1; buf.append(ch2); i += 2
                elif d_br == 0 and d_cu == 0 and (ch2 == sep or (is_hdr and ch2 == "||")):
                    parts.append("".join(buf)); buf = []; i += 2
                else:
                    buf.append(body[i]); i += 1
            parts.append("".join(buf))
            for part in parts:
                attrs, val, d_br, d_cu = "", part, 0, 0
                for j, ch in enumerate(part):
                    if part[j:j+2] == "[[": d_br += 1
                    elif part[j:j+2] == "]]" and d_br > 0: d_br -= 1
                    elif part[j:j+2] == "{{": d_cu += 1
                    elif part[j:j+2] == "}}" and d_cu > 0: d_cu -= 1
                    elif ch == "|" and d_br == 0 and d_cu == 0:
                        attrs, val = part[:j], part[j+1:]
                        break
                rs = 1
                cs = 1
                m = re.search(r'rowspan\s*=\s*"?(\d+)', attrs, re.I)
                if m: rs = min(int(m.group(1)), 20)
                m = re.search(r'colspan\s*=\s*"?(\d+)', attrs, re.I)
                if m: cs = min(int(m.group(1)), 20)
                cells.append((is_hdr, clean_wiki(val), rs, cs))

        row_out, c_idx = [], 0
        for is_hdr, txt, rs, cs in cells:
            while (r_idx, c_idx) in span_map:
                row_out.append(span_map.pop((r_idx, c_idx))); c_idx += 1
            for dr in range(rs):
                for dc in range(cs):
                    if dr == 0:
                        row_out.append((is_hdr, txt))
                    else:
                        span_map[(r_idx + dr, c_idx + dc)] = (is_hdr, txt)
            c_idx += cs
        while (r_idx, c_idx) in span_map:
            row_out.append(span_map.pop((r_idx, c_idx))); c_idx += 1
        grid.append(row_out)
    return grid


class HTMLTableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = []
        self._in_table = 0
        self._cur_table = None
        self._cur_row = None
        self._cur_cell = None
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        ad = dict(attrs)
        if tag in ("sup", "style", "script"):
            self._skip += 1
            return
        if tag == "table":
            self._in_table += 1
            if self._in_table == 1:
                self._cur_table = []
        elif self._in_table == 1 and tag == "tr":
            self._cur_row = []
        elif self._in_table == 1 and tag in ("th", "td") and self._cur_row is not None:
            rs = int(re.match(r"\d+", ad.get("rowspan", "1")).group(0)) if re.match(r"\d+", ad.get("rowspan", "1")) else 1
            cs = int(re.match(r"\d+", ad.get("colspan", "1")).group(0)) if re.match(r"\d+", ad.get("colspan", "1")) else 1
            self._cur_cell = [tag == "th", [], min(rs, 20), min(cs, 20)]
        elif self._cur_cell is not None and tag == "br":
            self._cur_cell[1].append(" ")

    def handle_endtag(self, tag):
        if tag in ("sup", "style", "script") and self._skip > 0:
            self._skip -= 1
            return
        if tag == "table" and self._in_table > 0:
            if self._in_table == 1 and self._cur_table is not None:
                self.tables.append(self._cur_table)
                self._cur_table = None
            self._in_table -= 1
        elif self._in_table == 1 and tag == "tr" and self._cur_row is not None:
            if self._cur_table is not None:
                self._cur_table.append(self._cur_row)
            self._cur_row = None
        elif self._in_table == 1 and tag in ("th", "td") and self._cur_cell is not None:
            txt = re.sub(r"\s+", " ", "".join(self._cur_cell[1])).strip()
            self._cur_row.append((self._cur_cell[0], txt, self._cur_cell[2], self._cur_cell[3]))
            self._cur_cell = None

    def handle_data(self, data):
        if self._skip == 0 and self._cur_cell is not None:
            self._cur_cell[1].append(data)


def html_table_to_grid(raw_rows):
    grid, span_map = [], {}
    for r_idx, row in enumerate(raw_rows):
        row_out, c_idx = [], 0
        for is_hdr, txt, rs, cs in row:
            while (r_idx, c_idx) in span_map:
                row_out.append(span_map.pop((r_idx, c_idx))); c_idx += 1
            for dr in range(rs):
                for dc in range(cs):
                    if dr == 0:
                        row_out.append((is_hdr, txt))
                    else:
                        span_map[(r_idx + dr, c_idx + dc)] = (is_hdr, txt)
            c_idx += cs
        while (r_idx, c_idx) in span_map:
            row_out.append(span_map.pop((r_idx, c_idx))); c_idx += 1
        grid.append(row_out)
    return grid


def match_state(cell_txt):
    t = cell_txt.strip()
    if not t:
        return None
    t_low = t.lower()
    if any(skip in t_low for skip in ["total", "territor", "puerto rico", "guam", "samoa", "virgin islands", "mariana", "abroad", "unassigned", "superdelegate", "democrats abroad"]):
        return None
    for nm in STATE_NAMES_SORTED:
        if re.match(r"^" + re.escape(nm) + r"(?:\b|\s|\(|\[|,|$)", t, re.I):
            return STATES[nm]
    if t in STATE_ABBRS:
        return t
    return None


def parse_cell_metric(txt):
    if not txt or txt in ("-", "–", "—", "N/A", ""):
        return None
    mp = re.search(r"(\d+(?:\.\d+)?)\s*%", txt)
    pct = float(mp.group(1)) if mp else None
    rest = re.sub(r"\d+(?:\.\d+)?\s*%", " ", txt)
    nums = [float(x.replace(",", "")) for x in re.findall(r"\b\d{1,3}(?:,\d{3})+(?:\.\d+)?\b|\b\d+(?:\.\d+)?\b", rest)]
    votes, dels = None, None
    if pct is not None:
        cnums = [int(x.replace(",", "")) for x in re.findall(r"\b\d{1,3}(?:,\d{3})+\b", rest)]
        if cnums:
            votes = max(cnums)
        elif nums and max(nums) > 200:
            votes = int(max(nums))
    else:
        if nums:
            val = nums[0]
            if val >= 500:
                votes = int(val)
            else:
                dels = val
    if pct is None and votes is None and dels is None:
        return None
    return (pct, votes, dels)


def match_candidate(hdr, race_cands):
    h = hdr.strip()
    if not h or len(h) < 2:
        return None
    hl = h.lower()
    if any(bad in hl for bad in ["date", "state", "contest", "total", "delegates", "type", "margin", "turnout", "source", "notes", "ref", "absent", "not voting", "abstaining", "pledged", "district", "ballot"]):
        return None
    if re.search(r"\b(uncommitted|unpledged|none of|no preference|others?|write-in|favorite son|scattering)\b", hl):
        return None
    for c in race_cands:
        if c.get("x"):
            continue
        cn = c["n"]
        parts = [p for p in re.split(r"[\s.]+", cn) if len(p) >= 2 and p.lower() not in ("jr", "sr", "ii", "iii")]
        last = parts[-1].lower() if parts else cn.lower()
        if cn.lower() in hl or (len(last) >= 3 and re.search(r"\b" + re.escape(last) + r"\b", hl)):
            return cn
    h_clean = re.sub(r"\s*\([^)]*\)", "", h).strip()
    if re.match(r"^[A-Z][a-zA-Z\.\-'\s]{2,32}$", h_clean) and len(h_clean.split()) <= 3:
        return h_clean
    return None


def parse_grid_for_states(grid, race_cands):
    if len(grid) < 5:
        return {}
    ncols = max(len(r) for r in grid)
    col_hdrs = [""] * ncols
    data_start = 0
    for r_i, row in enumerate(grid[:6]):
        hdr_cnt = sum(1 for c in row if c[0])
        has_st = any(match_state(c[1]) for c in row[:4])
        if has_st and r_i > 0:
            data_start = r_i
            break
        if hdr_cnt >= max(1, len(row) // 2) or r_i == 0:
            for c_i, cell in enumerate(row):
                if c_i < ncols and cell[1]:
                    col_hdrs[c_i] = cell[1]
            data_start = r_i + 1
        else:
            break

    cand_cols = {}
    for c_i, h in enumerate(col_hdrs):
        cm = match_candidate(h, race_cands)
        if cm:
            cand_cols[c_i] = cm
    if not cand_cols:
        return {}

    res = {}
    for row in grid[data_start:]:
        st, st_col = None, -1
        for c_i in range(min(4, len(row))):
            m = match_state(row[c_i][1])
            if m:
                st, st_col = m, c_i
                break
        if not st:
            continue
        scores = {}
        for c_i, cname in cand_cols.items():
            if c_i <= st_col or c_i >= len(row):
                continue
            met = parse_cell_metric(row[c_i][1])
            if met:
                pct, votes, dels = met
                prev = scores.get(cname, [None, None, None])
                if pct is not None and prev[0] is None: prev[0] = pct
                if votes is not None and (prev[1] is None or votes > prev[1]): prev[1] = votes
                if dels is not None and prev[2] is None: prev[2] = dels
                scores[cname] = prev
        if scores:
            has_pct = any(v[0] is not None for v in scores.values())
            has_votes = any(v[1] is not None for v in scores.values())
            if has_pct:
                ranked = sorted(scores.items(), key=lambda kv: (kv[1][0] or 0, kv[1][1] or 0), reverse=True)
            elif has_votes:
                ranked = sorted(scores.items(), key=lambda kv: (kv[1][1] or 0, kv[1][2] or 0), reverse=True)
            else:
                ranked = sorted(scores.items(), key=lambda kv: (kv[1][2] or 0), reverse=True)
            top = ranked[0][1]
            if (top[0] or 0) > 0 or (top[1] or 0) > 0 or (top[2] or 0) > 0:
                top3 = [[k, round(v[0], 1) if v[0] is not None else None, v[1], round(v[2], 1) if v[2] is not None else None] for k, v in ranked[:4]]
                # If a state appears twice (e.g. non-binding primary + binding caucus like NV 2024 R),
                # prefer the contest with a higher winner % (or higher total votes if % missing).
                prev = res.get(st)
                if not prev:
                    res[st] = {"w": ranked[0][0], "top": top3}
                else:
                    p_pct = prev["top"][0][1] or 0
                    n_pct = top3[0][1] or 0
                    if n_pct > p_pct + 15:
                        res[st] = {"w": ranked[0][0], "top": top3}
    return res


def parse_wiki_file(fn, race_cands):
    p = os.path.join(WIKI_DIR, fn)
    if not os.path.exists(p) or os.path.getsize(p) == 0:
        return {}
    txt = open(p, encoding="utf-8").read()
    best = {}
    for tb in extract_tables(txt):
        if sum(1 for nm in ("Alabama", "California", "Florida", "Illinois", "Iowa", "Michigan", "New Hampshire", "New York", "Ohio", "Pennsylvania", "Texas", "Wisconsin") if nm in tb) < 3:
            continue
        r = parse_grid_for_states(parse_wiki_grid(tb), race_cands)
        if len(r) > len(best):
            best = r
    return best


def parse_html_file(fn, race_cands):
    p = os.path.join(HTML_DIR, fn)
    if not os.path.exists(p) or os.path.getsize(p) == 0:
        return {}
    raw = open(p, encoding="utf-8").read()
    parser = HTMLTableParser()
    parser.feed(raw)
    best = {}
    for tb in parser.tables:
        r = parse_grid_for_states(html_table_to_grid(tb), race_cands)
        if len(r) > len(best):
            best = r
    return best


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


def rgb_dist(a, b):
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def is_neutral_gray(rgb):
    r, g, b = rgb
    # White, very light gray, or pure neutral gray (no-contest fill)
    if max(r, g, b) - min(r, g, b) < 12 and r > 170:
        return True
    if r == g == b and r < 20:
        return True
    return False


def extract_legend_colors(wiki_txt, race_cands):
    """Extract {hex: candidate_name} from {{legend0|#hex|Name}} or {{legend|#hex|Name}} in infobox."""
    legs = re.findall(r"\{\{legend0?\|([^|{}]+)\|([^{}|]+)", wiki_txt[:15000], re.I)
    out = {}
    for col, lbl in legs:
        col = col.strip()
        rgb = hex_to_rgb(col)
        if not rgb:
            continue
        lbl = clean_wiki(lbl)
        lbl = re.split(r"[—–\-]", lbl)[0].strip()
        if not lbl or any(x in lbl.lower() for x in ["no primary", "no contest", "not a state", "tie", "unpledged"]):
            continue
        # Match to full candidate name if possible
        matched = None
        for c in race_cands:
            cn = c["n"]
            last = cn.split()[-1].lower()
            if lbl.lower() in cn.lower() or (len(last) >= 3 and last in lbl.lower()):
                matched = cn
                break
        if not matched:
            if "various" in lbl.lower() or "favorite" in lbl.lower() or "other" in lbl.lower():
                matched = "Favorite sons / Others"
            else:
                matched = lbl
        out[col.lower()] = matched
    return out


def parse_conv_svg(svg_path, wiki_txt, race_cands):
    if not os.path.exists(svg_path) or os.path.getsize(svg_path) == 0:
        return {}
    legend = extract_legend_colors(wiki_txt, race_cands)
    if not legend:
        return {}
    leg_rgbs = [(hex_to_rgb(h), nm, h) for h, nm in legend.items() if hex_to_rgb(h)]

    raw = open(svg_path, encoding="utf-8", errors="ignore").read()
    # Parse CSS style classes in <style> blocks if present
    css_fills = {}
    for m in re.finditer(r"\.([A-Za-z0-9_-]+)\s*\{[^}]*fill\s*:\s*(#[0-9a-fA-F]{3,6})", raw):
        css_fills[m.group(1)] = m.group(2).lower()

    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return {}

    def get_fill(el):
        st = el.attrib.get("style", "")
        m = re.search(r"fill\s*:\s*(#[0-9a-fA-F]{3,6})", st)
        if m:
            return m.group(1).lower()
        fl = el.attrib.get("fill", "")
        if fl.startswith("#"):
            return fl.lower()
        cls = el.attrib.get("class", "")
        for c in cls.split():
            if c in css_fills:
                return css_fills[c]
        return None

    res = {}
    # Walk elements; check elements whose id is a 2-letter US state code
    for el in root.iter():
        eid = (el.attrib.get("id") or "").upper()
        if eid not in STATE_ABBRS:
            continue
        fl = get_fill(el)
        if not fl:
            # Check child path
            for ch in el.iter():
                fl = get_fill(ch)
                if fl:
                    break
        if not fl:
            continue
        rgb = hex_to_rgb(fl)
        if not rgb or is_neutral_gray(rgb):
            continue
        # Match nearest legend color
        best_nm, best_d = None, 999
        for lrgb, nm, _ in leg_rgbs:
            d = rgb_dist(rgb, lrgb)
            if d < best_d:
                best_d, best_nm = d, nm
        if best_nm and best_d < 75:
            res[eid] = {"w": best_nm}
    return res


def main():
    prim = json.load(open(PRIM_JSON, encoding="utf-8"))
    maps_out = {}

    for r in prim["races"]:
        y, p, cands, nom = r["y"], r["p"], r["c"], r["nom"]
        key = f"{y}_{p[0]}"
        wfn = f"{y}_{p}_Party_presidential_primaries.wiki"
        wtxt = open(os.path.join(WIKI_DIR, wfn), encoding="utf-8").read() if os.path.exists(os.path.join(WIKI_DIR, wfn)) else ""

        # 1. State primary results from wikitext or rendered HTML
        rp1 = parse_wiki_file(f"Results_of_the_{y}_{p}_Party_presidential_primaries.wiki", cands)
        rp2 = parse_wiki_file(wfn, cands)
        rp3 = parse_html_file(f"{key}.html", cands)
        rp = max([rp1, rp2, rp3], key=len)

        # 2. Convention roll-call results from wikitext table or Commons SVG
        rc_tbl = parse_wiki_file(f"{y}_{p}_National_Convention.wiki", cands) if y <= 1980 else {}
        rc_svg = parse_conv_svg(os.path.join(SVG_DIR, f"{key}.svg"), wtxt, cands) if y <= 1972 else {}
        rc = rc_tbl if len(rc_tbl) >= 35 else (rc_svg if len(rc_svg) >= len(rc_tbl) else rc_tbl)

        # 3. For uncontested modern incumbent sweeps (1972 R, 1984 R, 1996 D, 2004 R) with few parsed rows,
        # check if the race was completely uncontested (nominee >= 85% and no rival >= 10%)
        real_c = [c for c in cands if not c.get("x") and not c.get("late")]
        nom_c = next((c for c in real_c if c["n"] == nom), None)
        uncontested_modern = (
            y >= 1972 and nom_c and (nom_c.get("pct") or 0) >= 85 and
            len([c for c in real_c if (c.get("pct") or 0) >= 10]) <= 1
        )
        uncontested_fill = False
        if uncontested_modern and len(rp) < 25:
            rp = {st: {"w": nom} for st in sorted(STATE_ABBRS)}
            uncontested_fill = True

        # Build candidate color map
        cols = {}
        # First from primaries.json infobox colors
        for c in cands:
            if c.get("col") and len(c["col"]) in (4, 7):
                cols[c["n"]] = c["col"]
        # Second from Wikipedia legend0 colors
        for hx, nm in extract_legend_colors(wtxt, cands).items():
            if nm not in cols:
                cols[nm] = hx
        # Assign fallback distinct colors for any remaining winners
        used_c = set(v.lower() for v in cols.values())
        pi = 0
        all_winners = set()
        for src in (rp, rc):
            for v in src.values():
                all_winners.add(v["w"])
        for nm in [c["n"] for c in cands] + sorted(all_winners):
            if nm not in cols:
                if "favorite" in nm.lower() or "other" in nm.lower():
                    cols[nm] = "#916f6f"
                else:
                    while pi < len(PALETTE) and PALETTE[pi].lower() in used_c:
                        pi += 1
                    cols[nm] = PALETTE[pi % len(PALETTE)]
                    used_c.add(cols[nm].lower())
                    pi += 1

        entry = {"cols": cols}
        if rp:
            entry["prim"] = rp
        if rc:
            entry["conv"] = rc
        if uncontested_fill:
            entry["uncontested"] = 1
        if key == "1964_D":
            entry["prim"]["DC"] = {"w": "Unpledged", "top": [["Unpledged", 100.0, None, None]]}
            entry["prim"]["ND"] = {"w": "Unpledged", "top": [["Unpledged", 100.0, None, None]]}
            entry["cols"]["Unpledged"] = "#999999"
            entry["note"] = "LBJ won 17.8% directly under his own name; ~70% went to pro-Johnson favorite-son stand-ins (Pat Brown in CA, John Reynolds in WI, Matthew Welsh in IN, Daniel Brewster in MD, Albert Porter in OH) and unpledged slates. State results include Johnson surrogates."
        maps_out[key] = entry

    out_path = os.path.join(SITE, "data", "primaries_maps.json")
    json.dump({"maps": maps_out}, open(out_path, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
    print(f"Wrote {out_path} ({os.path.getsize(out_path)//1024} KB)")

    # Print coverage summary
    p_cnt = sum(1 for v in maps_out.values() if len(v.get("prim", {})) >= 8)
    c_cnt = sum(1 for v in maps_out.values() if len(v.get("conv", {})) >= 30)
    print(f"Coverage: {p_cnt}/58 races with >=8 primary states; {c_cnt} races with full convention maps.")
    for k in sorted(maps_out.keys(), reverse=True):
        v = maps_out[k]
        print(f"  {k}: prim={len(v.get('prim',{})):2d} | conv={len(v.get('conv',{})):2d} {'(uncontested)' if v.get('uncontested') else ''}")


if __name__ == "__main__":
    main()
