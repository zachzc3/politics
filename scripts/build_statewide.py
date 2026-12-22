"""Fetch and parse all 2,101+ Wikipedia U.S. statewide constitutional officer election
articles (AG, SoS, Treasurer, Lt. Governor, Auditor/Comptroller, Ag/Ins/Labor Comm,
Superintendent of Public Instruction) into data/statewide_races.json.

Caches raw wikitext in scratch so re-parsing takes ~1 second.
"""
import json, os, re, sys, time, urllib.request, urllib.parse
from collections import defaultdict

UA = 'AntigravityResearch/1.0 (https://zachzc3.github.io/politics/)'
TITLES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'statewide_titles.json')
WIKI_CACHE = r'C:\Users\zachc\.gemini\antigravity\brain\4efe812c-962f-4f23-8ec6-d2c2b1b06413\scratch\wiki_sw_pages.json'
OUT_FILE = r'c:\Users\zachc\Documents\Websites\politics\data\statewide_races.json'

OFFICE_NAMES = {
    'AG':  'Attorney General',
    'SOS': 'Secretary of State',
    'TR':  'State Treasurer',
    'LG':  'Lieutenant Governor',
    'AUD': 'State Auditor / Comptroller',
    'AGC': 'Agriculture Commissioner',
    'INS': 'Insurance Commissioner',
    'LAB': 'Labor Commissioner',
    'SUP': 'Superintendent of Public Instruction',
}

def fetch_batch(titles):
    params = {
        'action': 'query',
        'titles': '|'.join(titles),
        'prop': 'revisions',
        'rvprop': 'content',
        'rvslots': 'main',
        'redirects': '1',
        'format': 'json',
    }
    data = urllib.parse.urlencode(params).encode('utf-8')
    for attempt in range(4):
        try:
            req = urllib.request.Request('https://en.wikipedia.org/w/api.php', data=data, headers={'User-Agent': UA})
            resp = json.loads(urllib.request.urlopen(req, timeout=30).read().decode('utf-8'))
            # Map redirected titles back
            redir = {}
            for r in resp.get('query', {}).get('redirects', []):
                redir[r['to']] = r['from']
            out = {}
            for pg in resp.get('query', {}).get('pages', {}).values():
                if 'revisions' not in pg: continue
                t = pg['title']
                txt = pg['revisions'][0]['slots']['main']['*']
                out[t] = txt
                if t in redir:
                    out[redir[t]] = txt
            return out
        except Exception as e:
            if attempt == 3:
                print("Batch failed:", e)
                return {}
            time.sleep(2.0 * (attempt + 1))

def load_or_fetch_pages(all_titles):
    cache = json.load(open(WIKI_CACHE, encoding='utf-8')) if os.path.exists(WIKI_CACHE) else {}
    missing = [t for t in all_titles if t not in cache]
    if missing:
        print(f"Fetching {len(missing)} Wikipedia pages in batches of 50...")
        for i in range(0, len(missing), 50):
            batch = missing[i:i+50]
            got = fetch_batch(batch)
            cache.update(got)
            if (i // 50) % 10 == 0 or i + 50 >= len(missing):
                print(f"  fetched {min(i+50, len(missing))}/{len(missing)} (total cached: {len(cache)})")
            time.sleep(0.25)
        json.dump(cache, open(WIKI_CACHE, 'w', encoding='utf-8'))
    return cache

def clean_wiki(s):
    if not s: return ''
    s = re.sub(r'<ref[^>]*/\s*>', '', s)
    s = re.sub(r'<ref\b[^>]*>.*?</ref>', '', s, flags=re.S)
    s = re.sub(r'<!--.*?-->', '', s, flags=re.S)
    s = re.sub(r'<br\s*/?>', ' ', s, flags=re.I)
    s = re.sub(r'<[^>]+>', '', s)
    # Remove templates like {{small|...}} or {{nowrap|...}} keeping inner text
    s = re.sub(r'\{\{(?:nowrap|small|sortname|sort)\|([^}]+)\}\}', lambda m: m.group(1).split('|')[-1], s, flags=re.I)
    s = re.sub(r'\{\{[^}]*\}\}', '', s)
    # Extract link text [[Target|Label]] -> Label, [[Label]] -> Label
    s = re.sub(r'\[\[[^|\]]+\|([^\]]+)\]\]', r'\1', s)
    s = re.sub(r'\[\[([^\]]+)\]\]', r'\1', s)
    s = re.sub(r"'''|''", '', s)
    # Remove parenthetical notes like (incumbent), (write-in), (D), etc.
    s = re.sub(r'\s*\((?:inc\w*\.?|Incumbent|write-in|Write-in|appointed|acting|fusion|D|R|I|L|G)[^)]*\)', '', s)
    s = re.sub(r'\s+', ' ', s).strip(' *†‡#,;')
    return s

def norm_party(p):
    pl = clean_wiki(p).lower()
    if not pl: return 'O'
    if 'democratic-republican' in pl or 'democratic–republican' in pl: return 'DR'
    if 'national republican' in pl: return 'NR'
    if 'democrat' in pl or pl in ('d', 'dem', 'dfl', 'democratic-farmer-labor'): return 'D'
    if 'republican' in pl or pl in ('r', 'rep', 'gop'): return 'R'
    if 'libertarian' in pl or pl == 'l': return 'L'
    if 'green' in pl or pl == 'g': return 'G'
    if 'whig' in pl: return 'W'
    if 'independent' in pl or 'nonpartisan' in pl or 'no party' in pl or 'unaffiliated' in pl or pl == 'i': return 'I'
    if 'conservative' in pl: return 'R'
    if 'working families' in pl: return 'D'
    return 'O'

def parse_int(s):
    if not s: return None
    s = re.sub(r'<ref[^>]*/\s*>', '', s)
    s = re.sub(r'<ref\b[^>]*>.*?</ref>', '', s, flags=re.S)
    s = re.sub(r'\{\{[^}]*\}\}', '', s)
    m = re.search(r'(\d[\d,]*)', s)
    if not m: return None
    try:
        return int(m.group(1).replace(',', ''))
    except ValueError:
        return None

def is_primary_or_bad(label):
    l = (label or '').lower()
    bad = ['primary', 'caucus', 'convention', 'nomination', 'straw', 'poll', 'county', 'by county', 'by congressional', 'precinct', 'district']
    # "Democratic runoff results" is a party runoff, not the election
    return any(b in l for b in bad) or bool(re.search(r'(democratic|republican).*runoff', l))

# Races where the Wikipedia page itself is wrong or has no usable general-election box. Left out rather than guessed.
DROP_RACES = {
    (1970, 'FL', 'AG'),   # page credits the winner, Robert Shevin, with 943 votes
    (1976, 'AR', 'AG'),   # redirects to Bill Clinton's electoral history; only box that fits is another year's governor race
    (2003, 'MS', 'AG'),   # only party runoffs and district commissioners on the page
    (2018, 'PA', 'LG'),   # joint ticket, already counted as the governor's race
}
# Printed total does not match the candidates listed (digit typo); use the sum of the candidates.
SUM_TOTAL = {(1986, 'NY', 'AUD'), (1990, 'NY', 'AG'), (1998, 'FL', 'AGC'), (1998, 'GA', 'SOS')}
# Same candidate spelled two ways within one box
SAME_IN_BOX = {(1990, 'NY', 'AG'): {'bernard c. smith': 'Bernard Smith'}}

def extract_templates_in_span(text):
    """Extract top-level {{...}} template blocks cleanly handling nested braces."""
    out = []
    i = 0
    n = len(text)
    while i < n - 1:
        pos = text.find('{{', i)
        if pos < 0: break
        depth = 0
        j = pos
        while j < n - 1:
            if text[j:j+2] == '{{':
                depth += 1; j += 2
            elif text[j:j+2] == '}}':
                depth -= 1; j += 2
                if depth == 0:
                    out.append((pos, j, text[pos+2:j-2]))
                    break
            else:
                j += 1
        else:
            break
        i = j
    return out

def parse_kv(tpl_body):
    """Parse |key=val pairs from a template body (ignoring pipes inside [[...]] or {{...}})."""
    parts = []
    buf = []
    d_b = 0; d_k = 0
    i = 0; n = len(tpl_body)
    while i < n:
        ch = tpl_body[i:i+2]
        if ch == '{{': d_b += 1; buf.append(ch); i += 2
        elif ch == '}}': d_b = max(0, d_b - 1); buf.append(ch); i += 2
        elif ch == '[[': d_k += 1; buf.append(ch); i += 2
        elif ch == ']]': d_k = max(0, d_k - 1); buf.append(ch); i += 2
        elif tpl_body[i] == '|' and d_b == 0 and d_k == 0:
            parts.append(''.join(buf)); buf = []; i += 1
        else:
            buf.append(tpl_body[i]); i += 1
    parts.append(''.join(buf))
    name = parts[0].strip().lower()
    kv = {}
    for p in parts[1:]:
        if '=' in p:
            k, v = p.split('=', 1)
            kv[k.strip().lower()] = v.strip()
    return name, kv

def parse_election_boxes(txt):
    """Extract all {{Election box ...}} blocks with their preceding section heading."""
    # Precompute heading positions
    headings = [(m.start(), m.group(1).strip()) for m in re.finditer(r'^=+\s*([^=\n]+?)\s*=+', txt, re.M)]
    def heading_before(pos):
        h = ''
        for hp, ht in headings:
            if hp < pos: h = ht
            else: break
        return h

    # Nearest earlier top-level section, e.g. "Attorney General" on a whole-state page
    sections = [(m.start(), m.group(1).strip()) for m in re.finditer(r'^==\s*([^=\n]+?)\s*==\s*$', txt, re.M)]
    def section_before(pos):
        return next((t for p, t in reversed(sections) if p < pos), '')

    # Find Election box begin .. end spans
    boxes = []
    for m in re.finditer(r'\{\{\s*Election box begin[^}]*\}\}', txt, re.I):
        start = m.start()
        end_m = re.search(r'\{\{\s*Election box end\s*\}\}', txt[start:], re.I)
        if not end_m: continue
        end = start + end_m.end()
        span = txt[start:end]
        hdg = heading_before(start)
        tpls = extract_templates_in_span(span)
        title = ''
        cands = []
        tot_votes = None
        for _, _, body in tpls:
            tname, kv = parse_kv(body)
            if tname.startswith('election box begin'):
                title = clean_wiki(kv.get('title', ''))
            elif 'candidate' in tname:
                cname = clean_wiki(kv.get('candidate', ''))
                if not cname or cname.lower() in ('write-in', 'write-ins', 'scattering', 'others', 'all others', 'other', 'blank', 'total', 'total votes', 'none of these candidates', 'overvotes', 'undervotes'):
                    continue
                v = parse_int(kv.get('votes', ''))
                if v is None: continue
                pty = norm_party(kv.get('party', ''))
                won = 'winning' in tname
                is_tot = clean_wiki(kv.get('party', '')).lower().startswith('total')
                cands.append({'n': cname, 'p': pty, 'v': v, 'w': won, 'tot': is_tot})
            elif 'total' in tname and 'turnout' not in tname:
                tv = parse_int(kv.get('votes', ''))
                if tv: tot_votes = tv
        # Fusion voting (NY, CT): a candidate's party lines are followed by his own "Total" row. Counting both doubled him.
        lines = {c['n'].lower() for c in cands if not c['tot']}
        cands = [c for c in cands if not (c['tot'] and c['n'].lower() in lines)]
        if cands:
            # Merge duplicate candidate names inside same box (e.g. fusion voting in NY!)
            merged = {}
            for c in cands:
                key = c['n'].lower()
                if key in merged:
                    merged[key]['v'] += c['v']
                    merged[key]['w'] = merged[key]['w'] or c['w']
                    if merged[key]['p'] == 'O' and c['p'] != 'O':
                        merged[key]['p'] = c['p']
                else:
                    merged[key] = dict(c)
            clist = sorted(merged.values(), key=lambda x: -x['v'])
            calc_tot = sum(c['v'] for c in clist)
            if not tot_votes or tot_votes < calc_tot:
                tot_votes = calc_tot
            boxes.append({
                'hdg': hdg, 'sec': section_before(start), 'title': title, 'cands': clist, 'tot': tot_votes, 'pos': start
            })
    return boxes

def parse_infobox_fallback(txt):
    """Fallback: extract popular_vote1/nominee1/party1 from {{Infobox election}}."""
    m = re.search(r'\{\{\s*Infobox election\b', txt, re.I)
    if not m: return None
    tpls = extract_templates_in_span(txt[m.start():m.start()+15000])
    if not tpls: return None
    _, kv = parse_kv(tpls[0][2])
    cands = []
    for i in range(1, 7):
        nm = clean_wiki(kv.get(f'nominee{i}') or kv.get(f'candidate{i}') or '')
        v = parse_int(kv.get(f'popular_vote{i}', ''))
        if nm and v and v > 0:
            pty = norm_party(kv.get(f'party{i}', ''))
            cands.append({'n': nm, 'p': pty, 'v': v, 'w': i == 1})
    if not cands: return None
    cands.sort(key=lambda x: -x['v'])
    tot = sum(c['v'] for c in cands)
    return {'hdg': 'Infobox', 'title': 'General election', 'cands': cands, 'tot': tot, 'pos': 0}

def pick_general_box(boxes, txt):
    """Choose the best General Election (or Runoff, if both exist) box from a page."""
    # Filter out primaries, caucuses, conventions, county breakdowns
    good = [b for b in boxes if not is_primary_or_bad(b['hdg']) and not is_primary_or_bad(b['title'])]
    if not good:
        # Try infobox fallback
        ib = parse_infobox_fallback(txt)
        return ib

    # Prefer runoff if present (final round), else general election, else the box with highest total votes
    runoffs = [b for b in good if 'runoff' in (b['hdg'] + ' ' + b['title']).lower()]
    if runoffs:
        return max(runoffs, key=lambda b: b['tot'])
    generals = [b for b in good if 'general' in (b['hdg'] + ' ' + b['title']).lower()]
    if generals:
        return max(generals, key=lambda b: b['tot'])
    # Otherwise pick the last/largest non-primary box (general election usually appears after primaries and has the largest turnout)
    return max(good, key=lambda b: b['tot'])

def detect_office_from_text(s):
    sl = (s or '').lower()
    if 'attorney general' in sl: return 'AG'
    if 'secretary of state' in sl or 'secretary of the commonwealth' in sl: return 'SOS'
    if 'lieutenant governor' in sl or 'lieutenant gubernatorial' in sl: return 'LG'
    if 'treasurer' in sl: return 'TR'
    if 'comptroller' in sl or 'auditor' in sl or 'controller' in sl: return 'AUD'
    if 'agriculture' in sl: return 'AGC'
    if 'insurance' in sl: return 'INS'
    if 'labor' in sl: return 'LAB'
    if 'superintendent' in sl: return 'SUP'
    if 'governor' in sl or 'gubernatorial' in sl or 'senate' in sl or 'house' in sl or 'president' in sl: return 'SKIP'
    return None

def main():
    # build_statewide.py [pages.json]: the cache of page text; pages it lacks are fetched from Wikipedia
    global WIKI_CACHE
    if len(sys.argv) > 1:
        WIKI_CACHE = sys.argv[1]
    all_titles = json.load(open(TITLES_FILE, encoding='utf-8'))
    pages = load_or_fetch_pages(list(all_titles.keys()))

    races = []
    seen = set()       # (year, state, office, sp)
    seen_cand = set()  # (year, state, top_cand_lower, top_votes) prevents omnibus double-counting!
    by_off = defaultdict(int)
    skipped_no_box = 0

    # Load gov.json so we never double-count a joint-ticket or redirected gubernatorial page as a separate LG race
    gov_path = r'c:\Users\zachc\Documents\Websites\politics\data\cong\gov.json'
    gov_hist = json.load(open(gov_path, encoding='utf-8'))['hist'] if os.path.exists(gov_path) else {}
    gov_lookup = set()
    for gy, grs in gov_hist.items():
        for gr in grs:
            for gc in gr.get('c', []):
                parts = gc[0].lower().split()
                if parts:
                    gov_lookup.add((int(gy), gr['s'], parts[-1], parts[0][:3]))

    def emit_race(yr, st, code, is_spec, chosen):
        nonlocal skipped_no_box
        if not chosen or not chosen['cands'] or chosen['tot'] < 500:
            skipped_no_box += 1
            return
        if code != 'G':
            top_parts = chosen['cands'][0]['n'].lower().split()
            if top_parts and (yr, st, top_parts[-1], top_parts[0][:3]) in gov_lookup:
                skipped_no_box += 1
                return
        cands = [c for c in chosen['cands'] if len(c['n']) >= 3 and not c['n'].isdigit()]
        if not cands:
            return
        if (yr, st, code) in DROP_RACES:
            skipped_no_box += 1
            return
        dup = SAME_IN_BOX.get((yr, st, code), {})
        have = {c['n'].lower() for c in cands}
        cands = [c for c in cands if dup.get(c['n'].lower(), '').lower() not in have]
        cands.sort(key=lambda x: -x['v'])
        ck = (yr, st, cands[0]['n'].lower(), cands[0]['v'])
        if ck in seen_cand:
            return
        key = (yr, st, code, 1 if is_spec else 0)
        if key in seen:
            return
        seen.add(key)
        seen_cand.add(ck)
        tot = sum(c['v'] for c in cands) if (yr, st, code) in SUM_TOTAL else max(chosen['tot'], sum(c['v'] for c in cands))
        races.append({
            'y': yr, 'st': st, 'o': code, 'sp': 1 if is_spec else 0, 't': tot,
            'c': [[c['n'], c['p'], c['v']] for c in cands[:6]]
        })
        by_off[code] += 1

    # Process single-office pages FIRST so they take priority over omnibus "YYYY State elections" pages
    items = sorted(all_titles.items(), key=lambda x: (0 if detect_office_from_text(x[0]) else 1, x[1][1], x[1][2], x[1][0]))

    offices_on_page = defaultdict(set)
    for t in all_titles:
        if pages.get(t):
            offices_on_page[pages[t]].add(detect_office_from_text(t))

    for title, (code, yr, st) in items:
        tl = title.lower()
        if 'primary' in tl or ('gubernatorial' in tl and 'lieutenant' not in tl):
            continue
        txt = pages.get(title)
        if not txt:
            continue
        is_spec = 'special' in tl
        title_off = detect_office_from_text(title)
        boxes = parse_election_boxes(txt)

        if title_off and title_off != 'SKIP':
            # Dedicated single-office article
            # Many titles redirect to a whole-state page, so prefer boxes that name this office over other contests there
            named = []
            for field in ('title', 'hdg', 'sec'):
                # A results box under a "Polling" heading is just a page with no Results heading
                named = [dict(b, hdg='') if 'poll' in b['hdg'].lower() else b
                         for b in boxes if detect_office_from_text(b[field]) == title_off]
                if pick_general_box(named, ''):
                    break
                named = []
            if named:
                boxes = named
            elif len(offices_on_page[txt]) > 1:
                # A whole-state page with no results for this office: leave the race out rather than borrow another office's
                skipped_no_box += 1
                continue
            if (yr, st, title_off) == (2022, 'WY', 'SUP'):
                boxes = [b for b in boxes if b['tot'] == 189960]   # the other box adds the August primary to November
            chosen = pick_general_box(boxes, txt)
            emit_race(yr, st, title_off, is_spec, chosen)
        else:
            # Omnibus article like "1998 Illinois elections": match each non-primary box to its own office heading!
            good = [b for b in boxes if not is_primary_or_bad(b['hdg']) and not is_primary_or_bad(b['title'])]
            by_box_off = defaultdict(list)
            for b in good:
                bo = detect_office_from_text(b['hdg'] + ' ' + b['title'])
                if bo and bo != 'SKIP':
                    by_box_off[bo].append(b)
            for bo, blist in by_box_off.items():
                chosen = pick_general_box(blist, '')
                emit_race(yr, st, bo, is_spec, chosen)

    races.sort(key=lambda r: (r['y'], r['st'], r['o']))
    out = {
        'offices': OFFICE_NAMES,
        'count': len(races),
        'races': races
    }
    json.dump(out, open(OUT_FILE, 'w', encoding='utf-8'), separators=(',', ':'))
    print(f"Wrote {OUT_FILE} ({os.path.getsize(OUT_FILE):,} bytes)")
    print(f"Total parsed statewide races: {len(races)} (skipped without valid box: {skipped_no_box})")
    print("By office:", dict(by_off))
    print("Year range:", min(r['y'] for r in races), "-", max(r['y'] for r in races))
    # Spot check famous politicians!
    for nm in ['Kamala Harris', 'Greg Abbott', 'Josh Shapiro', 'Jerry Brown', 'Andrew Cuomo', 'Gavin Newsom', 'Alex Padilla', 'Roy Cooper', 'Josh Stein', 'Andy Beshear', 'Mike DeWine', 'Bill Clinton']:
        hits = [(r['y'], r['st'], r['o'], c[2]) for r in races for c in r['c'] if nm.split()[-1].lower() in c[0].lower() and nm.split()[0][:3].lower() in c[0].lower()]
        print(f"  {nm:16s}: {hits[:8]}")

if __name__ == '__main__':
    main()
