"""Upgrade presidential primary county JSONs (data/prim_cty/<race>.json) with exact county vote tables
parsed from cached Wikipedia state primary articles (Politics rebuild files/primaries_pres_states/<race>/<ST>.wiki).

Preserves existing Wikimedia Commons SVG county entries for states without Wikipedia county tables,
while upgrading states with verified county vote tables to full [winIdx, winPct, totalVotes, top4] records.

Usage:
    python -I -X utf8 scripts/upgrade_pres_counties.py <site_dir> <pres_states_cache_dir> --races 2024_D 2024_R
"""
import argparse
import collections
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import racewiki as W
import build_downballot_primaries as B

# Canonical candidate name normalization for presidential primaries
PRES_ALIASES = {
    "biden": "Joe Biden", "joseph biden": "Joe Biden", "joe biden": "Joe Biden",
    "phillips": "Dean Phillips", "dean phillips": "Dean Phillips",
    "williamson": "Marianne Williamson", "marianne williamson": "Marianne Williamson",
    "palmer": "Jason Palmer", "jason palmer": "Jason Palmer",
    "uncommitted": "Uncommitted", "no preference": "Uncommitted", "none of the above": "Uncommitted",
    "none of these candidates": "Uncommitted", "uninstructed": "Uncommitted", "noncommitted": "Uncommitted",
    "trump": "Donald Trump", "donald trump": "Donald Trump",
    "haley": "Nikki Haley", "nikki haley": "Nikki Haley",
    "desantis": "Ron DeSantis", "ron desantis": "Ron DeSantis",
    "vivek": "Vivek Ramaswamy", "ramaswamy": "Vivek Ramaswamy", "vivek ramaswamy": "Vivek Ramaswamy",
    "christie": "Chris Christie", "chris christie": "Chris Christie",
    "hutchinson": "Asa Hutchinson", "asa hutchinson": "Asa Hutchinson",
    "binkley": "Ryan Binkley", "ryan binkley": "Ryan Binkley",
    "burgum": "Doug Burgum", "doug burgum": "Doug Burgum",
    "sanders": "Bernie Sanders", "bernie sanders": "Bernie Sanders",
    "warren": "Elizabeth Warren", "elizabeth warren": "Elizabeth Warren",
    "buttigieg": "Pete Buttigieg", "pete buttigieg": "Pete Buttigieg",
    "bloomberg": "Michael Bloomberg", "michael bloomberg": "Michael Bloomberg", "mike bloomberg": "Michael Bloomberg",
    "klobuchar": "Amy Klobuchar", "amy klobuchar": "Amy Klobuchar",
    "gabbard": "Tulsi Gabbard", "tulsi gabbard": "Tulsi Gabbard",
    "yang": "Andrew Yang", "andrew yang": "Andrew Yang",
    "steyer": "Tom Steyer", "tom steyer": "Tom Steyer",
    "weld": "Bill Weld", "bill weld": "Bill Weld", "william weld": "Bill Weld",
    "walsh": "Joe Walsh", "joe walsh": "Joe Walsh",
    "de la fuente": "Rocky De La Fuente", "rocky de la fuente": "Rocky De La Fuente",
    "none of these": "Uncommitted",
    "mccain": "John McCain", "john mccain": "John McCain",
    "romney": "Mitt Romney", "mitt romney": "Mitt Romney",
    "huckabee": "Mike Huckabee", "mike huckabee": "Mike Huckabee",
    "paul": "Ron Paul", "ron paul": "Ron Paul",
    "giuliani": "Rudy Giuliani", "rudy giuliani": "Rudy Giuliani",
    "thompson": "Fred Thompson", "fred thompson": "Fred Thompson",
}


def norm_pres_cand(nm, existing_cands):
    s = B.clean_cand_name(nm)
    sl = re.sub(r"\s+", " ", s).lower().strip()
    if sl in PRES_ALIASES:
        return PRES_ALIASES[sl]
    # Check surname / partial match against existing_cands or aliases
    for k, v in PRES_ALIASES.items():
        if k == sl or (len(k) >= 5 and k in sl):
            return v
    for ec in existing_cands:
        if B.same_person(s, ec):
            return ec
    if re.search(r"other|write-?in|scatter", sl):
        return "Others"
    return s


def parse_state_county_table(text, sf, cty, cset, alias, existing_cands, town_map=None):
    """Parse any county-level vote table from a state presidential primary article."""
    tx = W.strip_refs(text)
    best = None
    for m in re.finditer(r"^\{\|.*?^\|\}", tx, re.M | re.S):
        tbl = m.group(0)
        rows = W.table_rows(tbl)
        if len(rows) < 4:
            continue
        while len(rows) > 3 and len(rows[0]) == 1 and (W.span(rows[0][0][1], "colspan") > 2 or not re.search(W.AREA + r"|town|city|district", W.plain(rows[0][0][2]), re.I)):
            rows = rows[1:]
        first = rows[0]
        if not first or not re.search(W.AREA + r"|town|city|municipality", W.plain(first[0][2]), re.I):
            continue
        # Skip congressional district tables
        if re.search(r"congressional|district", W.plain(first[0][2]), re.I) and not re.search(r"county|parish|borough", W.plain(first[0][2]), re.I):
            continue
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

        # Collect vote columns (integer counts, not percentages, not Total/Margin)
        cand_cols = []
        seen_nm = set()
        for ci in range(1, ncol):
            top_txt = W.plain((grid[0][ci] or ("", ""))[1]).split("\n")[0].strip()
            bot_txt = W.plain((grid[-1][ci] or ("", ""))[1]).split("\n")[0].strip() if len(grid) > 1 else ""
            if not top_txt or re.search(r"(total|votes cast|margin|turnout|ballots|precincts|^#$|^%$|delegates|^state$|^county$|blank|overvote|undervote|spoiled|eligible|registered|population|primary|primaries|caucus|election|various)", top_txt, re.I):
                continue
            if len(grid) > 1 and re.search(r"^%|percent|share|margin|total", bot_txt, re.I):
                continue
            if re.search(r"^(various|others|other|write-?in|scatter)", top_txt, re.I):
                nm = "Others"
            else:
                nm = norm_pres_cand(top_txt, existing_cands)
            if not nm or nm in seen_nm:
                continue
            samples = []
            for r in rows[len(hdr_rows):len(hdr_rows) + 10]:
                if ci < len(r):
                    v = W.num(r[ci][2])
                    if v is not None:
                        samples.append(v)
            if samples and not any("%" in v for v in samples):
                seen_nm.add(nm)
                cand_cols.append((ci, nm))
        if not cand_cols:
            continue

        by_fips = collections.defaultdict(lambda: collections.defaultdict(int))
        for r in rows[len(hdr_rows):]:
            if not r:
                continue
            lab = W.plain(r[0][2]).split("\n")[0].strip()
            if not lab or re.search(r"^(total|statewide|grand total|summary|all |source)", lab, re.I):
                continue
            lm = re.search(r"\[\[([^|\]]+)", r[0][2])
            link = lm.group(1).strip() if lm else ""
            fs = B.lookup_fips(sf, lab, link, cty, cset, alias)
            if not fs and town_map and sf in town_map:
                tk = B.key(re.sub(r"\s+(town|city|plantation|township)$", "", lab, flags=re.I))
                if tk in town_map[sf]:
                    fs = [town_map[sf][tk]]
            if not fs:
                continue
            for ci, nm in cand_cols:
                if ci < len(r):
                    v = W.num(r[ci][2])
                    if v is not None and "%" not in v:
                        iv = int(float(v))
                        if iv >= 0:
                            for f in fs:
                                by_fips[f][nm] += iv
        # Keep only counties with >0 total votes
        cleaned = {f: dict(d) for f, d in by_fips.items() if sum(d.values()) > 0}
        if len(cleaned) >= min(len(cset[sf]), 2):
            if best is None or len(cleaned) > len(best):
                best = cleaned
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("site_dir")
    ap.add_argument("cache_dir")
    ap.add_argument("--races", nargs="+", required=True)
    args = ap.parse_args()

    po2f, f2po, cty, cset, alias, cent = B.build_geo_index(args.site_dir)
    prim_dir = os.path.join(args.site_dir, "data", "prim_cty")

    for race in args.races:
        rdir = os.path.join(args.cache_dir, race)
        if not os.path.isdir(rdir):
            continue
        outp = os.path.join(prim_dir, f"{race}.json")
        if os.path.exists(outp):
            cur = json.load(open(outp, encoding="utf-8"))
        else:
            cur = {"mode": "votes", "src": f"{race.replace('_', ' ')} presidential primaries by county (Wikipedia, CC BY-SA 4.0)", "cands": [], "c": {}}

        cands = list(cur["cands"])
        cand_to_i = {nm: i for i, nm in enumerate(cands)}
        counties = dict(cur["c"])

        def get_ci(nm):
            if nm not in cand_to_i:
                cand_to_i[nm] = len(cands)
                cands.append(nm)
            return cand_to_i[nm]

        upgraded_states = []
        upgraded_counties = 0
        added_counties = 0
        for fn in sorted(glob.glob(os.path.join(rdir, "*.wiki"))):
            ab = os.path.basename(fn)[:-5]
            sf = po2f.get(ab)
            if not sf:
                continue
            txt = open(fn, encoding="utf-8").read()
            tm = re.match(r"<!-- TITLE: (.*?) -->", txt)
            wiki_title = tm.group(1).strip() if tm else ""
            # Reject redirects to general election pages (e.g., cancelled primaries in FL/DE)
            if wiki_title and not re.search(r"primar|caucus", wiki_title, re.I):
                continue
            parsed = parse_state_county_table(txt, sf, cty, cset, alias, cands)
            if not parsed:
                continue
            # Require at least 50% of state's counties (or 2+ for tiny states)
            if len(parsed) < min(len(cset[sf]), max(2, int(0.5 * len(cset[sf])))):
                continue
            # Sanity check: reject if top candidate statewide is not a plausible primary candidate (e.g. general-election leakage)
            state_totals = collections.Counter()
            for cmap in parsed.values():
                for nm, v in cmap.items():
                    state_totals[nm] += v
            top_cand = state_totals.most_common(1)[0][0]
            if race.endswith("_D") and top_cand in ("Donald Trump", "Nikki Haley", "Ron DeSantis"):
                continue
            if race.endswith("_R") and top_cand in ("Joe Biden", "Kamala Harris"):
                continue
            st_added = 0
            for f, cmap in parsed.items():
                tot = sum(cmap.values())
                if tot <= 0:
                    continue
                ranked = sorted(cmap.items(), key=lambda x: -x[1])
                top4 = [[get_ci(nm), v, round(100.0 * v / tot, 1)] for nm, v in ranked[:4]]
                if f not in counties:
                    added_counties += 1
                    st_added += 1
                counties[f] = [top4[0][0], top4[0][2], tot, top4]
                upgraded_counties += 1
            upgraded_states.append(f"{ab}({len(parsed)})")

        if upgraded_counties > 0:
            cur["mode"] = "votes"
            cur["cands"] = cands
            cur["c"] = counties
            if "Wikipedia county tables" not in cur["src"]:
                cur["src"] = cur["src"].rstrip(".") + "; exact county vote counts added from Wikipedia state primary tables (CC BY-SA 4.0)"
            json.dump(cur, open(outp, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
            print(f"{race}: upgraded {upgraded_counties} counties (+{added_counties} new) across {len(upgraded_states)} states: {', '.join(upgraded_states)} | total mapped: {len(counties)}")
        else:
            print(f"{race}: no exact county tables parsed.")


if __name__ == "__main__":
    main()
