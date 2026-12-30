"""The floors under the ground: vaults, caves and cellars, each a cell of its own, and the doors between them.

A floor keeps the old map's directions. Its middle is the middle of what can be walked on, so nothing is far from the
place where the game counts most finely. One leaves it where the old game changed maps: at the edge of a cave, on stairs
and ladders, and by lift. A pane across such a passage is the door; it is dark, or bright where daylight is behind it.
"""
import math,re
from collections import defaultdict
from dataclasses import dataclass,field
import numpy as np
from ..crosscountry.records import sub,rec,group,ref,portal,P,u
from .doors import PASSAGE
from .nif import Skin
from .paths import Paths,Level
from .shape import Pile
from .source import M,TURN,FRAME,beside
from .town import yaw_of
from .ways import ROOM,Spot
CHUNK=1024                                           # joined things stay this small, because only a few lamps can light one shape
SQUARES=4                                            # squares of land that the longest old map covers, either way from its middle
CELL,PATHS,PANES,HIDDEN,LOOSE=0,1,0x10,0x60,0xa00     # where in a floor's block of form numbers each sort begins
DOORS,PEOPLE,ITEMS=range(0x100,0x400),range(0x400,0x600),range(0x600,LOOSE)      # and those that every old thing keeps for good
EYE=8.                                               # how far above a floor somebody arrives
TILE=1.                                              # metres from one tile of the old map to the next
APART=8.                                             # metres: rows of one edge lie no further apart than this
NEAR_PANE=28.                                        # metres from an edge to the end of the passage behind it, at most
NEAR_DOOR=8.                                         # an edge this close to a door is left through that door
CORRIDOR=14.                                         # metres to look for a wall on either side of an edge
HEAD=3.3                                             # how high a pane is that hangs in a corridor
SEEN=6.                                              # metres that are kept behind walls, edges and what stands before a wall
IN_FRONT=.5                                          # the pane stands this far before the end of the passage
STEP={0:(.8660254,-.5),1:(.8660254,.5),2:(0,1),3:(-.8660254,.5),4:(-.8660254,-.5),5:(0,-1)}
AWAY=0x800                                           # a reference that is not there

CAVE=bytes((84,74,62,0, 34,30,25,0, 20,17,14,0))      # ambient light, light from one side, and the haze
MADE=bytes((104,108,104,0, 34,36,38,0, 18,20,21,0))
HAZE=(300.,6500.)

def place(tile):
    """The middle of a tile in the scene, in metres."""
    x=tile%200;return np.array([-x*.8660254,0.,tile//200-.5*(x%2)])

def heading(way):
    """The way somebody looks who looks along ``way`` in the scene."""
    v=TURN@way;return math.degrees(math.atan2(v[0],v[1]))%360

def reach(x,starts,stop=()):
    """The tiles that somebody gets to from ``starts``, through doors but not past ``stop``."""
    open_=set(x.walkable)|{o['tile'] for o in x.objects if o['door']}|set(starts);seen=set(starts)-set(stop);todo=list(seen)
    while todo:
        for n in beside(todo.pop()):
            if n in open_ and n not in seen and n not in stop:seen.add(n);todo.append(n)
    return seen

def numbers(x,first,*others):
    """A fixed form number for every door, stair, ladder, person and item of a floor, by its number in the old map. ``others``: more sorts of things
    with a use. They come after the doors, sort by sort, so that those before keep the numbers they always had."""
    out={}
    for kept,wanted in ((DOORS,lambda o:o['type']==2 and (o['door'] or o['subtype'] in (1,3,4))),(PEOPLE,lambda o:o['type']==1),(ITEMS,lambda o:o['type']==0)):
        serials=sorted(o['serial'] for o in x.objects if wanted(o))
        if len(serials)>len(kept):raise ValueError((x.name,'more than there are numbers for',len(serials)))
        out.update((s,first+k) for s,k in zip(serials,kept))
        if kept is not DOORS:continue
        for more in others:
            more=sorted(set(more)-set(serials));serials+=more
            if len(serials)>len(kept):raise ValueError((x.name,'more than there are numbers for',len(serials)))
            out.update((s,first+k) for s,k in zip(more,kept[len(serials)-len(more):]))
    return out

def shut(x):
    """The doors that start out closed. The others stand open as the old map shows them."""
    return {o['serial'] for o in x.objects if o['door'] and not (o['values'] and o['values'][0]&1)}

@dataclass
class Pane:
    """A door across the end of a passage. ``inward``: from the pane into the room, in the scene."""
    at:np.ndarray
    inward:np.ndarray
    wide:float
    high:float
    bright:bool

@dataclass
class Exit:
    """One way out of a floor: its door, and where that leads."""
    door:int
    at:np.ndarray                                    # in the game, at the door
    to:Spot|None

@dataclass
class Floor:
    """One floor of an old map in the new game, under the ground or on the land."""
    name:tuple
    first:int
    origin:np.ndarray
    middle:np.ndarray
    x:object
    refs:list=field(default_factory=list)            # what stands there: only for rooms
    people:list=field(default_factory=list)
    lamps:list=field(default_factory=list)
    panes:list=field(default_factory=list)           # form number, model name, place, yaw
    exits:list=field(default_factory=list)
    hidden:list=field(default_factory=list)
    inside:set=field(default_factory=set)            # the tiles that somebody can get to: only for rooms
    def spot(self,at):return TURN@(np.asarray(at,'f8')-self.middle)*M+self.origin

def edges(ways,name):
    """The edges of a floor: tiles beside each other that lead to the same floor."""
    left=[w for w in ways.leaving[name] if w.kind=='edge' and (w.to is None or w.to.floor!=name)];out=[]
    while left:
        row=[left.pop()]
        for w in row:
            near=[v for v in left if (v.to and v.to.floor)==(w.to and w.to.floor) and np.linalg.norm(place(v.here.tile)-place(w.here.tile))<APART]
            row+=near;left=[v for v in left if v not in near]
        out.append(row)
    return out

def door_by(x,row):
    """The closed door that an edge is left through, if one is near: its tile and number in the old map."""
    tiles=np.array([place(w.here.tile) for w in row]);closed=shut(x)
    far,tile,serial=min(((np.linalg.norm(tiles-place(o['tile']),axis=1).min(),o['tile'],o['serial']) for o in x.objects if o['serial'] in closed),default=(NEAR_DOOR,0,0))
    return (tile,serial) if far<NEAR_DOOR else None

def passages(x):
    """The far end of each passage that the other engine built where a floor is left over its edge."""
    out=[]
    for t in x.things:
        if not str(t.get('name','')).startswith(('WayOut','@Node3D')):continue      # the engine renames the second of two
        for part in x.shapes[t['shape']]:
            bright=(x.materials[part['material']].get('values') or {}).get('bright') if part['material']>=0 else None
            if bright is None:continue
            at=np.array(part['at'],'f8').reshape(4,3);whole=np.array(t['at'],'f8').reshape(4,3);low,high=(f(x.piece(part['piece'])[0],0) for f in (np.min,np.max));turn=at[:3]@whole[:3]
            out.append(Pane(at[3]@whole[:3]+whole[3]+turn[2]*IN_FRONT,turn[2],float(high[0]-low[0]),float(high[1]-low[1]),bright>1))
    return out

def across(x,row,starts):
    """A pane right across a corridor that goes on behind its edge. ``starts``: tiles on the near side of the edge."""
    open_=set(x.walkable);edge={w.here.tile for w in row};seen=reach(x,starts,edge);spots={t:place(t) for t in open_}
    near=[t for t in edge if any(n in seen for n in beside(t))] or list(edge);middle=np.mean([place(t) for t in near],0)
    back=[place(n)-place(t) for t in near for n in beside(t) if n in seen];out=-np.sum(back,0) if back else np.zeros(3)
    if np.linalg.norm(out)<.5:line=np.linalg.svd(np.array([place(t) for t in near])-middle)[2][0];out=np.cross(line,[0,1,0])
    out=out/np.linalg.norm(out);side=np.cross(out,[0,1,0]);walls=[]
    for hand in (-1,1):walls.append(next((r for r in np.arange(0,CORRIDOR,.25) if not any(np.linalg.norm(spots[t]-(middle+side*hand*r))<.7 for t in around(middle+side*hand*r) if t in open_)),CORRIDOR))
    return Pane(middle+out*TILE+side*(walls[1]-walls[0])/2+[0,HEAD/2,0],-out,float(sum(walls)+TILE),HEAD,row[0].to is None)

def around(at):
    """The tiles at and beside a spot of the scene."""
    column=round(-at[0]/.8660254);line=round(at[2]);return [b*200+a for a in range(max(0,column-1),min(200,column+2)) for b in range(max(0,line-1),min(200,line+3))]

class Rooms:
    def __init__(self,campaign,key,ways,stand,folk,lamps,handling):
        self.campaign,self.key,self.ways,self.stand,self.folk,self.lamps,self.handling=campaign,key,ways,stand,folk,lamps,handling;self.floors={};self.rooms=[];self.shut_off=[];self.leads={}
    def outdoors(self,x,origin,middle):
        """A floor that lies on the land. Its doors and stairs count here too."""
        name=x.name.rsplit('-',1);name=name[0],int(name[1]);self.floors[name]=Floor(name,self.ways.numbers[name],np.asarray(origin,'f8'),np.asarray(middle,'f8'),x);return self.floors[name]
    def put(self,floor,side):
        """Everything that stands on a floor. What people use ends with its form number."""
        x=floor.x;first=len(self.stand.refs);handled=self.handling.things(x,floor.name[0]);known=numbers(x,floor.first,self.climbs(floor.name),handled);special={s:(*use,s) for s,use in {**self.folk.cupboards(x),**handled}.items()}
        self.stand.put(x,lambda t:(floor.origin,floor.middle),special,shut(x),self.climbs(floor.name),side)
        self.stand.refs[first:]=[(*r[:4],(*r[4][:-1],known[r[4][-1]])) if r[4] else r for r in self.stand.refs[first:]]
    def climbs(self,name):
        """The stairs and ladders of a floor that lead somewhere."""
        return {w.serial for w in self.ways.leaving[name] if w.kind=='climb' and w.to}
    def add(self,x,town=None):
        """A floor under the ground, with everything on it. ``town``: whose words its people speak."""
        name=x.name.rsplit('-',1);name=name[0],int(name[1]);inside=self.inside(x,name);tiles=np.array([place(t) for t in inside]);floor=self.outdoors(x,(0,0,0),(tiles.min(0)+tiles.max(0))/2);floor.inside=inside;self.rooms.append(floor);stand,folk=self.stand,self.folk;where=floor.origin,floor.middle
        first=len(stand.refs);seen=self.seen(x,name,inside);stand.floors(x,None,*where,seen);self.put(floor,CHUNK);floor.refs=self.near(floor,stand.refs[first:],seen);del stand.refs[first:]
        first=len(folk.loose);folk.settle(x,*where,town);floor.people=folk.loose[first:];del folk.loose[first:]
        floor.lamps=list(self.lamps.hang(x,*where)) or list(self.lamps.grow([place(t) for t in self.rims(x,inside)],floor.spot))
    def rims(self,x,inside):
        """The tiles of a room that lie along its walls."""
        open_=set(x.walkable);return sorted(t for t in inside if t in open_ and any(n not in open_ for n in beside(t)))
    def inside(self,x,name):
        """The tiles of a room, from its people and from where one comes in."""
        edge=set()
        for row in edges(self.ways,name):door=door_by(x,row);edge|={door[0],*beside(door[0])} if door else {w.here.tile for w in row}
        return reach(x,{o['tile'] for o in x.objects if o['type']==1 and o['tile']>=0}|self.arrivals(name) or {x.entering[0]},edge)
    def seen(self,x,name,inside):
        """The squares of floor that can be seen: those of a room, a little more behind its walls, and the passages behind its edges."""
        spots=[place(t) for t in inside];ends=passages(x)
        for row in edges(self.ways,name):
            middle=np.mean([place(w.here.tile) for w in row],0)
            for pane in ends:
                way=(pane.at-middle)*[1,0,1];far=np.linalg.norm(way)
                if far<NEAR_PANE:spots+=[middle+way*part+pane.inward[[2,1,0]]*[1,0,-1]*off for part in np.arange(0,1+TILE/far,TILE/far) for off in np.arange(-pane.wide/2,pane.wide/2+1,TILE)]
        steps=np.arange(-SEEN,SEEN+1);return {round(s[2]+b)//2*100+round((-s[0]+a)/.8660254)//2 for s in spots for a in steps for b in steps}
    def near(self,floor,refs,seen):
        """The things that can be seen. The rock over and round a room is made for the whole old map: what lies far off is left out."""
        spots=np.array([floor.spot([-(k%100+.5)*2*.8660254,0,(k//100+.5)*2]) for k in seen])[:,:2];kept=[]
        for r in refs:
            box=np.array(self.stand.jobs[r[0]][2],'f8').reshape(2,3)[:,:2]+np.array(r[1])[:2]
            if r[4] or '_cell_' not in r[0] or (np.maximum(box[0]-spots,spots-box[1]).max(1)<2*M).any():kept.append(r)
            else:del self.stand.jobs[r[0]]
        return kept
    def pane(self,pane):
        """The model of a door across a passage."""
        name=f"{self.key}_pane_{round(pane.wide*10)}_{round(pane.high*10)}_{'day' if pane.bright else 'dark'}"
        if name not in self.stand.jobs:
            w,h=pane.wide*M/2,pane.high*M/2;v=np.array([[-w,0,-h],[w,0,-h],[w,0,h],[-w,0,h]],'f4');paint=self.stand.painter;skin=Skin(paint.flatcolour((.95,.93,.86) if pane.bright else (.01,.01,.01)),paint.flat(),glow=(1.,.96,.86) if pane.bright else (0,0,0))
            pile=Pile();pile.add(skin,(v,np.tile(np.array([0,-1,0],'f4'),(4,1)),np.array([[0,1],[1,1],[1,0],[0,0]],'f4'),np.ones((4,4),'f4'),np.array([[0,1,2],[0,2,3]],'i4')),both=True);self.stand.model(name,pile);self.stand.hung[name]=PASSAGE
        return name
    def leave(self,floor):
        """The doors where a floor is left."""
        x=floor.x;known=numbers(x,floor.first,self.climbs(floor.name));starts=self.arrivals(floor.name) or {x.entering[0]}
        for w in self.ways.leaving[floor.name]:
            if w.kind=='climb' and w.to and w.serial in known:floor.exits.append(Exit(known[w.serial],floor.spot(place(w.here.tile)),w.to))
        rows=[]
        for row in edges(self.ways,floor.name):
            if floor.x.outdoors and (row[0].to is None or not self.under(row[0].to.floor)):continue      # on the land one simply walks on
            door=door_by(x,row)
            if door:floor.exits.append(Exit(known[door[1]],floor.spot(place(door[0])),row[0].to))
            else:rows.append((row,np.mean([place(w.here.tile) for w in row],0),[]))
        for pane in passages(x):
            row=min(rows,key=lambda r:np.linalg.norm((pane.at-r[1])[[0,2]]),default=None)
            if row and np.linalg.norm((pane.at-row[1])[[0,2]])<NEAR_PANE:row[2].append(pane)
        for row,_,panes in rows:
            for pane in panes or [across(x,row,starts)]:self.hang(floor,pane,row[0].to)
    def hang(self,floor,pane,to):
        """A pane as a door."""
        form=floor.first+PANES+len(floor.panes);at=floor.spot(pane.at);turn=yaw_of((TURN@np.column_stack((np.cross([0,1,0],pane.inward),[0,1,0],pane.inward))@FRAME.T).T);floor.panes.append((form,self.pane(pane),tuple(at),turn[0]));floor.exits.append(Exit(form,at,to))
    def under(self,name):return any(f.name==name for f in self.rooms)
    def arrivals(self,name):
        """The tiles where one comes into a floor from another."""
        return {w.to.tile for rows in self.ways.leaving.values() for w in rows if w.to and w.to.floor==name!=w.here.floor}|{a for stops in self.ways.lines.values() for f,_,a in stops if f==name}
    def join(self,mouth,above):
        """Give each door the one it leads to. ``mouth``: the door on the land above a floor, the spot before it and which way one faces.
        ``above``: the town's own ground, for floors without such a door."""
        for floor in self.floors.values():self.leave(floor)
        for floor in self.floors.values():
            for way in floor.exits:
                if way.to is None:
                    door=mouth(floor.name)
                    if door or above.get(floor.name) in self.floors:self.leads[way.door]=door or self.entered(self.floors[above[floor.name]])
                    continue
                other=self.floors.get(way.to.floor)
                if not other:self.shut_off.append((floor.name,None,way.to));continue
                at=other.spot(place(way.to.tile))+[0,0,EYE];back=[e for e in other.exits if e.to and e.to.floor==floor.name]
                if back:door=min(back,key=lambda e:np.linalg.norm(e.at-at)).door
                else:door=self.unseen(other,tuple(at))
                self.leads[way.door]=door,tuple(at),heading(np.array([STEP[way.to.rotation%6][0],0,STEP[way.to.rotation%6][1]]))
    def entered(self,floor):
        """The spot where the old game sets one down on a town's own ground, and an unseen door there."""
        at,yaw=self.start(floor);return self.unseen(floor,at),at,yaw
    def start(self,floor):
        """Where the old game sets one down on a floor, and which way one looks."""
        tile,turn=floor.x.entering[:2];x,z=STEP[turn%6];return tuple(floor.spot(place(tile))+[0,0,EYE]),heading(np.array([x,0,z]))
    def unseen(self,floor,at):
        """A door that nobody sees, for a way that leads in only one direction."""
        door=floor.first+HIDDEN+len(floor.hidden);self.pane(BLANK);floor.hidden.append((door,at));return door
    def entrance(self,name):
        """Where somebody stands who comes into a floor from the land above, and the door behind them."""
        floor=self.floors[name];out=next((e for e in floor.exits if e.to is None),None)
        if not out:return None
        return out.door,*self.start(floor)
    def lead(self,door,gate=None):
        """What a door's reference says about the other side, and the triangle of the paths before it."""
        if door not in self.leads:return b''
        there,at,yaw=self.leads[door];return portal(there,at,yaw)+(sub('XNDP',P('<IHH',*gate,0)) if gate else b'')
    def outside(self,ids):
        """The passages of floors that lie on the land: the door in each, and the unseen ones that others lead to."""
        out=b''
        for floor in self.floors.values():
            if self.under(floor.name):continue
            for form,name,at,yaw in floor.panes:out+=ref(form,ids[name],at,yaw,persist=True,extra=self.lead(form))
            for form,at in floor.hidden:out+=ref(form,ids[self.pane(BLANK)],at,persist=True,flags=AWAY)
        return out
    def cells(self,ids,base_of,held):
        """Every room as a cell, and what the index of paths needs. ``base_of``: the form of a thing that stands somewhere. ``held``: what else is on a floor."""
        made={};sheets=[];doors={}
        for floor in self.rooms:
            cell=floor.first+CELL;serial=floor.first+LOOSE;loose=bytearray();fixed=bytearray(held.get(floor.name,b''));paths=Paths(floor.first+PATHS,cell,Level(SQUARES),cell);paths.town(floor.x,floor.origin,floor.middle,only=floor.inside)
            nav,sheet,gates=paths.room(floor.first+PATHS,cell,{e.door:e.at for e in floor.exits if e.door in self.leads});sheets.append(sheet);doors[sheet[0]]=tuple(gates);gate=lambda d:(sheet[0],gates[d]) if d in gates else None
            for name,at,yaw,scale,use in floor.refs:
                if use and use[0]=='door':form=use[1];fixed+=ref(form,ids[name],at,yaw,scale=round(scale,4),persist=True,extra=self.lead(form,gate(form)));continue
                form=use[-1] if use else serial;serial+=not use;one=ref(form,base_of(name,use,form),at,yaw,scale=1. if use and use[0]=='thing' else round(scale,4),persist=bool(use) and use[0]=='box')
                if use and use[0]=='box':fixed+=one
                else:loose+=one
            for form,name,at,yaw in floor.panes:fixed+=ref(form,ids[name],at,yaw,persist=True,extra=self.lead(form,gate(form)))
            for form,at in floor.hidden:fixed+=ref(form,ids[self.pane(BLANK)],at,persist=True,flags=AWAY)
            for form,at,yaw,kind,_ in floor.people:loose+=ref(serial,form,at,yaw,kind=kind,flags=self.folk.away(form));self.folk.refs[form]=serial;serial+=1
            for form,at in floor.lamps:loose+=ref(serial,form,at);serial+=1
            if serial>floor.first+ROOM:raise ValueError((floor.name,'too much stands there',serial-floor.first))
            made[cell]=rec('CELL',cell,sub('EDID',f'{self.key}{floor.x.name.replace("-","L")}')+sub('FULL',self.ways.names[floor.name])+sub('DATA',b'\1')+sub('XCLL',light(self.cave(floor))))+group(cell,6,group(cell,8,bytes(fixed))+group(cell,9,nav+bytes(loose)))
        return made,sheets,doors
    def cave(self,floor):
        """Whether a floor is mostly rock: its walls tell."""
        walls=[o['art'].replace('\\','/').rsplit('/',1)[-1].lower() for o in floor.x.objects if o['type']==3 and not re.match('block',o['art'].replace('\\','/').rsplit('/',1)[-1],re.I)];return sum(bool(re.match(r'ca\d',w)) for w in walls)*2>len(walls)
BLANK=Pane(np.zeros(3),np.array([0,0,1.]),1.,1.,False)

def light(cave):
    """The light that is everywhere in a room."""
    return (CAVE if cave else MADE)+P('<2f2i3f',*HAZE,0,0,.4,HAZE[1],1.)
