"""Probe each painted threshold against the actual door, wall and porch."""
from __future__ import annotations
import math
import numpy as np
from .survey_bends import triangles,probe
from .survey_freeways import world_tri
from .towns import KIT
from .interiors import SOCKET,MOTEL_PANELS
from .stencils import PLANE,LABELS
from .waysides import SHOPS

def surfaces(shell):
    parent='motel' if shell.startswith('suite') else shell
    base,(x,y,z,yaw),_=SOCKET[parent]
    if shell!=parent:
        x,y,z,yaw=MOTEL_PANELS[int(shell[-1])]
        x+=4.5*math.sin(math.radians(yaw-90))
        y+=4.5*math.cos(math.radians(yaw-90))
    turn,*_=PLANE[parent]
    c,s=math.cos(math.radians(turn+yaw)),math.sin(math.radians(turn+yaw))
    # Coordinates facing the entrance. +X is the observer's right.
    matrix=np.array([[-c,0,s],[s,0,c],[0,1,0]])
    door=world_tri(base,0,0,0,yaw)@matrix
    group=[KIT[parent][0]]
    if parent=='motel':group.extend((0x17b7a3,0x17b7a2))
    wall=(np.vstack([triangles(i) for i in group])-[x,y,z])@matrix
    return door,wall

def check():
    jobs={}
    for n,ix,parent,*_ in LABELS:
        shell=SHOPS[n-1][ix].shell if ix>=0 else parent
        jobs[shell]=parent
    for name,parent in jobs.items():
        t,b=surfaces(name)
        _,u,h,d,w,height=PLANE[parent]
        # Only include geometry in the plane of the door and its casing.
        j=(b[:,:,2].min(axis=1)<20)&(b[:,:,2].max(axis=1)>-60)
        x,y=np.meshgrid(np.linspace(u-w/2,u+w/2,w+1),np.linspace(h-height/2,h+height/2,height+1))
        gap=d-np.array(list(probe(np.vstack((t,b[j])),x.ravel(),y.ravel())))
        print(name,len(gap),'clearance',round(gap.min(),3),round(gap.max(),3))
        if not (.2<gap.min() and gap.max()<.59):raise ValueError((name,gap.min(),gap.max()))
        if name.startswith('suite'):
            # Verify the full flight of rays through the gap at waist and
            # shoulder height. The gameplay probe then walks this path.
            slot=-175 if name=='suite2' else 165
            j=(b[:,:,2].min(axis=1)<198)&(b[:,:,2].max(axis=1)>45)
            x,y=np.meshgrid(np.arange(slot-32,slot+33,2),np.arange(12,131,5))
            spans=np.array(list(probe(b[j],x.ravel(),y.ravel())))
            if ((spans>58)&(spans<197)).any():raise ValueError((name,'rail'))
if __name__=='__main__':check()
