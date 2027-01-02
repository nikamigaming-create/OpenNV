"""Who lives behind a cellar door: a sign beside it, and a lamp that is lit."""
import math
from .notices import HOUSES,LIVES
from .strewn import hang

LANTERN,GLOW,SIGN=0x10b187,0x3c73,.72
CAMP_SIGN=0x14072c

def place(scene,door,room):
    x,y,z,yaw=door
    c,s=math.cos(math.radians(yaw)),math.sin(math.radians(yaw))
    def at(u,v,h):return x+c*u+s*v,y-s*u+c*v,z-17.25+h
    # The lamp on one side of the hatch, the sign on the other, both clear of the latch.
    side=1 if room in ('farm','game','lamps') else -1
    a,b,_=at(-158*side,-12,0)
    lean=(-3,2,-2,4,-4,3,-1)[list(LIVES).index(room)]
    ground=scene.terrain.ground(a,b)-hang(scene.terrain,CAMP_SIGN,a,b,yaw+9*side,scale=SIGN)
    scene.stat(HOUSES+list(LIVES).index(room),a,b,ground-6,yaw+9*side,scale=SIGN,roll=lean)
    scene.stat(LANTERN,*at(75*side,-5,1),yaw+12)
    scene.stat(GLOW,*at(75*side,-25,73))
