"""Surveyed junctions along the outside of the high road.

These are new roadside places. The dirt ramp and shoulder come out of LAND.
No floor panels or per-object levelling planes are used.
"""
from __future__ import annotations
from dataclasses import dataclass
from functools import lru_cache
import numpy as np
from .routes import UNIT as M,ease

@dataclass(frozen=True)
class Layby:
    title:str
    plan:str
    x:int
    y:int
    elevation:int
    sign:int
    through:bool
    number:int
    @property
    def side(self):return 1 if self.x>0 else -1
    @property
    def slope(self):return self.sign or 1
    @property
    def turn(self):return self.y-self.sign*8192
    def location(self,u=0,v=0,z=0):
        return self.x+self.side*u,self.y+self.slope*v,self.elevation+z
    def entrance(self):return [(0,self.y),(self.x,self.y)]
    def bypass(self):
        if not self.through:return []
        # Short parallel track between two junctions. Curve into the grade
        # past the last property. Preserve the full width for a rigid truck.
        k=np.linspace(0,1,63)
        return [(self.x,self.y),(self.x,self.y-3480*self.sign)]+[
            (self.x*(1-ease(t)),self.y-self.sign*(3480+4712*np.sin(t*np.pi/2))) for t in k[1:]]
    def lanes(self):
        yield self.entrance()
        if self.through:yield self.bypass()
        else:yield [(self.x,self.y-1170),(self.x,self.y+1170)]

# An absent ramp is intentional. Drivers see different places on each
# approach and some lanes have no business at all after dark.
PLACES=(
 (('Dunn Pump','garage',5,True),('Sandy Cut','mine',7,False),('Last Diner','diner',5,False)),
 (('Lookout 93','watch',7,False),('The Draw','camp',6,False),('Gila Fuel','gas',6,True)),
 (('Needle Field','radio',6,True),('Santa Rosa','yard',7,False),('Isleta Siding','rail',5,False)),
 (('Vega Co-op','grain',6,False),('Adrian','farm',6,False),('Weather Post','mill',6,False)),
 (('Hearth Chapel','chapel',5,False),('Hickory Gap','timber',7,False),('Turnpike Spur','watch',6,True)),
 (('The Drydock','wharf',6,True),('Levee End','tanks',5,False),('The Switch','rail',7,True)),
 (('Pine Knob','timber',7,False),('Breaker No. 4','mine',7,False),('Winch Hill','mill',7,False)),
 (('Centreville','suburb',6,True),('Five Corners','diner',6,False),('Beltway West','army',6,True)),
)
@lru_cache(None)
def lots(r):
    return tuple(Layby(name,plan,-r.side*width*M,r.fork*s,0 if s else r.ridge,s,link,i)
        for i,((name,plan,width,link),s) in enumerate(zip(PLACES[r.number-1],(1,0,-1))))

@lru_cache(None)
def sockets(r):
    return frozenset({p.y for p in lots(r)}|{p.turn for p in lots(r) if p.through})

def backcountry(r):
    # Grain road and the mine service road reach around a toll, unlike the
    # short through lots near the approaches in other regions.
    for sign in ((1,-1) if r.number==4 else (-1,) if r.number==7 else ()):
        ys=np.arange(0,r.fork+1,128,dtype=float)*sign
        x=lots(r)[1].x
        if r.number==4:xs=np.full_like(ys,x)
        else:
            fade=ease((np.abs(ys)-4000)/6800)*ease((r.fork-4100-np.abs(ys))/8100)
            xs=x+r.side*(1170*np.sin(ys/3510)+660*np.sin(ys/1760))*fade
        yield sign,list(zip(xs,ys))

def sculpt(r,x,y,segment):
    slips=np.full((len(y),x.shape[1]),80000,dtype='f')
    pad=slips.copy()
    def line(sx,sy,ex,ey):
        # Work only within the apron of this one segment.
        i,j=np.searchsorted(x[0],(min(sx,ex)-5700,max(sx,ex)+5700))
        k,l=np.searchsorted(y[:,0],(min(sy,ey)-5700,max(sy,ey)+5700))
        xx,yy=x[:,i:j]-sx,y[k:l,:]-sy
        dx,dy=ex-sx,ey-sy
        weight=np.clip((xx*dx+yy*dy)/max(1,dx*dx+dy*dy),0,1)
        block=slips[k:l,i:j]
        np.minimum(block,np.hypot(xx-weight*dx,yy-weight*dy),out=block)
    for p in lots(r):
        parcel=np.maximum(abs(x-p.x)-2944,abs(y-p.y)-3328)
        np.minimum(pad,parcel-432,out=pad)
        for pts in p.lanes():
            for a,b in zip(pts,pts[1:]):line(*a,*b)
    for s,pts in backcountry(r):
        for a,b in zip(pts[::4],pts[4::4]):line(*a,*b)
    return slips,pad
