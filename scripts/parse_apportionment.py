"""House seats by state for every census apportionment, from Wikipedia's "United States congressional apportionment"
(CC BY-SA 4.0).

Usage: python -I scripts/parse_apportionment.py <apportionment.html> <out apport.json>
Writes {"census": [1789, 1790, ...], "seats": {abbr: [seats or null, ...]}}; 1789 is the Constitution's initial House.
"""
import io, json, re, sys, warnings
import pandas as pd

warnings.filterwarnings("ignore")
t = pd.read_html(io.StringIO(open(sys.argv[1], encoding="utf-8").read()))[4]
cols = list(t.columns)
out = {}
for _, row in t.iterrows():
    vals = []
    for c in cols[2:]:
        m = re.match(r"\s*(\d+)", str(row[c]))
        vals.append(int(m.group(1)) if m else None)
    out[row[cols[1]]] = vals
json.dump({"census": [int(c[1]) for c in cols[2:]], "seats": out}, open(sys.argv[2], "w"))
