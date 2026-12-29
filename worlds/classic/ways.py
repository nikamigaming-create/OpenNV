"""Where every edge, stair, ladder and lift of the old maps leads, and which floors are rooms under the ground.

Outdoors one simply walks from town to town. A floor that no sky looks down on is a cell of its own in New Vegas, and
the ways between them become its doors.
"""
import json
from collections import defaultdict
from dataclasses import dataclass
from functools import cached_property
from .source import QUARTERS,stem
from .target import EXPORT,OWN
FILE='ways.json'
FLOORS=3                                             # an old map has at most three
FIRST,ROOM=OWN|0x400000,0x2000                           # form numbers: one block for each floor of each map
# The places whose floors under the ground are built. The others are still to do.
OPENED={'fallout-1':('Vault 13',),'fallout-2':('Arroyo','Klamath','Klamath Toxic Caves')}

@dataclass(frozen=True)
class Spot:
    """A tile of a floor, and which way one faces there."""
    floor:tuple                                      # the map's short name and the elevation
    tile:int
    rotation:int=0

@dataclass(frozen=True)
class Way:
    """One tile or thing that leads somewhere else. ``to`` is empty where the world map opens."""
    kind:str                                         # edge or climb
    serial:int
    here:Spot
    to:Spot|None

class Ways:
    def __init__(self,campaign):
        said=json.loads((EXPORT/campaign/FILE).read_text(encoding='utf8'))
        if said['schema']!='opennv-classic-ways-export/v1':raise ValueError('Unknown list of ways')
        self.campaign,self.maps,self.lifts=campaign,said['maps'],said['lifts']
        self.names={(stem(m['map']),f['elevation']):f['name'] for m in self.maps for f in m['floors']}
        self.paths={stem(m['map']):m['map'] for m in self.maps}
    @cached_property
    def numbers(self):
        """The first form number of every floor. It stays the same however many of them are built."""
        return {(stem(m['map']),level):FIRST+(n*FLOORS+level)*ROOM for n,m in enumerate(self.maps) for level in range(FLOORS)}
    @cached_property
    def leaving(self):
        """All ways out of each floor."""
        out=defaultdict(list)
        for m in self.maps:
            for kind,rows in (('edge',m['edges']),('climb',m['climbs'])):
                for r in rows:
                    here=stem(m['map']),r['elevation'];to=r['to']
                    out[here].append(Way(kind,r['serial'],Spot(here,r['tile']),to and Spot((stem(to['map']),to['elevation']),to['tile'],to['rotation'])))
        return out
    @cached_property
    def lines(self):
        """The floors each lift serves, from its first to its last."""
        out=defaultdict(list)
        for s in sorted(self.lifts,key=lambda s:(s['line'],s['floor'])):out[s['line']].append(((stem(s['map']),s['elevation']),s['tile'],s['arrival']))
        return out
    def beyond(self,floor):
        """The floors one step away."""
        near={w.to.floor for w in self.leaving[floor] if w.to}
        for stops in self.lines.values():
            if any(f==floor for f,_,_ in stops):near|={f for f,_,_ in stops}
        return near-{floor}
    def reach(self,starts,closed=()):
        """Every floor that can be walked to, the starts first. ``closed``: maps that belong to somewhere else."""
        seen=list(dict.fromkeys(starts));todo=list(seen)
        while todo:
            for f in sorted(self.beyond(todo.pop(0))):
                if f not in seen and f[0] not in closed:seen.append(f);todo.append(f)
        return seen

def belonging(campaign,places,ways):
    """The floors of each opened place, by its name."""
    first=lambda p:[(stem(w['map']),max(0,w['elevation'])) for w in p['ways']]
    return {p['name']:ways.reach(first(p),{stem(w['map']) for q in places if q is not p for w in q['ways']}) for p in places if p['name'] in OPENED[campaign]}
