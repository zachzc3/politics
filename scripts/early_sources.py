"""Collect county returns for the presidential elections 1788-1864 from two open sources.

Usage: python -I early_sources.py <wiki_html_dir> <wiki_wikitext_dir> <nnv_xml_dir> <out.json>

  wiki_html_dir/st/<year>_<State>.html   Wikipedia "<year> United States presidential election in <State>" pages
                                           (CC BY-SA 4.0): the "Results by county" table
  wiki_wikitext_dir/<year>_<State>.wiki   the same pages' wikitext: the infobox (statewide votes, electoral votes)
  nnv_xml_dir/*.xml                        A New Nation Votes (Tufts, CC0) presidential-elector returns, 1788-1824,
                                           as mirrored by Mapping Early American Elections (mapping-elections/nnv-xml)

Writes {"county": {"<year>|<State>": {"src": "nnv"|"wiki", "rows": {county: {label: votes}}}},
        "state": {"<year>|<State>": {"cands": [[name, party, popular, electoral]], "how": "..."}}}
Labels are the source's own candidate labels; build_early.py maps them to candidates.
"""
import glob, io, json, os, re, sys, warnings, collections
import pandas as pd
import xml.etree.ElementTree as ET

warnings.filterwarnings("ignore")
html_dir, wt_dir, nnv_dir, out = sys.argv[1:5]
ST_AB = {"al": "Alabama", "ct": "Connecticut", "de": "Delaware", "ga": "Georgia", "ky": "Kentucky", "ma": "Massachusetts",
         "md": "Maryland", "me": "Maine", "nc": "North Carolina", "nh": "New Hampshire", "nj": "New Jersey", "ny": "New York",
         "oh": "Ohio", "pa": "Pennsylvania", "ri": "Rhode Island", "sc": "South Carolina", "tn": "Tennessee", "va": "Virginia",
         "vt": "Vermont"}


def num(x):
    s = re.sub(r"\[.*?\]", "", str(x)).replace(",", "").strip()
    try:
        return int(float(s))
    except ValueError:
        return None


def key_of(path):
    b = os.path.basename(path).rsplit(".", 1)[0]
    b = re.sub(r"^(\d{4})[^_]*_", r"\1_", b)         # 1788–89_Virginia -> 1788_Virginia
    y, st = b.split("_", 1)
    return int(y), st.replace("_", " ")


# ---------- Wikipedia county tables ----------
COUNTY_HEAD = re.compile(r'<h[234][^>]*id="(Results_by_[Cc]ount(y|ies)(_2)?|By_county|County_results|Results_[Bb]y_[Cc]ounty|Results_by_parish)"')
SKIP = re.compile(r"^(County|Parish|Margin|Total|Town|City|Votes|Unnamed|\d+$)", re.I)
county = {}
for f in sorted(glob.glob(os.path.join(html_dir, "st", "*.html"))):
    y, st = key_of(f)
    h = open(f, encoding="utf-8").read()
    m = COUNTY_HEAD.search(h)
    if not m:
        continue
    try:
        tables = pd.read_html(io.StringIO(h[m.start():]))
    except ValueError:
        continue
    t = next((t for t in tables[:3] if len(t) >= 3 and re.match(r"(County|Parish)", re.sub(r"\[.*?\]", "", str(t.columns[0][0] if isinstance(t.columns[0], tuple) else t.columns[0])), re.I)), None)
    if t is None:
        continue
    groups = collections.OrderedDict()   # label -> first column index (the vote count)
    for i, c in enumerate(t.columns):
        l0, l1 = (c[0], c[-1]) if isinstance(c, tuple) else (c, c)
        l0 = re.sub(r"\[.*?\]", "", str(l0)).strip()
        if i == 0 or SKIP.match(l0) or not l0:
            continue
        if l0 not in groups and not re.search(r"%|Per", str(l1)):
            groups[l0] = i
    rows = {}
    for _, r in t.iterrows():
        name = re.sub(r"\[.*?\]", "", str(r.iloc[0])).strip()
        if not name or name.lower().startswith(("total", "nan")) or name.lower() == "county":
            continue
        v = {l: num(r.iloc[i]) for l, i in groups.items()}
        if any(x for x in v.values()):
            rows[name] = {l: x or 0 for l, x in v.items()}
    if rows:
        county["%d|%s" % (y, st)] = {"src": "wiki", "rows": rows}
print("wikipedia county tables:", len(county))

# ---------- A New Nation Votes ----------
NS = "{http://dca.tufts.edu/aas}"
nnv = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(int)))
for f in sorted(glob.glob(os.path.join(nnv_dir, "*.xml"))):
    b = os.path.basename(f)
    st = ST_AB.get(b.split(".")[0])
    y = int(re.search(r"\.(1[78]\d\d)", b).group(1))
    if y == 1789:
        y = 1788
    if not st:
        continue
    try:
        root = ET.parse(f).getroot()
    except ET.ParseError:
        continue
    label = {}
    for e in root.iter(NS + "elector"):
        d = e.get("declared_for") or "null"
        a = e.get("affiliation") or "null"
        label[e.get("elector_num")] = d if d != "null" else ("unpledged " + a if a != "null" else "Other")

    def results(node):  # {elector_ref: votes}, from this node or summed over its sub-units
        own = {r.get("elector_ref"): num(r.get("vote")) or 0 for r in node.findall(NS + "result")}
        if own:
            return own
        tot = collections.defaultdict(int)
        for s in node.findall(NS + "sub_unit"):
            for k, v in results(s).items():
                tot[k] += v
        return tot

    for su in root.iter(NS + "sub_unit"):
        if su.get("type") != "County":
            continue
        name = su.get("name")
        res = results(su)
        best = collections.defaultdict(int)   # a ticket's vote in a county = its best elector's vote
        for ref, v in res.items():
            l = label.get(ref, "Other")
            best[l] = max(best[l], v)
        for l, v in best.items():
            nnv[(y, st)][name][l] += v          # several district files can share a county: add
for (y, st), rows in nnv.items():
    k = "%d|%s" % (y, st)
    rows = {n: dict(v) for n, v in rows.items() if sum(v.values())}
    if rows and (k not in county or y <= 1824):     # NNV first through 1824 (Wikipedia's early tables come from it)
        county[k] = {"src": "nnv", "rows": rows}
print("with NNV:", len(county))

# ---------- statewide results from the infoboxes ----------
state = {}
for f in sorted(glob.glob(os.path.join(wt_dir, "*.wiki"))):
    y, st = key_of(f)
    w = open(f, encoding="utf-8").read()
    if w.startswith("#REDIRECT") or "Too many requests" in w or "Wikimedia Error" in w:
        continue
    box = w[w.find("{{Infobox election"):]
    fld = {}
    for m in re.finditer(r"^\s*\|\s*(\w+?)\s*=\s*(.*)$", box[:20000], re.M):
        fld.setdefault(m.group(1), m.group(2).strip())
        if m.group(1) == "map_image":
            pass
    cands = []
    for i in range(1, 8):
        n = fld.get("nominee%d" % i)
        if not n:
            continue
        clean = lambda s: re.sub(r"<[^>]+>|\{\{[^}]*\}\}|'''|\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s or "").strip()
        cands.append([clean(n), clean(fld.get("party%d" % i)), num(clean(fld.get("popular_vote%d" % i)).split(" ")[0]) if fld.get("popular_vote%d" % i) else None,
                      num(clean(fld.get("electoral_vote%d" % i)).split(" ")[0]) if fld.get("electoral_vote%d" % i) else None])
    if cands:
        state["%d|%s" % (y, st)] = {"cands": cands}
print("statewide infoboxes:", len(state))
json.dump({"county": county, "state": state}, open(out, "w"), indent=0)
