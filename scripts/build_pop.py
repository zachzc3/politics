"""Census populations by state for each census, for the Huntington-Hill apportionment in Make Your Own.

Usage: python -I scripts/build_pop.py <historical_population.wiki> <apportionment.csv> <site>
  historical_population.wiki: Wikipedia, "List of U.S. states and territories by historical population" (CC BY-SA 4.0),
    wikitext; census figures 1790-2020 on today's state lines, with the enslaved population 1790-1860.
  apportionment.csv: U.S. Census Bureau, 2020 apportionment data, resident population 1910-2020 (public domain).
Writes <site>/data/studio/pop.json: {census year: {state or territory: population}}.
1790-1860 use the population the Constitution counted (free people plus three-fifths of enslaved people).
"""
import csv, json, os, re, sys

wiki, cfile, site = sys.argv[1:4]
txt = open(wiki, encoding="utf-8").read()


def tables(t):
    for m in re.finditer(r"\n\{\|(.*?)\n\|\}", t, re.S):
        yield m.group(0)


def parse(tb):
    years, rows = [], {}
    for line in tb.split("\n"):
        if line.startswith("!"):
            y = re.match(r"!\s*(\d{4})", line)
            if y: years.append(int(y.group(1)))
    for block in tb.split("\n|-")[1:]:
        cells = [c for c in block.split("\n") if c.startswith("|") and not c.startswith("|}")]
        if not cells: continue
        m = re.search(r"\{\{flag\|([^}|]+)", cells[0])
        if not m: continue
        vals = []
        for c in cells[1:]:
            # footnotes go first: they hold pipes and figures of their own (Oklahoma's 1890 and 1900 cells list both territories)
            c = re.sub(r"\{\{(?:[^{}]|\{\{[^{}]*\}\})*\}\}|<ref.*?(?:/>|</ref>)|<.*?>", "", c)
            v = c.split("|")[-1].strip()
            d = re.sub(r"[^\d]", "", v)
            vals.append(int(d) if d else None)
        if len(vals) > len(years): vals = vals[len(vals) - len(years):]   # drop the "Admitted" column
        rows[re.sub(r"\s*\(U\.S\. state\)", "", m.group(1)).strip()] = dict(zip(years, vals))
    return years, rows


out = {}
tl = list(tables(txt))
total1, enslaved = parse(tl[0])[1], parse(tl[1])[1]
for tb in tl[:5]:
    ys, rows = parse(tb)
    if tb is tl[1]: continue
    for n, d in rows.items():
        if n == "United States": continue
        for y, v in d.items():
            if v is None: continue
            if y <= 1860:
                v = round(v - 0.4 * ((enslaved.get(n) or {}).get(y) or 0))
            out.setdefault(y, {})[n] = v
for r in csv.DictReader(open(cfile, encoding="utf-8-sig")):
    if r["Geography Type"] != "State": continue
    out.setdefault(int(r["Year"]), {})[r["Name"]] = int(r["Resident Population"].replace(",", ""))
for y in sorted(out):
    print(y, len(out[y]), out[y].get("Virginia"), out[y].get("Puerto Rico"), out[y].get("Guam"))
json.dump({str(k): v for k, v in sorted(out.items())}, open(os.path.join(site, "data", "studio", "pop.json"), "w"), separators=(",", ":"))
