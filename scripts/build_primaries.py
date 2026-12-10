"""Presidential primaries, 1912-2024: data/primaries.json for primaries.html.

Usage: python -I scripts/build_primaries.py <dl_prim> <site>
<dl_prim>/<YYYY>_<Democratic|Republican>_Party_presidential_primaries.wiki   raw wikitext of each Wikipedia article
Reads each article's election infobox: the candidates with home state, states carried, popular vote, share of the
primary vote and delegates, and the party's nominee. Candidates are listed as the infobox lists them (Wikipedia; CC BY-SA 4.0).
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from wikibio import infobox, text  # noqa: E402

SRC, SITE = sys.argv[1:3]


def num(v):
    t = text(v or "")
    m = re.search(r"[\d,]+(?:\.\d+)?", t.replace(" ", ""))
    if not m:
        return None
    x = m.group(0).replace(",", "")
    try:
        return float(x) if "." in x else int(x)
    except ValueError:
        return None


def person(v):
    m = re.search(r"\[\[([^\]|#]+)", v or "")
    n = m.group(1) if m else text(v or "")
    n = re.sub(r"\s*\([^)]*\)\s*$", "", n).strip(" '")
    return ALIAS.get(n, n)


ALIAS = {"Gerald R. Ford": "Gerald Ford", "Hillary Rodham Clinton": "Hillary Clinton", "Herbert C. Hoover": "Herbert Hoover",
         "Frank Orren Lowden": "Frank Lowden", "Frank O. Lowden": "Frank Lowden"}
# each party's nominee (chosen at the national conventions)
NOM = {1912: ("Woodrow Wilson", "William Howard Taft"), 1916: ("Woodrow Wilson", "Charles Evans Hughes"),
       1920: ("James M. Cox", "Warren G. Harding"), 1924: ("John W. Davis", "Calvin Coolidge"), 1928: ("Al Smith", "Herbert Hoover"),
       1932: ("Franklin D. Roosevelt", "Herbert Hoover"), 1936: ("Franklin D. Roosevelt", "Alf Landon"),
       1940: ("Franklin D. Roosevelt", "Wendell Willkie"), 1944: ("Franklin D. Roosevelt", "Thomas E. Dewey"),
       1948: ("Harry S. Truman", "Thomas E. Dewey"), 1952: ("Adlai Stevenson II", "Dwight D. Eisenhower"),
       1956: ("Adlai Stevenson II", "Dwight D. Eisenhower"), 1960: ("John F. Kennedy", "Richard Nixon"),
       1964: ("Lyndon B. Johnson", "Barry Goldwater"), 1968: ("Hubert Humphrey", "Richard Nixon"),
       1972: ("George McGovern", "Richard Nixon"), 1976: ("Jimmy Carter", "Gerald Ford"), 1980: ("Jimmy Carter", "Ronald Reagan"),
       1984: ("Walter Mondale", "Ronald Reagan"), 1988: ("Michael Dukakis", "George H. W. Bush"), 1992: ("Bill Clinton", "George H. W. Bush"),
       1996: ("Bill Clinton", "Bob Dole"), 2000: ("Al Gore", "George W. Bush"), 2004: ("John Kerry", "George W. Bush"),
       2008: ("Barack Obama", "John McCain"), 2012: ("Barack Obama", "Mitt Romney"), 2016: ("Hillary Clinton", "Donald Trump"),
       2020: ("Joe Biden", "Donald Trump"), 2024: ("Kamala Harris", "Donald Trump")}
NOTREAL = re.compile(r"^(Uncommitted|Delegate|Protest|None of|Unpledged|Others?\b|Write-in|No preference)", re.I)


races = []
for f in sorted(os.listdir(SRC)):
    m = re.match(r"(\d{4})_(Democratic|Republican)_Party_presidential_primaries\.wiki$", f)
    if not m:
        continue
    y, party = int(m.group(1)), m.group(2)
    raw = open(os.path.join(SRC, f), encoding="utf-8").read()
    ib = infobox(raw)
    if not any(k.startswith("candidate") for k in ib) and "module" in ib:
        ib = {**ib, **infobox(ib["module"])}
    cands = []
    for i in range(1, 13):
        c = ib.get(f"candidate{i}") or ib.get(f"nominee{i}")
        if not c:
            continue
        cands.append({"n": person(c), "st": text(ib.get(f"home_state{i}", "")) or None,
                      "won": num(ib.get(f"states_carried{i}")), "pv": num(ib.get(f"popular_vote{i}")),
                      "pct": num(ib.get(f"percentage{i}")), "del": num(ib.get(f"delegate_count{i}")),
                      "col": ("#" + ib.get(f"colour{i}", "").strip().lstrip("#")) if ib.get(f"colour{i}", "").strip() else None})
        if NOTREAL.match(cands[-1]["n"]):
            cands[-1]["x"] = 1      # not a person (uncommitted, protest votes)
    nominee = NOM[y][0 if party == "Democratic" else 1]
    if nominee not in [c["n"] for c in cands]:
        cands.append({"n": nominee, "late": 1})   # chosen by the convention without being a leading primary candidate
    need = num(ib.get("needed_votes"))
    tot = num(ib.get("votes_for_election"))
    races.append({"y": y, "p": party, "c": cands, "nom": nominee, "need": need, "tot": tot})
    print(y, party, len(cands), "candidates; nominee", nominee, "| top:", ", ".join(f"{c['n']} {c.get('pct')}%/{c.get('del')}" for c in cands[:3]))

res = {"note": "Each party's presidential primaries, 1912-2024, from the election infobox of each Wikipedia article "
               "(\"YYYY Democratic/Republican Party presidential primaries\"; CC BY-SA 4.0): candidates, home state, contests "
               "won, popular vote in the primaries, share of the primary vote and delegates. Before 1972 most delegates were "
               "chosen by party leaders and conventions, not primaries, so primary votes and delegate counts tell different "
               "stories; delegate counts are as the infobox gives them (for contested conventions, the first or final ballot).",
       "races": races}
json.dump(res, open(os.path.join(SITE, "data", "primaries.json"), "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
print(len(races), "races")
