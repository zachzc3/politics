"""Add population and 2020 results to the metros in data/results.json.

Usage: python -I add_metro_pop.py <cbsa-est2024-alldata.csv> <site dir> [co-est2024-alldata.csv]   (after build_base.py)

With the county file, states and counties get "pop" too (Connecticut's planning regions match; Alaska's house
districts have none).

pop: Census Bureau Vintage 2024 population estimate for July 1, 2024 (same 2023 CBSA delineations).
p:   2020 [R, D, total] summed over the metro's counties, when every county has a 2020 result.
"""
import csv, json, os, sys

src, site = sys.argv[1], sys.argv[2]
pop = {}
for r in csv.DictReader(open(src, encoding="latin-1")):
    if r["LSAD"] in ("Metropolitan Statistical Area", "Micropolitan Statistical Area"):
        pop[r["CBSA"]] = int(r["POPESTIMATE2024"])
fn = os.path.join(site, "data", "results.json")
R = json.load(open(fn))
miss = 0
for k, m in R["metros"].items():
    if k in pop:
        m["pop"] = pop[k]
    else:
        miss += 1
    ps = [R["counties"].get(c, {}).get("p") for c in m["c"]]
    if ps and all(ps):
        m["p"] = [sum(p[i] for p in ps) for i in range(3)]
if len(sys.argv) > 3:
    n = 0
    for r in csv.DictReader(open(sys.argv[3], encoding="latin-1")):
        v = int(r["POPESTIMATE2024"])
        if r["SUMLEV"] == "040" and r["STATE"] in R["states"]:
            R["states"][r["STATE"]]["pop"] = v
        elif r["SUMLEV"] == "050" and r["STATE"] + r["COUNTY"] in R["counties"]:
            R["counties"][r["STATE"] + r["COUNTY"]]["pop"] = v; n += 1
    print("counties with population", n, "of", len(R["counties"]))
json.dump(R, open(fn, "w"), separators=(",", ":"))
print("metros", len(R["metros"]), "without population", miss,
      "over 1M", sum(1 for m in R["metros"].values() if m.get("pop", 0) >= 1e6))
