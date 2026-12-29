"""Go through every door of the finished Fallout 1 or 2 rooms in the flat game, look round behind it, and open what opens.

    python worlds/tests/walk-old-rooms.py D:/code/OpenNV/local/worlds/built --world FCF1 --place "Vault 13" --pictures D:/some/folder

A script inside the game stands before each door that leads somewhere, uses it, and writes down where that led: the
right room, on its floor. In each room it then opens every door that moves. It pushes the button of every lift and rides to every floor. Start it from a terminal of its own: inside a
packaged app the game does not find Steam.
"""
import argparse
import math
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
import flat_game as flat
from flat_game import HERE,REPORT,TICKS,WORLDS
from worlds.classic.source import Land
from worlds.classic.lifts import SPOT
from worlds.classic.rooms import CELL
from worlds.classic.ways import ROOM,Ways,belonging
from worlds.crosscountry import records as R

ARRIVE=16                # steps a room gets to load and settle
TURN=4                   # steps after which a look round has been drawn
SWING=8                  # steps a door gets to open: the vault's own takes its time
LOOKS=(0,120,240)        # degrees to the right of where one arrives
SOFT=60                  # units one may stand above or below the spot where a door puts one down
OPEN=1                   # what the game says of an open door
BUTTON='button'          # what a line about a lift's button is known by

@dataclass(frozen=True)
class Door:
    form:int
    cell:int                                         # the room it is in, or nothing on the land
    there:int=0                                      # the door behind it, if it leads somewhere
    at:tuple=()                                      # where it puts one down

def doors(plugin,floors):
    """All doors of some floors: those that lead somewhere, and those that only open."""
    raw=Path(plugin).read_bytes();kinds=set();leading={};moving=[]
    own=lambda form:any(first<=form<first+ROOM for first in floors)
    for tag,i,flags,at,size,where in R.records(raw,tops=(b'DOOR',b'CELL',b'WRLD')):
        if tag==b'DOOR':kinds.add(i)
        if tag!=b'REFR' or flags&0x800:continue
        said=dict(R.fields(R.body(raw,flags,at,size)));cell=R.ui(where[3][1]) if where[0][1]==b'CELL' else 0
        if b'XTEL' in said:
            there,*spot=R.struct.unpack_from('<I3f',said[b'XTEL'])
            if own(i) or own(there):leading[i]=Door(i,cell,there,tuple(spot))
        elif R.ui(said[b'NAME']) in kinds and own(i):moving.append(Door(i,cell))
    return leading,moving

@dataclass(frozen=True)
class Ride:
    """One stop of a lift."""
    call:str                                         # the function that takes the player to a floor
    stop:int
    button:int
    cell:int
    at:tuple

def rides(plugin,key,ways,floors):
    """Every stop of the lifts between some floors, and where one gets out."""
    landings={}
    raw=Path(plugin).read_bytes()
    for tag,i,flags,at,size,where in R.records(raw,tops=(b'CELL',)):
        if tag==b'REFR':landings[i]=R.struct.unpack_from('<3f',dict(R.fields(R.body(raw,flags,at,size)))[b'DATA'])
    for n,(line,stops) in enumerate(sorted((l,s) for l,s in ways.lines.items() if any(f in floors for f,_,_ in s))):
        for stop,(floor,_,_) in enumerate(stops):
            first=ways.numbers[floor];yield Ride(f'{key}Lift{line}',stop,first+SPOT+2*n,first+CELL,landings[first+SPOT+2*n+1])

def named(plugin,form):return f'(GetFormFromMod "{plugin}" "{form&0xffffff:06X}")'

SAY=f'''int fcNumber
ref fcCell
ref fcDoor
int fcIn
int fcOpen
int fcAsks
float fcX
float fcY
float fcZ
begin function {{fcNumber,fcCell,fcDoor}}
    if eval fcCell
        let fcIn := (player.GetParentCell) == fcCell
    else
        let fcIn := (player.IsInInterior) == 0
    endif
    if eval fcDoor
        let fcOpen := fcDoor.GetOpenState
    endif
    let fcAsks := MenuMode {flat.BOX}
    let fcX := player.GetPos X
    let fcY := player.GetPos Y
    let fcZ := player.GetPos Z
    WriteStringToFile "{REPORT}" 1 "%.0f in %.0f open %.0f asks %.0f at %.0f %.0f %.0f" fcNumber fcIn fcOpen fcAsks fcX fcY fcZ
end
'''

def plan(plugin,leading,moving,lifts=()):
    """The steps of the walk, and what each line of the report has to say."""
    steps=[];looks=[];at=2
    def do(wait,*lines):
        nonlocal at
        steps.append((at,*lines,'if IsPC1stPerson == 0','    ToggleFirstPerson 1','endif'));at+=wait
    def look(cell,door,what,want):
        do(1,f'let fcCell := {named(plugin,cell) if cell else 0}',f'let fcDoor := {named(plugin,door) if door else 0}',f'Call (CompileScript "{HERE}/Say.txt") {len(looks)} fcCell fcDoor');looks.append((what,want))
    seen=set()
    def explore(cell,name):
        """Look round a room and open its doors, the first time one is there."""
        if cell in seen:return
        seen.add(cell)
        for turn in LOOKS[1:]:do(TURN,f'let fcTurn := {LOOKS[1]} + player.GetAngle Z','player.SetAngle Z fcTurn');look(cell,0,f'look {turn} behind {name}',None)
        for m in [m for m in moving if cell and m.cell==cell]:
            do(TURN,f'let fcDoor := {named(plugin,m.form)}','player.MoveTo fcDoor 0 -120 0');do(SWING,f'let fcDoor := {named(plugin,m.form)}',f'if eval (fcDoor.GetOpenState) != {OPEN}','    fcDoor.Activate player 1','endif');look(cell,m.form,f'open {m.form&0xffffff:06x}',m)
    for d in leading.values():
        behind=leading[d.there].cell if d.there in leading else 0;name=f'{d.form&0xffffff:06x}'
        do(ARRIVE,f'let fcDoor := {named(plugin,d.form)}','player.MoveTo fcDoor');do(ARRIVE,f'let fcDoor := {named(plugin,d.form)}','fcDoor.Activate player 1');look(behind,0,f'through {name}',d);explore(behind,name)
    for r in lifts:
        name=f'{r.call} stop {r.stop}';do(ARRIVE,f'Call (CompileScript "FCWorlds/{r.call}.txt") {r.stop}');look(r.cell,0,name,r);explore(r.cell,name)
        do(ARRIVE,f'Call (CompileScript "FCWorlds/{r.call}.txt") {r.stop}');do(SWING,f'let fcDoor := {named(plugin,r.button)}','fcDoor.Activate player 1');do(1,f'let fcDoor := {named(plugin,r.button)}',f'Call (CompileScript "{HERE}/Say.txt") {len(looks)} 0 fcDoor');looks.append((name+' button',BUTTON));do(1);do(2,'CloseActiveMenu')
    do(2,flat.stop('Walk'),f'WriteStringToFile "{REPORT}" 1 "{flat.DONE}"','Console "qqq"')
    return steps,looks,at*TICKS/60

def script(steps):
    text=flat.timed('Walk',steps,1+max(s[0] for s in steps))      # the messages here are what the test looks for
    return text.replace('int fcPlace','float fcTurn\nref fcCell\nref fcDoor')

def judge(said,looks):
    """Every door led to the room it names, onto its floor, and every other door stands open."""
    rows={int(n[0]):n for n in ([float(v) for v in re.findall(r'-?\d+',l)] for l in said if l!=flat.DONE)};faults=[]
    for n,(what,want) in enumerate(looks):
        if n not in rows:faults.append(what+': never came to that');continue
        _,inside,open_,asks,x,y,z=rows[n]
        if want is None:continue
        if want==BUTTON:
            if not asks:faults.append(what+' asks nothing')
        elif isinstance(want,Ride) or want.there:
            if not inside:faults.append(what+' led somewhere else')
            if math.dist((x,y),want.at[:2])>SOFT*3 or abs(z-want.at[2])>SOFT:faults.append(f'{what}: came to {x:.0f} {y:.0f} {z:.0f} instead of {[round(v) for v in want.at]}')
        elif open_!=OPEN:faults.append(f'{what}: does not open ({open_:.0f})')
    return faults

def main():
    a=argparse.ArgumentParser(description=__doc__.splitlines()[0]);a.add_argument('built',type=Path);a.add_argument('--world',choices=[v.key for v in WORLDS],default='FCF1');a.add_argument('--place',required=True)
    a.add_argument('--minutes',type=float,default=12);a.add_argument('--pictures',type=Path);a=a.parse_args()
    campaign={'FCF1':'fallout-1','FCF2':'fallout-2'}[a.world];world=next(v for v in WORLDS if v.key==a.world);data=(a.built/campaign/'Data').resolve()
    ways=Ways(campaign);floors=belonging(campaign,Land(campaign).said['places'],ways)[a.place];leading,moving=doors(data/world.plugin,{ways.numbers[f] for f in floors});lifts=[*rides(data/world.plugin,a.world,ways,floors)]
    steps,looks,seconds=plan(world.plugin,leading,moving,lifts);print(f'{len(leading)} doors that lead somewhere, {len(moving)} that open, {len(lifts)} stops of lifts, {seconds/60:.1f} minutes',flush=True)
    try:
        begin,starts=flat.beginning('Walk',TICKS,(Path(world.plugin).stem,));flat.organizer('new-vegas',{world.title:data},[world.plugin],{'Walk':script(steps),'Say':SAY,**begin},starts)
        def told(line,number):
            what=looks[int(line.split()[0])][0];print(f'  {time.strftime("%H:%M:%S")} {what} | {line}',flush=True)
            if a.pictures:a.pictures.mkdir(parents=True,exist_ok=True);flat.picture(a.pictures/f'{number:03} {what}.jpg')
        said=flat.play('new-vegas',a.minutes,told)
    finally:flat.clean()
    faults=judge(said,looks)+([] if said[-1:]==[flat.DONE] else ['the game did not get to the end']);print('faults:',*(faults or ['none']),sep='\n  ');return not faults

if __name__=='__main__':sys.exit(0 if main() else 1)
