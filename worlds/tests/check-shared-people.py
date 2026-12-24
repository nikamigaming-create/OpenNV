"""Everyone of a finished world against the shared core: the right clothes, face, hair and nobody left out.

Reads the plugin's own bytes. How a face looks in the game is for the simulator and the headset.
"""
import sys
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from wastes.crosscountry import records as R
from wastes.classic import core
from wastes.classic.build import payload
def main(campaign):
    esp,files=payload(campaign);raw=next(p for r,p in files.items() if r.name==esp).read_bytes();worn={};hair={};faults=[]
    for src in R.sources():
        for i,r in src.named(b'ARMO'):worn[i]=R.text(dict(r).get(b'EDID',b'')).lower()
        for i,r in src.named(b'HAIR'):hair[i]=R.text(dict(r)[b'EDID'])
    cast={k[1]:p for k,p in core.cast().items() if k[0]==campaign};named={p['Name']:p for p in cast.values()};allowed={n.lower() for b in core.clothes().values() for n in (b['Outfit'],*b.get('Outfits',()))}|{p['Outfit'].lower() for p in cast.values()};seen=Counter();clothes=Counter();people=0
    for t,i,fl,p,n,path in R.records(raw,tops=(b'NPC_',)):
        if t!=b'NPC_':continue
        row=list(R.fields(R.body(raw,fl,p,n)));d=dict(row);who=R.text(d[b'FULL']);people+=1;on=[worn[R.ui(v[:4])] for k,v in row if k==b'CNTO' and R.ui(v[:4]) in worn]
        if not on:faults.append((who,'has no clothes'));continue
        clothes[on[0]]+=1
        if on[0] not in allowed:faults.append((who,'wears something the core does not know',on[0]))
        if who in named:
            q=named[who];seen[who]+=1
            if on[0]!=q['Outfit'].lower():faults.append((who,'wrong clothes',on[0]))
            if (hair.get(R.ui(d[b'HNAM'])) if b'HNAM' in d else None)!=q['Hair']:faults.append((who,'wrong hair'))
            if bool(R.ui(d[b'ACBS'][:4])&1)!=q['Female']:faults.append((who,'wrong sex'))
            if 'Shape' in q and not np.allclose(np.frombuffer(d[b'FGGS'],'<f4'),q['Shape']['Even'],atol=1e-4):faults.append((who,'not their own face'))
    missing=[n for n in named if not seen[n]];print(campaign,people,'people in',len(clothes),'kinds of clothes;',len(seen),'of',len(named),'named people found; missing:',missing or 'none');print('faults:',faults[:12] or 'none');return not faults and not missing
if __name__=='__main__':raise SystemExit(not main(sys.argv[1] if len(sys.argv)>1 else 'fallout-1'))
