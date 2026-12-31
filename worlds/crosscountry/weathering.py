"""Small, grounded street details shared across the eight road plans.

Keep the wheel track, the contact's counter, doorways and every NPC's
standing space clear. Driveable lanes are tested separately from the verge.
"""
import math
import random
from .atlas import REGIONS
from .records import SELF
from .roadside import STYLE

def yards(scene):
    r=scene.r
    rng=random.Random(r.seed*4727+48)
    grass,cactus,tree=0xf9dc1,0xec015,STYLE[r.number-1][0]
    plants=((0xec014,0xec019,cactus,0xe8b32,0x11650c) if r.number<4 else
            (0x11650c,0x155ad,0xec8d3,0x11650c) if r.number==4 else
            (0x155ad,0xec8d3,grass,grass,0xec8d2))
    grade=scene.terrain.ground
    zones=list(scene.sites)+getattr(scene,'landings',[])
    def free(x,y,size):
        return not any(x0-size<x<x1+size and y0-size<y<y1+size for x0,x1,y0,y1 in zones)
    def pos(base,x,y,dz,scale=1,yaw=None):
        scene.stat(base,x,y,grade(x,y)+dz*scale,rng.randrange(360) if yaw is None else yaw,scale=scale)
    def reserve(x,y,radius):
        zones.append((x-radius,x+radius,y-radius,y+radius))
    for end in (True,False):
        ox=r.end_x if end else r.lane
        oy=r.town_y
        height=3220 if end else 4350
        def local(u,v):return ox+r.side*u,oy+v
        def outside(x,y):
            u,v=(x-ox)*r.side,y-oy
            if abs(v)<524 and (not end or u<0):return False
            if not end:
                if abs(u)<655 or (u<0 and abs(y)<445):return False
                if -900<u<0 and abs(v)<2420:return False
            if end and (abs(u)<465 and abs(v)<2160 or math.hypot(u,v)<884):return False
            return True
        # A yard is a clearing inside the local tree line. Break up the
        # horizon with clusters, including behind the turnaround sign.
        for _ in range(86 if r.number<=4 else 136):
            a=rng.random()*math.tau
            u=math.sin(a)*rng.uniform(2600,5680)
            v=math.cos(a)*rng.uniform(height+270,height+2270)
            x,y=local(u,v)
            if not outside(x,y) or not free(x,y,228):continue
            if end and u<0 and abs(v)<765:continue
            n=rng.choice(tree)
            sc=rng.uniform(.68,1.4)
            pos(n,x,y,-12 if n<0xe0000 else -5,sc)
            reserve(x,y,87)
            if rng.random()<.5:
                pos(rng.choice(plants),x+84,y+68,-6,.72)
        for _ in range(34):
            u=rng.choice((-1,1))*rng.uniform(1120,2750)
            v=rng.uniform(-height,height)
            x,y=local(u,v)
            if not outside(x,y) or not free(x,y,192):continue
            sc=rng.uniform(.50,.95)
            base=rng.choice((0xa33,0x41387,0x2795d,0x2135f))
            pos(base,x,y,(-49 if base==0x2135f else -19),sc)
            reserve(x,y,154)
        for _ in range(254):
            u=rng.choice((-1,1))*rng.uniform(494,2410)
            v=rng.uniform(-height,height)
            x,y=local(u,v)
            if not outside(x,y) or not free(x,y,68):continue
            n=rng.choice(plants)
            pos(n,x,y,-2,rng.uniform(.38,.93))
            reserve(x,y,32)
            if rng.random()<.59:
                pos(grass if r.number>=4 else rng.choice((0xec019,0x11650c)),x-49,y+38,-2,rng.uniform(.35,.68))
        # Soft stains and broken concrete on the edges of the actual lanes.
        for _ in range(138):
            u=rng.choice((-1,1))*rng.uniform(313,715)
            v=rng.uniform(-height*.85,height*.85)
            if end or (abs(v)<625 and u>0):
                u,v=v,u
                if end and u>936:continue
            x,y=local(u,v)
            if not free(x,y,21):continue
            s=rng.random()
            if s<.16:pos(rng.choice((0xa0f,0xa10)),x,y,.55,rng.uniform(.20,.55))
            elif s<.26 and abs(u)>517 and abs(v)>517:pos(0x26543,x,y,11,rng.uniform(.73,1.08))
            elif s<.46:pos(0x288f0,x,y,3,rng.uniform(.4,.85))
            else:pos(rng.choice((0x1f966,0x1f969,0x288fc,0x288f1)),x,y,3,rng.uniform(.42,.9))
        # Burned pickets at the backs of two properties.
        for side in (-1,1):
            for i in range(12):
                x,y=local(side*(2190 if end else 2560),side*(820+256*i))
                if not free(x,y,134) or rng.random()<.22:continue
                if abs(grade(x,y-126)-grade(x,y+126))>25:continue
                pos(0x15761,x,y,-3,yaw=90)
                pos(0x15774,x,y+121,12,yaw=90)
    # The feeder is still live over Black Cable. These pole tops and the
    # ends of the hanging lines share the same Z, even on mirrored plans.
    for j in range(-3,3):
        x,y=r.end_x+864*(j+.5)*r.side,r.town_y+760
        if r.number!=1:break
        scene.stat(0x14da1,x,y,r.town_z)
        if j>-3:
            scene.stat(0x1cbee,x,y,r.town_z+406,0 if r.side>0 else 180,scale=864/1024)
            if j%2==0:scene.stat(0x3bf5,x-432*r.side,y,r.town_z+328)
    for name,x,y,z,yaw,w,h,end in scene.landmarks:
        if name in ('train','carriage','engine'):
            scene.stat(SELF+0x1150,x,y,z-2,0,scale=1)
            for side in (1,-1):
                scene.stat(SELF+0x1151,x,y+side*(544 if name=='carriage' else 612),z-2,0,
                           scale=.94 if name=='carriage' else 1)
