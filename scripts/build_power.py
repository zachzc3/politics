"""Data for the Congress, Court & Governors page (power.html): data/power.json.

Usage: python -I scripts/build_power.py <congress.wiki> <justices.wiki> <party_strength.wiki> <site dir>

Wikipedia pages as raw wikitext (CC BY-SA 4.0), fetched with action=raw:
- "Party divisions of United States Congresses": Senate and House seats by party at the start of each Congress (the
  first figure where the page gives "start/end").
- "List of justices of the Supreme Court of the United States": each justice's seat, start and end dates and appointing
  president (party from data/presidents.json).
- "Political party strength in U.S. states": governorships by party (1922 on), state legislatures by party (1938 on) and
  trifectas (1977 on).
"""
import json, os, re, sys
from datetime import date

CON, JUS, PSS, SITE = sys.argv[1:5]


def strip(t):
    t = re.sub(r"<ref[^>]*/>", "", t)
    t = re.sub(r"<ref[^>]*>.*?</ref>", "", t, flags=re.S)
    return t


def tables(t):
    out, i = [], 0
    while True:
        i = t.find("\n{|", i)
        if i < 0: return out
        j = t.find("\n|}", i)
        out.append(t[i + 1:j]); i = j


def cell_text(c):
    c = re.sub(r"\{\{[Pp]arty shading/[^}]*\}\}", "", c)
    c = re.sub(r"^\s*(?:(?:rowspan|colspan|style|align|valign|width)\s*=\s*\"?[^|\"]*\"?\s*)+\|", "", c.strip())
    c = re.sub(r"^\s*\|", "", c)
    c = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", c)
    return c.replace("'''", "").replace("''", "").replace("<br>", " ").replace("<br />", " ").strip()


def grid(tab):
    """Rows of a wikitable as lists of (text, bold, raw), filling rowspans."""
    rows, pend = [], {}
    for r in tab.split("\n|-")[1:]:
        cells = []
        for line in r.split("\n")[1:]:
            if not line or line[0] not in "|!" or line.startswith("|}"): continue
            for part in re.split(r"\|\||!!", line[1:]):
                cells.append((part, line[0] == "!"))
        row, k = [], 0
        for c, hdr in cells:
            while not hdr and k in pend: row.append(pend[k][0]); pend[k][1] -= 1; (pend.pop(k) if pend[k][1] == 0 else None); k += 1
            m = None if hdr else re.search(r"rowspan\s*=\s*\"?(\d+)", c.split("|")[0] if "|" in c else "")
            v = (cell_text(c), "'''" in c, c)
            row.append(v)
            if m and int(m.group(1)) > 1: pend[k] = [v, int(m.group(1)) - 1]
            k += 1
        if not (cells and cells[0][1]):
            while k in pend: row.append(pend[k][0]); pend[k][1] -= 1; (pend.pop(k) if pend[k][1] == 0 else None); k += 1
        rows.append(row)
    return rows


num = lambda s: int(re.match(r"\d+", s.replace(",", "")).group()) if re.match(r"\d+", s or "") else 0

# --- Congress
con = strip(open(CON, encoding="utf8").read())
congress, heads = [], None
for row in grid(tables(con)[0]):
    texts = [x[0] for x in row]
    if texts and texts[0] in ("Congress", "Total") or (len(texts) > 2 and texts[2] == "Total"):
        raw = [x[2] for x in row]
        if "Total" in texts:
            sh = [re.search(r"Party shading/([^}]*)\}", x) for x in raw]
            names = [(m.group(1).strip() if m else t) for m, t in zip(sh, texts)]
            i0 = texts.index("Total"); i1 = texts.index("Total", i0 + 1)
            heads = (names[i0 + 1:i1], names[i1 + 1:])
        continue
    if not texts or not re.match(r"\d+(st|nd|rd|th)$", texts[0]): continue
    sp, hp = heads
    ns, nh = len(sp), len([h for h in hp if h not in ("President", "Trifecta")])
    vals = row[2:]
    s, h = vals[:1 + ns], vals[1 + ns:2 + ns + nh]
    y0, y1 = [int(x) for x in re.findall(r"\d{4}", texts[1])[:2]]
    def side(cells, names):
        parties = [[n, num(c[0])] for n, c in zip(names, cells[1:]) if n not in ("Others", "Vacancies")]
        oth = num(cells[1 + names.index("Others")][0]) if "Others" in names else 0
        vac = num(cells[1 + names.index("Vacancies")][0]) if "Vacancies" in names else 0
        maj = next((n for n, c in zip(names, cells[1:]) if c[1] and n not in ("Others", "Vacancies")), None)
        return {"tot": num(cells[0][0]), "p": parties, "o": oth, "v": vac, "maj": maj}
    congress.append({"n": texts[0], "y0": y0, "y1": y1, "s": side(s, sp), "h": side(h, [x for x in hp if x not in ("President", "Trifecta")])})
print("congresses", len(congress), congress[0], congress[-1], sep="\n")

# --- Justices
P = json.load(open(os.path.join(SITE, "data", "presidents.json"), encoding="utf8"))["p"]
party = {p["n"]: p["p"] for p in P}
jus = strip(open(JUS, encoding="utf8").read())
justices, appointer = [], None
for r in jus.split("\n|- style")[1:]:
    r = r[:r.find("\n|}")] if "\n|}" in r else r
    cells = [l[1:] for l in r.split("\n")[1:] if l.startswith("|") and not l.startswith("|-")]
    if len(cells) < 8: continue
    nm = re.search(r"\{\{sortname\|([^|}]*)\|([^|}]*)", cells[2])
    if not nm: continue
    name = f"{nm.group(1)} {nm.group(2)}"
    pos = "Chief Justice" if "Chief" in cells[4] else "Associate Justice"
    dur = re.search(r"\{\{(?:ayd|age in years and days)\|(\d+)\|(\d+)\|(\d+)(?:\|(\d+)\|(\d+)\|(\d+))?", cells[8] if len(cells) > 8 else "", re.I)
    if not dur: continue
    start = date(*map(int, dur.groups()[:3])).isoformat()
    end = date(*map(int, dur.groups()[3:])).isoformat() if dur.group(4) else None
    if len(cells) > 9:
        a = re.search(r"\{\{sortname\|([^|}]*)\|([^|}]*)", cells[9]) or re.search(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", cells[9])
        if a: appointer = f"{a.group(1)} {a.group(2)}" if a.re.pattern.startswith(r"\{\{sortname") else a.group(1)
    st = cell_text(cells[3])
    justices.append({"n": name, "pos": pos, "st": st, "a": appointer, "s": start, "e": end})
FIX = {"Franklin Roosevelt": "Franklin D. Roosevelt", "Dwight Eisenhower": "Dwight D. Eisenhower", "John Kennedy": "John F. Kennedy",
       "Lyndon Johnson": "Lyndon B. Johnson", "George Bush": "George H. W. Bush", "Ulysses Grant": "Ulysses S. Grant", "Rutherford Hayes": "Rutherford B. Hayes",
       "Chester Arthur": "Chester A. Arthur", "Warren Harding": "Warren G. Harding", "Harry Truman": "Harry S. Truman", "James Polk": "James K. Polk",
       "Gerald Ford": "Gerald Ford", "George W. Bush": "George W. Bush", "James Garfield": "James A. Garfield", "Benjamin Harrison": "Benjamin Harrison",
       "William Taft": "William Howard Taft", "Grover Cleveland": "Grover Cleveland", "Theodore Roosevelt": "Theodore Roosevelt"}
for j in justices:
    a = FIX.get(j["a"], j["a"]); j["a"] = a
    if a not in party:
        hit = [n for n in party if n.split()[0] == a.split()[0] and n.split()[-1] == a.split()[-1]]
        if len(hit) == 1: j["a"] = a = hit[0]
    j["p"] = party.get(a)
print("justices", len(justices), [j for j in justices if not j["p"]][:5], justices[-2:], sep="\n")

# --- States: governors, legislatures, trifectas
pss = strip(open(PSS, encoding="utf8").read())
hist = pss[pss.index("==Historical party strength=="):]
tabs = tables(hist)
def yearly(tab):
    rows = grid(tab); head = [x[0] for x in rows[0]]
    out = []
    for r in rows[1:]:
        if not r or not re.match(r"\d{4}$", r[0][0]): continue
        out.append({"y": int(r[0][0]), **{h: num(c[0]) for h, c in zip(head[1:], r[1:])}})
    return out
leg, gov, tri = (yearly(t) for t in tabs[:3])
print("legislatures", leg[:2], leg[-1], "governors", gov[:2], gov[-1], "trifectas", tri[:2], tri[-1], sep="\n")

json.dump({"congress": congress, "justices": justices, "gov": gov, "leg": leg, "tri": tri},
          open(os.path.join(SITE, "data", "power.json"), "w", encoding="utf8"), separators=(",", ":"), ensure_ascii=False)
