"""The sign of each of the eight houses with a working door. It faces the lane and stands clear of the doorstep."""
import math
from .notices import FRONTS

# Local street (u,v), turned a little towards the lane, scale.
BOARD=((-1002,1636,14,.91),(-647,-1384,-6,.9),(-766,1670,-5,.86),
       (-963,-1675,12,.79),(979,2791,8,1),(-864,-2829,13,.98),
       (861,1431,-8,.88),(676,-2280,10,.92))

def place(scene):
    r=scene.r
    u,v,cant,k=BOARD[r.number-1]
    x,y=r.lane+r.side*u,r.town_y+v
    yaw=(math.copysign(90,u)+cant)*r.side
    scene.stat(FRONTS+r.number,x,y,yaw=yaw,scale=k,dz=-2)
    scene.landmarks.append(('shopfront',x,y,r.town_z-2,yaw,114*k,20*k,False))
    a=math.radians(yaw)
    c,s=abs(math.cos(a)),abs(math.sin(a))
    w,h=(114*c+20*s)*k,(114*s+20*c)*k
    scene.sites.append((x-w,x+w,y-h,y+h))
    if math.dist((x,y),scene.entry[2][:2])<114*k+106:raise ValueError(r.name)
