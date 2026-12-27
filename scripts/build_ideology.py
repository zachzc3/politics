"""Build data/ideology.json from Voteview DW-NOMINATE (Poole & Rosenthal, HSall_members.csv).

Usage: python scripts/build_ideology.py <voteview_dir> <site_dir>
Outputs:
  data/ideology.json:
    - people: all U.S. Presidents + major presidential nominees & primary contenders in Voteview,
              with DW-NOMINATE dim1 (economic left-right), dim2 (social/racial/regional),
              era-relative percentile in Congress, and distance from their own party's median.
    - eras:   party medians (D, North D, South D, R) per Congress 1789-2025 for historical trajectory lines.
"""
import csv
import json
import os
import re
import statistics
import sys

SRC_DIR, SITE = sys.argv[1:3]
CSV_PATH = os.path.join(SRC_DIR, "HSall_members.csv")

SOUTH_STATES = {"AL", "AR", "FL", "GA", "LA", "MS", "NC", "SC", "TN", "TX", "VA"}

# Major non-president nominees & iconic primary contenders who served in Congress (bioname match + primary/nomination year + role)
# Format: (display_name, regex_on_bioname, birth_year_or_None, ref_year, party_label, role_tag)
NOTABLE_CANDS = [
    ("Henry Clay", r"^CLAY, Henry$", 1777, 1832, "Whig", "Nominee (1824, 1832, 1844)"),
    ("Daniel Webster", r"^WEBSTER, Daniel$", 1782, 1836, "Whig", "Nominee (1836)"),
    ("Stephen A. Douglas", r"^DOUGLAS, Stephen Arnold$", 1813, 1860, "Democratic", "Nominee (1860)"),
    ("John C. Breckinridge", r"^BRECKINRIDGE, John Cabell$", 1821, 1860, "Southern Dem", "Nominee (1860)"),
    ("John Bell", r"^BELL, John$", 1796, 1860, "Const. Union", "Nominee (1860)"),
    ("James G. Blaine", r"^BLAINE, James Gillespie$", 1830, 1884, "Republican", "Nominee (1884)"),
    ("William Jennings Bryan", r"^BRYAN, William Jennings$", 1860, 1896, "Democratic", "Nominee (1896, 1900, 1908)"),
    ("Champ Clark", r"^CLARK, James Beauchamp", 1850, 1912, "Democratic", "Primary/Conv. contender (1912)"),
    ("Oscar Underwood", r"^UNDERWOOD, Oscar Wilder$", 1862, 1912, "Democratic", "Southern Dem contender (1912, 1924)"),
    ("Robert M. La Follette", r"^LA FOLLETTE, Robert Marion$", 1855, 1924, "Progressive", "Progressive nominee (1924)"),
    ("Robert A. Taft", r"^TAFT, Robert Alphonso$", 1889, 1952, "Republican", "Conservative contender (1940–52)"),
    ("Estes Kefauver", r"^KEFAUVER, Carey Estes$", 1903, 1952, "Democratic", "Primary leader (1952)"),
    ("Richard Russell Jr.", r"^RUSSELL, Richard Brevard", 1897, 1952, "Democratic", "Southern Dem contender (1952)"),
    ("Strom Thurmond", r"^THURMOND, James Strom$", 1902, 1948, "Dixiecrat", "States' Rights nominee (1948)"),
    ("Barry Goldwater", r"^GOLDWATER, Barry Morris$", 1909, 1964, "Republican", "Nominee (1964)"),
    ("Hubert Humphrey", r"^HUMPHREY, Hubert Horatio", 1911, 1968, "Democratic", "Nominee (1968)"),
    ("Eugene McCarthy", r"^MCCARTHY, Eugene Joseph$", 1916, 1968, "Democratic", "Anti-war contender (1968)"),
    ("Robert F. Kennedy", r"^KENNEDY, Robert Francis$", 1925, 1968, "Democratic", "Primary contender (1968)"),
    ("George McGovern", r"^MCGOVERN, George Stanley$", 1922, 1972, "Democratic", "Nominee (1972)"),
    ("Edmund Muskie", r"^MUSKIE, Edmund Sixtus$", 1914, 1972, "Democratic", "Primary contender (1972)"),
    ("Henry M. Jackson", r"^JACKSON, Henry Martin", 1912, 1976, "Democratic", "Primary contender (1972, 1976)"),
    ("Shirley Chisholm", r"^CHISHOLM, Shirley Anita$", 1924, 1972, "Democratic", "Primary contender (1972)"),
    ("Ted Kennedy", r"^KENNEDY, Edward Moore", 1932, 1980, "Democratic", "Primary challenger (1980)"),
    ("Walter Mondale", r"^MONDALE, Walter Frederick$", 1928, 1984, "Democratic", "Nominee (1984)"),
    ("Gary Hart", r"^HART, Gary Warren$", 1936, 1984, "Democratic", "Primary contender (1984)"),
    ("Al Gore", r"^GORE, Albert Arnold, Jr\.$", 1948, 2000, "Democratic", "Nominee (2000)"),
    ("Bob Dole", r"^DOLE, Robert Joseph$", 1923, 1996, "Republican", "Nominee (1996)"),
    ("John Kerry", r"^KERRY, John Forbes$", 1943, 2004, "Democratic", "Nominee (2004)"),
    ("John Edwards", r"^EDWARDS, John$", 1953, 2004, "Democratic", "Primary contender (2004, 2008)"),
    ("John McCain", r"^MCCAIN, John Sidney", 1936, 2008, "Republican", "Nominee (2008)"),
    ("Hillary Clinton", r"^CLINTON, Hillary Rodham$", 1947, 2016, "Democratic", "Nominee (2016)"),
    ("Bernie Sanders", r"^SANDERS, Bernard$", 1941, 2016, "Democratic", "Primary contender (2016, 2020)"),
    ("Ron Paul", r"^PAUL, Ronald Ernest$", 1935, 2012, "Republican", "Libertarian contender (2008, 2012)"),
    ("Rick Santorum", r"^SANTORUM, Richard John", 1958, 2012, "Republican", "Primary contender (2012)"),
    ("Newt Gingrich", r"^GINGRICH, Newton Leroy$", 1943, 2012, "Republican", "Primary contender (2012)"),
    ("Ted Cruz", r"^CRUZ, Rafael Edward \(Ted\)$", 1970, 2016, "Republican", "Primary contender (2016)"),
    ("Marco Rubio", r"^RUBIO, Marco$", 1971, 2016, "Republican", "Primary contender (2016)"),
    ("John Kasich", r"^KASICH, John Richard$", 1952, 2016, "Republican", "Primary contender (2016)"),
    ("Elizabeth Warren", r"^WARREN, Elizabeth$", 1949, 2020, "Democratic", "Primary contender (2020)"),
    ("Amy Klobuchar", r"^KLOBUCHAR, Amy$", 1960, 2020, "Democratic", "Primary contender (2020)"),
    ("Kamala Harris", r"^HARRIS, Kamala Devi$", 1964, 2024, "Democratic", "Nominee (2024)"),
    ("Mitt Romney", r"^ROMNEY, Mitt$", 1947, 2012, "Republican", "Nominee (2012)"),
    ("Ron DeSantis", r"^DESANTIS, Ron$", 1978, 2024, "Republican", "Primary contender (2024)"),
    ("Dean Phillips", r"^PHILLIPS, Dean$", 1969, 2024, "Democratic", "Primary challenger (2024)"),
]

PARTY_MAP = {
    100: "Democratic", 200: "Republican", 1: "Federalist", 13: "Dem-Republican",
    29: "Whig", 22: "Whig", 328: "Independent", 370: "Progressive", 5000: "Federalist"
}


def cong_to_year(c):
    return 1787 + 2 * c


def year_to_cong(y):
    return max(1, min(119, (y - 1787) // 2))


def clean_pres_name(bioname):
    # "CLINTON, William Jefferson (Bill)" -> "Bill Clinton" etc.
    OVERRIDES = {
        "WASHINGTON, George": "George Washington", "ADAMS, John": "John Adams",
        "JEFFERSON, Thomas": "Thomas Jefferson", "MADISON, James": "James Madison",
        "MONROE, James": "James Monroe", "ADAMS, John Quincy": "John Quincy Adams",
        "JACKSON, Andrew": "Andrew Jackson", "VAN BUREN, Martin": "Martin Van Buren",
        "HARRISON, William Henry": "William Henry Harrison", "TYLER, John": "John Tyler",
        "POLK, James Knox": "James K. Polk", "TAYLOR, Zachary": "Zachary Taylor",
        "FILLMORE, Millard": "Millard Fillmore", "PIERCE, Franklin": "Franklin Pierce",
        "BUCHANAN, James": "James Buchanan", "LINCOLN, Abraham": "Abraham Lincoln",
        "JOHNSON, Andrew": "Andrew Johnson", "GRANT, Ulysses Simpson": "Ulysses S. Grant",
        "HAYES, Rutherford Birchard": "Rutherford B. Hayes", "GARFIELD, James Abram": "James A. Garfield",
        "ARTHUR, Chester Alan": "Chester A. Arthur", "CLEVELAND, Stephen Grover": "Grover Cleveland",
        "HARRISON, Benjamin": "Benjamin Harrison", "MCKINLEY, William, Jr.": "William McKinley",
        "ROOSEVELT, Theodore": "Theodore Roosevelt", "TAFT, William Howard": "William Howard Taft",
        "WILSON, Thomas Woodrow": "Woodrow Wilson", "HARDING, Warren Gamaliel": "Warren G. Harding",
        "COOLIDGE, John Calvin": "Calvin Coolidge", "HOOVER, Herbert Clark": "Herbert Hoover",
        "ROOSEVELT, Franklin Delano": "Franklin D. Roosevelt", "TRUMAN, Harry S.": "Harry S. Truman",
        "EISENHOWER, Dwight David": "Dwight D. Eisenhower", "KENNEDY, John Fitzgerald": "John F. Kennedy",
        "JOHNSON, Lyndon Baines": "Lyndon B. Johnson", "NIXON, Richard Milhous": "Richard Nixon",
        "FORD, Gerald Rudolph, Jr.": "Gerald Ford", "CARTER, James Earl, Jr.": "Jimmy Carter",
        "REAGAN, Ronald Wilson": "Ronald Reagan", "BUSH, George Herbert Walker": "George H. W. Bush",
        "CLINTON, William Jefferson (Bill)": "Bill Clinton", "BUSH, George Walker": "George W. Bush",
        "OBAMA, Barack": "Barack Obama", "TRUMP, Donald John": "Donald Trump",
        "BIDEN, Joseph Robinette (Joe), Jr.": "Joe Biden",
        "MADISON, James, Jr.": "James Madison", "GRANT, Hiram Ulysses": "Ulysses S. Grant",
        "McKINLEY, William, Jr.": "William McKinley", "COOLIDGE, Calvin": "Calvin Coolidge",
    }
    return OVERRIDES.get(bioname, bioname)


def main():
    cong_d1 = {}       # cong -> list of all dim1 in House+Senate
    party_pts = {}     # cong -> {D: [(d1,d2)], ND: [...], SD: [...], R: [...]}
    pres_rows = {}     # icpsr -> {name, party, d1, d2, congs: [...]}
    cand_hits = {}     # display_name -> {name, party, d1, d2, year, role}

    with open(CSV_PATH, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            try:
                cong = int(float(row["congress"]))
                d1 = float(row["nominate_dim1"]) if row["nominate_dim1"] not in ("", "NA") else None
                d2 = float(row["nominate_dim2"]) if row["nominate_dim2"] not in ("", "NA") else None
            except ValueError:
                continue
            if d1 is None:
                continue
            chamber = row["chamber"]
            pcode = int(float(row["party_code"])) if row["party_code"] else 0
            st = row["state_abbrev"]
            bio = row["bioname"].strip()
            born = int(float(row["born"])) if row["born"] not in ("", "NA") else None

            if chamber in ("House", "Senate"):
                cong_d1.setdefault(cong, []).append(d1)
                pp = party_pts.setdefault(cong, {"D": [], "ND": [], "SD": [], "R": []})
                if pcode == 100:
                    pp["D"].append((d1, d2 or 0.0))
                    if st in SOUTH_STATES:
                        pp["SD"].append((d1, d2 or 0.0))
                    else:
                        pp["ND"].append((d1, d2 or 0.0))
                elif pcode == 200:
                    pp["R"].append((d1, d2 or 0.0))

                # Match notable congressional presidential candidates
                for disp, pat, byr, refy, plbl, role in NOTABLE_CANDS:
                    if disp in cand_hits:
                        continue
                    if byr is not None and born is not None and abs(born - byr) > 2:
                        continue
                    if re.search(pat, bio, re.I):
                        cand_hits[disp] = {
                            "n": disp, "p": plbl, "d1": round(d1, 3), "d2": round(d2 or 0.0, 3),
                            "y": refy, "role": role, "pres": 0
                        }
            elif chamber == "President":
                icpsr = row["icpsr"]
                nm = clean_pres_name(bio)
                plbl = PARTY_MAP.get(pcode, "Other")
                if icpsr not in pres_rows:
                    pres_rows[icpsr] = {"n": nm, "p": plbl, "d1": round(d1, 3), "d2": round(d2 or 0.0, 3), "congs": [cong], "pres": 1, "role": "President"}
                else:
                    pres_rows[icpsr]["congs"].append(cong)

    # Compute Congress medians and era-relative percentile for every person
    cong_med = {c: statistics.median(vs) for c, vs in cong_d1.items() if vs}
    eras = []
    for c in sorted(party_pts.keys()):
        y = cong_to_year(c)
        pp = party_pts[c]
        rec = {"c": c, "y": y, "med": round(cong_med.get(c, 0.0), 3)}
        for k in ("D", "ND", "SD", "R"):
            if len(pp[k]) >= 5:
                rec[k] = [round(statistics.median(p[0] for p in pp[k]), 3),
                          round(statistics.median(p[1] for p in pp[k]), 3)]
        eras.append(rec)

    def enrich(item):
        c = year_to_cong(item["y"])
        vs = cong_d1.get(c) or cong_d1.get(c - 1) or []
        if vs:
            below = sum(1 for v in vs if v < item["d1"])
            item["pct"] = round(below / len(vs) * 100, 1)
            item["rel"] = round(item["d1"] - statistics.median(vs), 3)
        else:
            item["pct"] = 50.0
            item["rel"] = item["d1"]
        return item

    people = []
    pres_names = set()
    PARTY_FIX = {"Andrew Jackson": "Democratic", "John Quincy Adams": "National Republican"}   # Voteview codes them by later or minor labels
    for pr in pres_rows.values():
        y0 = cong_to_year(min(pr["congs"]))
        y1 = cong_to_year(max(pr["congs"])) + 2
        item = {"n": pr["n"], "p": PARTY_FIX.get(pr["n"], pr["p"]), "d1": pr["d1"], "d2": pr["d2"], "y": y0, "span": f"{y0}–{min(y1, 2025)}", "pres": 1, "role": "President"}
        people.append(enrich(item))
        pres_names.add(pr["n"])

    for disp, item in cand_hits.items():
        if disp not in pres_names:
            people.append(enrich(item))

    people.sort(key=lambda x: (x["y"], x["n"]))
    out = {
        "src": "Voteview DW-NOMINATE (Lewis, Poole, Rosenthal, Boche, Rudkin & Sonnet, voteview.com)",
        "people": people,
        "eras": eras,
    }
    outp = os.path.join(SITE, "data", "ideology.json")
    json.dump(out, open(outp, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
    print(f"Wrote {outp} ({os.path.getsize(outp)//1024} KB): {len(people)} people ({len(pres_names)} presidents + {len(people)-len(pres_names)} nominees/contenders), {len(eras)} Congresses.")
    for nm in ["Barry Goldwater", "George McGovern", "Bill Clinton", "Dwight D. Eisenhower", "Ronald Reagan", "Barack Obama", "Bernie Sanders", "Donald Trump", "Joe Biden", "Strom Thurmond", "Richard Russell Jr."]:
        hit = next((x for x in people if x["n"] == nm), None)
        if hit:
            print(f"  {hit['n']:22s} ({hit['y']}): d1={hit['d1']:+.3f} d2={hit['d2']:+.3f} | era_pct={hit['pct']:5.1f}% rel={hit['rel']:+.3f}")


if __name__ == "__main__":
    main()
