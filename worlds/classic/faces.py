"""Places from which people can really be seen, nothing in between: python -m worlds.classic.faces fallout-1 "Shady Sands" """
import math,sys
import numpy as np
from collections import Counter
from .source import Land,Export,EXPORT,M,TURN,page
from .people import STEP,BEASTS
from . import owned
def faces(campaign,town):
    land=Land(campaign);middle=np.array(land.said['middle']);place=next(p for p in land.said['places'] if p['name']==town);stem=place['ways'][0]['map'].split('/')[-1].split('.')[0]
    x=Export(campaign,sorted((EXPORT/campaign/'maps').glob(page(place['ways'][0])))[0].stem);home=np.array([*land.world(place['at']),0.]);at=lambda p:(TURN@(np.array(p,'f8')-middle)*M+home)[:2]
    walls=np.array([at(o['at']) for o in x.objects if o['type']==3 or o['type']==2 and not o['flags']&0x10 and not o['door']]);run=owned.scripts(campaign,stem);uses=Counter(run.get(o['script']) for o in x.objects);folk=[]
    for o in x.objects:
        if o['type']!=1:continue
        dx,dz=STEP[o['rotation']%6];f=(TURN@np.array([dx,0,dz]))[:2];s=run.get(o['script']);folk.append((at(o['at']),f/np.hypot(*f),(owned.called(campaign,s) if s and uses[s]==1 else '') or '',o['art'].replace('\\','/').split('/')[-1][:6]))
    spots=np.array([f[0] for f in folk])
    def clear(p,q):
        d=q-p;n=np.hypot(*d);u=d/n;w=walls-p;t=w@u;side=np.abs(w@np.array([u[1],-u[0]]));return not ((t>20)&(t<n-60)&(side<62)).any()
    best=[]
    for who,face,name,art in folk:
        for a in range(0,360,20):
            for r in (260,400,560):
                p=who+r*np.array([math.cos(math.radians(a)),math.sin(math.radians(a))])
                if np.hypot(*(walls-p).T).min()<95 or np.hypot(*(spots-p).T).min()<150 or not clear(p,who):continue
                f=(who-p)/r;h=math.degrees(math.atan2(f[0],f[1]))%360;score=0;seen=[]
                for q,g,n,b in folk:
                    d=q-p;far=np.hypot(*d)
                    if not 120<far<1500 or d@f<far*.8 or not clear(p,q):continue
                    score+=(1.6 if n else 1)*(1+max(0,-(g@d)/far))*(450/max(300,far))*(.6 if b in BEASTS else 1);seen.append(n or b)
                best.append((round(score,2),*p.round().astype(int).tolist(),round(h),seen))
    best.sort(key=lambda b:-b[0]);out=[]
    for b in best:
        if all(math.hypot(b[1]-c[1],b[2]-c[2])>500 for c in out):out.append(b)
        if len(out)==4:break
    return out
if __name__=='__main__':
    for t in sys.argv[2:]:
        for b in faces(sys.argv[1],t):print(t,*b)
