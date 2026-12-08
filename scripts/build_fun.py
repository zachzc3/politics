"""Comparison data for the "≈" chips beside vote counts: data/fun.json.

Usage: python -I scripts/build_fun.py <stadiums.html> <site dir>
stadiums.html: https://en.wikipedia.org/w/index.php?title=List_of_U.S._stadiums_by_capacity&action=render
(CC BY-SA 4.0). The Boeing 747-400 typically carried 416 passengers (Wikipedia, "Boeing 747").
County populations come from data/results.json (Census Bureau 2024 estimates), already on the page.
"""
import io, json, os, re, sys, warnings
import pandas as pd

warnings.filterwarnings("ignore")
src, site = sys.argv[1:3]
t = pd.read_html(io.StringIO(open(src, encoding="utf-8").read()))[0]
seen, rows = set(), []
for _, r in t.iterrows():
    name = re.sub(r"\[.*?\]", "", str(r["Stadium"])).strip()
    m = re.match(r"\s*([\d,]+)", str(r["Capacity"]))
    if not m or name in seen:
        continue
    seen.add(name)
    rows.append([name, int(m.group(1).replace(",", "")), str(r["City"]), str(r["State"])])
rows.sort(key=lambda x: -x[1])
json.dump({"stadiums": rows, "b747": 416}, open(os.path.join(site, "data", "fun.json"), "w", encoding="utf-8"),
          ensure_ascii=False, separators=(",", ":"))
print(len(rows), rows[:3], rows[-2:])
