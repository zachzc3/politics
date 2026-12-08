"""Helpers for reading the officeholder infobox of a Wikipedia biography (raw wikitext).

Used by build_pres_extra.py. Only the infobox is read: offices with their start and end dates, military service,
birth and death fields and the education field.
"""
import re

MONTHS = {m: i + 1 for i, m in enumerate("january february march april may june july august september october november december".split())}


def infobox(s):
    i = s.lower().find("{{infobox")
    if i < 0:
        return {}
    d, j = 0, i
    while j < len(s):
        if s.startswith("{{", j):
            d += 1; j += 2; continue
        if s.startswith("}}", j):
            d -= 1; j += 2
            if d == 0:
                break
            continue
        j += 1
    body = s[i + 2:j - 2]
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    body = re.sub(r"<ref[^>/]*/>", "", body)
    body = re.sub(r"<ref[^>]*>.*?</ref>", "", body, flags=re.S)
    parts, d, cur = [], 0, ""
    k = 0
    while k < len(body):
        two = body[k:k + 2]
        if two in ("{{", "[["):
            d += 1; cur += two; k += 2; continue
        if two in ("}}", "]]"):
            d -= 1; cur += two; k += 2; continue
        if body[k] == "|" and d == 0:
            parts.append(cur); cur = ""; k += 1; continue
        cur += body[k]; k += 1
    parts.append(cur)
    out = {}
    for p in parts[1:]:
        if "=" in p:
            a, b = p.split("=", 1)
            out[a.strip().lower()] = b.strip()
    return out


def text(v):
    """Wikitext to plain text: links to their labels, list templates to '; '-joined items."""
    v = re.sub(r"\{\{(?:ubl|unbulleted list|plainlist|plain list|hlist|flatlist|nowrap|small|nobr|br separated entries|tree list)\s*\|", "{{L|", v, flags=re.I)
    for _ in range(4):
        v = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", v)
        v = re.sub(r"\{\{L\|([^{}]*)\}\}", lambda m: "; ".join(x.strip() for x in m.group(1).split("|") if x.strip() and "=" not in x), v)
        v = re.sub(r"\{\{(?:efn|refn|sfn|nbsp|snd|·|dot|r)[^{}]*\}\}", "", v, flags=re.I)
        v = re.sub(r"\{\{ushr\|([A-Z]{2})\|([^|}]*)(?:\|[^}]*)?\}\}", r"\1-\2", v)
        v = re.sub(r"\{\{[^{}|]*\|([^{}|]*)[^{}]*\}\}", r"\1", v)
    v = re.sub(r"'{2,}", "", v)
    v = re.sub(r"<br\s*/?>", "; ", v)
    v = re.sub(r"<[^>]+>", "", v)
    v = re.sub(r"^\s*\*\s*", "", v, flags=re.M)
    v = v.replace("&nbsp;", " ").replace("&ndash;", "–")
    v = re.sub(r"\s*\n\s*", "; ", v.strip())
    return re.sub(r"\s+", " ", v).strip(" ;,")


def date(v):
    """A start or end date as 'YYYY-MM-DD', 'YYYY-MM' or 'YYYY'; None if absent or ongoing."""
    if not v:
        return None
    m = re.search(r"\{\{(?:start date|end date|birth date|death date|birth date and age|death date and age|dts)[^|}]*\|\s*(\d{3,4})\s*(?:\|\s*(\d{1,2})\s*)?(?:\|\s*(\d{1,2}))?", v, re.I)
    if m:
        y, mo, d = m.groups()
        return y + ("-%02d" % int(mo) if mo else "") + ("-%02d" % int(d) if mo and d else "")
    t = text(v)
    m = re.search(r"([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})", t)
    if m and m.group(1).lower() in MONTHS:
        return "%s-%02d-%02d" % (m.group(3), MONTHS[m.group(1).lower()], int(m.group(2)))
    m = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", t)
    if m and m.group(2).lower() in MONTHS:
        return "%s-%02d-%02d" % (m.group(3), MONTHS[m.group(2).lower()], int(m.group(1)))
    m = re.search(r"([A-Za-z]+)\s+(\d{4})", t)
    if m and m.group(1).lower() in MONTHS:
        return "%s-%02d" % (m.group(2), MONTHS[m.group(1).lower()])
    m = re.search(r"\b(1[6-9]\d\d|20\d\d)\b", t)
    return m.group(1) if m else None


def category(title):
    t = title.lower()
    us = re.search(r"united states|u\.s\.|federal|confedera", t)
    if re.search(r"^president of the united states", t): return "President"
    if re.search(r"vice president of the united states", t): return "Vice President"
    if re.search(r"continental congress|congress of the confederation|confederation congress", t): return "Continental Congress"
    if re.search(r"governors association|national committee|republican conference of|national convention|republican party$|democratic party$", t): return "Party office"
    if re.search(r"senate|senator", t) and (us or re.search(r"^chair of the senate|^senate (majority|minority)", t)): return "U.S. Senate"
    if t == "delegate to the":
        return "U.S. House"   # W. H. Harrison, delegate from the Northwest Territory (the link label is lost)
    if re.search(r"house|representative|delegate to the", t) and (us or re.search(r"^(chair|chairman) of the house|^house (majority|minority)|^leader of the house|^chair of the house", t)) and "white house" not in t: return "U.S. House"
    if re.search(r"lieutenant governor|attorney general of (?!the united states)|comptroller of new york|secretary of state of|treasurer of", t) and not re.search(r"united states", t): return "State office"
    if re.search(r"secretary of|attorney general|postmaster general|white house chief of staff|director of the bureau of the budget|solicitor general", t): return "Cabinet & federal"
    if re.search(r"ambassador|minister to|minister plenipotentiary|envoy|liaison office", t): return "Diplomat"
    if re.search(r"territor|military governor|governor-general|provisional governor", t): return "Territorial governor"
    if re.search(r"governor", t): return "Governor"
    if re.search(r"house of delegates|senate|assembly|house of representatives|house of commons|general court|legislature|house of burgesses|\bhouse\b", t): return "State legislature"
    if re.search(r"judge|justice|court", t): return "Judge"
    if re.search(r"army|navy|militia|allied|commander|general of|marine", t): return "Military"
    if re.search(r"mayor|county|sheriff|city council|alderman|police commissioner|district attorney|state's attorney|surrogate|executive of|collector of the port", t): return "Local office"
    if re.search(r"director|comptroller of the currency|board|food administration|united states attorney", t): return "Cabinet & federal"
    if re.search(r"university|college", t): return "University president"
    return "Other"


def offices(ib):
    """[[category, title, start, end], ...] from office/jr/sr/state/district/state_house keys."""
    keys = sorted({re.sub(r"^.*?(\d*)$", r"\1", k) for k in ib if re.match(r"(term_start|term_end)\d*$", k)}, key=lambda x: int(x or 0))
    out = []
    for n in keys:
        g = lambda k: ib.get(k + n, "")
        t = text(g("office") or g("title") or (g("order") if not re.fullmatch(r"\s*\d+(st|nd|rd|th)\s*", g("order")) else ""))
        if not t and (g("minister_from") or g("country")) and not g("state"):
            t = "Minister to " + text(g("country") or g("minister_from"))
        own = [k for k in ib if re.fullmatch(r"[a-z_/ ]+" + n, k) and not re.match(r"(term_start|term_end|predecessor|successor|alongside|preceded|succeeded|president|primeminister|monarch|governor|appointer|nominator|leader|deputy|lieutenant|vicepresident|vice_president)", k)] if n else []
        if not t and not own and out:
            t = out[-1][1]
        if not t:
            if g("jr/sr") or g("senator"):
                t = "U.S. Senator from " + text(g("state") or g("jr/sr"))
            elif g("state") and g("district"):
                t = "U.S. Representative from " + text(g("state"))
            elif g("state_house") or g("state_senate") or g("state_assembly") or g("state_delegate"):
                which = "state_house" if g("state_house") else "state_senate" if g("state_senate") else "state_assembly" if g("state_assembly") else "state_delegate"
                t = "Member of the " + text(g(which)) + {"state_house": " House", "state_senate": " Senate", "state_assembly": " Assembly", "state_delegate": " House of Delegates"}[which]
            elif g("state"):
                t = "U.S. Representative from " + text(g("state"))
            elif g("order") and g("governor"):
                t = text(g("order"))
            else:
                continue
        if re.fullmatch(r"\d+(st|nd|rd|th)", text(g("order"))) and not re.match(r"\d", t):
            t = text(g("order")) + " " + t
        t = re.sub(r"s*;s*", " ", t)
        s, e = date(g("term_start")), date(g("term_end"))
        if not s:
            continue
        out.append([category(re.sub(r"^\d+(st|nd|rd|th) ", "", t)), t, s, e])
    return out


def military(ib):
    """[branch, start year, end year] blocks from service_years (e.g. '1861–1865', '1942–1946; 1950')."""
    sy = text(ib.get("service_years", "") or ib.get("serviceyears", ""))
    br = text(ib.get("branch", "")).split(";")[0].strip()
    if "{" in br or not br: br = "Military service"
    if not sy:
        return []
    out = []
    sy = re.sub(r"(\d{3}0)s\s*[–-]\s*(\d{3})0s", lambda m: m.group(1) + "–" + m.group(2) + "9", sy)
    for a, b in re.findall(r"(\d{4})\s*(?:[–-]\s*(\d{4}|\d{2}))?", sy):
        b = b or a
        if len(b) == 2: b = a[:2] + b
        out.append(["Military", br or "Military service", a, b])
    return out
