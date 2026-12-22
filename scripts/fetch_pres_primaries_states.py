"""Fetch state-level Wikipedia presidential primary articles to extract exact county vote tables (and SVGs).

Usage:
    python -I -X utf8 scripts/fetch_pres_primaries_states.py <cache_dir> --races 2024_D 2024_R 2008_R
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

STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon",
    "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia",
    "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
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
            time.sleep(2 * (attempt + 1))


def fetch_batch(titles):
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
    norm = {x["from"]: x["to"] for x in q.get("normalized", [])}
    redir = {x["from"]: x["to"] for x in q.get("redirects", [])}
    by_t = {}
    for p in q.get("pages", []):
        if p.get("missing"):
            continue
        revs = p.get("revisions") or []
        if revs:
            by_t[p["title"]] = revs[0]["slots"]["main"]["content"]
    out = {}
    for orig in titles:
        t = norm.get(orig, orig)
        seen = set()
        while t in redir and t not in seen:
            seen.add(t)
            t = redir[t]
        if t in by_t:
            out[orig] = (t, by_t[t])
    return out


def candidate_titles(year, party_full, st_name):
    return [
        f"{year} {st_name} {party_full} presidential primary",
        f"{year} {st_name} {party_full} presidential caucuses",
        f"{year} {st_name} {party_full} presidential primaries",
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cache_dir")
    ap.add_argument("--races", nargs="+", required=True)
    args = ap.parse_args()

    for race in args.races:
        y_s, p_s = race.split("_")
        year = int(y_s)
        party_full = "Democratic" if p_s == "D" else "Republican"
        rdir = os.path.join(args.cache_dir, race)
        os.makedirs(rdir, exist_ok=True)
        todo = []
        for ab, nm in STATES.items():
            fn = os.path.join(rdir, f"{ab}.wiki")
            if not os.path.exists(fn) or os.path.getsize(fn) == 0:
                todo.append((ab, nm, fn))
        if not todo:
            print(f"{race}: all states already cached.")
            continue
        # Try primary title first (batch of 35)
        titles_1 = [f"{year} {nm} {party_full} presidential primary" for _, nm, _ in todo]
        fetched = {}
        for i in range(0, len(titles_1), 35):
            fetched.update(fetch_batch(titles_1[i:i + 35]))
            time.sleep(0.5)
        still = []
        saved = 0
        for ab, nm, fn in todo:
            t1 = f"{year} {nm} {party_full} presidential primary"
            if t1 in fetched:
                canon, txt = fetched[t1]
                open(fn, "w", encoding="utf-8").write(f"<!-- TITLE: {canon} -->\n" + txt)
                saved += 1
            else:
                still.append((ab, nm, fn))
        if still:
            titles_2 = []
            for _, nm, _ in still:
                titles_2.append(f"{year} {nm} {party_full} presidential caucuses")
                titles_2.append(f"{year} {nm} {party_full} presidential primary and caucuses")
                titles_2.append(f"{year} {nm} {party_full} presidential primaries")
            fetched2 = {}
            for i in range(0, len(titles_2), 35):
                fetched2.update(fetch_batch(titles_2[i:i + 35]))
                time.sleep(0.5)
            for ab, nm, fn in still:
                for cand in (
                    f"{year} {nm} {party_full} presidential caucuses",
                    f"{year} {nm} {party_full} presidential primary and caucuses",
                    f"{year} {nm} {party_full} presidential primaries",
                ):
                    if cand in fetched2:
                        canon, txt = fetched2[cand]
                        open(fn, "w", encoding="utf-8").write(f"<!-- TITLE: {canon} -->\n" + txt)
                        saved += 1
                        break
        print(f"{race}: saved {saved}/{len(todo)} state pages (total cached: {len(os.listdir(rdir))})")


if __name__ == "__main__":
    main()
