"""Read statewide and county results from a Wikipedia election page (raw wikitext).

race_results(text) -> list of {"sp": 0|1, "ro": 0|1, "c": [[name, party, votes]], "o": others, "t": total, "src": "infobox"|"box"}
county_tables(text) -> list of {"sp", "ro", "c": [[name, party]], "rows": [[county label, link target, [votes per c..., others]]]}
Party codes: D, R, L, I (everyone else).
"""
import re

PARTY = [("democratic-farmer", "D"), ("democratic–farmer", "D"), ("democratic-npl", "D"), ("democratic–npl", "D"), ("democrat", "D"),
         ("dfl", "D"), ("republican", "R"), ("gop", "R"), ("libertarian", "L")]


def pcode(s):
    s = (s or "").lower()
    if "independent republican" in s or "independent democrat" in s:
        return "I"
    for k, v in PARTY:
        if k in s:
            return v
    return "I"


def strip_refs(t):
    t = re.sub(r"<ref[^>/]*/>", "", t)
    t = re.sub(r"<ref[^>]*>.*?</ref>", "", t, flags=re.S)
    return re.sub(r"<!--.*?-->", "", t, flags=re.S)


def plain(s):
    """wikitext cell -> text"""
    s = re.sub(r"\{\{\s*(?:sortname|Sortname)\s*\|([^|}]*)\|([^|}]*)[^}]*\}\}", r"\1 \2", s)
    s = re.sub(r"\{\{\s*(?:nowrap|nobr|small|big|center|ubl|plainlist)\s*\|([^{}]*)\}\}", r"\1", s, flags=re.I)
    s = re.sub(r"\{\{\s*(?:party (?:shading|color)|party stripe|Party shading|Party color)[^{}]*\}\}", "", s, flags=re.I)
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[https?://\S+\s*([^\]]*)\]", r"\1", s)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = s.replace("'''", "").replace("''", "").replace("&nbsp;", " ")
    return s.strip()


def num(s):
    s = plain(s).replace(",", "").replace("−", "-").replace("–", "-").strip()
    m = re.match(r"^-?\d+(?:\.\d+)?%?$", s)
    return s if m else None


# ---------------- statewide ----------------
def infobox(text):
    m = re.search(r"\{\{\s*Infobox election", text, re.I)
    if not m:
        return None
    i, d = m.start(), 0
    j = i
    while j < len(text):
        if text.startswith("{{", j):
            d += 1; j += 2; continue
        if text.startswith("}}", j):
            d -= 1; j += 2
            if d == 0:
                break
            continue
        j += 1
    body = text[i:j]
    f = {}
    depth = 0; cur = ""; parts = []
    for ch_i in range(2, len(body) - 2):
        ch = body[ch_i]
        if body.startswith("{{", ch_i) or body.startswith("[[", ch_i):
            depth += 1
        if body.startswith("}}", ch_i) or body.startswith("]]", ch_i):
            depth -= 1
        if ch == "|" and depth == 0:
            parts.append(cur); cur = ""
        else:
            cur += ch
    parts.append(cur)
    for p in parts:
        if "=" in p:
            k, v = p.split("=", 1)
            f[k.strip().lower()] = v.strip()
    return f


def from_infobox(text):
    f = infobox(strip_refs(text))
    if not f:
        return None
    c = []
    for n in range(1, 7):
        nm = f.get("nominee%d" % n) or f.get("candidate%d" % n)
        if not nm:
            continue
        v = num(f.get("popular_vote%d" % n, "") or "")
        if v is None or "%" in v:
            return None
        c.append([plain(nm).split("\n")[0], pcode(plain(f.get("party%d" % n, ""))), int(float(v))])
    if len(c) < 1 or not sum(x[2] for x in c):
        return None
    return c


BOX = re.compile(r"\{\{\s*Election box (?:winning )?candidate(?: with party link)?(?: no change)?\s*\|(.*?)\}\}\s*$", re.I | re.M)


def boxes(text):
    """Every {{Election box begin}} ... {{Election box end}} block: (title, [[name, party, votes]], total)."""
    out = []
    for m in re.finditer(r"\{\{\s*Election box begin[^\n]*?(?:title\s*=\s*([^\n]*))?\}\}(.*?)\{\{\s*Election box end", text, re.I | re.S):
        title = plain(m.group(1) or ""); body = m.group(2); c = []
        for b in re.finditer(r"\{\{\s*Election box (?:winning )?candidate[^|]*\|(.*?)\}\}\s*$", body, re.I | re.M):
            kv = dict((k.strip().lower(), v.strip()) for k, v in (p.split("=", 1) for p in b.group(1).split("|") if "=" in p))
            v = num(kv.get("votes", ""))
            if v is None or "%" in v:
                continue
            c.append([plain(kv.get("candidate", "")), pcode(kv.get("party", "")), int(float(v))])
        t = re.search(r"Election box total[^|]*\|[^}]*votes\s*=\s*([\d,]+)", body, re.I)
        if c:
            out.append((title, c, int(t.group(1).replace(",", "")) if t else sum(x[2] for x in c), m.start()))
    return out


# ---------------- sections ----------------
def section_at(text, pos):
    """Headings above pos, as a lowercase path."""
    path = {}
    for m in re.finditer(r"^(={2,6})\s*(.*?)\s*\1\s*$", text[:pos], re.M):
        lv = len(m.group(1)); path = {k: v for k, v in path.items() if k < lv}; path[lv] = plain(m.group(2)).lower()
    return " / ".join(path[k] for k in sorted(path))


SKIP_SEC = ("primary", "primaries", "caucus", "convention", "nomination", "polling", "poll", "fundrais", "debate", "endorse", "aftermath", "predictions")


def kind_of(sec):
    if any(w in sec for w in SKIP_SEC) and "general" not in sec:
        return None
    return (1 if "special" in sec else 0, 1 if "runoff" in sec or "run-off" in sec or "second round" in sec else 0)


def race_results(text, title=""):
    text = strip_refs(text)
    res = []
    ib = from_infobox(text)
    if ib:
        res.append({"sp": 1 if "special" in title.lower() else 0, "ro": 0, "c": ib, "o": 0, "t": sum(x[2] for x in ib), "src": "infobox"})
    # election boxes in general-election sections (more complete; adds runoffs and second races)
    for bt, c, tot, pos in boxes(text):
        sec = section_at(text, pos) + " / " + bt.lower()
        k = kind_of(sec)
        if k is None or "primary" in bt.lower():
            continue
        sp, ro = k
        if "special" in title.lower():
            sp = 1
        c = sorted(c, key=lambda x: -x[2])
        res.append({"sp": sp, "ro": ro, "c": c, "o": max(0, tot - sum(x[2] for x in c)), "t": max(tot, sum(x[2] for x in c)), "src": "box"})
    return res


# ---------------- county tables ----------------
def table_rows(tbl):
    """wikitable -> list of rows; each row a list of (is_header, attrs, content)."""
    rows, cur = [], []
    for line in tbl.split("\n")[1:]:
        s = line.strip()
        if s.startswith("|}"):
            break
        if s.startswith("|-"):
            if cur:
                rows.append(cur)
            cur = []
            continue
        if s.startswith("|+"):
            continue
        if s.startswith("!") or s.startswith("|"):
            hdr = s.startswith("!")
            body = s[1:]
            if not hdr and body.startswith("|") and not body.startswith("|}"):
                body = body[1:]
            cells = re.split(r"!!|\|\|", body) if hdr else re.split(r"\|\|", body)
            for c in cells:
                # "attrs | content" (a single pipe outside links/templates)
                depth, cut = 0, -1
                for i, ch in enumerate(c):
                    if c.startswith("[[", i) or c.startswith("{{", i):
                        depth += 1
                    elif c.startswith("]]", i) or c.startswith("}}", i):
                        depth -= 1
                    elif ch == "|" and depth == 0:
                        cut = i; break
                attrs, content = (c[:cut], c[cut + 1:]) if cut >= 0 else ("", c)
                if cut >= 0 and not re.search(r"=|party shading|style|align|rowspan|colspan|class", attrs, re.I):
                    attrs, content = "", c
                if hdr and not attrs:
                    content = re.sub(r"^\s*\|\s*", "", content)
                cur.append((hdr, attrs, content))
        elif cur:
            a = cur[-1]; cur[-1] = (a[0], a[1], a[2] + "\n" + line)
    if cur:
        rows.append(cur)
    return rows


def span(attrs, k):
    m = re.search(k + r'\s*=\s*"?(\d+)', attrs, re.I)
    return int(m.group(1)) if m else 1


AREA = r"county|counties|parish|borough|municipalit|county or|census area|independent city|jurisdiction|localit"


def county_tables(text):
    text = strip_refs(text)
    out = []
    for m in re.finditer(r"^\{\|.*?^\|\}", text, re.M | re.S):
        tbl = m.group(0)
        rows = table_rows(tbl)
        if len(rows) < 4:
            continue
        while len(rows) > 3 and len(rows[0]) == 1 and (span(rows[0][0][1], "colspan") > 2 or not re.search(AREA, plain(rows[0][0][2]), re.I)):
            rows = rows[1:]          # a title row across the whole table
        first = rows[0]
        sec = section_at(text, m.start())
        if not first or not (re.search(AREA, plain(first[0][2]), re.I) or (not plain(first[0][2]).strip() and re.search(AREA, sec, re.I))):
            continue
        k = kind_of(sec)
        if k is None:
            continue
        # header grid
        hdr_rows = []
        for r in rows:
            if (all(c[0] for c in r) or (r is rows[0] or hdr_rows) and len(hdr_rows) < 3 and not re.search(r"\[\[", "".join(c[2] for c in r[:1]))) and not any(re.search(r"\d{2,}", plain(c[2]).replace(",", "")) for c in r[1:]):
                hdr_rows.append(r)
            else:
                break
        if not hdr_rows:
            continue
        ncol = sum(span(a, "colspan") for _, a, _ in hdr_rows[0])
        grid = [[None] * ncol for _ in hdr_rows]
        for ri, r in enumerate(hdr_rows):
            ci = 0
            for _, a, c in r:
                while ci < ncol and grid[ri][ci] is not None:
                    ci += 1
                cs, rs = span(a, "colspan"), span(a, "rowspan")
                for dr in range(rs):
                    for dc in range(cs):
                        if ri + dr < len(grid) and ci + dc < ncol:
                            grid[ri + dr][ci + dc] = (ri, c)
                ci += cs
        top = [g[1] if g else "" for g in grid[0]]
        sub = [plain(g[1]).lower() if g and g[0] == len(grid) - 1 and len(grid) > 1 else "" for g in grid[-1]]
        # candidate columns: group by top cell
        cands, col_of, oth_cols, grp_of = [], {}, [], {}
        i = 1
        while i < ncol:
            t = top[i]; j = i
            while j < ncol and top[j] is t:
                j += 1
            txt = plain(t)
            if len(grid) == 1:            # one header row: "Harris #", "Harris %", "Harris votes", or "Nixon | Votes"
                if re.search(r"(%|percent|pct\.?)\s*$|^\s*%", txt, re.I) or re.match(r"^\s*(#|votes?|no\.)\s*$", txt, re.I):
                    i = j; continue
                txt = re.sub(r"\s*(#|votes?|no\.)\s*$", "", txt, flags=re.I)
                if j < ncol and re.match(r"^\s*(#|votes?|no\.)\s*$", plain(top[j]), re.I):
                    sub[j] = "#"; j += 1
            low = txt.lower()
            cols = list(range(i, j))
            votes_col = None
            for cc in cols:
                if sub[cc] in ("#", "votes", "vote", "no.", "number", "#.", "no"):
                    votes_col = cc
            if votes_col is None and len(cols) == 1 and not sub[cols[0]]:
                votes_col = cols[0]
            if votes_col is None and len(cols) == 2 and "%" in (sub[cols[0]] + sub[cols[1]]):
                votes_col = cols[1] if "%" in sub[cols[0]] else cols[0]
            if re.search(r"margin|total|turnout|swing|lead|registered|precinct|reporting", low):
                pass
            elif re.search(r"^(others?|other candidates|write-?ins?|all others|scattering|various|independents?|third part)", low) or not txt:
                if votes_col is not None:
                    oth_cols.append(votes_col)
            elif votes_col is not None:
                lines = [x.strip() for x in txt.split("\n") if x.strip()]
                name = lines[0] if lines else txt
                party = " ".join(lines[1:]) if len(lines) > 1 else ""
                if not party:
                    pm = re.search(r"\(([^)]*)\)", name)
                    if pm:
                        party = pm.group(1); name = name[:pm.start()].strip()
                    else:
                        pl = re.search(r"\[\[([^\]|]*(?:Party|party)[^\]|]*)", t)
                        party = pl.group(1) if pl else ""
                if re.match(r"^(democratic|republican|libertarian|independent|green|other)", name.lower()) and len(lines) > 1:
                    name, party = lines[1], lines[0]
                cands.append([name, pcode(party + " " + t if not party else party)])
                col_of[len(cands) - 1] = votes_col
                grp_of[len(cands) - 1] = cols
            i = j
        if not cands:
            continue
        data = []
        for r in rows[len(hdr_rows):]:
            if len(r) < 2:
                continue
            label_raw = r[0][2]
            lab = plain(label_raw).split("\n")[0].strip()
            if not lab or re.search(r"^total|^statewide|^state total|^overall", lab, re.I):
                continue
            link = re.search(r"\[\[([^\]|]*)", label_raw)
            # expand row cells with colspans
            cells = []
            for _, a, c in r:
                cells += [c] * span(a, "colspan")
            vals = []
            ok = True
            for ci in range(len(cands)):
                cc = col_of[ci]
                v = num(cells[cc]) if cc < len(cells) else None
                if (v is None or "%" in v or "%" in cells[cc]) and len(grp_of.get(ci, ())) == 2:
                    alt = [x for x in grp_of[ci] if x != cc][0]
                    if alt < len(cells) and "%" not in cells[alt]:
                        v = num(cells[alt])
                if v is None or "%" in v or ("." in v and float(v) <= 100 and not re.search(r"\d{4}", v)):
                    ok = False; break
                vals.append(int(float(v)))
            if not ok:
                continue
            o = 0
            for cc in oth_cols:
                v = num(cells[cc]) if cc < len(cells) else None
                if v and "%" not in v and "." not in v:
                    o += int(float(v))
            data.append([lab, link.group(1).strip() if link else "", vals + [o]])
        if len(data) >= 2:
            out.append({"sp": k[0], "ro": k[1], "c": cands, "rows": data, "sec": sec})
    return out
