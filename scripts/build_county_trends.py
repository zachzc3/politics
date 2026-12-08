"""Build compact per-state Senate & Governor county history files for congress.html.

Reads data/cong/sen<year>.json and data/cong/gov<year>.json (exact county vote counts,
ignoring map-band estimates) and writes one file per state to data/cong/st/<sfips>.json.

Schema of data/cong/st/<sfips>.json:
{
  "r": {
    "s": [[year, sp, ro, [[name, party], ...]], ...],
    "g": [[year, sp, ro, [[name, party], ...]], ...]
  },
  "c": {
    "<county_fips>": {
      "s": [[race_idx, [v0, v1, ..., other]], ...],
      "g": [[race_idx, [v0, v1, ..., other]], ...]
    }
  }
}

Usage:
  python scripts/build_county_trends.py <site_dir>
"""
import collections
import glob
import json
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "."
CONG = os.path.join(SITE, "data", "cong")
OUT = os.path.join(CONG, "st")
os.makedirs(OUT, exist_ok=True)

geo = json.load(open(os.path.join(SITE, "data", "geo.json"), encoding="utf-8"))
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
SFIPS = {g["properties"]["i"]: g["properties"]["n"] for g in geo["objects"]["states"]["geometries"]}
PO2F = {STATES[n]: f for f, n in SFIPS.items() if n in STATES}
GEO_FIPS = {g["properties"]["i"] for g in geo["objects"]["counties"]["geometries"]}

# Per-state accumulators
state_data = {
    sf: {"r": {"s": [], "g": []}, "c": collections.defaultdict(lambda: {"s": [], "g": []})}
    for sf in PO2F.values()
}

for kind, prefix in [("s", "sen"), ("g", "gov")]:
    files = sorted(glob.glob(os.path.join(CONG, f"{prefix}[0-9]*.json")))
    for fn in files:
        m = re.match(rf"{prefix}(\d{{4}})\.json$", os.path.basename(fn))
        if not m:
            continue
        y = int(m.group(1))
        d = json.load(open(fn, encoding="utf-8"))
        for race in d.get("races", []):
            if race.get("m") or not race.get("cty"):
                continue  # exact vote counts only
            sf = PO2F.get(race["s"])
            if not sf:
                continue
            sd = state_data[sf]
            ridx = len(sd["r"][kind])
            sd["r"][kind].append([y, race["sp"], race["ro"], race["c"]])
            for cf, vals in race["cty"].items():
                if cf in GEO_FIPS and cf.startswith(sf):
                    sd["c"][cf][kind].append([ridx, vals])

total_bytes = 0
max_file = ("", 0)
total_counties = 0
for sf, sd in sorted(state_data.items()):
    out_obj = {"r": sd["r"], "c": dict(sorted(sd["c"].items()))}
    out_path = os.path.join(OUT, f"{sf}.json")
    s = json.dumps(out_obj, separators=(",", ":"))
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(s)
    sz = len(s.encode("utf-8"))
    total_bytes += sz
    total_counties += len(out_obj["c"])
    if sz > max_file[1]:
        max_file = (sf, sz)

print(f"Wrote {len(state_data)} state files to data/cong/st/ ({total_counties:,} counties, total {total_bytes/1024/1024:.2f} MB, largest={max_file[0]} at {max_file[1]/1024:.1f} KB)")
