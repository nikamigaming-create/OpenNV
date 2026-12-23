"""Installed-mesh clearance, deck continuity and grade regressions.

Intersect the real local road triangles. A sight-line mesh can flag a bad
placement early. A successful survey still needs the in-engine drive test.
"""
import math
import numpy as np
from .atlas import REGIONS,M,Surface
from .mainstreet import roads
from .flyovers import ruins,beltway,CURVE,FREEWAY,BREACH
from .survey_bends import triangles,probe
from .world import Scene

def world_tri(base,x,y,z,yaw,scale=1.):
    a=math.radians(yaw)
    c,s=math.cos(a),math.sin(a)
    return triangles(base)@(scale*np.array([[c,-s,0],[s,c,0],[0,0,1]]))+[x,y,z]

def tunnel(t):
    r=t.r
    for arch in ruins(r):
        verts=world_tri(arch.model,arch.x,arch.y,arch.z,arch.yaw,arch.scale)
        if arch.y==r.bridge:
            lane=verts[:,:,1]-r.bridge
            width=520
        else:
            lane=verts[:,:,0]
            width=335
            for j in (0,1):
                for y in range(int(arch.y)-1330,int(arch.y)+1331,112):
                    x,z=t.route(y,False,j)
                    assert abs(x)<2 and abs(z)<2,(r.name,y,x,z)
                    for d in (-183,0,183):
                        assert -27<t.ground(x+d,y)<-9,(r.name,y,d,t.ground(x+d,y))
        low=lane[verts[:,:,2].min(axis=1)<741]
        # Include triangles straddling the lane even with all three vertices
        # outside it. A beam between piers could still obstruct a vehicle.
        gap=np.maximum(low.min(axis=1),-low.max(axis=1))
        assert min(gap)>width,(r.name,arch,min(gap))
        print(r.number,'arch',int(arch.y/M),'road half-clearance',round(min(gap)),flush=True)

def lanes(scene):
    r=scene.r
    t=scene.terrain
    assert r.number==8
    # Survey all statics authored for the lower drive including shoulder
    # scrap, signs and any intrusions from the high bridge above.
    pieces=[]
    def record(i,x,y,z=None,yaw=0,scale=1,**kw):
        if i>=0x1000000:return
        if not (-5200<x<8400 and abs(y-r.bridge)<3000):return
        pieces.append((i,world_tri(i,x,y-r.bridge,(t.ground(x,y) if z is None else z)+kw.get('dz',0),yaw,scale)))
    scene.stat=record
    scene.pavement()
    pavement=[]
    for base,tri in pieces:
        lo,hi=tri.min(axis=1),tri.max(axis=1)
        if base in (FREEWAY,BREACH):
            pavement.append(tri[hi[:,2]<400])
            continue
        near=(lo[:,2]<406)&(hi[:,2]>128)&(lo[:,0]<7168)&(hi[:,0]>-4096)
        if near.any():
            gap=np.maximum(lo[near,1],-hi[near,1]).min()
            assert gap>465,('intrusion',hex(base),round(gap))
    assert len(pavement)==11
    xs=np.arange(-4095,7168,7.)
    samples=[]
    for tri in pavement:
        v=xs[(xs>=tri[:,:,0].min())&(xs<=tri[:,:,0].max())]
        for dy in (188,247,322,396,461):
            for side in (-1,1):
                y=np.full_like(v,dy*side)
                h=np.array(list(probe(tri,v,y)))
                # Some crumbled portions of the road expose the inset soil.
                bed=np.array([t.ground(a,r.bridge+b) for a,b in zip(v,y)])
                samples.extend(np.maximum(h,bed))
    print('Lower deck',len(samples),'vertical rays',round(min(samples)),round(max(samples)),flush=True)
    assert 120<=min(samples) and max(samples)<184
    # Continuous rise on the two-lane feeder. Sample under all four wheels.
    path=np.array(beltway(r),dtype=float)
    lengths=np.linalg.norm(np.diff(path,axis=0),axis=1)
    at=np.r_[0,np.cumsum(lengths)]
    stations=np.arange(0,at[-1],24.)
    p=np.column_stack([np.interp(stations,at,axis)for axis in path.T])
    d=np.gradient(p,axis=0)
    unit=d/np.linalg.norm(d,axis=1)[:,None]
    for side in (-458,-310,-182,182,310,458):
        pts=p+np.stack([unit[:,1],-unit[:,0]],axis=-1)*side
        h=np.array([t.ground(x,y) for x,y in pts])
        grade=np.max(np.abs(np.diff(h)))/24
        assert grade<=.34,('feeder grade',side,grade,pts[np.argmax(np.abs(np.diff(h)))])
        print('Feeder',side,'peak grade',round(grade,3),flush=True)
    center=world_tri(0x2c9b3,0,0,r.ridge,90)
    for y in (-254,0,253):
        x=np.arange(-187,188,8.)
        heights=list(probe(center,x,np.full_like(x,y)))
        assert all(abs(z-r.ridge)<26 for z in heights)
    # Follow the two shoulders across both joints. Cover the uphill
    # ramp as well as the bend and exercise both possible road layouts.
    for bank in (-1,1):
        for layout in (0,1):
            for at in range(2560,3457,32):
                y=r.bridge+at*bank
                x,z=t.route(y,False,layout)
                for dx in (-189,0,189):
                    gap=z-t.ground(x+dx,y)
                    assert 8<=gap<=29,('upper bridge approach',bank,layout,x+dx,y,gap)
    print('Upper bridge approaches 348 roadbed samples')

def streets(t):
    r=t.r
    count=0
    for base,x,y,z,angle in roads(r):
        if base==0x1dd4c:continue
        a=math.radians(angle)
        for along in range(-480,482,96):
            for across in (-163,0,163):
                if angle==0 and base in (0x1dd4a,0x1dd55,0x1dd4b):
                    u,v=across,along
                else:
                    u=along*math.cos(a)+across*math.sin(a)
                    v=across*math.cos(a)-along*math.sin(a)
                h=t.ground(x+u,y+v)
                assert -26<h-z<-8,('town pavement',r.number,base,x,y,u,v,h-z)
                count+=1
    print(r.name,count,'roadbed samples',flush=True)

def check():
    for r in REGIONS:
        scene=Scene(r)
        t=scene.terrain
        tunnel(t)
        streets(t)
        if r.number==8:lanes(scene)
if __name__=='__main__':check()
