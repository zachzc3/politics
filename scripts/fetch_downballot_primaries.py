"""Fetch and cache Wikipedia election pages and primary county SVG maps for Senate and Governor primaries.

Usage:
    python -I -X utf8 scripts/fetch_downballot_primaries.py <site_dir> <cache_dir> --years 2024 [2026 ...]

Reads race lists from <site_dir>/data/cong/senate.json and gov.json.
Caches raw wikitext in <cache_dir>/wiki/<kind>_<year>_<ST>[_sp].wiki
and Wikimedia Commons primary county SVGs in <cache_dir>/svg/<filename>.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

UA = "ZachPoliticsSite/1.0 (https://zachzc3.github.io/politics/; polite educational archive)"

ABBR_TO_NAME = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa",
    "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri",
    "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey",
    "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio",
    "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina",
    "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont",
    "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}


def api_json(base, params):
    url = base + "?" + urllib.parse.urlencode(params)
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            if attempt == 3:
                raise
            wait = 2 * (attempt + 1)
            print(f"  retry {attempt+1} after {e} (sleep {wait}s)", file=sys.stderr)
            time.sleep(wait)


def fetch_wiki_batch(titles):
    """Fetch raw wikitext for up to 40 Wikipedia titles in one polite API call."""
    res = {}
    data = api_json("https://en.wikipedia.org/w/api.php", {
        "action": "query",
        "titles": "|".join(titles),
        "prop": "revisions",
        "rvprop": "content",
        "rvslots": "main",
        "redirects": "1",
        "format": "json",
        "formatversion": "2",
    })
    q = data.get("query", {})
    norm_map = {x["from"]: x["to"] for x in q.get("normalized", [])}
    redir_map = {x["from"]: x["to"] for x in q.get("redirects", [])}
    by_title = {}
    for p in q.get("pages", []):
        if p.get("missing"):
            continue
        revs = p.get("revisions") or []
        if revs:
            by_title[p["title"]] = revs[0]["slots"]["main"]["content"]
    for orig in titles:
        t = norm_map.get(orig, orig)
        seen = set()
        while t in redir_map and t not in seen:
            seen.add(t)
            t = redir_map[t]
        if t in by_title:
            res[orig] = (t, by_title[t])
    return res


def candidate_titles(kind, year, st, sp):
    name = ABBR_TO_NAME[st]
    if kind == "s":
        if sp:
            return [
                f"{year} United States Senate special election in {name}",
                f"{year} United States Senate elections in {name}",
            ]
        return [
            f"{year} United States Senate election in {name}",
            f"{year} United States Senate elections in {name}",
        ]
    else:
        if sp:
            return [
                f"{year} {name} gubernatorial special election",
                f"{year} {name} gubernatorial recall election",
                f"{year} {name} gubernatorial election",
            ]
        return [f"{year} {name} gubernatorial election"]


def find_primary_svgs(wikitext):
    """Return Wikimedia Commons SVG filenames referenced in primary/caucus/runoff sections."""
    # Find headings and check which ranges are inside a primary/nomination section (not general election)
    heads = [(m.start(), len(m.group(1)), m.group(2).strip().lower())
             for m in re.finditer(r"^(={2,6})\s*(.*?)\s*\1\s*$", wikitext, re.M)]
    svgs = []
    seen = set()
    for m in re.finditer(r"\[\[(?:File|Image):([^|\]]+\.svg)", wikitext, re.I):
        pos = m.start()
        fname = m.group(1).strip().replace("_", " ")
        # Determine section path at pos
        path = {}
        for hpos, lv, htxt in heads:
            if hpos > pos:
                break
            path = {k: v for k, v in path.items() if k < lv}
            path[lv] = htxt
        sec = " / ".join(path[k] for k in sorted(path))
        fl = fname.lower()
        if "precinct" in fl or "ward" in fl or "district" in fl or "municipality" in fl or "town" in fl:
            # Skip precinct/district maps unless no county/parish word — wait, keep municipality/town only for New England?
            # Actually skip precinct/ward/district; keep county/parish/general primary maps
            if not re.search(r"county|parish|borough", fl):
                continue
        if "general" in sec and "primary" not in sec and "primary" not in fl:
            continue
        if ("primary" in sec or "primaries" in sec or "jungle" in sec or "blanket" in sec or "primary" in fl):
            # Must look like a results map (avoid portraits, logos, party symbols)
            if re.search(r"map|result|county|parish|primary|election", fl) and not re.search(r"logo|seal|flag|portrait|signature|house", fl):
                if fname not in seen:
                    seen.add(fname)
                    svgs.append(fname)
    return svgs


def safe_svg_name(fname):
    return re.sub(r'[\\/:*?"<>|]', "_", fname.replace(" ", "_"))


def fetch_commons_svgs(svg_names, svg_dir):
    os.makedirs(svg_dir, exist_ok=True)
    todo = [n for n in svg_names if not os.path.exists(os.path.join(svg_dir, safe_svg_name(n)))]
    if not todo:
        print(f"All {len(svg_names)} primary SVGs already cached.")
        return
    print(f"Resolving {len(todo)} SVG URLs on Wikimedia Commons...")
    url_map = {}
    for i in range(0, len(todo), 40):
        batch = todo[i:i + 40]
        titles = ["File:" + n for n in batch]
        data = api_json("https://commons.wikimedia.org/w/api.php", {
            "action": "query",
            "titles": "|".join(titles),
            "prop": "imageinfo",
            "iiprop": "url",
            "redirects": "1",
            "format": "json",
            "formatversion": "2",
        })
        q = data.get("query", {})
        norm_map = {x["from"]: x["to"] for x in q.get("normalized", [])}
        redir_map = {x["from"]: x["to"] for x in q.get("redirects", [])}
        by_t = {}
        for p in q.get("pages", []):
            ii = p.get("imageinfo") or []
            if ii and ii[0].get("url"):
                by_t[p["title"]] = ii[0]["url"]
        for n in batch:
            t = "File:" + n
            t = norm_map.get(t, t)
            seen = set()
            while t in redir_map and t not in seen:
                seen.add(t)
                t = redir_map[t]
            if t in by_t:
                url_map[n] = by_t[t]
        time.sleep(0.5)

    # Fallback to en.wikipedia imageinfo for locally hosted SVGs
    missing = [n for n in todo if n not in url_map]
    if missing:
        for i in range(0, len(missing), 40):
            batch = missing[i:i + 40]
            data = api_json("https://en.wikipedia.org/w/api.php", {
                "action": "query",
                "titles": "|".join("File:" + n for n in batch),
                "prop": "imageinfo",
                "iiprop": "url",
                "redirects": "1",
                "format": "json",
                "formatversion": "2",
            })
            q = data.get("query", {})
            norm_map = {x["from"]: x["to"] for x in q.get("normalized", [])}
            by_t = {p["title"]: p["imageinfo"][0]["url"] for p in q.get("pages", []) if p.get("imageinfo")}
            for n in batch:
                t = norm_map.get("File:" + n, "File:" + n)
                if t in by_t:
                    url_map[n] = by_t[t]
            time.sleep(0.5)

    print(f"Downloading {len(url_map)}/{len(todo)} SVGs (polite 2.5s interval)...")
    ok = 0
    for idx, (n, url) in enumerate(url_map.items(), 1):
        outp = os.path.join(svg_dir, safe_svg_name(n))
        for attempt in range(4):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    raw = resp.read()
                if b"<svg" in raw[:4096].lower() or b"<?xml" in raw[:200].lower():
                    open(outp, "wb").write(raw)
                    ok += 1
                break
            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt < 3:
                    ra = int(e.headers.get("Retry-After", 10 * (attempt + 1))) if e.headers else 10 * (attempt + 1)
                    time.sleep(min(ra, 30))
                elif attempt == 3:
                    print(f"  FAILED {n}: {e}", file=sys.stderr)
                else:
                    time.sleep(4 * (attempt + 1))
            except Exception as e:
                if attempt == 3:
                    print(f"  FAILED {n}: {e}", file=sys.stderr)
                else:
                    time.sleep(3 * (attempt + 1))
        if idx % 10 == 0 or idx == len(url_map):
            print(f"  progress {idx}/{len(url_map)} (ok={ok})...", flush=True)
        time.sleep(2.5)
    print(f"Downloaded {ok} SVGs ({len(todo) - len(url_map)} not found on Commons).")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("site_dir")
    ap.add_argument("cache_dir")
    ap.add_argument("--years", nargs="+", type=int, required=True)
    ap.add_argument("--wiki-only", action="store_true", help="Only fetch Wikipedia wikitext pages, skip Commons SVG downloads")
    args = ap.parse_args()

    wiki_dir = os.path.join(args.cache_dir, "wiki")
    svg_dir = os.path.join(args.cache_dir, "svg")
    os.makedirs(wiki_dir, exist_ok=True)
    os.makedirs(svg_dir, exist_ok=True)

    sen = json.load(open(os.path.join(args.site_dir, "data", "cong", "senate.json"), encoding="utf-8"))["hist"]
    gov = json.load(open(os.path.join(args.site_dir, "data", "cong", "gov.json"), encoding="utf-8"))["hist"]

    # Build list of unique (kind, year, st, sp) races
    races = []
    seen_r = set()
    for y in args.years:
        ys = str(y)
        for kind, src in (("s", sen.get(ys, [])), ("g", gov.get(ys, []))):
            for r in src:
                k = (kind, y, r["s"], r["sp"])
                if k not in seen_r and r["s"] in ABBR_TO_NAME:
                    seen_r.add(k)
                    races.append(k)

    print(f"Target races for years {args.years}: {len(races)}")

    # Fetch missing wikitext pages in batches
    todo_races = []
    for k in races:
        kind, y, st, sp = k
        fn = os.path.join(wiki_dir, f"{kind}_{y}_{st}{'_sp' if sp else ''}.wiki")
        if not os.path.exists(fn) or os.path.getsize(fn) == 0:
            todo_races.append((k, fn))

    if todo_races:
        all_titles = []
        for k, _ in todo_races:
            all_titles.extend(candidate_titles(*k))
        all_titles = list(dict.fromkeys(all_titles))
        print(f"Fetching {len(all_titles)} candidate Wikipedia titles in {(len(all_titles)+39)//40} batches...")
        fetched = {}
        for i in range(0, len(all_titles), 40):
            batch = all_titles[i:i + 40]
            fetched.update(fetch_wiki_batch(batch))
            time.sleep(0.5)
        saved = 0
        for k, fn in todo_races:
            for t in candidate_titles(*k):
                if t in fetched:
                    canon, text = fetched[t]
                    open(fn, "w", encoding="utf-8").write(f"<!-- TITLE: {canon} -->\n" + text)
                    saved += 1
                    break
            else:
                print(f"  MISSING page for {k}", file=sys.stderr)
        print(f"Saved {saved}/{len(todo_races)} wiki pages.")
    else:
        print("All wiki pages already cached.")

    # Discover and fetch primary SVGs for all target races
    all_svgs = []
    seen_s = set()
    for kind, y, st, sp in races:
        fn = os.path.join(wiki_dir, f"{kind}_{y}_{st}{'_sp' if sp else ''}.wiki")
        if not os.path.exists(fn):
            continue
        text = open(fn, encoding="utf-8").read()
        for sv in find_primary_svgs(text):
            if sv not in seen_s:
                seen_s.add(sv)
                all_svgs.append(sv)
    print(f"Found {len(all_svgs)} unique primary SVG maps referenced across {len(races)} races.")
    if not args.wiki_only:
        fetch_commons_svgs(all_svgs, svg_dir)


if __name__ == "__main__":
    main()
