"""Projected 2030 electoral votes, for the 2030 switch in the Swingometer and Make Your Own.
Usage: python -I build_ev2030.py <site folder> <state-migration folder>
Reads econ.json (state populations each July, Census Bureau via BEA) and politics.json (the State Atlas's own projection)
from https://github.com/zachzc3/state-migration, and <site>/data/results.json.
Each state's population is carried to 2030 at its 2020-25 growth, then the 435 House seats are shared out with the Census
Bureau's Huntington-Hill method; D.C. keeps 3 electoral votes. The result must match the atlas's.
Writes <site>/data/ev2030.json {"ev": {state: electoral votes}, "pop": {state: 2030 population}, "last": the states that
got the last five House seats, latest first, "next": [[state, people
it was short], ...] for the five that just missed one}.
"""
import heapq, json, math, os, sys

SITE, SM = sys.argv[1:3]
def load(*p):
    with open(os.path.join(*p), encoding="utf8") as f:
        return json.load(f)
econ, atlas, res = load(SM, "econ.json"), load(SM, "politics.json"), load(SITE, "data", "results.json")
names = sorted(v["n"] for v in res["states"].values())   # both atlas files list the states in this order
po = {v["n"]: v["po"] for v in res["states"].values()}
a, b = econ["iy"].index(2020), econ["iy"].index(2025)
pop = {po[n]: s["pop"][b] ** 2 / s["pop"][a] for n, s in zip(names, econ["s"])}
house = {s: 1 for s in pop if s != "DC"}
order = []
while len(order) < 435 - 50:   # every state starts with one
    s = max(house, key=lambda s: pop[s] / math.sqrt(house[s] * (house[s] + 1)))
    house[s] += 1; order.append(s)
ev = {s: house[s] + 2 if s != "DC" else 3 for s in pop}
assert sum(ev.values()) == 538 and [ev[po[n]] for n in names] == [x[5] for x in atlas["s"]], "differs from the State Atlas"
assert ev["ME"] == 4 and ev["NE"] == 5   # their district votes stay as they are
nxt = heapq.nlargest(5, house, key=lambda s: pop[s] / math.sqrt(house[s] * (house[s] + 1)))
# how many more people each of the next states would need to take the last seat
last = pop[order[-1]] / math.sqrt((house[order[-1]] - 1) * house[order[-1]])
nxt = [[s, round(last * math.sqrt(house[s] * (house[s] + 1)) - pop[s])] for s in nxt]
print("last seats", order[:-6:-1], "next", nxt)
now = {v["po"]: v["ev"] for v in res["states"].values()}
print("changes", {s: ev[s] - now[s] for s in ev if ev[s] != now[s]})
with open(os.path.join(SITE, "data", "ev2030.json"), "w", encoding="utf8") as f:
    json.dump({"ev": ev, "pop": {s: round(p) for s, p in pop.items()}, "last": order[:-6:-1], "next": nxt}, f, separators=(",", ":"))
