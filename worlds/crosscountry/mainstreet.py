"""Pavement, town intersections and the physical approaches to the eight courts."""
from __future__ import annotations
from .atlas import M,WHOLE,PATCHED,THREE,FULL,ease

# A northbound endcap meets the socket at local y=-96. Its crumbled lip
# drops to -25 and is buried by LAND before the dirt continuation.
CAP=0x1dd4c

def roads(r):
    x,y,h=r.lane,r.town_y,r.town_z
    assert y%M==0 and abs(y)<=4*M and abs(r.end_x-x)==10*M
    # Both the back street and the main cut have an actual junction, even
    # when the garage sits on a different block from the turn to the ridge.
    for i in range(-4,5):
        v=y+i*M
        if v==0 and i==0:piece=FULL
        elif v==0:piece=THREE[-r.side]
        elif i==0:piece=THREE[r.side]
        else:piece=PATCHED if (i+r.number)%4==0 else WHOLE
        yield piece,x,v,h,90 if piece in (WHOLE,PATCHED) else 0
    for d in (-1,1):
        yield CAP,x,y+d*(4.5*M+96),h,0 if d==1 else 180
    yield WHOLE,x-r.side*M,0,h,0
    yield CAP,x-r.side*(1.5*M+96),0,h,-90*r.side
    for i in range(1,10):
        piece=PATCHED if (i+r.number)%4==1 else WHOLE
        yield piece,x+r.side*i*M,y,h,0 if i%2 else 180
    yield THREE[-r.side],r.end_x,y,h,0
    for d in (-1,1):
        # At Black Cable the back street went on to California, both ways. It still reaches the two tunnels.
        blocks=4 if r.number==1 else 1
        for i in range(1,blocks+1):yield PATCHED if i==2 else WHOLE,r.end_x,y+i*M*d,h,90
        if blocks==1:yield CAP,r.end_x,y+d*(1.5*M+96),h,0 if d==1 else 180

def seat(t,bed,segment):
    """Recess only the road skin. A garage pier and a bench stay on grade."""
    import numpy as np
    r=t.r
    x,y=r.lane,r.town_y
    reach=4.5 if r.number==1 else 1.5
    d=np.minimum.reduce((segment(x,y-4.5*M,x,y+4.5*M),
                         segment(x,0,x-1.5*M*r.side,0),
                         segment(x,y,r.end_x,y),
                         segment(r.end_x,y-reach*M,r.end_x,y+reach*M)))
    # Narrow feather before sidewalks. No rectangular pads or hidden planks.
    bed-=16*(1-ease((d-229)/135))
    np.minimum(t.drive,d,out=t.drive)
    t.street=d

def build(scene):
    for model,x,y,h,yaw in roads(scene.r):scene.stat(model,x,y,h,yaw)
