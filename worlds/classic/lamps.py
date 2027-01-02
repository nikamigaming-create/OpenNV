"""The lamps, fires and glowing things of the old maps, as lights of New Vegas."""
from ..crosscountry.records import sub,rec,ref,P
from .source import M,TURN
from .growth import forms
import numpy as np
FULL=7.                                              # the strength in the other engine that is 1 here
WEAKEST,STRONGEST=.3,1.
# What grows and glows in New Vegas's own caves, for old caves whose maps hold no lamp: the light of a clump, and how far apart they stand.
STALKS=['landscape/plants/wastelandfungusstalk0%d.nif'%n for n in (1,2,3,4)]
GLOW=dict(range=9.,colour=(.56,.78,.38),energy=4.2)
APART,TOGETHER=11.,.7                                 # metres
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
    def grow(self,rims,spot):
        """Glowing stalks along the walls of a cave without a lamp, so that nobody walks in the dark: their forms and
        where they are. ``rims`` are tiles in the scene; ``spot`` turns one into a place in the game."""
        known=forms();stalks=[known[n][0] for n in STALKS if n in known];chosen=[]
        for tile in rims:
            if all(np.hypot(*(tile-other)[[0,2]])>=APART for other in chosen):chosen.append(tile)
        for n,tile in enumerate(chosen):
            yield self.form(GLOW),tuple(float(a) for a in spot(tile+[0,1.1,0]))
            for k in range(2+n%3):
                turn=2.4*(n+k);yield stalks[(n+k)%len(stalks)],tuple(float(a) for a in spot(tile+[TOGETHER*np.cos(turn),0,TOGETHER*np.sin(turn)]))
    def hang(self,x,origin,middle):
        """Every lamp of a map: its form and where it is."""
        for lamp in x.lights:
            yield from self.hang_one(lamp, origin, middle)

    def hang_one(self, lamp, origin, middle):
        """Place a light in the cell that owns it."""
        if lamp['energy'] > 0 and lamp['range'] > 0:
            at = TURN @ (np.array(lamp['at'], 'f8') - middle) * M + origin
            yield self.form(lamp), tuple(at)
