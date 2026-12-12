"""Build data/coalitions.json: multi-year empirical 5-party faction models (1976, 2012, 2016, 2020, 2024).

Usage: python scripts/build_coalitions.py <site_dir>

Key methodological upgrades over pure primary splits:
1. Calendar-free general-election swing (Romney 2012 vs. Trump 2016/2020/2024) separates Populist Right
   from Moderate Center-Right / Traditional Conservative without primary-calendar momentum bias
   (e.g., Indiana/WV/CA voting after the 2016 GOP field collapsed, or Ohio's favorite-son Kasich effect).
2. Late-calendar 2016 primary states (May-June) are down-weighted so dropout momentum does not distort them.
3. National intra-party faction shares are raked/calibrated to published polling benchmarks
   (YouGov 2025/2026 MAGA vs. Traditional GOP, UMass Amherst Poll 2026, Pew Political Typology 2014-2021)
   while preserving each county's exact real two-party vote total and relative geographic lean.
"""
import json
import math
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
# States whose 2016 GOP primaries occurred in May/June after rivals dropped out or were eliminated
LATE_2016_GOP = {"IN", "NE", "WV", "OR", "WA", "CA", "MT", "NJ", "NM", "SD"}
CT_PR_TO_LEGACY = {"09110":"09003","09120":"09001","09130":"09007","09140":"09009","09150":"09015","09160":"09005","09170":"09009","09180":"09011","09190":"09001"}
FIPS_REMAP = {"46113": "46102", "51515": "51019"}

res24 = json.load(open(os.path.join(SITE, "data", "results.json"), encoding="utf-8"))
pmaps = json.load(open(os.path.join(SITE, "data", "primaries_maps.json"), encoding="utf-8"))["maps"]
c16d = json.load(open(os.path.join(SITE, "data", "prim_cty", "2016_D.json"), encoding="utf-8"))
c16r = json.load(open(os.path.join(SITE, "data", "prim_cty", "2016_R.json"), encoding="utf-8"))
c20d = json.load(open(os.path.join(SITE, "data", "prim_cty", "2020_D.json"), encoding="utf-8"))
c24r = json.load(open(os.path.join(SITE, "data", "prim_cty", "2024_R.json"), encoding="utf-8"))
c12r = json.load(open(os.path.join(SITE, "data", "prim_cty", "2012_R.json"), encoding="utf-8"))
c08d = json.load(open(os.path.join(SITE, "data", "prim_cty", "2008_D.json"), encoding="utf-8"))
c72d = json.load(open(os.path.join(SITE, "data", "prim_cty", "1972_D.json"), encoding="utf-8"))
c76r = json.load(open(os.path.join(SITE, "data", "prim_cty", "1976_R.json"), encoding="utf-8"))


def load_hist_counties(year):
    """Return {fips: (R, D)} from data/h/{year}.json (remapping legacy FIPS to 2024 geo.json where needed)."""
    h = json.load(open(os.path.join(SITE, "data", "h", f"{year}.json"), encoding="utf-8"))
    out = {}
    for g in h["topo"]["objects"]["c"]["geometries"]:
        p = g.get("properties") or {}
        f = p.get("f")
        v = p.get("v")
        if not f or not v or len(v) < 2:
            continue
        f = FIPS_REMAP.get(f, f)
        out[f] = (float(v[0] or 0), float(v[1] or 0))
    # Map CT legacy counties to 2024 planning regions so 2024 geo.json renders CT seamlessly
    for pr, leg in CT_PR_TO_LEGACY.items():
        if pr not in out and leg in out:
            out[pr] = out[leg]
    return out


def get_seats_ev(year):
    s = json.load(open(os.path.join(SITE, "data", "studio", f"{year}.json"), encoding="utf-8"))
    out = {}
    for row in s["st"]:
        ab, ev, hs = row[1], row[3], row[4]
        if ab in NAME_TO_ABBR.values():
            out[ab] = (hs, ev)
    return out


def logit(p):
    p = max(0.03, min(0.97, p))
    return math.log(p / (1.0 - p))


def inv_logit(z):
    return 1.0 / (1.0 + math.exp(-max(-10, min(10, z))))


def rake_group(items, target_shares):
    """Calibrate county-level shares within a party (D or R) so weighted national average hits target_shares.
    items: list of (weight, [s0, s1, ...])
    Uses multiplicative scaling (softmax / log-linear raking) so county relative ordering is strictly preserved.
    """
    k = len(target_shares)
    mult = [1.0] * k
    for _ in range(18):
        totals = [0.0] * k
        grand = 0.0
        for w, s in items:
            adj = [s[i] * mult[i] for i in range(k)]
            asum = sum(adj) or 1.0
            for i in range(k):
                totals[i] += w * (adj[i] / asum)
            grand += w
        if grand <= 0:
            break
        for i in range(k):
            cur = totals[i] / grand
            if cur > 1e-6:
                mult[i] *= (target_shares[i] / cur) ** 0.75
    # Return calibrated shares
    res = []
    for _, s in items:
        adj = [s[i] * mult[i] for i in range(k)]
        asum = sum(adj) or 1.0
        res.append([x / asum for x in adj])
    return res


# Load general-election county tables for 2012, 2016, 2020, 2024
GEN = {
    2012: load_hist_counties(2012),
    2016: load_hist_counties(2016),
    2020: load_hist_counties(2020),
    2024: {f: (float(c.get("R") or 0), float(c.get("D") or 0)) for f, c in res24["counties"].items()},
}

# Precompute Romney 2012 two-party R share per county AND Trump 2016/2024 R share per county
R_SHARE = {}
for y in (2012, 2016, 2020, 2024):
    R_SHARE[y] = {f: (r / (r + d)) for f, (r, d) in GEN[y].items() if (r + d) > 0}

# State-level primary fallback splits
ST_PROG_16 = {}
for ab, rec in pmaps.get("2016_D", {}).get("prim", {}).items():
    top = {nm: (pct or 0) for nm, pct, _, _ in rec.get("top", [])}
    bs, hc = top.get("Bernie Sanders", 0), top.get("Hillary Clinton", 0)
    if bs + hc > 0:
        ST_PROG_16[ab] = bs / (bs + hc)

ST_GOP_16 = {}
for ab, rec in pmaps.get("2016_R", {}).get("prim", {}).items():
    top = {nm: (pct or 0) for nm, pct, _, _ in rec.get("top", [])}
    tr = top.get("Donald Trump", 0)
    cz = top.get("Ted Cruz", 0)
    md = top.get("John Kasich", 0) + top.get("Marco Rubio", 0) + top.get("Jeb Bush", 0)
    if tr + cz + md > 0:
        ST_GOP_16[ab] = (md / (tr + cz + md), cz / (tr + cz + md), tr / (tr + cz + md))

MODERN_PARTIES = [
    {"id": 0, "n": "Progressive Left", "ab": "PRG", "col": "#1b9e77", "pos": -0.68, "desc": "College-town & progressive left (Sanders / Warren wing; Pew Progressive Left)"},
    {"id": 1, "n": "Mainstream Liberal", "ab": "LIB", "col": "#2f6db5", "pos": -0.32, "desc": "Core Democratic coalition (urban, Black & union base; Pew Establishment Liberals)"},
    {"id": 2, "n": "Moderate / Centrist", "ab": "MOD", "col": "#e6ab02", "pos": 0.02, "desc": "Cross-partisan center: pulls from BOTH moderate Democrats and Romney/Haley Republicans"},
    {"id": 3, "n": "Traditional Conservative", "ab": "CON", "col": "#d95f02", "pos": 0.48, "desc": "Religious, suburban & institutional conservatives (Cruz / Romney-conservative / non-MAGA GOP)"},
    {"id": 4, "n": "Populist Right", "ab": "POP", "col": "#b2182b", "pos": 0.74, "desc": "Working-class & rural nationalist base (Trump-swing / YouGov & UMass MAGA GOP)"},
]

# Symmetric 3-way split inside BOTH parties!
# Each party splits into 3 wings, with the middle wing of BOTH Democrats (moderate Dems) and Republicans (moderate/Romney GOP)
# feeding the cross-partisan Moderate / Centrist party!
# Format: year -> ([d_prog, d_lib, d_mod], [r_mod, r_trad, r_pop], title, sub)
YEAR_TARGETS = {
    2012: ([0.24, 0.50, 0.26], [0.34, 0.42, 0.24], "2012 (Romney–Obama Era)",
           "Pre-MAGA electorate with a cross-partisan Moderate/Centrist party drawing from both moderate Democrats and Romney Republicans; calibrated to Pew 2014 Typology."),
    2016: ([0.32, 0.44, 0.24], [0.22, 0.34, 0.44], "2016 (Trump & Sanders Disruption)",
           "2016 county returns + Romney-to-Trump general-election swing + de-biased primaries, with moderate Democrats and moderate Republicans feeding a cross-partisan Center party."),
    2020: ([0.28, 0.46, 0.26], [0.20, 0.30, 0.50], "2020 (COVID & Suburban Realignment)",
           "2020 county returns + 2012→2020 suburban vs. rural swing; Moderate/Centrist and Mainstream Liberal surge in suburbs while Populist Right holds its rural floor."),
    2024: ([0.31, 0.46, 0.23], [0.18, 0.28, 0.54], "2024 (Presidential Electorate · Polling-Calibrated)",
           "Symmetric 5-party model: 3 Democratic wings + 3 Republican wings where moderate Dems & Romney/Haley Republicans unite in a cross-partisan Center; calibrated to YouGov (~54% MAGA GOP) & Pew Typology."),
    2026: ([0.33, 0.44, 0.23], [0.22, 0.31, 0.47], "2026 (Midterm-Informed · UMass Sept 2026 Poll)",
           "2024 county base shifted by real 2026 Senate, Governor & House midterm swings + UMass Sept 2026 poll (MAGA dip among Republicans, stronger Center & Democratic wings)."),
}


def load_2026_state_d_share():
    """Compute each state's 2026 midterm average D two-party share from data/cong/senate.json, gov.json, house2026.json."""
    sen = json.load(open(os.path.join(SITE, "data", "cong", "senate.json"), encoding="utf-8"))["hist"].get("2026", [])
    gov = json.load(open(os.path.join(SITE, "data", "cong", "gov.json"), encoding="utf-8"))["hist"].get("2026", [])
    h26 = json.load(open(os.path.join(SITE, "data", "cong", "house2026.json"), encoding="utf-8"))["d"]
    out = {}
    for ab in NAME_TO_ABBR.values():
        vals = []
        for lst in (sen, gov):
            for r in lst:
                if r["s"] == ab:
                    dv = sum(c[2] for c in r["c"] if c[1] == "D")
                    rv = sum(c[2] for c in r["c"] if c[1] == "R")
                    if dv + rv > 0:
                        vals.append(dv / (dv + rv))
        hd = hr = 0
        for k, v in h26.items():
            if k.startswith(ab + "-"):
                hd += sum(c[2] for c in v["c"] if c[1] == "D")
                hr += sum(c[2] for c in v["c"] if c[1] == "R")
        if hd + hr > 0:
            vals.append(hd / (hd + hr))
        if vals:
            out[ab] = sum(vals) / len(vals)
    return out


def build_2026_gen():
    """Shift 2024 county (R, D) vote totals by 65% of each state's real 2024->2026 midterm D-share swing (in logit space)."""
    st26 = load_2026_state_d_share()
    # Compute 2024 state D share
    st24_d, st24_r = defaultdict(float), defaultdict(float)
    for f, (r, d) in GEN[2024].items():
        ab = ST_FIPS.get(f[:2])
        if ab:
            st24_r[ab] += r; st24_d[ab] += d
    st_delta = {}
    for ab, d26 in st26.items():
        tot = st24_d[ab] + st24_r[ab]
        if tot > 0:
            d24 = st24_d[ab] / tot
            # Dampen slightly (0.65) so extreme midterm turnout swings don't over-extrapolate, while preserving true direction
            st_delta[ab] = (logit(d26) - logit(d24)) * 0.65
    out = {}
    for f, (r, d) in GEN[2024].items():
        ab = ST_FIPS.get(f[:2])
        tot = r + d
        if not ab or tot <= 0:
            continue
        dz = st_delta.get(ab, 0.0)
        d_new = inv_logit(logit(d / tot) + dz)
        out[f] = (tot * (1.0 - d_new), tot * d_new)
    return out


GEN[2026] = build_2026_gen()
R_SHARE[2026] = {f: (r / (r + d)) for f, (r, d) in GEN[2026].items() if (r + d) > 0}


def build_modern_year(year):
    seats = get_seats_ev(2024 if year == 2026 else year)
    dem_tgts, gop_tgts, title, sub = YEAR_TARGETS[year]
    gen = GEN[year]

    fips_list = []
    dem_raw = []  # (D_votes, [d_prog, d_lib, d_mod])
    gop_raw = []  # (R_votes, [r_mod, r_trad, r_pop])
    meta_list = []

    for fips, (R, D) in gen.items():
        ab = ST_FIPS.get(fips[:2])
        if not ab or (R + D) <= 0:
            continue

        # --- 1. Calendar-free Romney (2012) vs Trump (2016/2024) swing ---
        r12 = R_SHARE[2012].get(fips)
        r_tr = R_SHARE[2024].get(fips) if year >= 2020 else R_SHARE[2016].get(fips)
        if r_tr is None:
            r_tr = R_SHARE[2016].get(fips) or r12
        # Positive swing = Trump outran Romney (Populist Right signal); Negative = Romney outran Trump (Moderate/Traditional GOP signal)
        swing_rt = (r_tr - r12) if (r12 is not None and r_tr is not None) else 0.0
        # Also 2020 vs 2016 suburban/COVID shift
        r16 = R_SHARE[2016].get(fips)
        r20 = R_SHARE[2020].get(fips)
        swing_20 = (r20 - r16) if (r16 is not None and r20 is not None) else 0.0

        # --- 2. Democratic 3-way internal split (Progressive, Mainstream Liberal, Moderate Dem) ---
        # Cap extreme caucus-state Sanders skew (e.g., UT 79% caucus) by dampening toward state/national prior!
        prog = ST_PROG_16.get(ab, 0.36) * 0.55 + 0.36 * 0.45
        rec16d = c16d["c"].get(fips)
        if rec16d and len(rec16d) >= 4 and rec16d[3]:
            by_nm = {c16d["cands"][ci]: v for ci, v, _ in rec16d[3]}
            bs, hc = by_nm.get("Bernie Sanders", 0), by_nm.get("Hillary Clinton", 0)
            if bs + hc > 0:
                prog = (bs / (bs + hc)) * 0.65 + 0.36 * 0.35
        elif rec16d:
            prog = 0.46 if c16d["cands"][rec16d[0]] == "Bernie Sanders" else 0.30

        rec20d = c20d["c"].get(fips)
        d_mod_boost = 0.0
        if rec20d and year >= 2020:
            w20 = c20d["cands"][rec20d[0]]
            if w20 in ("Bernie Sanders", "Elizabeth Warren"):
                prog = prog * 0.70 + 0.54 * 0.30
            elif w20 in ("Pete Buttigieg", "Amy Klobuchar", "Michael Bloomberg"):
                d_mod_boost = 0.10
                prog = prog * 0.78 + 0.28 * 0.22
            elif w20 == "Joe Biden":
                prog = prog * 0.78 + 0.28 * 0.22
        elif year == 2012:
            rec08 = c08d["c"].get(fips)
            if rec08:
                w08 = c08d["cands"][rec08[0]]
                prog = prog * 0.7 + (0.38 if w08 == "Barack Obama" else 0.24) * 0.3

        # Moderate Dem share is higher in suburban Romney-to-Dem swing counties (-swing_rt) & competitive counties
        d_mod = max(0.10, min(0.45, 0.24 + max(-0.12, min(0.14, -swing_rt * 1.1)) + d_mod_boost))
        # Split remaining (1 - d_mod) between Progressive and Mainstream Liberal
        prog_rel = max(0.15, min(0.68, prog))
        d_prog = (1.0 - d_mod) * prog_rel
        d_lib = (1.0 - d_mod) * (1.0 - prog_rel)

        # --- 3. Republican internal split (Moderate Center-Right, Traditional Conservative, Populist Right) ---
        # Start from Romney-vs-Trump general-election swing (100% calendar-free!)
        # swing_rt typically ranges from -0.15 (Romney suburbs like Hamilton IN / Salt Lake UT) to +0.18 (Appalachia/rural OH/IA)
        pop_base = inv_logit(0.0 + swing_rt * 9.5 + (swing_20 * 3.0 if year >= 2020 else 0.0))
        mod_base = inv_logit(-0.6 - swing_rt * 10.5 - (swing_20 * 3.5 if year >= 2020 else 0.0))
        trad_base = max(0.15, 1.0 - 0.55 * pop_base - 0.55 * mod_base)
        # Normalize base from general-election swing
        bs_sum = mod_base + trad_base + pop_base
        mod, trad, pop = mod_base / bs_sum, trad_base / bs_sum, pop_base / bs_sum

        # Blend with 2012 GOP primary (Romney vs Santorum/Gingrich/Paul — great signal for Moderate vs Traditional Conservative!)
        rec12r = c12r["c"].get(fips)
        if rec12r:
            w12 = c12r["cands"][rec12r[0]]
            w_12 = 0.42 if year == 2012 else 0.20
            if w12 == "Mitt Romney":
                mod = mod * (1 - w_12) + 0.52 * w_12
                trad = trad * (1 - w_12) + 0.26 * w_12
                pop = pop * (1 - w_12) + 0.22 * w_12
            elif w12 in ("Rick Santorum", "Newt Gingrich"):
                mod = mod * (1 - w_12) + 0.16 * w_12
                trad = trad * (1 - w_12) + 0.54 * w_12
                pop = pop * (1 - w_12) + 0.30 * w_12
            elif w12 == "Ron Paul":
                mod = mod * (1 - w_12) + 0.35 * w_12
                trad = trad * (1 - w_12) + 0.30 * w_12
                pop = pop * (1 - w_12) + 0.35 * w_12

        # Blend with 2016 GOP primary — DE-WEIGHTED for late-calendar states (May/June) & Ohio favorite-son!
        rec16r = c16r["c"].get(fips)
        if rec16r and year >= 2016:
            w_16 = 0.12 if ab in LATE_2016_GOP else (0.18 if ab == "OH" else 0.34)
            if len(rec16r) >= 4 and rec16r[3]:
                by_nm = {c16r["cands"][ci]: v for ci, v, _ in rec16r[3]}
                tr = by_nm.get("Donald Trump", 0)
                cz = by_nm.get("Ted Cruz", 0) + by_nm.get("Ben Carson", 0)
                md = by_nm.get("John Kasich", 0) + by_nm.get("Marco Rubio", 0) + by_nm.get("Jeb Bush", 0)
                t16 = tr + cz + md
                if t16 > 0:
                    mod = mod * (1 - w_16) + (md / t16) * w_16
                    trad = trad * (1 - w_16) + (cz / t16) * w_16
                    pop = pop * (1 - w_16) + (tr / t16) * w_16
            else:
                w16 = c16r["cands"][rec16r[0]]
                if w16 == "Donald Trump":
                    pop = pop * (1 - w_16) + 0.56 * w_16
                elif w16 == "Ted Cruz":
                    trad = trad * (1 - w_16) + 0.52 * w_16
                elif w16 in ("Marco Rubio", "John Kasich"):
                    mod = mod * (1 - w_16) + 0.48 * w_16

        # Blend with 2024 GOP primary (Haley vs Trump margin shades) for 2024
        rec24r = c24r["c"].get(fips)
        if rec24r and year == 2024:
            w24 = c24r["cands"][rec24r[0]]
            pct24 = rec24r[1] if len(rec24r) > 1 else 65
            if w24 == "Nikki Haley":
                mod = mod * 0.65 + 0.52 * 0.35
                pop = pop * 0.72 + 0.24 * 0.28
            elif pct24 >= 82:
                pop = pop * 0.78 + 0.70 * 0.22
                mod = mod * 0.80 + 0.10 * 0.20

        gs = mod + trad + pop
        mod, trad, pop = mod / gs, trad / gs, pop / gs

        fips_list.append(fips)
        meta_list.append((ab, R, D, swing_rt))
        dem_raw.append((D, [d_prog, d_lib, d_mod]))
        gop_raw.append((R, [mod, trad, pop]))

    # Rake national intra-party totals to polling benchmarks!
    dem_cal = rake_group(dem_raw, dem_tgts)
    gop_cal = rake_group(gop_raw, gop_tgts)

    st_votes = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0.0])
    cty_out = {}
    for fips, (ab, R, D, _), ds, gs in zip(fips_list, meta_list, dem_cal, gop_cal):
        # Cross-partisan Moderate/Centrist (index 2) combines moderate Dems (D * ds[2]) + moderate GOP (R * gs[0])!
        v = [D * ds[0], D * ds[1], D * ds[2] + R * gs[0], R * gs[1], R * gs[2]]
        for i in range(5):
            st_votes[ab][i] += v[i]
        tot = sum(v) or 1.0
        pcts = [round(x / tot * 100) for x in v]
        wi = max(range(5), key=lambda i: v[i])
        cty_out[fips] = [wi] + pcts

    states_out = {}
    for ab, v in sorted(st_votes.items()):
        hs, ev = seats.get(ab, (1, 3))
        states_out[ab] = {"hs": hs, "ev": ev, "v": [round(x) for x in v]}

    return {"name": title, "sub": sub, "parties": MODERN_PARTIES, "states": states_out, "counties": cty_out}


def build_1976():
    seats76 = get_seats_ev(1976)
    h76 = load_hist_counties(1976)

    st_d72 = {}
    for ab, rec in pmaps.get("1972_D", {}).get("prim", {}).items():
        top = {nm: (pct or 0) for nm, pct, _, _ in rec.get("top", [])}
        mg = top.get("George McGovern", 0)
        wl = top.get("George Wallace", 0)
        hb = top.get("Hubert Humphrey", 0) + top.get("Edmund Muskie", 0) + top.get("Henry M. Jackson", 0)
        if mg + wl + hb > 0:
            st_d72[ab] = (mg / (mg + wl + hb), hb / (mg + wl + hb), wl / (mg + wl + hb))

    st_r76 = {}
    for ab, rec in pmaps.get("1976_R", {}).get("prim", {}).items():
        top = {nm: (pct or 0) for nm, pct, _, _ in rec.get("top", [])}
        fd, rg = top.get("Gerald Ford", 0), top.get("Ronald Reagan", 0)
        if fd + rg > 0:
            st_r76[ab] = (fd / (fd + rg), rg / (fd + rg))

    st_votes = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0.0])
    cty_out = {}
    for fips, (R, D) in h76.items():
        ab = ST_FIPS.get(fips[:2])
        if not ab or (R + D) <= 0:
            continue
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
            if w76 == "Gerald Ford": fd, rg = pct76, 1 - pct76
            elif w76 == "Ronald Reagan": rg, fd = pct76, 1 - pct76

        v = [D * mg, D * hb, D * wl, R * fd, R * rg]
        for i in range(5):
            st_votes[ab][i] += v[i]
        tot = sum(v) or 1.0
        pcts = [round(x / tot * 100) for x in v]
        wi = max(range(5), key=lambda i: v[i])
        cty_out[fips] = [wi] + pcts

    states_out = {}
    for ab, v in sorted(st_votes.items()):
        hs, ev = seats76.get(ab, (1, 3))
        states_out[ab] = {"hs": hs, "ev": ev, "v": [round(x) for x in v]}

    return {
        "name": "1976 (New Deal Fracture)",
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
    out = {
        "y1976": build_1976(),
        "y2012": build_modern_year(2012),
        "y2016": build_modern_year(2016),
        "y2020": build_modern_year(2020),
        "y2024": build_modern_year(2024),
        "y2026": build_modern_year(2026),
    }
    outp = os.path.join(SITE, "data", "coalitions.json")
    json.dump(out, open(outp, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
    print(f"Wrote {outp} ({os.path.getsize(outp)//1024} KB)")
    for sk, sc in out.items():
        tot = [0] * 5
        for st in sc["states"].values():
            for i in range(5):
                tot[i] += st["v"][i]
        gt = sum(tot) or 1
        print(f"  {sk}: " + " | ".join(f"{p['ab']} {v/gt*100:.1f}%" for p, v in zip(sc["parties"], tot)))
    for yr in ("y2024", "y2026"):
        for ab in ("UT", "KS", "NM", "IN", "VT"):
            v = out[yr]["states"][ab]["v"]
            t = sum(v) or 1
            wi = max(range(5), key=lambda i: v[i])
            print(f"  {yr} {ab}: winner={MODERN_PARTIES[wi]['ab']} " + " ".join(f"{MODERN_PARTIES[i]['ab']}:{v[i]/t*100:.1f}%" for i in range(5)))


if __name__ == "__main__":
    main()
