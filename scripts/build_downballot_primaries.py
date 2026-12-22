"""Build Senate and Governor primary JSONs (statewide + county results) from cached Wikipedia pages & Commons SVGs.

Usage:
    python -I -X utf8 scripts/build_downballot_primaries.py <site_dir> <cache_dir> [--years 2024 ...]

Reads:
    <cache_dir>/wiki/<kind>_<year>_<ST>[_sp].wiki
    <cache_dir>/svg/<filename>.svg
    <site_dir>/data/geo.json
Writes:
    <site_dir>/data/prim_races/index.json
    <site_dir>/data/prim_races/sen_<year>.json
    <site_dir>/data/prim_races/gov_<year>.json
"""
import argparse
import collections
import difflib
import glob
import json
import math
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import racewiki as W
import racemaps as RM

STATES = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA",
    "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE", "District of Columbia": "DC",
    "Florida": "FL", "Georgia": "GA", "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL",
    "Indiana": "IN", "Iowa": "IA", "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA",
    "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN",
    "Mississippi": "MS", "Missouri": "MO", "Montana": "MT", "Nebraska": "NE", "Nevada": "NV",
    "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM", "New York": "NY",
    "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK", "Oregon": "OR",
    "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD",
    "Tennessee": "TN", "Texas": "TX", "Utah": "UT", "Vermont": "VT", "Virginia": "VA",
    "Washington": "WA", "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY",
}
ABBR_TO_NAME = {v: k for k, v in STATES.items()}

CT_LEGACY_TO_PR = {
    "09003": ["09110"], "09001": ["09120", "09190"], "09007": ["09130"],
    "09009": ["09140", "09170"], "09015": ["09150"], "09005": ["09160"], "09011": ["09180"],
}
CT_NAME_TO_LEGACY = {
    "fairfield": "09001", "hartford": "09003", "litchfield": "09005", "middlesex": "09007",
    "newhaven": "09009", "newlondon": "09011", "tolland": "09013", "windham": "09015",
}


def key(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\bsaint\b", "st", s).replace("ste.", "ste").replace("&", " and ")
    s = re.sub(r"\s+(county|parish|borough|census area|city and borough|municipality|municipio|planning region)$", "", s.strip())
    return re.sub(r"[^a-z]", "", s)


def surname(n):
    n = unicodedata.normalize("NFKD", (n or "").split("/")[0]).encode("ascii", "ignore").decode()
    n = re.sub(r"\([^)]*\)", "", n)
    n = re.sub(r"\b(Democratic|Republican|Independent|Libertarian|Party|Incumbent|Write-in|Other|Others|Tie)\b", "", n, flags=re.I)
    w = [x for x in re.sub(r"[^A-Za-z ]", " ", n).upper().split() if x not in ("JR", "SR", "II", "III", "IV", "DR", "REV")]
    return w[-1] if w else ""


def same_person(a, b):
    if not a or not b:
        return False
    ka, kb = key(a), key(b)
    if ka and kb and (ka == kb or (len(ka) >= 4 and ka in kb) or (len(kb) >= 4 and kb in ka)):
        return True
    sa, sb = surname(a), surname(b)
    if not sa or not sb:
        return False
    return sa == sb or (len(sa) >= 4 and len(sb) >= 4 and difflib.SequenceMatcher(None, sa, sb).ratio() >= 0.82)


def clean_cand_name(s):
    s = W.plain(s or "").split("\n")[0].strip()
    s = re.sub(r"\s*\((?:incumbent|withdrawn|write-in|write in|disqualified|eliminated)\)\s*$", "", s, flags=re.I).strip()
    s = re.sub(r"\s+", " ", s)
    return s


def iter_templates(text, prefix_re):
    """Yield (start, end, body) for brace-balanced {{...}} templates matching prefix_re."""
    for m in re.finditer(prefix_re, text, re.I):
        i = m.start()
        j = i
        depth = 0
        while j < len(text):
            if text.startswith("{{", j):
                depth += 1
                j += 2
            elif text.startswith("}}", j):
                depth -= 1
                j += 2
                if depth == 0:
                    yield i, j, text[i + 2:j - 2]
                    break
            else:
                j += 1


def split_top_pipes(s):
    """Split template body on top-level '|' outside nested {{ }} and [[ ]]."""
    parts, cur, depth = [], [], 0
    i = 0
    while i < len(s):
        if s.startswith("{{", i) or s.startswith("[[", i):
            depth += 1
            cur.append(s[i:i + 2])
            i += 2
        elif s.startswith("}}", i) or s.startswith("]]", i):
            depth = max(0, depth - 1)
            cur.append(s[i:i + 2])
            i += 2
        elif s[i] == "|" and depth == 0:
            parts.append("".join(cur))
            cur = []
            i += 1
        else:
            cur.append(s[i])
            i += 1
    parts.append("".join(cur))
    return parts


def parse_kv(parts):
    kv = {}
    for p in parts[1:]:
        if "=" in p:
            k, v = p.split("=", 1)
            kv[k.strip().lower()] = v.strip()
    return kv


def parse_all_election_boxes(text):
    """Brace-balanced parser for all {{Election box begin...}} ... {{Election box end}} blocks."""
    tx = W.strip_refs(text)
    out = []
    begins = list(iter_templates(tx, r"\{\{\s*Election box begin"))
    ends = list(re.finditer(r"\{\{\s*Election box end\b[^}]*\}\}", tx, re.I))
    end_starts = [e.start() for e in ends]

    for bi, (bs, be, bbody) in enumerate(begins):
        # Find the first Election box end after be (and before next begin if any)
        next_b = begins[bi + 1][0] if bi + 1 < len(begins) else len(tx)
        end_pos = next((ep for ep in end_starts if be <= ep < next_b), None)
        if end_pos is None:
            continue
        bkv = parse_kv(split_top_pipes(bbody))
        title = W.plain(bkv.get("title", ""))
        chunk = tx[be:end_pos]
        cands = []
        tot_votes = None
        for _, _, tbody in iter_templates(chunk, r"\{\{\s*Election box "):
            parts = split_top_pipes(tbody)
            tname = parts[0].strip().lower()
            kv = parse_kv(parts)
            if "candidate" in tname:
                v_s = W.num(kv.get("votes", ""))
                if v_s is None or "%" in v_s:
                    continue
                nm = clean_cand_name(kv.get("candidate", ""))
                if not nm:
                    continue
                pct_s = W.num(kv.get("percentage", ""))
                pct = float(pct_s.rstrip("%")) if pct_s else None
                party = W.pcode(kv.get("party", ""))
                cands.append([nm, party, int(float(v_s)), pct])
            elif "total" in tname:
                v_s = W.num(kv.get("votes", ""))
                if v_s and "%" not in v_s:
                    tot_votes = int(float(v_s))
        if cands:
            s_v = sum(c[2] for c in cands)
            tot = max(tot_votes or 0, s_v)
            if tot > 0:
                for c in cands:
                    if c[3] is None:
                        c[3] = round(100.0 * c[2] / tot, 1)
                    else:
                        c[3] = round(c[3], 1)
            cands.sort(key=lambda x: -x[2])
            sec = W.section_at(tx, bs)
            out.append({"title": title, "sec": sec, "pos": bs, "end": end_pos, "c": cands, "t": tot})
    return out


def classify_primary_section(sec, title=""):
    """Return (party_code, runoff, special) or None if not a primary result."""
    top = sec.split(" / ")[0] if sec else ""
    comb = (sec + " / " + title).lower()
    # Reject general election, county conventions, endorsements, fundraising, polling
    if "general" in top and "primary" not in top:
        return None
    if re.search(r"general election|county convention|state convention|district convention|ward convention|endorsement|fundrais|polling|debate|caucus poll", comb):
        if "primary" not in title.lower():
            return None
    # Reject local county party conventions (e.g., NJ Monmouth County Democratic Convention)
    if re.search(r"\bcounty\b.*\bconvention\b", title.lower()):
        return None
    # Reject minor parties (Libertarian, Green, Constitution, Forward, Independent, Progressive) unless top-two/blanket
    if re.search(r"\b(libertarian|green|constitution|forward|working families|peace and freedom|socialist|legal marijuana|american independent|progressive|liberty union|mountain|reform|natural law|approval voting)\b", top):
        return None
    if not re.search(r"primar|jungle|blanket|top-two|top two|runoff|run-off|nonpartisan", comb):
        return None
    ro = 1 if re.search(r"runoff|run-off|second round", comb) else 0
    sp = 1 if re.search(r"\bspecial\b", comb) else 0
    if re.search(r"blanket|jungle|top-two|top two|nonpartisan|all-party", comb):
        return ("T", ro, sp)
    if re.search(r"republican", top) or ("republican" in title.lower() and "democratic" not in title.lower()):
        return ("R", ro, sp)
    if re.search(r"democrat|dfl", top) or ("democrat" in title.lower() and "republican" not in title.lower()):
        return ("D", ro, sp)
    # Top-level "Primary election" with mixed D & R candidates -> Top-two/Blanket
    if "primary" in top:
        return ("T", ro, sp)
    return None


def parse_primary_legend(cap):
    """Enhanced Wikimedia caption legend parser: supports both '''Name''' and {{collapsible list|title={{legend|#hex|Name}}|...}}."""
    cap = W.strip_refs(cap or "")
    out = {}

    # 1. Handle {{collapsible list | title = {{legend|#hex|Name}} | {{legend|#hex|40–50%}} ... }}
    for _, _, body in iter_templates(cap, r"\{\{\s*(?:collapsible list|collapsed list|hidden)"):
        parts = split_top_pipes(body)
        who = None
        # Check title= parameter
        for p in parts[1:]:
            if "=" in p:
                k, v = p.split("=", 1)
                if k.strip().lower() == "title":
                    # May contain {{legend|#hex|Candidate}} or plain/bold text
                    lm = re.search(r"\{\{\s*(?:legend0|legend|legend inline|color box)\s*\|\s*(#?[0-9A-Fa-f]{3,6})\s*\|([^{}]*?)\}\}", v, re.I)
                    if lm:
                        who = W.plain(lm.group(2).split("|")[0]).strip().rstrip(":").strip()
                    else:
                        who = W.plain(v).strip().rstrip(":").strip()
                    if who and re.search(r"\b(tie|no vote|n/?a|map legend|legend|results|key|counties|county results)\b", who, re.I):
                        who = None
                    break
        # Now parse every {{legend...}} inside this collapsible list
        for lm in re.finditer(r"\{\{\s*(?:legend0|legend|legend inline|color box)\s*\|\s*(#?[0-9A-Fa-f]{3,6})\s*\|([^{}]*?)\}\}", body, re.I):
            c = RM.norm(lm.group(1))
            lab = W.plain(lm.group(2).split("|")[0]).strip()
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
            # Check if lab itself names a candidate (e.g., "White—20–30%" or "Wicker: 40–50%")
            rest = re.sub(r"[\d.%–—\-<>≥=+]+", " ", lab).strip(" :—-")
            cand_who = who
            if re.search(r"\b(tie|no vote|no data|n/?a)\b", lab, re.I):
                cand_who = None
            elif rest and len(rest) >= 2 and not re.search(r"^(under|over|less|more|than|to|or|pct|percent)$", rest, re.I):
                cand_who = rest
            if lo is not None:
                out[c] = (cand_who, lo, hi)
            elif cand_who and c not in out:
                out[c] = (cand_who, None, None)

    # 2. Also run standard racemaps.legend() for non-collapsible legends, merging any missing colors
    std = RM.legend(cap)
    for c, val in std.items():
        if c not in out or (out[c][1] is None and val[1] is not None):
            out[c] = val
    return out


def extract_file_blocks(text):
    """Extract [[File:...|...]] blocks with nested [[...]] / {{...}} properly balanced."""
    tx = W.strip_refs(text)
    out = []
    for m in re.finditer(r"\[\[(?:File|Image):([^|\]]+\.svg)", tx, re.I):
        i = m.start()
        j = i + 2
        depth = 1
        while j < len(tx) and depth > 0:
            if tx.startswith("[[", j):
                depth += 1
                j += 2
            elif tx.startswith("]]", j):
                depth -= 1
                j += 2
            else:
                j += 1
        full = tx[i:j]
        fname = m.group(1).strip().replace("_", " ")
        # Caption is everything after the last top-level pipe inside [[File:...|thumb|...|CAPTION]]
        inner = full[2:-2]
        parts = split_top_pipes(inner)
        cap = parts[-1] if len(parts) > 1 else ""
        sec = W.section_at(tx, i)
        out.append({"file": fname, "cap": cap, "sec": sec, "pos": i})
    return out


def parse_primary_county_tables(text):
    """Find county-level vote tables inside primary sections."""
    tx = W.strip_refs(text)
    out = []
    for m in re.finditer(r"^\{\|.*?^\|\}", tx, re.M | re.S):
        sec = W.section_at(tx, m.start())
        cls = classify_primary_section(sec)
        if cls is None:
            continue
        tbl = m.group(0)
        rows = W.table_rows(tbl)
        if len(rows) < 4:
            continue
        while len(rows) > 3 and len(rows[0]) == 1 and (W.span(rows[0][0][1], "colspan") > 2 or not re.search(W.AREA, W.plain(rows[0][0][2]), re.I)):
            rows = rows[1:]
        first = rows[0]
        if not first or not re.search(W.AREA, W.plain(first[0][2]), re.I):
            continue
        # Header grid (same logic as racewiki.county_tables)
        hdr_rows = []
        for r in rows:
            if (all(c[0] for c in r) or (r is rows[0] or hdr_rows) and len(hdr_rows) < 3 and not re.search(r"\[\[", "".join(c[2] for c in r[:1]))) and not any(re.search(r"\d{2,}", W.plain(c[2]).replace(",", "")) for c in r[1:]):
                hdr_rows.append(r)
            else:
                break
        if not hdr_rows:
            continue
        ncol = sum(W.span(a, "colspan") for _, a, _ in hdr_rows[0])
        grid = [[None] * ncol for _ in hdr_rows]
        for ri, r in enumerate(hdr_rows):
            ci = 0
            for _, a, c in r:
                while ci < ncol and grid[ri][ci] is not None:
                    ci += 1
                cs, rs = W.span(a, "colspan"), W.span(a, "rowspan")
                for dr in range(rs):
                    for dc in range(cs):
                        if ri + dr < len(grid) and ci + dc < ncol:
                            grid[ri + dr][ci + dc] = (a, c)
                ci += cs
        # Identify candidate vote columns
        cand_cols = []  # (col_idx, cand_name)
        seen_names = set()
        for ci in range(1, ncol):
            top_txt = W.plain((grid[0][ci] or ("", ""))[1]).split("\n")[0].strip()
            bot_txt = W.plain((grid[-1][ci] or ("", ""))[1]).split("\n")[0].strip() if len(grid) > 1 else ""
            if not top_txt or re.search(r"^(total|margin|turnout|ballots|precincts|#|%)$", top_txt, re.I):
                continue
            if len(grid) > 1 and re.search(r"^%|percent|share", bot_txt, re.I):
                continue
            if top_txt in seen_names:
                continue
            # Check if column values in data rows look like integer votes (not %)
            sample_vals = []
            for r in rows[len(hdr_rows):len(hdr_rows) + 8]:
                if ci < len(r):
                    v = W.num(r[ci][2])
                    if v is not None:
                        sample_vals.append(v)
            if sample_vals and not any("%" in v for v in sample_vals):
                seen_names.add(top_txt)
                cand_cols.append((ci, clean_cand_name(top_txt)))
        if len(cand_cols) < 1:
            continue
        data_rows = []
        for r in rows[len(hdr_rows):]:
            if not r:
                continue
            lab = W.plain(r[0][2]).split("\n")[0].strip()
            if not lab or re.search(r"^(total|statewide|grand total|summary|all counties)", lab, re.I):
                continue
            lm = re.search(r"\[\[([^|\]]+)", r[0][2])
            link = lm.group(1).strip() if lm else ""
            vals = []
            ok = False
            for ci, _ in cand_cols:
                if ci < len(r):
                    v = W.num(r[ci][2])
                    if v is not None and "%" not in v:
                        vals.append(int(float(v)))
                        ok = True
                    else:
                        vals.append(0)
                else:
                    vals.append(0)
            if ok and sum(vals) > 0:
                data_rows.append((lab, link, vals))
        if len(data_rows) >= 2:
            out.append({"cls": cls, "sec": sec, "cands": [nm for _, nm in cand_cols], "rows": data_rows})
    return out


def safe_svg_name(fname):
    return re.sub(r'[\\/:*?"<>|]', "_", fname.replace(" ", "_"))


def build_geo_index(site_dir):
    geo = json.load(open(os.path.join(site_dir, "data", "geo.json"), encoding="utf-8"))
    sfips = {g["properties"]["i"]: g["properties"]["n"] for g in geo["objects"]["states"]["geometries"]}
    po2f = {STATES[n]: f for f, n in sfips.items() if n in STATES}
    f2po = {f: s for s, f in po2f.items()}

    cty = collections.defaultdict(dict)
    cset = collections.defaultdict(set)
    for g in geo["objects"]["counties"]["geometries"]:
        f, n = g["properties"]["i"], g["properties"]["n"]
        cset[f[:2]].add(f)
        k = key(n)
        if n.lower().endswith(" city") and not n.lower().endswith("county"):
            cty[f[:2]][k] = f
            cty[f[:2]].setdefault(key(n[:-5]) + "@city", f)
        else:
            cty[f[:2]][k] = f

    alias = {
        "46": {"shannon": "46102"},
        "29": {"kansascity": "29095"},
        "12": {"dade": "12086"},
        "51": {"bedford": "51019"},
        "24": {"baltimorecity": "24510"},
        "29": {"stlouiscity": "29510", "kansascity": "29095"},
    }

    # County centroids for spatial SVG matching
    tr = geo["transform"]
    arcs = []
    for a in geo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in a:
            x += dx
            y += dy
            pts.append((x * tr["scale"][0] + tr["translate"][0], y * tr["scale"][1] + tr["translate"][1]))
        arcs.append(pts)
    cent = collections.defaultdict(dict)
    for g in geo["objects"]["counties"]["geometries"]:
        rings = g["arcs"] if g["type"] == "Polygon" else [r for p in g["arcs"] for r in p]
        pts = [p for r in rings for i in r for p in (arcs[i] if i >= 0 else arcs[~i])]
        if not pts:
            continue
        lon = (min(p[0] for p in pts) + max(p[0] for p in pts)) / 2
        lat = (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2
        cent[g["properties"]["i"][:2]][g["properties"]["i"]] = (lon, lat)
    for sf, d in cent.items():
        cos_k = math.cos(math.radians(sum(v[1] for v in d.values()) / len(d)))
        cent[sf] = {f: (v[0] * cos_k, v[1]) for f, v in d.items()}

    return po2f, f2po, cty, cset, alias, cent


def lookup_fips(sf, lab, link, cty, cset, alias):
    d = cty.get(sf, {})
    name = link.split(",")[0].strip() if link and "," in link else lab
    name = re.sub(r"\s*\(.*\)$", "", name)
    is_city = bool(re.search(r"\bcity\b", lab + " " + link, re.I)) or (link and not re.search(r"county|parish|borough|census|municipality", link, re.I) and "," in link)
    if is_city and key(re.sub(r"\s+city$", "", name, flags=re.I)) + "@city" in d:
        return [d[key(re.sub(r"\s+city$", "", name, flags=re.I)) + "@city"]]
    for cand in (name, lab, re.sub(r"\s+city$", "", lab, flags=re.I)):
        k = key(cand)
        if sf == "09" and k in CT_NAME_TO_LEGACY:
            return [f for f in CT_LEGACY_TO_PR.get(CT_NAME_TO_LEGACY[k], []) if f in cset[sf]]
        if k in d:
            return [d[k]]
        if k in alias.get(sf, {}):
            return [alias[sf][k]]
    return []


def map_svg_fips(sf, lab, cty, cset, alias, state_name):
    s = (lab or "").strip()
    m = re.fullmatch(r"(?i)(?:c|fips|county|cty|id)?[_ -]?(\d{5})", s)
    if m:
        f5 = m.group(1)
        if f5 in CT_LEGACY_TO_PR:
            return [f for f in CT_LEGACY_TO_PR[f5] if f in cset[sf]]
        if f5 in cset[sf]:
            return [f5]
    m = re.fullmatch(r"(?i)(?:c|fips|county|cty)[_ -]?(\d{3})", s)
    if m and sf + m.group(1) in cset[sf]:
        return [sf + m.group(1)]
    if re.fullmatch(r"(?i)(path|g|svg|layer|polygon|rect|use|text|tspan)[_ -]?\d+[-\d]*", s):
        return []
    for v in RM.id_variants(s, state_name):
        res = lookup_fips(sf, v, "", cty, cset, alias)
        if res:
            return res
    return []


def read_svg_county_bands(svg_path, cap, sf, state_name, sw_cands, cty, cset, alias, cent):
    """Parse a Wikimedia county primary SVG using caption legend -> {fips: [candIdx, lo, hi]}."""
    leg = parse_primary_legend(cap)
    if not leg:
        return None
    raw = open(svg_path, "rb").read()
    # Normalize rgb(r, g, b) fills (e.g. Fabric.js / YAPms SVGs) to #rrggbb so racemaps.svg_fills reads them
    raw = re.sub(
        rb"rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)",
        lambda m: ("#%02x%02x%02x" % (min(255, int(m.group(1))), min(255, int(m.group(2))), min(255, int(m.group(3))))).encode("ascii"),
        raw,
    )
    shapes = RM.svg_fills(raw)
    if not shapes:
        return None

    # Resolve each shape's color against legend
    colored = []
    for ls, col, at in shapes:
        ent = RM.resolve(col, leg)
        if ent is not None:
            colored.append((ls, ent, at))
    if not colored:
        return None

    # Map legend candidate names to indices in sw_cands (or add if extra)
    c_names = [c[0] for c in sw_cands]

    def cand_idx(who):
        if who is None:
            return -1  # Tie
        for i, nm in enumerate(c_names):
            if same_person(who, nm):
                return i
        # Partial token match
        wl = who.lower().strip()
        for i, nm in enumerate(c_names):
            if wl in nm.lower() or nm.lower().split()[-1] == wl:
                return i
        return None

    # Try matching shapes by ID/label first
    by_id = {}
    for ls, ent, _ in colored:
        who, lo, hi = ent
        ci = cand_idx(who)
        if ci is None:
            continue
        for lab in ls:
            fs = map_svg_fips(sf, lab, cty, cset, alias, state_name)
            if fs:
                for f in fs:
                    by_id[f] = [ci, lo, hi]
                break

    total_st = len(cset[sf])
    matched = by_id
    if len(by_id) < max(3, int(0.65 * total_st)):
        # Try spatial matching of all colored shapes with centroids
        pts = [(i, at) for i, (_, _, at) in enumerate(colored) if at is not None]
        if len(pts) >= 3 and sf in cent:
            pmap = RM.match_by_place([p[1] for p in pts], cent[sf])
            by_pos = {}
            for pi, f in pmap.items():
                orig_i = pts[pi][0]
                who, lo, hi = colored[orig_i][1]
                ci = cand_idx(who)
                if ci is not None:
                    by_pos[f] = [ci, lo, hi]
            if len(by_pos) > len(matched):
                matched = by_pos

    if not matched:
        return None
    # Coverage check: at least 60% of state's counties (or 2+ for tiny states like DE/RI/HI)
    min_req = min(total_st, max(2, int(0.60 * total_st)))
    if len(matched) < min_req:
        return None
    # Sanity check: statewide winner (index 0) should win at least 1 county
    if not any(v[0] == 0 for v in matched.values()):
        return None
    return matched


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("site_dir")
    ap.add_argument("cache_dir")
    ap.add_argument("--years", nargs="+", type=int, default=None)
    args = ap.parse_args()

    po2f, f2po, cty, cset, alias, cent = build_geo_index(args.site_dir)
    wiki_dir = os.path.join(args.cache_dir, "wiki")
    svg_dir = os.path.join(args.cache_dir, "svg")
    out_dir = os.path.join(args.site_dir, "data", "prim_races")
    os.makedirs(out_dir, exist_ok=True)

    by_bucket = collections.defaultdict(list)  # (kind, year) -> list of primary race dicts
    stats = collections.Counter()

    for fn in sorted(glob.glob(os.path.join(wiki_dir, "*.wiki"))):
        base = os.path.basename(fn)
        m = re.match(r"([sg])_(\d{4})_([A-Z]{2})(_sp)?\.wiki$", base)
        if not m:
            continue
        kind, year, st, sp_flag = m.group(1), int(m.group(2)), m.group(3), 1 if m.group(4) else 0
        if args.years and year not in args.years:
            continue
        sf = po2f.get(st)
        if not sf:
            continue
        raw_text = open(fn, encoding="utf-8").read()
        tm = re.match(r"<!-- TITLE: (.*?) -->", raw_text)
        wiki_title = tm.group(1).strip() if tm else ""

        # 1. Parse all primary Election boxes
        all_boxes = parse_all_election_boxes(raw_text)
        prim_races = {}  # (sp, party, ro) -> race dict
        for b in all_boxes:
            cls = classify_primary_section(b["sec"], b["title"])
            if cls is None:
                continue
            party, ro, sp_b = cls
            sp = 1 if (sp_flag or sp_b) else 0
            # If party is "T" (blanket/jungle) verify whether candidates are all one party
            cand_parties = {c[1] for c in b["c"] if c[1] in ("D", "R")}
            if party == "T" and len(cand_parties) == 1 and not re.search(r"blanket|jungle|top-two|nonpartisan", (b["sec"] + " " + b["title"]).lower()):
                party = next(iter(cand_parties))
            rk = (sp, party, ro)
            # Keep the box with highest total votes (avoids county-level endorsement boxes)
            if rk not in prim_races or b["t"] > prim_races[rk]["t"]:
                prim_races[rk] = {
                    "s": st, "sp": sp, "p": party, "ro": ro,
                    "title": b["title"], "sec": b["sec"],
                    "c": b["c"][:8], "t": b["t"],
                    "mode": "none", "cty": {},
                    "wiki": wiki_title,
                    "src": f"Wikipedia: {wiki_title}" if wiki_title else "Wikipedia (CC BY-SA 4.0)",
                }

        # 2. Match exact county vote tables from the page
        cty_tables = parse_primary_county_tables(raw_text)
        for ct in cty_tables:
            party, ro, sp_t = ct["cls"]
            sp = 1 if (sp_flag or sp_t) else 0
            rk = (sp, party, ro)
            race = prim_races.get(rk)
            if not race:
                # Try matching regardless of sp
                race = next((v for (s2, p2, r2), v in prim_races.items() if p2 == party and r2 == ro), None)
            if not race:
                continue
            # Map table candidate columns to race["c"] indices
            col_to_ci = []
            for nm in ct["cands"]:
                ci = next((i for i, rc in enumerate(race["c"]) if same_person(nm, rc[0])), None)
                col_to_ci.append(ci)
            if not any(ci == 0 for ci in col_to_ci):
                continue
            mapped = {}
            win_sum = 0
            for lab, link, vals in ct["rows"]:
                fs = lookup_fips(sf, lab, link, cty, cset, alias)
                if not fs:
                    continue
                by_ci = collections.defaultdict(int)
                for v, ci in zip(vals, col_to_ci):
                    if ci is not None:
                        by_ci[ci] += v
                tot = sum(by_ci.values())
                if tot <= 0:
                    continue
                win_sum += by_ci.get(0, 0)
                ranked = sorted(by_ci.items(), key=lambda x: -x[1])
                top3 = [[ci, v, round(100.0 * v / tot, 1)] for ci, v in ranked[:4]]
                for f in fs:
                    mapped[f] = [top3[0][0], top3[0][2], tot, top3]
            # Validate against statewide winner votes
            sw_win = race["c"][0][2]
            ratio = win_sum / sw_win if sw_win else 0
            if len(mapped) >= min(len(cset[sf]), 2) and 0.75 <= ratio <= 1.05:
                race["mode"] = "votes"
                race["cty"] = mapped
                race["src"] = f"Wikipedia county table: {wiki_title} (CC BY-SA 4.0)"
                stats["exact_table"] += 1

        # 3. For races still without county data, match cached Wikimedia Commons primary county SVGs
        fblocks = extract_file_blocks(raw_text)
        for rk, race in prim_races.items():
            if race["mode"] != "none":
                continue
            sp, party, ro = rk
            # Find candidate SVG file blocks matching this race's section/party/runoff
            best_svg = None
            for fb in fblocks:
                fl = fb["file"].lower()
                if re.search(r"precinct|ward|district|municipality|town|logo|flag|seal|portrait", fl) and not re.search(r"county|parish|borough", fl):
                    continue
                fcls = classify_primary_section(fb["sec"], fb["file"])
                if fcls is None:
                    continue
                fp, fro, fsp = fcls
                if fp != party or fro != ro:
                    continue
                svg_path = os.path.join(svg_dir, safe_svg_name(fb["file"]))
                if not os.path.exists(svg_path):
                    continue
                res = read_svg_county_bands(svg_path, fb["cap"], sf, ABBR_TO_NAME[st], race["c"], cty, cset, alias, cent)
                if res and (best_svg is None or len(res) > len(best_svg[1])):
                    best_svg = (fb["file"], res)
            if best_svg:
                race["mode"] = "band"
                race["cty"] = best_svg[1]
                race["src"] = f"Wikimedia Commons county map: {best_svg[0]} (CC BY-SA 4.0)"
                stats["svg_band"] += 1
            else:
                stats["state_only"] += 1

        for race in sorted(prim_races.values(), key=lambda x: (x["s"], x["sp"], x["p"], x["ro"])):
            # Clean internal fields
            race.pop("sec", None)
            by_bucket[(kind, year)].append(race)
            stats[f"{kind}_total"] += 1

    # Write per-year JSONs and update index.json (merging with any existing years not rebuilt)
    idx_path = os.path.join(out_dir, "index.json")
    index = json.load(open(idx_path, encoding="utf-8")) if os.path.exists(idx_path) else {"senate": {}, "governor": {}}

    for (kind, year), races in sorted(by_bucket.items()):
        # Deduplicate across combined regular+special Wikipedia pages (e.g. CA 2024)
        dedup = {}
        rank_mode = {"votes": 2, "band": 1, "none": 0}
        for r in races:
            dk = (r["s"], r["sp"], r["p"], r["ro"])
            prev = dedup.get(dk)
            if prev is None or (rank_mode[r["mode"]], len(r["cty"]), r["t"]) > (rank_mode[prev["mode"]], len(prev["cty"]), prev["t"]):
                dedup[dk] = r
        races = sorted(dedup.values(), key=lambda x: (x["s"], x["sp"], x["p"], x["ro"]))
        office = "senate" if kind == "s" else "governor"
        fname = f"{'sen' if kind == 's' else 'gov'}_{year}.json"
        outp = os.path.join(out_dir, fname)
        json.dump({"office": office, "year": year, "races": races},
                  open(outp, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
        n_votes = sum(1 for r in races if r["mode"] == "votes")
        n_band = sum(1 for r in races if r["mode"] == "band")
        n_states = len({r["s"] for r in races})
        index[office][str(year)] = {
            "file": fname, "races": len(races), "states": n_states,
            "cty_votes": n_votes, "cty_band": n_band,
        }
        print(f"{fname:14s}: {len(races):3d} primaries across {n_states:2d} states | exact county tables: {n_votes:2d}, SVG county bands: {n_band:2d}, state-only: {len(races)-n_votes-n_band:2d} ({os.path.getsize(outp)//1024} KB)")

    json.dump(index, open(idx_path, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
    print("Stats:", dict(stats))


if __name__ == "__main__":
    main()
