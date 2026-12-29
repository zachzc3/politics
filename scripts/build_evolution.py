"""Run from the site root after rebuilding election data."""
import json
from pathlib import Path

def read(name):
    return json.loads(Path(f'data/{name}.json').read_text())

states = read('results')['states']
senate = read('cong/senate')['hist']
years = {}
for year in range(1900, 2025, 4):
    votes = ({v['n']: [v['R'], v['D'], v['T']-v['R']-v['D']] for v in states.values()}
             if year == 2024 else read(f'h/{year}')['st'])
    regular = {r['s']: max(r['c'], key=lambda c: c[2])[1] for r in senate.get(str(year), [])
               if not r['sp'] and r['c']}
    years[year] = {abbr: [3 if abbr == 'DC' else ev, votes.get(name), regular.get(abbr)]
                   for name, abbr, _, ev, *_ in read(f'studio/{year}')['st'] if abbr and ev}
Path('data/evolution.json').write_text(json.dumps(years, separators=(',', ':')))
