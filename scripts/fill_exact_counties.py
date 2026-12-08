"""Fill exact county-level U.S. Senate and Gubernatorial election results (1914-2025).

Upgrades races that currently have no county data or only SVG map color-band estimates ("m": 1)
to exact official county vote counts, while NEVER overwriting existing verified exact county
counts from MEDSL or Wikipedia.

Sources:
  1. Algara & Amlani (2021), Harvard Dataverse doi:10.7910/DVN/DGUMFI (CC0 1.0):
     - dataverse_shareable_us_senate_county_returns_1908_2020.Rdata
     - dataverse_shareable_gubernatorial_county_returns_1865_2020.Rdata
     Marked with "a": 1 in output county race objects.
  2. Wikipedia election pages (CC BY-SA 4.0) parsed with balanced-table extraction for
     remaining gaps (e.g. 2020 CO Senate, 2020 GA Senate regular/special/runoffs,
     2023 LA Gov, 2023 MS Gov, 2012 UT Gov, 1967 MS Gov). Marked with "w": 1.
  3. MIT Election Data and Science Lab (MEDSL, CC0), 2022-elections-official:
     - 2022-ma-local-precinct-general.zip (2022 MA Governor).

Usage:
  python scripts/fill_exact_counties.py <raw_dir> <site_dir> [--dry-run]
"""
import collections
import csv
import difflib
import glob
import io
import json
import os
import re
import sys
import unicodedata
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rdata
import racewiki as W

RAW = sys.argv[1]
SITE = sys.argv[2]
DRY = "--dry-run" in sys.argv[3:]
CONG = os.path.join(SITE, "data", "cong")

geo = json.load(open(os.path.join(SITE, "data", "geo.json"), encoding="utf-8"))
GEO_FIPS = {g["properties"]["i"] for g in geo["objects"]["counties"]["geometries"]}
ST_CTY_COUNT = collections.Counter(f[:2] for f in GEO_FIPS)
STATES = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA",
    "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE", "Florida": "FL", "Georgia": "GA",
    "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA",
    "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD",
    "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN", "Mississippi": "MS", "Missouri": "MO",
    "Montana": "MT", "Nebraska": "NE", "Nevada": "NV", "New Hampshire": "NH", "New Jersey": "NJ",
    "New Mexico": "NM", "New York": "NY", "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH",
    "Oklahoma": "OK", "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC",
    "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX", "Utah": "UT", "Vermont": "VT",
    "Virginia": "VA", "Washington": "WA", "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY",
}
SNAME = {v: k for k, v in STATES.items()}
SFIPS = {g["properties"]["i"]: g["properties"]["n"] for g in geo["objects"]["states"]["geometries"]}
PO2F = {STATES[n]: f for f, n in SFIPS.items() if n in STATES}

# Historical renamed/merged county FIPS -> modern geo.json FIPS
FIPS_MAP = {
    "46113": "46102",  # Shannon -> Oglala Lakota, SD
    "46133": "46102",  # Washington -> Shannon -> Oglala Lakota, SD
    "46131": "46071",  # Washabaugh -> Jackson, SD
    "46001": "46041",  # Armstrong -> Dewey, SD
    "12025": "12086",  # Dade -> Miami-Dade, FL
    "32025": "32510",  # Ormsby -> Carson City, NV
    "51123": "51800",  # Nansemond -> Suffolk, VA
    "51560": "51005",  # Clifton Forge -> Alleghany, VA
    "51129": "51550",  # Norfolk County -> Chesapeake, VA
    "51785": "51550",  # South Norfolk City -> Chesapeake, VA
    "51151": "51810",  # Princess Anne -> Virginia Beach, VA
    "51515": "51019",  # Bedford City -> Bedford County, VA
    "51055": "51650",  # Elizabeth City -> Hampton, VA
    "51189": "51700",  # Warwick -> Newport News, VA
    "51780": "51083",  # South Boston -> Halifax, VA
    "13041": "13121",  # Campbell -> Fulton, GA
    "13203": "13121",  # Milton -> Fulton, GA
}


def map_algara_fips(st, fips, cname):
    if fips is None:
        if st == "TN" and cname and cname.upper() == "JAMES":
            return "47065"  # James County -> Hamilton County, TN (merged 1919)
        return None
    f = str(fips).strip().zfill(5)
    if f in GEO_FIPS:
        return f
    return FIPS_MAP.get(f)


def key(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\bsaint\b", "st", s).replace("ste.", "ste").replace("&", " and ")
    s = re.sub(r"\s+(county|parish|borough|census area|city and borough|municipality|municipio)$", "", s.strip())
    return re.sub(r"[^a-z]", "", s)


CTY = collections.defaultdict(dict)
for g in geo["objects"]["counties"]["geometries"]:
    f, n = g["properties"]["i"], g["properties"]["n"]
    k = key(n)
    if n.lower().endswith(" city") and not n.lower().endswith("county"):
        CTY[f[:2]][k] = f
        CTY[f[:2]].setdefault(key(n[:-5]) + "@city", f)
    else:
        CTY[f[:2]][k] = f

NAME_ALIAS = {
    "46": {"shannon": "46102", "washabaugh": "46071", "armstrong": "46041", "washington": "46102"},
    "29": {"kansascity": "29095"},
    "12": {"dade": "12086"},
    "32": {"ormsby": "32510"},
    "13": {"campbell": "13121", "milton": "13121", "dekalb": "13089", "mcduffie": "13189", "mcintosh": "13191"},
    "47": {"james": "47065"},
    "22": {"lasalle": "22059", "stjohn": "22095", "desoto": "22031"},
    "28": {"desoto": "28033"},
    "51": {
        "bedford": "51019", "nansemond": "51800", "princessanne": "51810", "warwick": "51700",
        "warwickcity": "51700", "norfolk": "51550", "southnorfolk": "51550", "southnorfolkcity": "51550",
        "elizabethcity": "51650", "cliftonforge": "51005", "cliftonforgecity": "51005",
        "southboston": "51083", "southbostoncity": "51083", "nansemondcity": "51800",
    },
}


def fips_of_name(sf, label, link=""):
    d = CTY.get(sf, {})
    name = link.split(",")[0].strip() if link and "," in link else label
    name = re.sub(r"\s*\(.*\)$", "", name)
    lk = key(name)
    is_city = bool(re.search(r"\bcity\b", label + " " + link, re.I)) or (
        link and not re.search(r"county|parish|borough|census|municipality", link, re.I) and "," in link
    )
    if is_city and key(re.sub(r"\s+city$", "", name, flags=re.I)) + "@city" in d:
        return d[key(re.sub(r"\s+city$", "", name, flags=re.I)) + "@city"]
    for k in (lk, key(label), key(re.sub(r"\s+city$", "", label, flags=re.I))):
        if k in d:
            return d[k]
        if k in NAME_ALIAS.get(sf, {}):
            return NAME_ALIAS[sf][k]
    return None


def surname(n):
    if not n:
        return ""
    n = re.sub(r"\s*\([^)]*\)", "", str(n))
    n = unicodedata.normalize("NFKD", n.split("/")[0]).encode("ascii", "ignore").decode()
    if "," in n:
        n = n.split(",")[0]
    n = re.sub(r"\b(Democratic|Republican|Independent|Libertarian|Party|None|Incumbent)\b", "", n, flags=re.I)
    w = [x for x in re.sub(r"[^A-Za-z ]", " ", n).upper().split() if x not in ("JR", "SR", "II", "III", "IV")]
    return w[-1] if w else ""


def same_person(a, b):
    sa, sb = surname(a), surname(b)
    if not sa or not sb:
        return False
    return sa == sb or difflib.SequenceMatcher(None, sa, sb).ratio() >= 0.8


def ok_ratio(a, b, lo=0.90, hi=1.06):
    if b == 0:
        return a == 0 or a < 500
    return lo <= (a / b) <= hi


# ---------------- 1. Load Algara & Amlani ----------------
def load_algara(rfile, dfkey):
    df = rdata.load(os.path.join(RAW, rfile))[dfkey]
    by_eid = collections.defaultdict(list)
    for i in range(len(df["election_year"])):
        y = df["election_year"][i]
        if y is None or int(y) < 1914:
            continue
        by_eid[(int(y), df["state"][i], df["election_id"][i])].append((
            map_algara_fips(df["state"][i], df["fips"][i], df["county_name"][i]),
            df["democratic_raw_votes"][i],
            df["republican_raw_votes"][i],
            df["raw_county_vote_totals"][i],
            df["dem_nominee"][i],
            df["rep_nominee"][i],
            df["election_type"][i],
        ))
    by_ys = collections.defaultdict(list)
    for (y, st, eid), rows in by_eid.items():
        by_ys[(y, st)].append((eid, rows))
    return by_ys


def build_algara_race(y, r, by_ys):
    """Try to build a strictly validated exact county race from Algara & Amlani."""
    st = r["s"]
    if st in ("AK", "CT"):
        return None
    cands = by_ys.get((y, st), [])
    if not cands:
        return None

    sw_tot = r["t"] or (sum(x[2] for x in r["c"]) + r["o"])
    if not r["c"] or sw_tot <= 0:
        return None
    top2 = sorted(r["c"], key=lambda x: -x[2])[:2]
    sw_win = top2[0]
    # Skip same-party top-2 races (Solid South primaries or CA top-two same party)
    if len(top2) == 2 and top2[0][1] == top2[1][1]:
        return None

    d_sw = next((x for x in r["c"] if x[1] == "D"), None)
    r_sw = next((x for x in r["c"] if x[1] == "R"), None)
    i_sw = next((x for x in r["c"] if x[1] not in ("D", "R")), None)

    for eid, rows in cands:
        # Nominee surname guard: never cross-match regular vs special (e.g. 2020 GA Class II vs Class III!)
        d_nom = next((x[4] for x in rows if x[4] and x[4] != "None"), None)
        r_nom = next((x[5] for x in rows if x[5] and x[5] != "None"), None)
        if d_nom and d_sw and not same_person(d_nom, d_sw[0]):
            # Allow only if an Independent (Sanders/King) is stored in d_nom
            if not (i_sw and same_person(d_nom, i_sw[0])):
                continue
        if r_nom and r_sw and not same_person(r_nom, r_sw[0]):
            if not (i_sw and same_person(r_nom, i_sw[0])):
                continue

        agg = {}
        for f, dv, rv, tv, dn, rn, et in rows:
            if not f or (dv is None and rv is None):
                continue
            dv_i = int(round(dv or 0))
            rv_i = int(round(rv or 0))
            tv_i = int(round(tv)) if tv is not None else (dv_i + rv_i)
            tv_i = max(tv_i, dv_i + rv_i)
            if f in agg:
                agg[f] = [agg[f][0] + dv_i, agg[f][1] + rv_i, agg[f][2] + tv_i]
            else:
                agg[f] = [dv_i, rv_i, tv_i]
        if len(agg) < 2:
            continue

        # Verified MD/MO Baltimore/St. Louis double-count fix (exact to single vote on 42 races)
        if st in ("MD", "MO"):
            cty_f, city_f = ("24005", "24510") if st == "MD" else ("29189", "29510")
            if cty_f in agg and city_f in agg:
                sw_d_v = d_sw[2] if d_sw else 0
                sw_r_v = r_sw[2] if r_sw else 0
                sd_raw = sum(v[0] for v in agg.values())
                sr_raw = sum(v[1] for v in agg.values())
                if sw_d_v > 0 and sd_raw / sw_d_v > 1.15 and agg[cty_f][0] >= agg[city_f][0] and agg[cty_f][1] >= agg[city_f][1]:
                    ad = sd_raw - agg[city_f][0]
                    ar = sr_raw - agg[city_f][1]
                    if 0.95 <= ad / sw_d_v <= 1.05 and (sw_r_v == 0 or 0.95 <= ar / sw_r_v <= 1.05):
                        agg[cty_f] = [
                            agg[cty_f][0] - agg[city_f][0],
                            agg[cty_f][1] - agg[city_f][1],
                            max(agg[cty_f][0] - agg[city_f][0] + agg[cty_f][1] - agg[city_f][1], agg[cty_f][2] - agg[city_f][2]),
                        ]

        sd = sum(v[0] for v in agg.values())
        sr = sum(v[1] for v in agg.values())
        st_tot = sum(v[2] for v in agg.values())
        so = sum(max(0, v[2] - v[0] - v[1]) for v in agg.values())

        # Reject corrupt zeroed counties in major two-party races
        bad_zero = sum(1 for v in agg.values() if v[0] == 0 and v[1] == 0 and v[2] > 500)
        if bad_zero > max(1, len(agg) * 0.05) and sw_win[1] in ("D", "R"):
            continue

        # Special fusion case: 1968 VT Senate (George Aiken nominated by both R and D)
        if y == 1968 and st == "VT" and len(r["c"]) == 1 and r["c"][0][1] == "R" and ok_ratio(sd + sr, r["c"][0][2], 0.98, 1.02):
            cty_out = {f: [v[0] + v[1], max(0, v[2] - v[0] - v[1])] for f, v in agg.items()}
            return {"s": st, "sp": r["sp"], "ro": r["ro"], "c": [[r["c"][0][0], "R"]], "cty": cty_out, "a": 1}

        # Check if an Independent candidate (e.g. Bernie Sanders, Angus King) was coded into D or R column by Algara
        d_is_ind = False
        r_is_ind = False
        d_ok = ok_ratio(sd, d_sw[2]) if d_sw else (sd < 0.12 * sw_tot)
        r_ok = ok_ratio(sr, r_sw[2]) if r_sw else (sr < 0.12 * sw_tot)
        if not d_ok and i_sw and not d_sw and ok_ratio(sd, i_sw[2]):
            d_ok = True
            d_is_ind = True
        if not r_ok and i_sw and not r_sw and ok_ratio(sr, i_sw[2]):
            r_ok = True
            r_is_ind = True

        # Check total ratio: allow slightly higher total when sw["t"] only summed top 2 (common in gov.json)
        t_ok = ok_ratio(st_tot, sw_tot, 0.88, 1.12)
        if not t_ok and d_sw and r_sw and ok_ratio(sd, d_sw[2], 0.97, 1.03) and ok_ratio(sr, r_sw[2], 0.97, 1.03):
            # Both D and R match to within 3%; allow larger total if sw["t"] omitted minor candidates
            if st_tot >= sw_tot and st_tot <= sw_tot * 1.25:
                t_ok = True
        if not (d_ok and r_ok and t_ok):
            continue

        # Determine candidate columns and county arrays
        # Case A: Major 3rd-party/Independent candidate in "Other" (not coded into D or R)
        has_other_3p = i_sw and not d_is_ind and not r_is_ind and i_sw[2] >= 0.08 * sw_tot
        if has_other_3p:
            if ok_ratio(so, i_sw[2], 0.85, 1.15):
                # Clean single major 3rd-party candidate: assign (total - D - R) to i_sw
                cols = []
                if d_sw:
                    cols.append((d_sw[0], "D", 0))
                if r_sw:
                    cols.append((r_sw[0], "R", 1))
                cols.append((i_sw[0], i_sw[1], 2))
                # Sort candidates by statewide total desc
                cols.sort(key=lambda x: -(sd if x[2] == 0 else sr if x[2] == 1 else so))
                cty_out = {}
                for f, v in agg.items():
                    ov = max(0, v[2] - v[0] - v[1])
                    vals = [v[0] if c[2] == 0 else v[1] if c[2] == 1 else ov for c in cols]
                    rem = (v[0] if not d_sw else 0) + (v[1] if not r_sw else 0)
                    cty_out[f] = vals + [rem]
                # Verify county winner matches statewide winner
                sums = [sum(v[idx] for v in cty_out.values()) for idx in range(len(cols))]
                if not same_person(cols[max(range(len(sums)), key=lambda i: sums[i])][0], sw_win[0]):
                    continue
                return {"s": st, "sp": r["sp"], "ro": r["ro"], "c": [[c[0], c[1]] for c in cols], "cty": cty_out, "a": 1}
            elif sw_win[1] in ("D", "R") and len(top2) > 1 and top2[1][1] in ("D", "R"):
                # Multiple 3rd parties split Other, but D and R are cleanly #1 and #2 -> show D, R, Others
                pass
            else:
                # 3rd party finished 1st or 2nd but Other is contaminated by other big 3rd parties -> skip
                continue

        # Case B: Standard D / R (or Sanders/King coded in D/R col) + Others
        cols = []
        if d_is_ind:
            cols.append((i_sw[0], i_sw[1], 0))
        elif d_sw:
            cols.append((d_sw[0], "D", 0))
        if r_is_ind:
            cols.append((i_sw[0], i_sw[1], 1))
        elif r_sw:
            cols.append((r_sw[0], "R", 1))
        if not cols:
            continue
        cols.sort(key=lambda x: -(sd if x[2] == 0 else sr))
        cty_out = {}
        for f, v in agg.items():
            vals = [v[0] if c[2] == 0 else v[1] for c in cols]
            oth = max(0, v[2] - sum(vals))
            cty_out[f] = vals + [oth]
        sums = [sum(v[idx] for v in cty_out.values()) for idx in range(len(cols))]
        if not sums or max(sums) <= 0:
            continue
        if not same_person(cols[max(range(len(sums)), key=lambda i: sums[i])][0], sw_win[0]):
            continue
        return {"s": st, "sp": r["sp"], "ro": r["ro"], "c": [[c[0], c[1]] for c in cols], "cty": cty_out, "a": 1}

    return None


# ---------------- 2. Enhanced Wikipedia Balanced-Table Parser ----------------
def safe_strip_refs(t):
    t = re.sub(r"<ref\b[^>]*/\s*>", "", t, flags=re.I)
    t = re.sub(r"<ref\b[^>]*?>.*?</ref>", "", t, flags=re.I | re.S)
    return re.sub(r"<!--.*?-->", "", t, flags=re.S)


def find_tables(text):
    out = []
    pos = 0
    while True:
        i = text.find("{|", pos)
        if i == -1:
            break
        depth = 1
        j = i + 2
        while j < len(text) and depth > 0:
            nxt_open = text.find("{|", j)
            nxt_close = text.find("|}", j)
            if nxt_close == -1:
                j = len(text)
                break
            if nxt_open != -1 and nxt_open < nxt_close:
                depth += 1
                j = nxt_open + 2
            else:
                depth -= 1
                j = nxt_close + 2
        out.append((i, text[i:j]))
        pos = j
    return out


def parse_wiki_tables(text, title=""):
    text = safe_strip_refs(text)
    sp_title = 1 if "special" in title.lower() else 0
    out = []
    for pos, tbl in find_tables(text):
        rows = W.table_rows(tbl)
        if len(rows) < 5:
            continue
        while len(rows) > 3 and len(rows[0]) == 1 and (
            W.span(rows[0][0][1], "colspan") > 2 or not re.search(W.AREA, W.plain(rows[0][0][2]), re.I)
        ):
            rows = rows[1:]
        first = rows[0]
        sec = W.section_at(text, pos)
        if not first or not (
            re.search(W.AREA, W.plain(first[0][2]), re.I)
            or (not W.plain(first[0][2]).strip() and re.search(W.AREA, sec, re.I))
        ):
            continue
        k = W.kind_of(sec)
        if k is None:
            if any(w in sec for w in ("jungle primary", "nonpartisan blanket primary", "blanket primary", "open primary")):
                k = (1 if "special" in sec else 0, 1 if "runoff" in sec else 0)
            else:
                continue
        sp = 1 if sp_title else k[0]
        ro = k[1]

        hdr_rows = []
        for r in rows:
            has_big_num = any(re.search(r"\d{2,}", W.plain(c[2]).replace(",", "")) for c in r[1:])
            has_cty_link = bool(re.search(r"\[\[[^\]]*(?:County|Parish|Borough|City)", r[0][2], re.I)) if r else False
            if len(hdr_rows) == 0 or (
                len(hdr_rows) < 3
                and not has_cty_link
                and not has_big_num
                and (
                    all(c[0] for c in r)
                    or re.search(r"^(%|#|votes|democratic|republican|no\.?|\s)*$", " ".join(W.plain(c[2]).lower() for c in r))
                )
            ):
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
                            grid[ri + dr][ci + dc] = (ri, c)
                ci += cs
        top = [g[1] if g else "" for g in grid[0]]
        sub = [W.plain(g[1]).lower() if g and g[0] == len(grid) - 1 and len(grid) > 1 else "" for g in grid[-1]]

        cands, col_of, oth_cols, grp_of = [], {}, [], {}
        i = 1
        while i < ncol:
            t = top[i]
            j = i
            while j < ncol and top[j] is t:
                j += 1
            txt = W.plain(t)
            if len(grid) == 1 or all(not s or s in ("democratic", "republican") for s in sub[i:j]):
                if re.search(r"(%|percent|pct\.?)\s*$|^\s*%", txt, re.I) or re.match(r"^\s*(#|votes?|no\.)\s*$", txt, re.I):
                    i = j
                    continue
                txt = re.sub(r"\s*(#|votes?|no\.)\s*$", "", txt, flags=re.I)
                if j < ncol and re.match(r"^\s*(#|votes?|no\.)\s*$", W.plain(top[j]), re.I):
                    sub[j] = "#"
                    j += 1
            low = txt.lower()
            cols = list(range(i, j))
            votes_col = None
            for cc in cols:
                if sub[cc] in ("#", "votes", "vote", "no.", "number", "#.", "no"):
                    votes_col = cc
            if votes_col is None and len(cols) == 1 and not sub[cols[0]]:
                votes_col = cols[0]
            if votes_col is None and len(cols) == 2 and "%" in (sub[cols[0]] + sub[cols[1]]):
                votes_col = cols[1] if "%" in sub[cols[0]] else cols[0]
            if re.search(r"margin|total|turnout|swing|lead|registered|precinct|reporting", low):
                pass
            elif re.search(r"^(others?|other candidates|write-?ins?|all others|scattering|various|independents?|third part)", low) or not txt:
                if votes_col is not None:
                    oth_cols.append(votes_col)
            elif votes_col is not None:
                lines = [x.strip() for x in txt.split("\n") if x.strip()]
                name = lines[0] if lines else txt
                party = " ".join(lines[1:]) if len(lines) > 1 else ""
                if not party:
                    pm = re.search(r"\(([^)]*)\)", name)
                    if pm:
                        party = pm.group(1)
                        name = name[:pm.start()].strip()
                    else:
                        pl = re.search(r"\[\[([^\]|]*(?:Party|party)[^\]|]*)", t)
                        party = pl.group(1) if pl else ""
                if re.match(r"^(democratic|republican|libertarian|independent|green|other)", name.lower()) and len(lines) > 1:
                    name, party = lines[1], lines[0]
                cands.append([name, W.pcode(party + " " + t if not party else party)])
                col_of[len(cands) - 1] = votes_col
                grp_of[len(cands) - 1] = cols
            i = j
        if not cands:
            continue
        data = []
        for r in rows[len(hdr_rows):]:
            if len(r) < 2:
                continue
            label_raw = r[0][2]
            lab = W.plain(label_raw).split("\n")[0].strip()
            if not lab or re.search(r"^totals?|^statewide|^state total|^overall", lab, re.I):
                continue
            link = re.search(r"\[\[([^\]|]*)", label_raw)
            cells = []
            for _, a, c in r:
                cells += [c] * W.span(a, "colspan")
            # Skip total rows where first cell was blank/shaded and second cell says Total
            if any(re.match(r"^totals?$", W.plain(x), re.I) for x in cells[:2]):
                continue
            vals = []
            ok = True
            for ci in range(len(cands)):
                cc = col_of[ci]
                raw_c = cells[cc] if cc < len(cells) else ""
                v = W.num(raw_c)
                if (v is None or "%" in v or "%" in raw_c) and len(grp_of.get(ci, ())) == 2:
                    alt = [x for x in grp_of[ci] if x != cc][0]
                    if alt < len(cells) and "%" not in cells[alt]:
                        v = W.num(cells[alt])
                if v is None and ci >= 2 and re.match(r"^[-–—\s]*$", W.plain(raw_c)):
                    v = "0"
                if v is None or "%" in v or ("." in v and float(v) <= 100 and not re.search(r"\d{4}", v)):
                    ok = False
                    break
                vals.append(int(float(v)))
            if not ok:
                continue
            o = 0
            for cc in oth_cols:
                v = W.num(cells[cc]) if cc < len(cells) else None
                if v and "%" not in v and "." not in v:
                    o += int(float(v))
            data.append([lab, link.group(1).strip() if link else "", vals + [o]])
        if len(data) >= 2:
            out.append({"sp": sp, "ro": ro, "c": cands, "rows": data, "sec": sec})
    return out


def build_wiki_race(kind, y, r, wiki_dir):
    st = r["s"]
    sf = PO2F.get(st)
    if not sf:
        return None
    sname = SNAME[st]
    cand_titles = []
    if kind == "s":
        if y == 2020 and st == "GA":
            cand_titles.append("2020–21 United States Senate special election in Georgia" if r["sp"] else "2020–21 United States Senate election in Georgia")
        if r["sp"]:
            cand_titles.append(f"{y} United States Senate special election in {sname}")
        cand_titles.append(f"{y} United States Senate election in {sname}")
        cand_titles.append(f"{y} United States Senate elections in {sname}")
    else:
        if r["sp"]:
            cand_titles.append(f"{y} {sname} gubernatorial special election")
        cand_titles.append(f"{y} {sname} gubernatorial election")

    sw_win = max(r["c"], key=lambda x: x[2])
    for t in cand_titles:
        fn = os.path.join(wiki_dir, t.replace("/", "_").replace(":", "_").replace("?", "_") + ".wiki")
        if not os.path.exists(fn):
            continue
        txt = open(fn, encoding="utf-8").read()
        for ct in parse_wiki_tables(txt, t):
            if ct["sp"] != r["sp"] or ct["ro"] != r["ro"]:
                continue
            cty = {}
            for lab, link, vals in ct["rows"]:
                f = fips_of_name(sf, lab, link)
                if f:
                    if f in cty:
                        cty[f] = [a + b for a, b in zip(cty[f], vals)]
                    else:
                        cty[f] = list(vals)
            if len(cty) < max(2, int(0.85 * ST_CTY_COUNT[sf])):
                continue
            # Match candidate names/parties to statewide race
            c_out = []
            for nm, p in ct["c"]:
                m = next((x for x in r["c"] if same_person(nm, x[0])), None)
                c_out.append([m[0], m[1]] if m else [re.split(r"\s*/\s*", nm)[0], p])
            tots = [sum(v[i] for v in cty.values()) for i in range(len(c_out))]
            if not tots or max(tots) <= 0:
                continue
            lead_i = max(range(len(tots)), key=lambda i: tots[i])
            if not same_person(c_out[lead_i][0], sw_win[0]):
                continue
            # Allow Utah 2012 where gov.json had preliminary 624,678 vs certified 688,592 (ratio 1.10)
            hi_lim = 1.12 if (kind == "g" and y == 2012 and st == "UT") else 1.05
            if not (0.85 <= tots[lead_i] / sw_win[2] <= hi_lim):
                continue
            # Cap to top 4 candidates, folding rest into Others
            if len(c_out) > 4:
                order = sorted(range(len(c_out)), key=lambda i: -tots[i])
                keep = order[:4]
                rest = order[4:]
                c_out = [c_out[i] for i in keep]
                cty = {
                    f: [v[i] for i in keep] + [v[-1] + sum(v[i] for i in rest)]
                    for f, v in cty.items()
                }
            return {"s": st, "sp": r["sp"], "ro": r["ro"], "c": c_out, "cty": cty, "w": 1}
    return None


# ---------------- 3. MEDSL 2022 MA Governor ----------------
def build_medsl_2022_ma_gov():
    zpath = os.path.join(RAW, "2022-ma-local-precinct-general.zip")
    if not os.path.exists(zpath):
        return None
    by_fips = collections.defaultdict(collections.Counter)
    with zipfile.ZipFile(zpath) as zf:
        csv_name = [n for n in zf.namelist() if n.endswith(".csv")][0]
        with zf.open(csv_name) as f:
            for row in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", errors="replace")):
                if (row.get("office") or "").strip().upper() != "GOVERNOR":
                    continue
                cand = (row.get("candidate") or "").strip().upper()
                if cand in ("BLANK", "OVER VOTES", "UNDER VOTES", "OVERVOTES", "UNDERVOTES"):
                    continue
                cf = (row.get("county_fips") or "").strip().zfill(5)
                if cf not in GEO_FIPS:
                    continue
                v = int(float(row.get("votes") or 0))
                if cand == "HEALEY":
                    by_fips[cf]["HEALEY"] += v
                elif cand == "DIEHL":
                    by_fips[cf]["DIEHL"] += v
                elif cand == "REED":
                    by_fips[cf]["REED"] += v
                else:
                    by_fips[cf]["OTHERS"] += v
    if len(by_fips) != 14:
        return None
    cty = {f: [c["HEALEY"], c["DIEHL"], c["REED"], c["OTHERS"]] for f, c in sorted(by_fips.items())}
    return {
        "s": "MA", "sp": 0, "ro": 0,
        "c": [["Maura Healey", "D"], ["Geoff Diehl", "R"], ["Kevin Reed", "L"]],
        "cty": cty,
    }


# ---------------- 4. Fix Verified MEDSL Statewide Typos in senate.json ----------------
def fix_known_senate_statewide_bugs(sen, algara_sen):
    """Fix blatant MEDSL statewide errors (1978 WY swap, 1978/1984/1990/1992 LA 1-vote placeholders, 2006 WV partial)."""
    fixes = 0
    hist = sen["hist"]
    # 1978 WY: MEDSL swapped Whitaker (D, 50,456) and Simpson (R, 82,908)
    for r in hist.get("1978", []):
        if r["s"] == "WY" and r["sp"] == 0 and r["ro"] == 0:
            if r["c"][0][0] == "Raymond B. Whitaker" and r["c"][0][2] == 82908:
                r["c"] = [["Alan Kooi Simpson", "R", 82908], ["Raymond B. Whitaker", "D", 50456]]
                fixes += 1
    # 1978, 1984, 1990, 1992 LA: MEDSL placeholder 1 vote -> replace with exact certified totals from Algara
    for y_str in ("1978", "1984", "1990", "1992"):
        for r in hist.get(y_str, []):
            if r["s"] == "LA" and r["sp"] == 0 and r["ro"] == 0 and r["t"] == 1:
                cands = algara_sen.get((int(y_str), "LA"), [])
                if cands:
                    rows = cands[0][1]
                    sd = int(round(sum(x[1] or 0 for x in rows)))
                    sr = int(round(sum(x[2] or 0 for x in rows)))
                    st = int(round(sum(max(x[3] or 0, (x[1] or 0) + (x[2] or 0)) for x in rows)))
                    r_nom = next((x[5] for x in rows if x[5] and x[5] != "None"), None)
                    new_c = [[r["c"][0][0], "D", sd]]
                    if sr > 0 and r_nom:
                        new_c.append([r_nom, "R", sr])
                    r["c"] = new_c
                    r["o"] = max(0, st - sum(x[2] for x in new_c))
                    r["t"] = max(st, sum(x[2] for x in new_c))
                    fixes += 1
    # 2006 WV: MEDSL had only partial counties (159,154 vs 47,408); certified result is Byrd 296,276 vs Raese 155,043
    for r in hist.get("2006", []):
        if r["s"] == "WV" and r["sp"] == 0 and r["ro"] == 0 and r["t"] == 206562:
            cands = algara_sen.get((2006, "WV"), [])
            if cands:
                rows = cands[0][1]
                sd = int(round(sum(x[1] or 0 for x in rows)))
                sr = int(round(sum(x[2] or 0 for x in rows)))
                st = int(round(sum(max(x[3] or 0, (x[1] or 0) + (x[2] or 0)) for x in rows)))
                if sd > 290000 and sr > 150000:
                    r["c"] = [["Robert C. Byrd", "D", sd], ["John R. Raese", "R", sr]]
                    r["o"] = max(0, st - sd - sr)
                    r["t"] = st
                    fixes += 1
    return fixes


# ---------------- Main ----------------
algara_sen = load_algara("dataverse_shareable_us_senate_county_returns_1908_2020.Rdata", "senate_elections_release")
algara_gov = load_algara("dataverse_shareable_gubernatorial_county_returns_1865_2020.Rdata", "gov_elections_release")
wiki_dir = os.path.join(RAW, "wiki_gaps")
ma_2022_gov = build_medsl_2022_ma_gov()

for kind, idx_file, prefix, algara_by_ys in [
    ("s", "senate.json", "sen", algara_sen),
    ("g", "gov.json", "gov", algara_gov),
]:
    idx_path = os.path.join(CONG, idx_file)
    idx = json.load(open(idx_path, encoding="utf-8"))
    if kind == "s":
        sw_fixes = fix_known_senate_statewide_bugs(idx, algara_sen)
        print(f"[SENATE] Fixed {sw_fixes} verified MEDSL statewide bugs in senate.json")

    stats = collections.Counter()
    upgraded_from_map = 0
    upgraded_from_none = 0
    cy_set = set(idx.get("cy", []))
    years_modified = 0

    for y_str, races in sorted(idx["hist"].items(), key=lambda kv: int(kv[0])):
        y = int(y_str)
        cpath = os.path.join(CONG, f"{prefix}{y}.json")
        cdata = json.load(open(cpath, encoding="utf-8")) if os.path.exists(cpath) else {"races": []}
        cmap = {(cr["s"], cr["sp"], cr["ro"]): i for i, cr in enumerate(cdata["races"])}
        changed = False

        for r in races:
            k = (r["s"], r["sp"], r["ro"])
            existing = cdata["races"][cmap[k]] if k in cmap else None
            if existing and existing.get("cty") and not existing.get("m"):
                stats["kept_existing_exact"] += 1
                continue

            new_race = None
            src = None

            # Try MEDSL 2022 MA Gov
            if kind == "g" and y == 2022 and r["s"] == "MA" and ma_2022_gov:
                new_race = ma_2022_gov
                src = "medsl_2022"

            # Try Algara & Amlani (1914-2020)
            if new_race is None and y <= 2020:
                new_race = build_algara_race(y, r, algara_by_ys)
                if new_race:
                    src = "algara"

            # Try Enhanced Wikipedia parser for remaining gaps (incl 2020 CO, 2020 GA, 2023 LA/MS, 2012 UT, 1967 MS)
            if new_race is None:
                new_race = build_wiki_race(kind, y, r, wiki_dir)
                if new_race:
                    src = "wiki_enhanced"

            # Special handling for 2002 & 2014 & 2016 LA Senate where MEDSL summed primary+runoff in ro=0
            if new_race is None and kind == "s" and r["s"] == "LA" and y in (2002, 2014, 2016):
                cands = algara_by_ys.get((y, "LA"), [])
                if cands:
                    rows = cands[0][1]
                    agg = {}
                    for f, dv, rv, tv, dn, rn, et in rows:
                        if not f or (dv is None and rv is None):
                            continue
                        dv_i, rv_i = int(round(dv or 0)), int(round(rv or 0))
                        tv_i = max(int(round(tv or 0)), dv_i + rv_i)
                        agg[f] = [dv_i, rv_i, tv_i]
                    if len(agg) == 64:
                        d_sw = next((x for x in r["c"] if x[1] == "D"), None)
                        r_sw = next((x for x in r["c"] if x[1] == "R"), None)
                        if d_sw and r_sw:
                            sd = sum(v[0] for v in agg.values())
                            sr = sum(v[1] for v in agg.values())
                            cols = [(r_sw[0], "R", 1), (d_sw[0], "D", 0)] if sr >= sd else [(d_sw[0], "D", 0), (r_sw[0], "R", 1)]
                            cty_out = {f: [v[c[2]] for c in cols] + [max(0, v[2] - v[0] - v[1])] for f, v in agg.items()}
                            new_race = {"s": "LA", "sp": 0, "ro": 0, "c": [[c[0], c[1]] for c in cols], "cty": cty_out, "a": 1}
                            src = "algara_la_runoff"

            if new_race:
                stats[f"added_{src}"] += 1
                if src != "algara":
                    print(f"  [{kind.upper()}] {y} {r['s']} sp={r['sp']} ro={r['ro']} -> {src} ({len(new_race['cty'])} counties)")
                if existing and existing.get("m"):
                    upgraded_from_map += 1
                else:
                    upgraded_from_none += 1
                if k in cmap:
                    cdata["races"][cmap[k]] = new_race
                else:
                    cmap[k] = len(cdata["races"])
                    cdata["races"].append(new_race)
                changed = True
            else:
                if y >= 2020 and r["s"] not in ("AK", "CT"):
                    print(f"  [MISS 2020+] {kind.upper()} {y} {r['s']} sp={r['sp']} ro={r['ro']}")
                if existing and existing.get("m"):
                    stats["kept_map_fallback"] += 1
                else:
                    stats["still_none"] += 1

        if changed:
            years_modified += 1
            cy_set.add(y)
            if not DRY:
                cdata["races"].sort(key=lambda x: (x["s"], x["sp"], x["ro"]))
                json.dump(cdata, open(cpath, "w", encoding="utf-8"), separators=(",", ":"))

    idx["cy"] = sorted(cy_set)
    if not DRY:
        json.dump(idx, open(idx_path, "w", encoding="utf-8"), separators=(",", ":"))

    label = "SENATE" if kind == "s" else "GOVERNOR"
    total = sum(stats.values())
    exact_now = stats["kept_existing_exact"] + upgraded_from_map + upgraded_from_none
    print(f"=== {label} SUMMARY ({'DRY RUN' if DRY else 'WRITTEN'}) ===")
    print("  Stats:", dict(stats))
    print(f"  Upgraded from SVG map bands: {upgraded_from_map}, from missing: {upgraded_from_none}")
    print(f"  Exact county counts NOW: {exact_now}/{total} ({exact_now / total * 100:.1f}%) across {len(idx['cy'])} county years (modified {years_modified} files)")
    print()
