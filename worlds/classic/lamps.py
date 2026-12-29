"""The lamps, fires and glowing things of the old maps, as lights of New Vegas."""
from ..crosscountry.records import sub,rec,ref,P
from .source import M,TURN
import numpy as np
FULL=7.                                              # the strength in the other engine that is 1 here
WEAKEST,STRONGEST=.3,1.
STEP=32                                              # how finely the reach of a lamp is told apart, in game units

class Lamps:
    def __init__(self,first):self.next=first;self.made={};self.records=bytearray()
    def form(self,lamp):
        """The light for one colour, reach and strength."""
        reach=max(STEP,round(lamp['range']*M/STEP)*STEP);colour=tuple(int(round(min(1,max(0,c))*255)) for c in lamp['colour']);fade=round(min(STRONGEST,max(WEAKEST,lamp['energy']/FULL)),1);key=reach,colour,fade
        if key not in self.made:
            self.made[key]=self.next;self.next+=1
            self.records+=rec('LIGH',self.made[key],sub('EDID',f'FCLamp{self.made[key]&0xffffff:X}')+sub('OBND',P('<6h',*[-8]*3,*[8]*3))+sub('DATA',P('<iI4BIffIf',-1,reach,*colour,0,0,1.,90.,0,0.))+sub('FNAM',P('<f',fade)))
        return self.made[key]
    def hang(self,x,origin,middle):
        """Every lamp of a map: its form and where it is."""
        for lamp in x.lights:
            if lamp['energy']>0 and lamp['range']>0:yield self.form(lamp),tuple(float(a) for a in TURN@(np.array(lamp['at'],'f8')-middle)*M+origin)
