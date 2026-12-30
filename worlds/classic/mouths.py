"""The caves on the land that lead down to a floor under the ground."""
import math
import numpy as np
from ..crosscountry.records import ref
from .rooms import EYE,heading
ROCK,DOOR=0x8d41d,0x14e28b                           # New Vegas's own rock with an opening, and the dark in it
SILL=74.                                             # the rock's own middle is this far above the ground before the opening
DOOR_AT=(9.,-134.,-74.,352.)                         # where the game itself hangs a door in this rock: aside, out, up, and its turn
BEFORE=360.                                          # how far before the opening somebody comes out

class Mouths:
    def __init__(self,land,g,homes,first):
        """``homes``: the floors of each place."""
        self.land,self.g=land,g;self.first=first;self.places=[p for p in land.said['places'] if p['under'] and p['name'] in homes];self.homes=homes
    def middle(self,place):
        """The rock's middle in the game, and the way it opens."""
        x,y=self.land.world(place['at']);return np.array([x,y,float(self.g.z(x,y))]),heading(np.array([place['opens'][0],0,place['opens'][1]]))
    def out(self,at,yaw,aside,far):
        """A spot before the opening."""
        a=math.radians(yaw);return at+[far*math.sin(a)-aside*math.cos(a),far*math.cos(a)+aside*math.sin(a),0]
    def openings(self):
        """Where each cave opens on the land, and which way."""
        return [self.middle(p) for p in self.places]
    def door(self,floor):
        """The door above a floor, the spot before it, and which way one faces who comes out."""
        for n,p in enumerate(self.places):
            if floor not in self.homes[p['name']]:continue
            at,yaw=self.middle(p);x,y,_=self.out(at,yaw,0,BEFORE);return self.first+2*n,(x,y,float(self.g.z(x,y))+EYE),yaw
        return None
    def records(self,rooms):
        """The rocks and their doors. A door leads to the first floor that has a way out to the land."""
        out=b''
        for n,p in enumerate(self.places):
            floor=next((f for f in self.homes[p['name']] if f in rooms.floors and rooms.entrance(f)),None)
            if not floor:continue
            at,yaw=self.middle(p);aside,far,up,turn=DOOR_AT;door=self.out(at,yaw,aside,-far);rooms.leads[self.first+2*n]=rooms.entrance(floor)
            out+=ref(self.first+2*n+1,ROCK,(at[0],at[1],at[2]+SILL),yaw+180,persist=True)+ref(self.first+2*n,DOOR,(door[0],door[1],at[2]+SILL+up),yaw+180+turn,persist=True,extra=rooms.lead(self.first+2*n))
        return out
