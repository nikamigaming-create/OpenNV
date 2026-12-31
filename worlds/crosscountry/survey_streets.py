"""Check the complete placed footprint, not just the pivot, against generated LAND."""
import math
import itertools
from .world import Scene
from .towns import build
from .atlas import REGIONS

def rect(x,y,yaw,w,h):
    a=math.radians(yaw)
    c,s=math.cos(a),math.sin(a)
    return [(x+i*w*c+j*h*s,y-i*w*s+j*h*c) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]

def overlap(a,b):
    small=1e7
    for corners in (a,b):
        for (px,py),(qx,qy) in zip(corners[:2],corners[1:3]):
            vx,vy=qy-py,px-qx
            d=math.hypot(vx,vy)
            def span(q):
                values=[(vx*x+vy*y)/d for x,y in q]
                return min(values),max(values)
            la,ha=span(a)
            lb,hb=span(b)
            small=min(small,ha-lb,hb-la)
    return small

def sightlines(scene):
    """Permanent obstructions between the passing lane and a shop name."""
    from .shopfront import BOARD
    r=scene.r
    u,v,cant,k=BOARD[r.number-1]
    # Protect the whole type area, from the approaching and departing
    # driver's seats as well as dead centre. Signs turn with the storefront.
    yaw=math.radians((math.copysign(90,u)+cant)*r.side)
    x,y=r.lane+r.side*u,r.town_y+v
    tip=100*k
    corners=sorted([(x+j*tip*math.cos(yaw)-4*k*math.sin(yaw),
                     y-j*tip*math.sin(yaw)-4*k*math.cos(yaw)) for j in (-1,1)],key=lambda pt:pt[1])
    run=1 if r.town_y>=0 else -1
    walls=[('service',r.lane-r.side*745,r.town_y+928*run,0,0,19,128,False)]
    walls.extend(scene.landmarks)
    for name,a,b,z,angle,w,h,end in walls:
        if end or name in ('shopfront','bench','bed','fountain','drum','crate','bike','coupe','dolly'):continue
        if abs(b-y)>w+h+374:continue
        # Test individual rays. A rotated fixture can lie outside the
        # centre sightline but obscure lettering near the edge.
        c,s=math.cos(math.radians(angle)),math.sin(math.radians(angle))
        def local(x,y):return (x-a)*c-(y-b)*s,(x-a)*s+(y-b)*c
        def obstructed(offset,t):
            eye=local(r.lane,y+offset)
            face=local(*(corners[0][i]*(1-t)+corners[1][i]*t for i in (0,1)))
            start,end=0,1
            for p,q,size in zip(eye,face,(w,h)):
                if abs(p-q)<.001:
                    if abs(p)>size:return False
                    continue
                u,v=sorted(((-size-p)/(q-p),(size-p)/(q-p)))
                start,end=max(start,u),min(end,v)
            return start<end
        if any(obstructed(offset,i/8) for offset in (-151,0,151) for i in range(9)):
            yield r.number,'sightline',name,((a-r.lane)*r.side,b-r.town_y)

def footprints(scene):
    sites=[]
    r=scene.r
    if hasattr(scene,'entry'):yield from sightlines(scene)
    for name,x,y,z,theta,w,h,end in scene.landmarks:
        face=rect(x,y,theta,w,h)
        grade=[scene.terrain.ground(a,b)-r.town_z for a,b in face]
        key=(name,(x-(r.end_x if end else r.lane))*r.side,y-r.town_y)
        if max(map(abs,grade))>9:yield r.number,'grade',key,tuple(map(round,grade))
        for other,vertices in sites:
            depth=overlap(vertices,face)
            if depth>8:yield r.number,'footprint',key,other,round(depth)
        sites.append((key,face))
        if end:
            if min(math.hypot(a-r.end_x,b-r.town_y) for a,b in face)<702:yield r.number,'turnaround',key
        else:
            # Loosen to +/-210 on the central unsurfaced cross-lane only.
            if any(abs(a-r.lane)<326 for a,b in face):yield r.number,'lane',key
            if min(a*r.side for a,b in face)<abs(r.lane)-384 and min(b for a,b in face)<210 and max(b for a,b in face)>-210:
                yield r.number,'crossover',key

if __name__=='__main__':
    for r in REGIONS:
        s=Scene(r)
        build(s)
        for issue in footprints(s):print(*issue)
