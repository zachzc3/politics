"""Fetch Wikipedia pages' wikitext, slowly, for early_sources.py.

Usage: python -I scripts/wikifetch.py <titles.txt> <out dir>
titles.txt holds page titles separated by whitespace, such as 1836_United_States_presidential_election_in_Ohio.
Each page is saved as <out dir>/<year>_<State>.wiki ("1836_Ohio.wiki"); pages already saved are skipped. Titles are
percent-encoded (an unencoded en dash, as in "1788–89", gets an HTTP 400), and the pace stays slow to avoid 429s.
"""
import os, re, sys, time, urllib.parse, urllib.request

lst, outdir = sys.argv[1:3]
os.makedirs(outdir, exist_ok=True)
for p in open(lst, encoding="utf-8").read().split():
    p = urllib.parse.unquote(p)
    o = os.path.join(outdir, p.replace("_United_States_presidential_election_in_", "_") + ".wiki")
    if os.path.exists(o) and os.path.getsize(o) > 0:
        continue
    url = "https://en.wikipedia.org/w/index.php?title=%s&action=raw" % urllib.parse.quote(p, safe="_(),.'")
    for k in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "election-map-builder/1.0"})
            open(o, "wb").write(urllib.request.urlopen(req, timeout=30).read())
            break
        except Exception:
            time.sleep(20 * (k + 1))
    time.sleep(1.5)
print(len(os.listdir(outdir)), "files")
