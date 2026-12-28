"""Good places to stand in a town: clear ground ahead, plenty to look at. python -m wastes.classic.views fallout-1"""
import json,math,sys
import numpy as np
from .source import Land,Export,EXPORT,M,TURN
from .target import notes
def views(campaign,town=None):
    land=Land(campaign);built=json.loads((notes(campaign)/'built.json').read_text()) if (notes(campaign)/'built.json').is_file() else {'spots':{}};middle=np.array(land.said['middle']);out={}
    for i,place in enumerate(land.said['places']):
        if place['under'] or not place['ways'] or town and place['name']!=town:continue
        stem=place['ways'][0]['map'].split('/')[-1].split('.')[0];files=sorted((EXPORT/campaign/'maps').glob(stem+'-*.json'))
        if not files:continue
        x=Export(campaign,files[0].stem);place_at=np.array([*land.world(place['at']),0.]);at=lambda p:(TURN@(np.array(p,'f8')-middle)*M+place_at)[:2]
        solid=np.array([at(o['at']) for o in x.objects if o['type'] in (2,3) and not o['flags']&0x10 and (o['type']==3 or not o['flags']&1)]);walls=np.array([at(o['at']) for o in x.objects if o['type']==3 or o['type']==2]);roof=np.array([at(t['at'][9:12]) for t in x.things if 'oof' in str(t.get('name'))] or [[1e9,1e9]])
        people=np.array([at(o['at']) for o in x.objects if o['type']==1] or [[1e9,1e9]]);best=[]
        for row in solid[::3]:
            for a in np.arange(0,360,20):
                for r in (300,700,1200):
                    p=row+r*np.array([math.cos(a),math.sin(a)]);d=np.hypot(*(solid-p).T)
                    if d.min()<190 or np.hypot(*(roof-p).T).min()<330:continue
                    for h in range(0,360,30):
                        f=np.array([math.sin(math.radians(h)),math.cos(math.radians(h))]);s=np.array([f[1],-f[0]]);u,v=(solid-p)@f,(solid-p)@s
                        if ((u>0)&(u<900)&(np.abs(v)<130)).any():continue
                        u,v=(walls-p)@f,(walls-p)@s;cone=(u>450)&(u<3300)&(np.abs(v)<u*.75);pu,pv=(people-p)@f,(people-p)@s
                        best.append((cone.sum()+160*min(6,((pu>250)&(pu<2000)&(np.abs(pv)<pu*.7)).sum()),*p.round().tolist(),h))
        best.sort(reverse=True);picked=[]
        for b in best:
            if all(math.hypot(b[1]-q[1],b[2]-q[2])>900 or abs((b[3]-q[3]+180)%360-180)>80 for q in picked):picked.append(b)
            if len(picked)==3:break
        out[place['name']]=picked
    return out
if __name__=='__main__':
    for k,v in views(sys.argv[1],sys.argv[2] if len(sys.argv)>2 else None).items():print(k,[tuple(int(a) for a in b) for b in v])
