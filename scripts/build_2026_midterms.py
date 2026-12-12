"""Parse 2026 Senate, Governor, and House election results from Wikipedia into data/cong/.

Usage: python scripts/build_2026_midterms.py <wiki_2026_dir> <site_dir>
Updates:
  - data/cong/senate.json (adds hist["2026"])
  - data/cong/gov.json    (adds hist["2026"])
  - data/cong/house2026.json (creates all 435 districts using cd119 geometry)
  - <wiki_2026_dir>/midterm_2026_margins.json (state-level 2026 D-R margin summary for coalitions.py)
"""
import json
import os
import re
import sys

SRC, SITE = sys.argv[1:3]

STATES = {
    "Alabama":"AL","Alaska":"AK","Arizona":"AZ","Arkansas":"AR","California":"CA","Colorado":"CO","Connecticut":"CT",
    "Delaware":"DE","Florida":"FL","Georgia":"GA","Hawaii":"HI","Idaho":"ID","Illinois":"IL","Indiana":"IN","Iowa":"IA",
    "Kansas":"KS","Kentucky":"KY","Louisiana":"LA","Maine":"ME","Maryland":"MD","Massachusetts":"MA","Michigan":"MI",
    "Minnesota":"MN","Mississippi":"MS","Missouri":"MO","Montana":"MT","Nebraska":"NE","Nevada":"NV","New Hampshire":"NH",
    "New Jersey":"NJ","New Mexico":"NM","New York":"NY","North Carolina":"NC","North Dakota":"ND","Ohio":"OH","Oklahoma":"OK",
    "Oregon":"OR","Pennsylvania":"PA","Rhode Island":"RI","South Carolina":"SC","South Dakota":"SD","Tennessee":"TN",
    "Texas":"TX","Utah":"UT","Vermont":"VT","Virginia":"VA","Washington":"WA","West Virginia":"WV","Wisconsin":"WI","Wyoming":"WY"
}
AT_LARGE = {"AK", "DE", "ND", "SD", "VT", "WY"}


def clean_name(raw):
    s = re.sub(r"\{\{[^}]*\}\}", "", raw)
    m = re.search(r"\[\[[^\]|]+\|([^\]]+)\]\]", s)
    if m:
        s = m.group(1)
    else:
        m = re.search(r"\[\[([^\]]+)\]\]", s)
        if m:
            s = m.group(1)
    s = re.sub(r"'{2,}", "", s)
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", s).strip(" *|")


def map_party(pstr):
    pl = pstr.lower()
    if "democrat" in pl or "dfl" in pl:
        return "D"
    if "republican" in pl:
        return "R"
    return "I"


def parse_candidates_block(block):
    """Extract [[name, party, scaled_votes], ...] from a Wikipedia {{Plainlist}} candidates cell.
    If Instant-runoff / Runoff final round is present, prefer the final round lines!
    """
    # If there's an Instant runoff or Runoff section, parse from there onward
    for kw in (r"Instant runoff", r"Final round", r"Runoff"):
        m = re.search(kw, block, re.I)
        if m:
            sub = block[m.start():]
            if re.search(r"\d+(?:\.\d+)?%", sub):
                block = sub
                break

    cands = []
    # Match lines with {{Party stripe|...}} Name (Party) XX.X%
    pat = re.compile(r"\{\{Party stripe\|([^}]+)\}\}([^\n\r]*?)\(([^()]+)\)\s*(\d+(?:\.\d+)?)%", re.I)
    for m in pat.finditer(block):
        nm = clean_name(m.group(2))
        pty = map_party(m.group(3))
        pct = float(m.group(4))
        if nm and pct > 0:
            cands.append([nm, pty, round(pct * 100)])
    # Also handle unopposed (100% or "Unopposed")
    if not cands:
        m = re.search(r"\{\{Party stripe\|([^}]+)\}\}([^\n\r]*?)\(([^()]+)\)", block, re.I)
        if m:
            nm = clean_name(m.group(2))
            pty = map_party(m.group(3))
            if nm:
                cands.append([nm, pty, 10000])
    # Deduplicate & sort descending
    seen = set()
    uniq = []
    for c in sorted(cands, key=lambda x: -x[2]):
        if c[0] not in seen:
            seen.add(c[0])
            uniq.append(c)
    return uniq


def parse_statewide_races(fn, is_senate=False):
    txt = open(os.path.join(SRC, fn), encoding="utf-8").read()
    # Find all tables with "Candidates" header
    races = []
    seen_keys = set()
    for tb in re.findall(r"\{\|.*?\|\}", txt, re.S):
        if "Candidates" not in tb or "{{Party stripe" not in tb:
            continue
        is_special_tbl = bool(re.search(r"special election|Class 3", tb[:600], re.I)) and is_senate
        rows = re.split(r"\n\|-", tb)
        for row in rows[1:]:
            # Find state in first cell (! ...)
            first_ln = row.strip().splitlines()[0] if row.strip() else ""
            st_ab = None
            for nm, ab in STATES.items():
                if re.search(r"(?:\||\b)" + re.escape(nm) + r"(?:\]\]|\b)", first_ln):
                    st_ab = ab
                    break
            if not st_ab:
                continue
            sp = 1 if (is_special_tbl or "special" in first_ln.lower()) else 0
            key = (st_ab, sp)
            if key in seen_keys:
                continue
            cands = parse_candidates_block(row)
            if not cands:
                continue
            tot = sum(c[2] for c in cands)
            other = max(0, 10000 - tot)
            races.append({"s": st_ab, "sp": sp, "ro": 0, "c": cands, "o": other, "t": max(tot, 10000), "w": 1})
            seen_keys.add(key)
    races.sort(key=lambda r: (r["s"], r["sp"]))
    return races


def parse_house_2026():
    txt = open(os.path.join(SRC, "2026_United_States_House_of_Representatives_elections.wiki"), encoding="utf-8").read()
    d = {}
    # Split on |- rows that contain {{ushr|ST|NUM|...}}
    rows = re.split(r"\n\|-", txt)
    for row in rows:
        m = re.search(r"\{\{ushr\|([A-Z]{2})\|(\d+|AL)\|[^}]*\}\}", row, re.I)
        if not m:
            continue
        st = m.group(1).upper()
        if st not in STATES.values():
            continue
        raw_num = m.group(2).upper()
        num = 0 if (raw_num == "AL" or st in AT_LARGE) else int(raw_num)
        key = f"{st}-{num}"
        cands = parse_candidates_block(row)
        if not cands:
            continue
        tot = sum(c[2] for c in cands)
        other = max(0, 10000 - tot)
        d[key] = {"c": cands, "o": other, "w": 1}
    return d


def main():
    sen26 = parse_statewide_races("2026_United_States_Senate_elections.wiki", is_senate=True)
    gov26 = parse_statewide_races("2026_United_States_gubernatorial_elections.wiki", is_senate=False)
    house26 = parse_house_2026()

    print(f"Parsed 2026 Senate: {len(sen26)} races")
    print(f"Parsed 2026 Governors: {len(gov26)} races")
    print(f"Parsed 2026 House: {len(house26)} districts")

    # Update data/cong/senate.json
    sen_p = os.path.join(SITE, "data", "cong", "senate.json")
    sen_j = json.load(open(sen_p, encoding="utf-8"))
    sen_j["hist"]["2026"] = sen26
    json.dump(sen_j, open(sen_p, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)

    # Update data/cong/gov.json
    gov_p = os.path.join(SITE, "data", "cong", "gov.json")
    gov_j = json.load(open(gov_p, encoding="utf-8"))
    gov_j["hist"]["2026"] = gov26
    json.dump(gov_j, open(gov_p, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)

    # Write data/cong/house2026.json
    h_p = os.path.join(SITE, "data", "cong", "house2026.json")
    json.dump({"d": house26, "cd": "cd119"}, open(h_p, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)

    # Compute state-level 2026 D two-party share across Senate, Governor, and House for coalitions.py!
    st_shares = {}
    for ab in STATES.values():
        vals = []
        for lst in (sen26, gov26):
            for r in lst:
                if r["s"] == ab:
                    dv = sum(c[2] for c in r["c"] if c[1] == "D")
                    rv = sum(c[2] for c in r["c"] if c[1] == "R")
                    if dv + rv > 0:
                        vals.append(dv / (dv + rv))
        # House average across districts in state
        hd, hr = 0, 0
        for k, v in house26.items():
            if k.startswith(ab + "-"):
                dv = sum(c[2] for c in v["c"] if c[1] == "D")
                rv = sum(c[2] for c in v["c"] if c[1] == "R")
                hd += dv; hr += rv
        if hd + hr > 0:
            vals.append(hd / (hd + hr))
        if vals:
            st_shares[ab] = round(sum(vals) / len(vals), 4)

    m_p = os.path.join(SRC, "midterm_2026_margins.json")
    json.dump(st_shares, open(m_p, "w", encoding="utf-8"), indent=2)
    print(f"Saved 2026 state D-share summary for {len(st_shares)} states -> {m_p}")
    for ab in ("KS", "NM", "TX", "OH", "IA", "GA", "NV", "AK"):
        print(f"  2026 {ab} avg D two-party share: {st_shares.get(ab, 0)*100:.1f}%")


if __name__ == "__main__":
    main()
