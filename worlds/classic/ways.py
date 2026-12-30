"""Where every edge, stair, ladder and lift of the old maps leads, and which floors are rooms under the ground.

Outdoors one simply walks from town to town. A floor that no sky looks down on is a cell of its own in New Vegas, and
the ways between them become its doors.
"""
import json
from collections import defaultdict
from dataclasses import dataclass
from functools import cached_property
from .source import stem
from .owned import scripts
from .target import EXPORT,OWN
FILE='ways.json'
FLOORS=3                                             # an old map has at most three
FIRST,ROOM=OWN|0x400000,0x2000                           # form numbers: one block for each floor of each map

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
        self.entering={stem(m['map']):m['entering']['elevation'] for m in self.maps}
    def floor(self,way):
        """The floor that a way into a town leads to. Without a level of its own it is the one the map starts on."""
        name=stem(way['map']);return name,way['elevation'] if way['elevation']>=0 else self.entering[name]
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
        for floor in self.names:out[floor]+=self._ladders(floor,{w.serial for w in out[floor] if w.to})
        return out
    def _ladders(self,floor,said):
        """The things on an exported floor that take people elsewhere by their script. ``said``: those that say so themselves."""
        from .passages import ladders
        goals=ladders(self.campaign,floor[0]);page=EXPORT/self.campaign/'maps'/f'{floor[0]}-{floor[1]}.json'
        if not goals or not page.is_file():return
        run=scripts(self.campaign,floor[0])
        for o in json.loads(page.read_text(encoding='utf8'))['objects']:
            goal=goals.get(run.get(o['script']))
            if goal and o['serial'] not in said:yield Way('climb',o['serial'],Spot(floor,o['tile']),Spot(goal[:2],*goal[2:]))
    @cached_property
    def lines(self):
        """The floors each lift serves, from its first to its last."""
        out=defaultdict(list)
        for s in sorted(self.lifts,key=lambda s:(s['line'],s['floor'])):out[s['line']].append(((stem(s['map']),s['elevation']),s['tile'],s['arrival']))
        return out
    def beyond(self,floor):
        """The floors one step away, those that somebody has to lead the way to as well."""
        from .passages import led
        return self.near(floor)|{goal[:2] for goal in led(self.campaign,floor[0])}
    def near(self,floor):
        """The floors one step away on foot."""
        from .passages import ladders
        near={w.to.floor for w in self.leaving[floor] if w.to}|{goal[:2] for goal in ladders(self.campaign,floor[0]).values()}
        for stops in self.lines.values():
            if any(f==floor for f,_,_ in stops):near|={f for f,_,_ in stops}
        return near-{floor}
    def reach(self,starts,closed,step):
        """Every floor that one gets to by ``step``, the starts first. ``closed``: maps that belong to somewhere else."""
        seen=list(dict.fromkeys(starts));todo=list(seen)
        while todo:
            for f in sorted(step(todo.pop(0))):
                if f not in seen and f[0] not in closed:seen.append(f);todo.append(f)
        return seen

def on_foot(places,ways):
    """Every floor of each place that one can walk to, by the place's name: the one it is entered by comes first."""
    towns=[p for p in places if p['ways'] and 'of' not in p];entered={p['name']:[ways.floor(w) for w in p['ways']] for p in towns}
    return {name:ways.reach(floors,{f[0] for other in entered if other!=name for f in entered[other]},ways.near) for name,floors in entered.items()}

def belonging(places,ways):
    """The same with the floors that somebody has to lead the way to, as long as they are not a walk away from another place."""
    walked=on_foot(places,ways);maps={name:{f[0] for f in floors} for name,floors in walked.items()}
    return {name:ways.reach(floors,set().union(*(maps[other] for other in maps if other!=name)),ways.beyond) for name,floors in walked.items()}
