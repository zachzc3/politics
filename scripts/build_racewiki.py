"""Senate and governor results from Wikipedia's state election pages: statewide totals and county tables.

Usage: python -I scripts/build_racewiki.py <dl_racewiki> <site>
  <dl_racewiki>/links.json   {page title: [kind "s"|"g", year]} from the national "<year> United States Senate elections"
                             and "<year> United States gubernatorial elections" pages
  <dl_racewiki>/p/<title>.wiki   raw wikitext of each page (CC BY-SA 4.0)
Run after build_congress.py. It
  - adds Senate races before 1976 (and any MEDSL lacks) to data/cong/senate.json, marked "w": 1
  - adds county results to data/cong/sen<year>.json for every race MEDSL has no county file for, marked "w": 1
  - writes data/cong/gov.json (statewide, every year) and data/cong/gov<year>.json (counties)
"""
import json, os, re, sys, glob, collections, unicodedata, difflib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import racewiki as W

SRC, SITE = sys.argv[1], sys.argv[2]
COUSUB = sys.argv[3] if len(sys.argv) > 3 else None   # Census national_cousub2020.txt: New England towns -> counties
OUT = os.path.join(SITE, "data", "cong")
STATES = {"Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA", "Colorado": "CO", "Connecticut": "CT",
          "Delaware": "DE", "Florida": "FL", "Georgia": "GA", "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA",
          "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA", "Michigan": "MI",
          "Minnesota": "MN", "Mississippi": "MS", "Missouri": "MO", "Montana": "MT", "Nebraska": "NE", "Nevada": "NV", "New Hampshire": "NH",
          "New Jersey": "NJ", "New Mexico": "NM", "New York": "NY", "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK",
          "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD", "Tennessee": "TN",
          "Texas": "TX", "Utah": "UT", "Vermont": "VT", "Virginia": "VA", "Washington": "WA", "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY"}
geo = json.load(open(os.path.join(SITE, "data", "geo.json"), encoding="utf-8"))
SFIPS = {g["properties"]["i"]: g["properties"]["n"] for g in geo["objects"]["states"]["geometries"]}
PO2F = {STATES[n]: f for f, n in SFIPS.items() if n in STATES}


def key(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\bsaint\b", "st", s).replace("ste.", "ste").replace("&", " and ")
    s = re.sub(r"\s+(county|parish|borough|census area|city and borough|municipality|municipio)$", "", s.strip())
    return re.sub(r"[^a-z]", "", s)


CTY = collections.defaultdict(dict)   # state fips -> key -> county fips
for g in geo["objects"]["counties"]["geometries"]:
    f, n = g["properties"]["i"], g["properties"]["n"]
    k = key(n)
    if n.lower().endswith(" city") and not n.lower().endswith("county"):
        CTY[f[:2]][k] = f            # "richmondcity"
        CTY[f[:2]].setdefault(key(n[:-5]) + "@city", f)
    else:
        CTY[f[:2]][k] = f
ALIAS = {"46": {"shannon": "46102"}, "29": {"kansascity": "29095"}, "12": {"dade": "12086"}, "51": {"bedford": "51019"}}


TOWN = collections.defaultdict(dict)   # New England tables list towns; add them up into counties (not CT: its counties are gone)
if COUSUB:
    for line in open(COUSUB, encoding="utf-8", errors="replace").read().splitlines()[1:]:
        x = line.split("|")
        if x[1] in ("23", "25", "33", "44", "50"):
            nm = re.sub(r"\s+(town|city|plantation|township|gore|grant|location|purchase|unorganized territory)$", "", x[6], flags=re.I)
            TOWN[x[1]].setdefault(key(nm), x[1] + x[2])


def fips_of(sf, label, link):
    d = CTY.get(sf, {})
    name = link.split(",")[0].strip() if link and "," in link else label
    name = re.sub(r"\s*\(.*\)$", "", name)
    lk = key(name)
    is_city = bool(re.search(r"\bcity\b", label + " " + link, re.I)) or (link and not re.search(r"county|parish|borough|census|municipality", link, re.I) and "," in link)
    if is_city and key(re.sub(r"\s+city$", "", name, flags=re.I)) + "@city" in d:
        return d[key(re.sub(r"\s+city$", "", name, flags=re.I)) + "@city"]
    for k in (lk, key(label), key(re.sub(r"\s+city$", "", label, flags=re.I))):
        if k in d:
            return d[k]
        if k in ALIAS.get(sf, {}):
            return ALIAS[sf][k]
    for k in (lk, key(label)):
        if k in TOWN.get(sf, {}):
            return TOWN[sf][k]
    return None


def title_info(t):
    m = re.match(r"(\d{4}) United States Senate (special )?elections? in (.+)$", t)
    if m:
        return "s", int(m.group(1)), 1 if m.group(2) else 0, STATES.get(m.group(3).strip())
    m = re.match(r"(\d{4}) (.+?) gubernatorial (special )?(?:recall )?election$", t)
    if m:
        return "g", int(m.group(1)), 1 if m.group(3) else 0, STATES.get(m.group(2).strip())
    return None, None, None, None


links = json.load(open(os.path.join(SRC, "links.json"), encoding="utf-8"))
statew = collections.defaultdict(list)    # (kind, year) -> races
county = collections.defaultdict(list)    # (kind, year) -> races with cty
stats = collections.Counter()
unmatched = collections.Counter()
def process(kind, y, sp_t, st, text, t):
    rr = W.race_results(text, t)
    seen = set()
    multi = "elections in" in t     # one page for two races (regular and special)
    for r in rr:
        sp = 1 if sp_t else r["sp"]
        k = (sp, r["ro"])
        if k in seen or (multi and r["src"] == "infobox"):
            continue
        seen.add(k)
        c = [[n, p, v] for n, p, v in r["c"] if n]
        if not c:
            continue
        statew[(kind, y)].append({"s": st, "sp": sp, "ro": r["ro"], "c": c[:4], "o": r["o"] + sum(x[2] for x in c[4:]), "t": r["t"], "w": 1})
    stats[kind + " statewide"] += bool(seen)
    sf = PO2F.get(st)
    for ct in W.county_tables(text):
        sp = 1 if sp_t else ct["sp"]
        cty = {}
        for lab, link, vals in ct["rows"]:
            f = fips_of(sf, lab, link)
            if f:
                if f in cty:
                    cty[f] = [a + b for a, b in zip(cty[f], vals)]
                else:
                    cty[f] = vals
            else:
                unmatched[(st, lab)] += 1
        if len(cty) >= 2:
            county[(kind, y)].append({"s": st, "sp": sp, "ro": ct["ro"], "c": [[re.split(r"\s*/\s*", n)[0], p] for n, p in ct["c"]], "cty": cty, "w": 1})
            stats[kind + " county tables"] += 1


done = set()
for t in sorted(links):
    kind, y, sp_t, st = title_info(t)
    if not st:
        continue
    fn = os.path.join(SRC, "p", re.sub(r'[\\/:*?"<>|]', "_", t) + ".wiki")
    if not os.path.exists(fn):
        continue
    stats[kind + " pages"] += 1
    process(kind, y, sp_t, st, open(fn, encoding="utf-8").read(), t)
    done.add((kind, y, st, sp_t))

# years whose national page holds each state's results in its own section, with no state page
for fn in sorted(glob.glob(os.path.join(SRC, "nat", "*.wiki"))):
    m = re.match(r"(\d{4}) United States (Senate|gubernatorial) elections\.wiki$", os.path.basename(fn))
    if not m:
        continue
    y, kind = int(m.group(1)), "s" if m.group(2) == "Senate" else "g"
    text = open(fn, encoding="utf-8").read()
    heads = [(h.start(), len(h.group(1)), h.group(2).strip()) for h in re.finditer(r"^(={2,4})\s*([^=].*?)\s*\s*$", text, re.M)]
    for i, (pos, lv, name) in enumerate(heads):
        nm = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"", name)
        mm = re.match(r"^(.+?)(?:\s*\((special|regular|class \d)[^)]*\))?$", nm, re.I)
        st = STATES.get(mm.group(1).strip()) if mm else None
        if not st:
            continue
        sp = 1 if (mm.group(2) or "").lower() == "special" else 0
        if (kind, y, st, sp) in done or (kind, y, st, 0) in done and sp == 0:
            continue
        end = next((p for p, l, _ in heads[i + 1:] if l <= lv), len(text))
        sect = text[pos:end]
        if "Infobox election" not in sect and "Election box" not in sect:
            continue
        stats[kind + " national sections"] += 1
        process(kind, y, sp, st, sect, "")
        done.add((kind, y, st, sp))
print(dict(stats))
print("unmatched county labels:", len(unmatched), unmatched.most_common(40))


def surname(n):
    n = unicodedata.normalize("NFKD", n.split("/")[0]).encode("ascii", "ignore").decode()
    n = re.sub(r"(Democratic|Republican|Independent|Libertarian|Party)", "", n, flags=re.I)
    w = [x for x in re.sub(r"[^A-Za-z ]", " ", n).upper().split() if x not in ("JR", "SR", "II", "III", "IV")]
    return w[-1] if w else ""


def same(a, b):
    sa, sb = surname(a), surname(b)
    return sa == sb or difflib.SequenceMatcher(None, sa, sb).ratio() >= 0.8 or (len(sa) > 3 and sa in key(b).upper()) or (len(sb) > 3 and sb in key(a).upper())


bad = []


def valid(r, state_races):
    """County table agrees with the statewide result: same leader, and the leader's county votes add up to 85-105% of his statewide votes."""
    sw = next((x for x in state_races if x["s"] == r["s"] and x["sp"] == r["sp"] and x["ro"] == r["ro"]), None)
    if not sw:
        return True
    tot = [sum(v[i] for v in r["cty"].values()) for i in range(len(r["c"]))]
    if not tot or not max(tot):
        return False
    lead = r["c"][max(range(len(tot)), key=lambda i: tot[i])][0]
    win = max(sw["c"], key=lambda c: c[2])
    if not same(lead, win[0]):
        bad.append((r["s"], r["sp"], r["ro"], "leader", lead, win[0])); return False
    ratio = max(tot) / win[2] if win[2] else 1
    if not 0.85 <= ratio <= 1.05:
        bad.append((r["s"], r["sp"], r["ro"], "ratio %.2f" % ratio)); return False
    return True


def dedupe(rs):
    out, seen = [], set()
    for r in rs:
        k = (r["s"], r["sp"], r["ro"])
        if k not in seen:
            seen.add(k); out.append(r)
    return out


# ---- Senate: merge
sen = json.load(open(os.path.join(OUT, "senate.json"), encoding="utf-8"))
hist = sen["hist"]
added = 0
for (kind, y), rs in statew.items():
    if kind != "s":
        continue
    have = {(r["s"], r["sp"], r["ro"]) for r in hist.get(str(y), [])}
    for r in dedupe(rs):
        if (r["s"], r["sp"], r["ro"]) not in have and (y < 1976 or r["ro"]):
            hist.setdefault(str(y), []).append(r); added += 1
for y in hist:
    hist[y].sort(key=lambda r: (r["s"], r["sp"], r["ro"]))
sen["hist"] = dict(sorted(hist.items(), key=lambda kv: int(kv[0])))
json.dump(sen, open(os.path.join(OUT, "senate.json"), "w"), separators=(",", ":"))
print("senate statewide races added from Wikipedia:", added)
cy = []
for (kind, y), rs in sorted(county.items()):
    if kind != "s":
        continue
    fn = os.path.join(OUT, "sen%d.json" % y)
    d = json.load(open(fn)) if os.path.exists(fn) else {"races": []}
    have = {(r["s"], r["sp"], r["ro"]) for r in d["races"]}
    n = 0
    for r in dedupe(rs):
        if (r["s"], r["sp"], r["ro"]) not in have and valid(r, hist.get(str(y), [])):
            d["races"].append(r); n += 1
    if n:
        json.dump(d, open(fn, "w"), separators=(",", ":"))
    cy.append(y)
print("senate county years:", sorted(set(cy)))

# ---- Governors
gh = {}
for (kind, y), rs in sorted(statew.items()):
    if kind == "g":
        gh[str(y)] = sorted(dedupe(rs), key=lambda r: (r["s"], r["sp"], r["ro"]))
gy = []
for (kind, y), rs in sorted(county.items()):
    if kind == "g":
        ok = [r for r in dedupe(rs) if valid(r, statew[("g", y)])]
        if ok:
            json.dump({"races": ok}, open(os.path.join(OUT, "gov%d.json" % y), "w"), separators=(",", ":"))
            gy.append(y)
json.dump({"hist": gh, "cy": gy}, open(os.path.join(OUT, "gov.json"), "w"), separators=(",", ":"))
sen["cy"] = sorted({int(os.path.basename(f)[3:7]) for f in glob.glob(os.path.join(OUT, "sen[0-9]*.json"))})
json.dump(sen, open(os.path.join(OUT, "senate.json"), "w"), separators=(",", ":"))
print("governor years:", len(gh), "county years:", gy)
print("county tables dropped (disagree with statewide):", len(bad), bad[:30])
