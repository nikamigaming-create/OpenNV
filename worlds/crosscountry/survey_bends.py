"""Regression survey of the road skin using locally installed, owned geometry."""
from __future__ import annotations
from functools import lru_cache
import math
import numpy as np
from .atlas import (REGIONS,Surface,road_models,turn_fraction,Part,
                    EAST,WEST,WHOLE,STEP,M,ARC)
from .measure import geometry
from .roadside import tolls
from .switches import CHOICES,wash

@lru_cache(None)
def triangles(model):return geometry(model)

def pieces(p):
    for i,x,y,z,yaw,scale in road_models(p):
        c=math.cos(math.radians(yaw))
        s=math.sin(math.radians(yaw))
        matrix=scale*np.array([[c,-s,0],[s,c,0],[0,0,1]])
        yield triangles(i)@matrix+[x,y,z]

def probe(polys,x,y):
    """Highest upward face intersected by each vertical ray."""
    a=polys[:,0]
    b,c=polys[:,1]-a,polys[:,2]-a
    nx=np.cross(b,c)[:,2]
    mask=nx>1e-5
    a,b,c,nx=a[mask],b[mask],c[mask],nx[mask]
    for k in range(0,len(x),100):
        rx=x[k:k+100,None]-a[:,0]
        ry=y[k:k+100,None]-a[:,1]
        u=(rx*c[:,1]-ry*c[:,0])/nx
        v=(b[:,0]*ry-b[:,1]*rx)/nx
        q=(u>=-1e-5)&(v>=-1e-5)&(u+v<=1.00001)
        height=a[:,2]+u*b[:,2]+v*c[:,2]
        yield from np.max(np.where(q,height,-np.inf),axis=1)

def curve(op,side):
    b=STEP if op==EAST else -STEP
    # Join a complete straight on either side and test the two seams.
    top=8*M*side+M/2
    tail=top-3*M
    p=Part(op,b/2,top-1.5*M,0,90,top,tail,0,b,0,0)
    models=[Part(WHOLE,0,top+M/2,0,90,top+M,top,0,0,0,0),
            p,Part(WHOLE,b,tail-M/2,0,90,tail,tail-M,b,b,0,0)]
    polys=np.concatenate([tri for part in models for tri in pieces(part)])
    ys=np.arange(tail-100,top+101,4.)
    results=[]
    for t in (-185,-90,0,90,185):
        x=b*turn_fraction(p,(top-ys)/(3*M))+t
        z=np.array(list(probe(polys,x,ys)))
        gaps=ys[~np.isfinite(z)]
        if gaps.size:print('Gap at',op,side,t,top-gaps[:8])
        assert not len(gaps)
        results.extend(z)
    print('Curve',op,side,'rays',len(results),'skin above datum',
          round(min(results),2),round(max(results),2))
    assert min(results)>-13 and max(results)<18

def clearance():
    for op in (WEST,EAST):
        for side in (1,-1):curve(op,side)
    for r in REGIONS:
        t=Surface(r)
        for p in tolls(t):
            for v in (0,1):
                for a in (-2080,0,2080):
                    x,z=t.route(p.y+a,False,v)
                    assert abs(x-p.x)<28 and abs(z-p.z)<10,(r.name,p.y,v,x,z)
        for alt in (0,1):
            for sign in (1,-1):
                x,y,z=wash(t,sign,alt)
                other,h=t.route(y,True,not alt)
                assert abs(other-x)>1650
            for p in (t.alternate if alt else t.parts):
                if p.base not in (EAST,WEST):continue
                for y in np.arange(p.south,p.north+1,128):
                    x,z=t.route(y,False,alt)
                    for d in (-189,0,189):
                        bed=t.ground(x+d,y)
                        assert bed<=z-10 and bed>=z-27,(r.name,p,y,x,z,bed)
        print('Both alignments, toll corridors and open lanes',r.name,flush=True)

if __name__=='__main__':clearance()
