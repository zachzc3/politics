"""Build data/coalitions.json: empirical multi-party faction models from county primary + general returns.

Usage: python scripts/build_coalitions.py <site_dir>
Produces data/coalitions.json with two scenarios:
  1. modern (2024 electorate split by 2016/2020/2024 county primary coalitions):
     5 parties: Progressive Left, Mainstream Liberal, Moderate Center-Right, Traditional Conservative, Populist Right
  2. era1970s (1976 electorate split by 1972 D & 1976 R primary coalitions):
     5 parties: New Politics Liberal, Labor/Establishment Dem, Southern Populist (Wallace), Moderate GOP (Ford), Conservative GOP (Reagan)
"""
import json
import os
import sys
from collections import defaultdict

SITE = sys.argv[1]

ST_FIPS = {
    "01":"AL","02":"AK","04":"AZ","05":"AR","06":"CA","08":"CO","09":"CT","10":"DE","11":"DC","12":"FL",
    "13":"GA","15":"HI","16":"ID","17":"IL","18":"IN","19":"IA","20":"KS","21":"KY","22":"LA","23":"ME",
    "24":"MD","25":"MA","26":"MI","27":"MN","28":"MS","29":"MO","30":"MT","31":"NE","32":"NV","33":"NH",
    "34":"NJ","35":"NM","36":"NY","37":"NC","38":"ND","39":"OH","40":"OK","41":"OR","42":"PA","44":"RI",
    "45":"SC","46":"SD","47":"TN","48":"TX","49":"UT","50":"VT","51":"VA","53":"WA","54":"WV","55":"WI","56":"WY"
}
NAME_TO_ABBR = {
    "Alabama":"AL","Alaska":"AK","Arizona":"AZ","Arkansas":"AR","California":"CA","Colorado":"CO","Connecticut":"CT",
    "Delaware":"DE","District of Columbia":"DC","Florida":"FL","Georgia":"GA","Hawaii":"HI","Idaho":"ID","Illinois":"IL",
    "Indiana":"IN","Iowa":"IA","Kansas":"KS","Kentucky":"KY","Louisiana":"LA","Maine":"ME","Maryland":"MD",
    "Massachusetts":"MA","Michigan":"MI","Minnesota":"MN","Mississippi":"MS","Missouri":"MO","Montana":"MT",
    "Nebraska":"NE","Nevada":"NV","New Hampshire":"NH","New Jersey":"NJ","New Mexico":"NM","New York":"NY",
    "North Carolina":"NC","North Dakota":"ND","Ohio":"OH","Oklahoma":"OK","Oregon":"OR","Pennsylvania":"PA",
    "Rhode Island":"RI","South Carolina":"SC","South Dakota":"SD","Tennessee":"TN","Texas":"TX","Utah":"UT",
    "Vermont":"VT","Virginia":"VA","Washington":"WA","West Virginia":"WV","Wisconsin":"WI","Wyoming":"WY"
}
SOUTH = {"AL","AR","FL","GA","KY","LA","MS","NC","OK","SC","TN","TX","VA","WV"}
NE_MOD = {"CT","DE","MA","MD","ME","NH","NJ","NY","PA","RI","VT"}

res24 = json.load(open(os.path.join(SITE, "data", "results.json"), encoding="utf-8"))
s24 = json.load(open(os.path.join(SITE, "data", "studio", "2024.json"), encoding="utf-8"))
s76 = json.load(open(os.path.join(SITE, "data", "studio", "1976.json"), encoding="utf-8"))
pmaps = json.load(open(os.path.join(SITE, "data", "primaries_maps.json"), encoding="utf-8"))["maps"]
c16d = json.load(open(os.path.join(SITE, "data", "prim_cty", "2016_D.json"), encoding="utf-8"))
c16r = json.load(open(os.path.join(SITE, "data", "prim_cty", "2016_R.json"), encoding="utf-8"))
c20d = json.load(open(os.path.join(SITE, "data", "prim_cty", "2020_D.json"), encoding="utf-8"))
c24r = json.load(open(os.path.join(SITE, "data", "prim_cty", "2024_R.json"), encoding="utf-8"))
c12r = json.load(open(os.path.join(SITE, "data", "prim_cty", "2012_R.json"), encoding="utf-8"))
c72d = json.load(open(os.path.join(SITE, "data", "prim_cty", "1972_D.json"), encoding="utf-8"))
c76r = json.load(open(os.path.join(SITE, "data", "prim_cty", "1976_R.json"), encoding="utf-8"))
h76 = json.load(open(os.path.join(SITE, "data", "h", "1976.json"), encoding="utf-8"))


def get_seats_ev(studio_data):
    out = {}
    for row in studio_data["st"]:
        n, ab, kind, ev, hs = row[0], row[1], row[2], row[3], row[4]
        if ab in NAME_TO_ABBR.values():
            out[ab] = (hs, ev)
    return out


def build_modern():
    """5 modern factions:
      0: Progressive Left (Sanders/Warren wing)
      1: Mainstream Liberal (Clinton/Biden wing)
      2: Moderate Center-Right (Haley/Kasich/Rubio/Romney wing)
      3: Traditional Conservative (Cruz/Santorum/Evangelical wing)
      4: Populist Right (Trump wing)
    """
    seats24 = get_seats_ev(s24)
    # Precompute state-level fallback splits from 2016 D & 2016 R state primary tables
    st_prog_share = {}
    for ab, rec in pmaps.get("2016_D", {}).get("prim", {}).items():
        top = {nm: (pct or 0) for nm, pct, _, _ in rec.get("top", [])}
        bs = top.get("Bernie Sanders", 0); hc = top.get("Hillary Clinton", 0)
        if bs + hc > 0:
            st_prog_share[ab] = bs / (bs + hc)

    st_gop_split = {}
    for ab, rec in pmaps.get("2016_R", {}).get("prim", {}).items():
        top = {nm: (pct or 0) for nm, pct, _, _ in rec.get("top", [])}
        tr = top.get("Donald Trump", 0)
        cz = top.get("Ted Cruz", 0)
        md = top.get("John Kasich", 0) + top.get("Marco Rubio", 0) + top.get("Jeb Bush", 0)
        tot = tr + cz + md
        if tot > 0:
            st_gop_split[ab] = (md / tot, cz / tot, tr / tot)

    # Also fold in 2024 R Haley share per state for Moderate Center-Right
    st_haley = {}
    for ab, rec in pmaps.get("2024_R", {}).get("prim", {}).items():
        top = {nm: (pct or 0) for nm, pct, _, _ in rec.get("top", [])}
        hl = top.get("Nikki Haley", 0); tr = top.get("Donald Trump", 0)
        if hl + tr > 0:
            st_haley[ab] = hl / (hl + tr)

    st_votes = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0.0])
    cty_out = {}  # fips -> [winner_idx, p0, p1, p2, p3, p4] (rounded ints summing to 100)

    for fips, c in res24["counties"].items():
        ab = ST_FIPS.get(fips[:2])
        if not ab:
            continue
        D = float(c.get("D") or 0)
        R = float(c.get("R") or 0)
        if D + R <= 0:
            continue

        # --- Dem split: Progressive (0) vs Mainstream Liberal (1) ---
        prog = st_prog_share.get(ab, 0.42)
        rec16d = c16d["c"].get(fips)
        if rec16d and len(rec16d) >= 4 and rec16d[3]:
            by_nm = {c16d["cands"][ci]: v for ci, v, _ in rec16d[3]}
            bs = by_nm.get("Bernie Sanders", 0); hc = by_nm.get("Hillary Clinton", 0)
            if bs + hc > 0:
                prog = bs / (bs + hc)
        elif rec16d:
            w = c16d["cands"][rec16d[0]]
            prog = 0.56 if w == "Bernie Sanders" else 0.36
        # Blend with 2020 D county signal (Sanders/Warren -> +0.10 progressive; Biden -> -0.05)
        rec20d = c20d["c"].get(fips)
        if rec20d:
            w20 = c20d["cands"][rec20d[0]]
            if w20 in ("Bernie Sanders", "Elizabeth Warren"):
                prog = min(0.82, prog * 0.72 + 0.62 * 0.28)
            elif w20 == "Joe Biden":
                prog = max(0.14, prog * 0.78 + 0.32 * 0.22)
        prog = max(0.12, min(0.85, prog))

        # --- GOP split: Moderate Center-Right (2), Traditional Conservative (3), Populist Right (4) ---
        mod, trad, pop = st_gop_split.get(ab, (0.24, 0.28, 0.48))
        rec16r = c16r["c"].get(fips)
        if rec16r and len(rec16r) >= 4 and rec16r[3]:
            by_nm = {c16r["cands"][ci]: v for ci, v, _ in rec16r[3]}
            tr = by_nm.get("Donald Trump", 0)
            cz = by_nm.get("Ted Cruz", 0) + by_nm.get("Ben Carson", 0)
            md = by_nm.get("John Kasich", 0) + by_nm.get("Marco Rubio", 0) + by_nm.get("Jeb Bush", 0)
            tot = tr + cz + md
            if tot > 0:
                mod, trad, pop = md / tot, cz / tot, tr / tot
        elif rec16r:
            w16 = c16r["cands"][rec16r[0]]
            if w16 == "Donald Trump": mod, trad, pop = 0.20, 0.24, 0.56
            elif w16 == "Ted Cruz": mod, trad, pop = 0.18, 0.50, 0.32
            elif w16 in ("Marco Rubio", "John Kasich"): mod, trad, pop = 0.46, 0.22, 0.32

        # Blend with 2024 R county Haley/Trump shade (shifts moderate vs populist to reflect 2024 realignment)
        rec24r = c24r["c"].get(fips)
        if rec24r:
            w24 = c24r["cands"][rec24r[0]]
            pct24 = rec24r[1] if len(rec24r) > 1 else 65
            if w24 == "Nikki Haley":
                mod = mod * 0.55 + 0.52 * 0.45
                pop = pop * 0.60 + 0.28 * 0.40
            elif pct24 >= 80:
                pop = pop * 0.65 + 0.68 * 0.35
                mod = mod * 0.70 + 0.12 * 0.30
        elif ab in st_haley:
            hl = st_haley[ab]
            mod = mod * 0.75 + hl * 0.25

        # Normalize GOP shares
        gs = mod + trad + pop
        mod, trad, pop = mod / gs, trad / gs, pop / gs

        v = [D * prog, D * (1 - prog), R * mod, R * trad, R * pop]
        for i in range(5):
            st_votes[ab][i] += v[i]

        tot = sum(v)
        pcts = [round(x / tot * 100) for x in v]
        wi = max(range(5), key=lambda i: v[i])
        cty_out[fips] = [wi] + pcts

    states_out = {}
    for ab, v in sorted(st_votes.items()):
        hs, ev = seats24.get(ab, (1, 3))
        states_out[ab] = {"hs": hs, "ev": ev, "v": [round(x) for x in v]}

    return {
        "name": "Modern 5-Party America (2024 electorate)",
        "sub": "2024 county general-election totals split by each county's 2016–2024 primary faction voting patterns.",
        "parties": [
            {"id": 0, "n": "Progressive Left", "ab": "PRG", "col": "#1b9e77", "pos": -0.62, "desc": "College-town & progressive base (Sanders / Warren primary wing)"},
            {"id": 1, "n": "Mainstream Liberal", "ab": "LIB", "col": "#2f6db5", "pos": -0.28, "desc": "Suburban, urban & Black Democratic base (Clinton / Biden primary wing)"},
            {"id": 2, "n": "Moderate Center-Right", "ab": "MOD", "col": "#e6ab02", "pos": 0.22, "desc": "Affluent suburban & business GOP base (Kasich / Rubio / Haley primary wing)"},
            {"id": 3, "n": "Traditional Conservative", "ab": "CON", "col": "#d95f02", "pos": 0.56, "desc": "Religious & constitutional conservative base (Cruz / Santorum primary wing)"},
            {"id": 4, "n": "Populist Right", "ab": "POP", "col": "#b2182b", "pos": 0.72, "desc": "Working-class & rural nationalist base (Trump primary wing)"},
        ],
        "states": states_out,
        "counties": cty_out,
    }


def build_1970s():
    """5 historical 1970s factions (the New Deal Coalition Fracture):
      0: New Politics Liberal (McGovern)
      1: Labor / Establishment Dem (Humphrey / Muskie / Carter)
      2: Southern Populist (George Wallace)
      3: Moderate GOP (Gerald Ford / Rockefeller)
      4: Conservative GOP (Ronald Reagan / Goldwater)
    """
    seats76 = get_seats_ev(s76)
    # State primary splits from 1972 D and 1976 R
    st_d72 = {}
    for ab, rec in pmaps.get("1972_D", {}).get("prim", {}).items():
        top = {nm: (pct or 0) for nm, pct, _, _ in rec.get("top", [])}
        mg = top.get("George McGovern", 0)
        wl = top.get("George Wallace", 0)
        hb = top.get("Hubert Humphrey", 0) + top.get("Edmund Muskie", 0) + top.get("Henry M. Jackson", 0)
        tot = mg + wl + hb
        if tot > 0:
            st_d72[ab] = (mg / tot, hb / tot, wl / tot)

    st_r76 = {}
    for ab, rec in pmaps.get("1976_R", {}).get("prim", {}).items():
        top = {nm: (pct or 0) for nm, pct, _, _ in rec.get("top", [])}
        fd = top.get("Gerald Ford", 0); rg = top.get("Ronald Reagan", 0)
        if fd + rg > 0:
            st_r76[ab] = (fd / (fd + rg), rg / (fd + rg))

    st_votes = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0.0])
    cty_out = {}

    for g in h76["topo"]["objects"]["c"]["geometries"]:
        p = g.get("properties") or {}
        fips = p.get("f")
        vraw = p.get("v")
        if not fips or not vraw or len(vraw) < 2:
            continue
        ab = ST_FIPS.get(fips[:2]) or NAME_TO_ABBR.get(p.get("s", ""))
        if not ab:
            continue
        # In 1976.json: index 0 is Ford (R), index 1 is Carter (D)
        R, D = float(vraw[0] or 0), float(vraw[1] or 0)
        if D + R <= 0:
            continue

        # Dem split: McGovern (0), Humphrey/Labor (1), Wallace (2)
        if ab in st_d72:
            mg, hb, wl = st_d72[ab]
        elif ab in SOUTH:
            mg, hb, wl = 0.16, 0.34, 0.50
        elif ab in NE_MOD:
            mg, hb, wl = 0.42, 0.46, 0.12
        else:
            mg, hb, wl = 0.34, 0.44, 0.22

        rec72 = c72d["c"].get(fips)
        if rec72:
            w72 = c72d["cands"][rec72[0]]
            if w72 == "George McGovern": mg, hb, wl = mg * 0.4 + 0.55 * 0.6, hb * 0.5 + 0.30 * 0.5, wl * 0.5 + 0.15 * 0.5
            elif w72 == "George Wallace": mg, hb, wl = mg * 0.5 + 0.14 * 0.5, hb * 0.5 + 0.28 * 0.5, wl * 0.4 + 0.58 * 0.6
            elif w72 in ("Hubert Humphrey", "Edmund Muskie"): mg, hb, wl = mg * 0.5 + 0.26 * 0.5, hb * 0.4 + 0.56 * 0.6, wl * 0.5 + 0.18 * 0.5
        ds = mg + hb + wl
        mg, hb, wl = mg / ds, hb / ds, wl / ds

        # GOP split: Ford (3) vs Reagan (4)
        if ab in st_r76:
            fd, rg = st_r76[ab]
        elif ab in SOUTH:
            fd, rg = 0.38, 0.62
        elif ab in NE_MOD:
            fd, rg = 0.72, 0.28
        else:
            fd, rg = 0.50, 0.50

        rec76 = c76r["c"].get(fips)
        if rec76:
            w76 = c76r["cands"][rec76[0]]
            pct76 = (rec76[1] if len(rec76) > 1 else 60) / 100.0
            if w76 == "Gerald Ford":
                fd, rg = pct76, 1 - pct76
            elif w76 == "Ronald Reagan":
                rg, fd = pct76, 1 - pct76

        v = [D * mg, D * hb, D * wl, R * fd, R * rg]
        for i in range(5):
            st_votes[ab][i] += v[i]
        tot = sum(v)
        pcts = [round(x / tot * 100) for x in v]
        wi = max(range(5), key=lambda i: v[i])
        cty_out[fips] = [wi] + pcts

    states_out = {}
    for ab, v in sorted(st_votes.items()):
        hs, ev = seats76.get(ab, (1, 3))
        states_out[ab] = {"hs": hs, "ev": ev, "v": [round(x) for x in v]}

    return {
        "name": "1970s 5-Party America (New Deal Fracture)",
        "sub": "1976 county electorate split by 1972 Democratic (Wallace / McGovern / Humphrey) and 1976 Republican (Ford / Reagan) primary coalitions.",
        "parties": [
            {"id": 0, "n": "New Politics Liberal", "ab": "NPL", "col": "#1b9e77", "pos": -0.60, "desc": "Anti-war, youth & college-town liberals (George McGovern wing)"},
            {"id": 1, "n": "Labor & Mainstream Dem", "ab": "LAB", "col": "#2f6db5", "pos": -0.32, "desc": "Northern union, urban & establishment Democrats (Humphrey / Muskie wing)"},
            {"id": 2, "n": "Southern Populist", "ab": "SOU", "col": "#8c564b", "pos": 0.05, "desc": "Southern conservative & protest Democrats (George Wallace wing; high Dim 2)"},
            {"id": 3, "n": "Moderate Republican", "ab": "MOD", "col": "#e6ab02", "pos": 0.30, "desc": "Northeast & Midwest moderate Republicans (Gerald Ford / Rockefeller wing)"},
            {"id": 4, "n": "Conservative Republican", "ab": "CON", "col": "#b2182b", "pos": 0.68, "desc": "Sunbelt & Western movement conservatives (Ronald Reagan / Goldwater wing)"},
        ],
        "states": states_out,
        "counties": cty_out,
    }


def main():
    # Double check 1976.json candidate order
    print("1976.json candidates:", h76.get("c"))
    out = {"modern": build_modern(), "era1970s": build_1970s()}
    outp = os.path.join(SITE, "data", "coalitions.json")
    json.dump(out, open(outp, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
    print(f"Wrote {outp} ({os.path.getsize(outp)//1024} KB)")
    for sk, sc in out.items():
        tot = [0] * 5
        for st in sc["states"].values():
            for i in range(5):
                tot[i] += st["v"][i]
        gt = sum(tot) or 1
        print(f"  {sk}: {len(sc['states'])} states, {len(sc['counties'])} counties")
        for p, v in zip(sc["parties"], tot):
            print(f"    {p['n']:26s}: {v/gt*100:5.1f}%")


if __name__ == "__main__":
    main()
