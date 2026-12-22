"""Add the 2026 midterms to data/shifts.json (American Shifts), leaving every earlier year as it is.

Usage: python -X utf8 scripts/add_shifts_2026.py <nhgis_csv_dir> <relig_cty.json> <acs_dir> .
<nhgis_csv_dir>   the first NHGIS extract of build_shifts.py
<relig_cty.json>  from build_relig_cty.py (the 2000 and 2020 files are enough)
<acs_dir>         Census Bureau ACS 2020-24 table files b04006.dat, b03001.dat, b05002.dat and shells.txt
                  (www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/)
Run after build_shifts.py, which stops at 2024.

Method. build_shifts.py sets a midterm between the presidential elections on either side. There is no 2028 yet, so:
- groups without a 2026 poll start from their 2024 presidential level, plus the gap between the 2026 office vote and the
  2024 presidential vote in the same counties, plus up to half the group's own extra gap in the counties (as before);
- groups with a 2026 national poll start from the poll of House voters instead, plus the gap between the office vote and
  what those counties would have given if they had moved with the nation from the 2024 presidential to the 2026 House vote.
Redo 2026 with build_shifts.py once 2028 is in.
"""
import csv
import importlib.util
import json
import os
import sys

import numpy as np

NH, RELIG, ACS, SITE = sys.argv[1:5]
sys.argv = ["build_shifts.py", NH, RELIG, SITE]
spec = importlib.util.spec_from_file_location("bs", os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_shifts.py"))
bs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bs)
lgt, expit = bs.lgt, bs.expit

# 2026 House vote, (Democratic %, Republican %): Voter Poll by SSRS as published by ABC News
POLL26 = {"black": (91, 8), "hisp": (65, 33), "asian": (72, 27), "cathall": (51, 48), "jewish": (69, 30),
          "nocong": (79, 20), "muslim": (87, 11), "lds": (31, 66)}


def acs(table):
    """county FIPS -> {line number: estimate}"""
    out = {}
    with open(os.path.join(ACS, table + ".dat"), encoding="utf8") as fh:
        rd = csv.reader(fh, delimiter="|")
        head = next(rd)
        cols = [(i, int(h[-3:])) for i, h in enumerate(head) if "_E" in h]
        for r in rd:
            if r[0].startswith("0500000US"):
                out[r[0][9:]] = {n: float(r[i] or 0) for i, n in cols}
    return out


def load_acs():
    lab = {}
    for line in open(os.path.join(ACS, "shells.txt"), encoding="utf8", errors="replace"):
        p = line.split("|")
        if p[0] == "B04006":
            lab[int(p[3][-3:])] = p[4].strip().rstrip(":")
    grp = {n: bs.orig_of(t) for n, t in lab.items() if n > 1}
    o = bs.OSH.setdefault(2022, {})
    for f, v in acs("b04006").items():
        if v[1]:
            d = o[f] = {g: 0.0 for g in bs.ORIG if g != "mexican"}
            for n, g in grp.items():
                if g and g != "mexican":
                    d[g] += v[n]
            for g in d:
                d[g] = min(1, d[g] / v[1])
    for f, v in acs("b03001").items():
        if v[1]:
            o.setdefault(f, {}).update(mexican=v[4] / v[1], prican=v[5] / v[1], cuban=v[6] / v[1])
    bs.NSH[2022] = {f: {"fbs": v[13] / v[1]} for f, v in acs("b05002").items() if v[1]}
    bs.OYEARS, bs.NYEARS = sorted(bs.OSH), sorted(bs.NSH)


def fits(units, y, rng, boot):
    e = {}
    for m in bs.MODELS:
        e.update(bs.fit(units, y, m, rng, boot=boot))
    return e


def with_cathall(e):
    """raw all-Catholic estimate, as build_shifts.all_catholics"""
    d = {"pres": {2024: e}, "sen": {}, "gov": {}}
    bs.all_catholics(d)
    return e


def house26():
    D = R = 0
    for v in json.load(open(os.path.join(SITE, "data", "cong", "house2026.json"), encoding="utf8"))["d"].values():
        for c in v["c"]:
            D += c[2] * (c[1] == "D")
            R += c[2] * (c[1] == "R")
    return D / (D + R)


def comp(fips, y):
    gp = bs.group_pop(fips, y)
    c = {k: min(1, gp.get(k, 0) / gp["hisp"]) for k in ("mexican", "prican", "cuban")}
    c["other"] = max(0, 1 - sum(c.values()))
    return c


def mexican_from(h, c, yy):
    gaps = {"mexican": 0.0, "prican": bs.HGAP["prican"], "other": bs.HGAP["other"], "cuban": float(np.interp(yy, *zip(*bs.CUBGAP)))}
    lo, hi = -8.0, 8.0
    for _ in range(60):
        b = (lo + hi) / 2
        lo, hi = (b, hi) if sum(c[k] * expit(b + gaps[k]) for k in gaps) < h else (lo, b)
    return expit(b)


def office(kind, y, pub, raw24, pres24, rng, base=None, nat=None):
    """one year's estimates; base: {group: two-party share from the 2026 poll}"""
    races = bs.load_office(kind, 9999)[y]
    units = [(rid, f, d, r) for rid, cty in races for f, (d, r) in cty.items() if d + r > 0]
    td, tr = sum(u[2] for u in units), sum(u[3] for u in units)
    raw = with_cathall(fits(units, y, rng, 25))
    fs = {u[1] for u in units}
    inr, natl = bs.group_pop(fs, y), bs.group_pop(set(pres24), y)
    dd, rr = (sum(pres24[f][i] for f in fs if f in pres24) for i in (0, 1))
    us24, uo = lgt(pub["us"] / 100), lgt(round(td / (td + tr) * 100, 1) / 100)
    pus = lgt(round(dd / (dd + rr) * 100, 2) / 100)
    e, info = {"us": round(td / (td + tr) * 100, 1), "n": len(races)}, {}
    for k, g in raw.items():
        if k not in pub or k not in raw24:
            continue
        ck = "catholic" if k == "cathall" else k
        c = inr.get(ck, 0) / natl[ck] if natl.get(ck) else 1.0
        own = (lgt(g[0] / 100) - uo) - (lgt(raw24[k][0] / 100) - us24)     # the group's own shift seen in the counties
        if base and k in base:
            z = lgt(base[k]) + uo - (pus + lgt(nat) - us24)
        else:
            z = lgt(pub[k][0] / 100) + uo - pus + 0.5 * min(1, max(0, (c - bs.COV0) / (bs.COV1 - bs.COV0))) * own
        d = z - lgt(g[0] / 100)
        e[k] = [round(float(np.clip(expit(lgt(v / 100) + d) * 100, 1, 99)), 1) for v in g[:3]] + [g[3]]
        info[k] = (round(c, 2), round(own, 2))
    bs.hisp_subs({"pres": {}, "sen": {y: e}, "gov": {}}, {y: comp(set(pres24), y if y <= 2024 else 2024)})
    return e, info, uo - pus


def main():
    load_acs()
    path = os.path.join(SITE, "data", "shifts.json")
    out = json.load(open(path, encoding="utf8"))
    pub = out["pres"]["2024"]
    pres24 = bs.load_pres()[2024]
    units = [(f[:2], f, d, r) for f, (d, r) in pres24.items() if d + r > 0]
    raw24 = with_cathall(fits(units, 2024, np.random.default_rng(7), 2))

    # check: rebuild 2024 from these inputs and compare with the published numbers
    print("2024 president, groups no poll adjusts (rebuilt - published):",
          {k: round(raw24[k][0] - pub[k][0], 1) for k in raw24 if k in pub and k not in bs.POLLS and k != "mexican"})
    worst = 0
    for kind in ("sen", "gov"):
        e, _, _ = office(kind, 2024, pub, raw24, pres24, np.random.default_rng(7))
        old = out[kind]["2024"]
        diff = {k: round(e[k][0] - old[k][0], 1) for k in e if k in old and isinstance(e[k], list)}
        print(kind, "2024 rebuilt - published:", diff, "missing", [k for k in old if k not in e])
        worst = max([worst] + [abs(v) for v in diff.values()])
    if worst > 1.5:
        sys.exit(f"2024 does not reproduce (off by {worst}); nothing written")

    nat = house26()
    base = {k: d / (d + r) for k, (d, r) in POLL26.items()}
    base["mexican"] = mexican_from(base["hisp"], comp(set(pres24), 2024), 2026)
    h = bs.HCATH[-1][1]                                   # white Catholics: all Catholics less the Hispanic part
    base["catholic"] = (base["cathall"] - h * base["hisp"]) / (1 - h)
    print("House 2026 two-party", round(nat * 100, 1), "2026 base", {k: round(v * 100, 1) for k, v in base.items()})
    for kind in ("sen", "gov"):
        e, info, gap = office(kind, 2026, pub, raw24, pres24, np.random.default_rng(2026), base, nat)
        out[kind]["2026"] = e
        print(kind, 2026, "n", e["n"], "us", e["us"], "gap to 2024 president", round(gap, 3))
        for k, v in e.items():
            if isinstance(v, list):
                print(f"   {k:10s} 2024 pres {pub[k][0]:5} 2022 {out[kind]['2022'].get(k, ['-'])[0]:5} 2024 {out[kind]['2024'].get(k, ['-'])[0]:5} -> 2026 {v}  coverage, own county shift {info.get(k)}")
    json.dump(out, open(path, "w", encoding="utf8"), separators=(",", ":"))


if __name__ == "__main__":
    main()
