"""Open ground at the edge of a town where a fight can happen: python -m wastes.classic.arena fallout-2 Klamath

Prints x, y and heading for the game, best first. The strip ahead is walkable, under open sky, away from townspeople,
and has a building or two behind it.
"""
import sys,math
import numpy as np
from .build import Land,GATES,join,ground,EXPORT
from .source import Export,TURN,M
from .paths import centre,near

def spots(campaign,*names,length=15,half=4):
    land=Land(campaign);join(land,GATES[campaign]);g=ground(land,{'fallout-1':'FCF1','fallout-2':'FCF2'}[campaign])
    for place in land.said['places']:
        if place['name'] not in names:continue
        stem=place['ways'][0]['map'].split('/')[-1].split('.')[0]
        x=Export(campaign,sorted((EXPORT/campaign/'maps').glob(stem+'-*.json'))[0].stem)
        origin=np.array((*land.world(place['at']),g.level[place['name']]*8.));middle=land.said['middle']
        game=lambda p:TURN@(np.array([p[0],0,p[1]])-middle)*M+origin
        busy=set()
        for o in x.objects:
            if o['tile']>=0 and o['type'] in (0,1,2,3):busy.update(near(o['tile'],6))
        free=np.array([centre(t) for t in sorted(set(x.walkable)&busy)]);people=np.array([centre(o['tile']) for o in x.objects if o['type']==1 and o['tile']>=0] or [(1e5,1e5)])
        things=np.array([centre(o['tile']) for o in x.objects if o['tile']>=0 and o['type'] in (2,3)]);grid={(round(a*2),round(b*2)) for a,b in free};found=[]
        for a,b in free[::23]:
            if np.hypot(*(people-(a,b)).T).min()<9:continue
            for k in range(12):
                t=math.radians(k*30);d=np.array((math.sin(t),math.cos(t)));side=np.array((d[1],-d[0]));ok=True;n=0
                for i in range(-1,length+1):
                    for j in range(-half,half+1,2):
                        p=np.array((a,b))+d*i+side*j;n+=1
                        if not any((round(p[0]*2)+u,round(p[1]*2)+v) in grid for u in(-1,0,1) for v in(-1,0,1)):ok=False;break
                    if not ok:break
                if not ok:continue
                rel=things-(a,b);along=rel@d;across=np.abs(rel@side);behind=int(((along>length)&(along<length+25)&(across<along*.6)).sum())
                q=people-(a,b);close=int(((q@d>-4)&(q@d<length+4)&(np.abs(q@side)<9)).sum())
                p,r=game((a,b)),game((a,b)+d);found.append((min(behind,120)-60*close,round(p[0]),round(p[1]),round(math.degrees(math.atan2(r[0]-p[0],r[1]-p[1])))%360))
        print(place['name'],sorted(found,reverse=True)[:4])

if __name__=='__main__':spots(sys.argv[1],*sys.argv[2:])
