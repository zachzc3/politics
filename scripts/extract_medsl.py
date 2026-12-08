"""Pull the 2024 US PRESIDENT rows out of MEDSL's per-state precinct files.

Usage: python -I extract_medsl.py <dir with x/<st>/<st>24.csv> <out.json>

Output: {state_po: {"fips": "01", "rows": [[county_fips, jurisdiction, precinct, R, D, O], ...]}}
Votes are summed over modes and over fusion lines for the same candidate.
"""
import csv, json, sys, glob, os, collections

src, out = sys.argv[1], sys.argv[2]
csv.field_size_limit(10**8)
SKIP = {"OVERVOTES", "UNDERVOTES", "OVER VOTES", "UNDER VOTES", "BLANK", "SPOILED", "REJECTED", "VOID"}
res = {}
cands = collections.Counter()
for f in sorted(glob.glob(os.path.join(src, "x", "*", "*24.csv"))):
    acc = collections.OrderedDict()
    st = None
    with open(f, newline="", encoding="utf-8", errors="replace") as fh:
        for r in csv.DictReader(fh):
            if r["office"] != "US PRESIDENT" or r.get("stage", "GEN") != "GEN":
                continue
            c = (r["candidate"] or "").strip().upper()
            if not c or c in SKIP or ("VOTES" in c and "WRITE" not in c) or "TOTAL" in c or "BALLOTS" in c or "REGISTERED" in c:
                continue
            try:
                v = int(float(r["votes"]))
            except ValueError:
                v = 0
            st = r["state_po"]
            sf = r["state_fips"].zfill(2)
            if "COUNTY TOTAL" in r["precinct"].upper():
                continue
            k = (r["county_fips"].zfill(5) if r["county_fips"] else "", r["jurisdiction_name"], r["precinct"])
            i = 0 if "TRUMP" in c else 1 if "HARRIS" in c else 2
            # per precinct: use mode TOTAL rows if any exist, else the sum of the other modes
            a = acc.setdefault(k, {"T": [0, 0, 0], "M": [0, 0, 0], "hasT": False})
            if r["mode"].strip().upper() == "TOTAL":
                a["T"][i] += v
                a["hasT"] = True
            else:
                a["M"][i] += v
            if i == 2:
                cands[(st, c)] += v
    if st:
        acc = collections.OrderedDict((k, a["T"] if a["hasT"] else a["M"]) for k, a in acc.items())
        res[st] = {"fips": sf, "rows": [[k[0], k[1], k[2]] + v for k, v in acc.items()]}
        tot = [sum(x[i] for x in acc.values()) for i in range(3)]
        print(st, len(acc), "precincts", tot)
json.dump(res, open(out, "w"))
print("top other candidates:", cands.most_common(8))
