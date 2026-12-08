"""Electoral votes by state, 1868-2020, from Wikipedia's national election pages (CC BY-SA 4.0).

Usage: python -I scripts/parse_natev.py <site>/data/h/index.json <dir of nat_<year>.html> <out natev.json>
The pages are https://en.wikipedia.org/w/index.php?title=<year>_United_States_presidential_election&action=render
Each candidate's electoral-vote column is filed under R, D or O by the nominee names in index.json.
"""
import pandas as pd, io, warnings, re, json, sys
warnings.filterwarnings('ignore')
ix=json.load(open(sys.argv[1])); by={e['y']:e for e in ix['years']}
STATES=set("Alabama Alaska Arizona Arkansas California Colorado Connecticut Delaware Florida Georgia Hawaii Idaho Illinois Indiana Iowa Kansas Kentucky Louisiana Maine Maryland Massachusetts Michigan Minnesota Mississippi Missouri Montana Nebraska Nevada Ohio Oklahoma Oregon Pennsylvania Tennessee Texas Utah Vermont Virginia Washington Wisconsin Wyoming".split())|{"New Hampshire","New Jersey","New Mexico","New York","North Carolina","North Dakota","Rhode Island","South Carolina","South Dakota","West Virginia","District of Columbia"}
def num(x):
    m=re.match(r"\s*(\d+)",str(x)); return int(m.group(1)) if m else 0
def last(n): return [w for w in n.replace(',', ' ').split() if w not in ('Jr.','II','III','Sr.')][-1]
out={}
import os
HTML = sys.argv[2]
for y in range(1868,2021,4):
    e=by[y]; Rn=last(e['R']); Dn=last(e['D'])
    h=open(os.path.join(HTML, f'nat_{y}.html'),encoding='utf-8').read()
    h=re.sub(r'(rowspan|colspan)="[^"0-9]*"', '', h)
    best=None
    for t in pd.read_html(io.StringIO(h)):
        if t.shape[0]>=30 and isinstance(t.columns,pd.MultiIndex):
            subs=[' '.join(str(x) for x in c[1:]) for c in t.columns]
            if sum('lectoral' in s or s.strip().startswith('EV') for s in subs)>=2: best=t; break
    if best is None: print(y,'NO TABLE'); continue
    t=best; st={}
    for _,row in t.iterrows():
        n=re.sub(r"\[.*?\]|†|\*|‡","",str(row.iloc[0])).strip()
        n={"D.C.":"District of Columbia","Washington, D.C.":"District of Columbia","Washington D.C.":"District of Columbia","Dist. of Col.":"District of Columbia"}.get(n,n)
        if n not in STATES or n in st: continue
        ev={"R":0,"D":0,"O":0}
        for j,c in enumerate(t.columns):
            sub=' '.join(str(x) for x in c[1:])
            if j<2 or not ('lectoral' in sub or sub.strip().startswith('EV')): continue
            g=str(c[0])
            if g.startswith('Unnamed') or 'Margin' in g or 'Total' in g: continue
            k='R' if Rn in g else 'D' if Dn in g else 'O'
            ev[k]+=num(row.iloc[j])
        if sum(ev.values()): st[n]=ev
    tot={k:sum(v[k] for v in st.values()) for k in 'RDO'}
    real=dict(zip('RDO',e['ev']))
    print(y,len(st),tot,'real',real, '' if tot==real else '  <-- differs')
    out[y]=st
json.dump(out,open(sys.argv[3],'w'))
