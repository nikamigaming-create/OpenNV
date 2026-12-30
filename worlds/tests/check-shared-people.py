"""Everyone of a finished world against the shared core: the right clothes, face, hair and nobody left out.

Reads the plugin's own bytes. How a face looks in the game is for the simulator and the headset.
"""
import json
import re
import sys
from functools import lru_cache
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import numpy as np
from worlds.crosscountry import records as R
from worlds.classic import bulk,core,desk,standins
from worlds.classic.build import payload
from worlds.classic.target import EXPORT,sources
def fallen(campaign,name):
    """Whether the old map marks this one as a body. ``name`` is what the plugin calls them: the map and the number there."""
    from worlds.classic.people import FALLEN
    stem,serial=re.fullmatch(r'[^_]+_(.+)_(\d+)',name).groups()
    return any(o['serial']==int(serial) and o['values'][4]&FALLEN for path in (EXPORT/campaign/'maps').glob(stem.replace('_','?')+'-*.json') for o in objects(path))
@lru_cache(None)
def objects(path):return json.loads(path.read_text(encoding='utf8'))['objects']

def main(campaign):
    esp,files=payload(campaign);raw=next(p for r,p in files.items() if r.name==esp).read_bytes();worn={};hair={};faults=[]
    for src in sources():
        for i,r in src.named(b'ARMO'):worn[i]=R.text(dict(r).get(b'EDID',b'')).lower()
        for i,r in src.named(b'HAIR'):hair[i]=R.text(dict(r)[b'EDID'])
    own={}
    for t,i,fl,p,n,path in R.records(raw,tops=(b'RACE',b'ARMO')):
        if t in (b'RACE',b'ARMO'):
            e=R.text(dict(R.fields(R.body(raw,fl,p,n)))[b'EDID']);own[i]=e
            if t==b'ARMO':worn[i]=e.split('_')[-1].lower()
    cast={k[1]:p for k,p in core.cast().items() if k[0]==campaign};named={p['Name']:p for p in cast.values()};allowed={n.lower() for b in core.clothes().values() for n in (b['Outfit'],*b.get('Outfits',()))}|{standins.clothes(p['Outfit']).lower() for p in cast.values()};seen=Counter();clothes=Counter();people=0
    for t,i,fl,p,n,path in R.records(raw,tops=(b'NPC_',)):
        if t!=b'NPC_':continue
        row=list(R.fields(R.body(raw,fl,p,n)));d=dict(row);who=R.text(d[b'FULL']);people+=1;on=[worn[R.ui(v[:4])] for k,v in row if k==b'CNTO' and R.ui(v[:4]) in worn]
        health=int.from_bytes(d[b'DATA'][:4],'little',signed=True)
        if health<40 and not (health==0 and fallen(campaign,R.text(d[b'EDID']))):faults.append((who,'next to dead'))
        if not on:faults.append((who,'has no clothes'));continue
        clothes[on[0]]+=1
        if on[0] not in allowed:faults.append((who,'wears something the core does not know',on[0]))
        if who in named:
            q=named[who];seen[who]+=1
            if on[0]!=standins.clothes(q['Outfit']).lower():faults.append((who,'wrong clothes',on[0]))
            if (hair.get(R.ui(d[b'HNAM'])) if b'HNAM' in d else None)!=q['Hair']:faults.append((who,'wrong hair'))
            if bool(R.ui(d[b'ACBS'][:4])&1)!=q['Female']:faults.append((who,'wrong sex'))
            if q['Script'] in bulk.HEAVY and not (own.get(R.ui(d[b'RNAM'][:4]),'').split('_')[1:2]==[q['Script']]==own.get(R.ui(next(v for k,v in row if k==b'CNTO')[:4]),'').split('_')[1:2]):faults.append((who,'not their own size'))
            if q['Script'] in desk.DESKS and next(R.ui(v[:4]) for k,v in row if k==b'PKID')!=desk.ids(i&0xff000000)[1]:faults.append((who,'does not sit at their desk'))
            if 'Shape' in q and not np.allclose(np.frombuffer(d[b'FGGS'],'<f4'),q['Shape']['Even'],atol=1e-4):faults.append((who,'not their own face'))
    missing=[n for n in named if not seen[n]];print(campaign,people,'people in',len(clothes),'kinds of clothes;',len(seen),'of',len(named),'named people found; missing:',missing or 'none');print('faults:',faults[:12] or 'none');return not faults and not missing
if __name__=='__main__':raise SystemExit(not main(sys.argv[1] if len(sys.argv)>1 else 'fallout-1'))
