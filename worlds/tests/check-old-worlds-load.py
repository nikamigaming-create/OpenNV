"""Load the finished Fallout 1 and 2 worlds in the flat game, stand in them, save, load and cross their gates.

    python tests/check-old-worlds-load.py new-vegas build/old-worlds
    python tests/check-old-worlds-load.py ttw build/old-worlds
    python tests/check-old-worlds-load.py ttw build/old-worlds --waste
    python tests/check-old-worlds-load.py clean

The same finished mods serve both games. --waste adds The Waste and the extras that join the worlds to it.
Makes a Mod Organizer folder of its own out of links, so no profile, save or mod of the owner is touched. The game needs
a real window, because without the headset it cannot draw on a hidden desktop, but no key or mouse press: a script
inside it does everything and writes down what it finds. The game takes no input while its window is not in front, so
nobody walks by hand here: the player is dropped and has to land, and the people of the towns have to walk by themselves.
Start it from a terminal of its own: inside a packaged app the
game does not find Steam.
"""
import argparse
import json
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
import flat_game as flat
from flat_game import HERE,REPORT,ROOT,TICKS,WORLDS
from wastes.crosscountry import records as R

EXTRA=' - The Waste'
MENU=20                  # steps the main menu gets before the first journey
JOURNEY=22               # steps a new place gets to load and settle
DROP=300                 # units the player is let fall
FALL=8                   # steps that takes, and a moment more
SOFT=90                  # units between two landings on uneven ground
CELL=4096
SAVE='FCOldWorldsTest'
SAVED='FCOldWorldsSaved' # a mark that lives in the save itself: the first journey out of the main menu also counts as a load
NPC,CREATURE,STATIC=42,43,32

@dataclass(frozen=True)
class Look:
    """One line of the report: what was done, and the world one must then be in."""
    what:str
    world:str
    lands:bool=False     # whether the player has just been dropped
    crowd:bool=False     # whether people have to be there

def spots(world,mods,towns):
    """The squares of one world with the most people in them, far enough apart to be different towns."""
    raw=(mods/world.title/world.plugin).read_bytes();count={};own=None
    for tag,i,flags,at,size,where in R.records(raw,tops=(b'WRLD',)):
        if tag==b'WRLD' and R.text(dict(R.fields(R.body(raw,flags,at,size)))[b'EDID'])==world.key:own=i
        if tag==b'ACHR' and R.ui(where[1][1])==own:
            x,y=R.struct.unpack_from('<2f',dict(R.fields(R.body(raw,flags,at,size)))[b'DATA'])
            square=(int(x//CELL),int(y//CELL));count[square]=count.get(square,0)+1
    chosen=[]
    for x,y in sorted(count,key=count.get,reverse=True):
        if all(max(abs(a-x),abs(b-y))>5 for a,b in chosen):chosen.append((x,y))
        if len(chosen)==towns:break
    return chosen

class Script:
    """A list of steps, each at its own moment, as one function the game calls again and again."""
    def __init__(self,name,first):
        self.name,self.at,self.steps,self.looks=name,first,[],[]
    def do(self,*lines,wait):
        self.steps.append((self.at,lines))
        self.at+=wait
    def look(self,number,look):
        self.looks.append(look)
        self.do(f'let fcIn := player.GetInWorldspace {look.world}',f'Call (CompileScript "{HERE}/Say.txt") {number} fcIn',wait=2)
    def end(self,*lines):
        """The last step. The function is taken off the clock first, so that nothing is done twice."""
        self.do(flat.stop(self.name),*lines,wait=0)
    def text(self):
        rows=['float fcStep','float fcHigh','int fcIn','ref fcRadio','begin function {}',f'    let fcStep := 1 + player.AuxiliaryVariableGetFloat "*FC{self.name}"',f'    player.AuxiliaryVariableSetFloat "*FC{self.name}" fcStep']
        rows+=[f'    if fcStep > {MENU}',*('        '+l for l in flat.ANSWERED),'    endif']
        for at,lines in self.steps:rows+=[f'    if fcStep == {at}',*('        '+l for l in lines),'    endif']
        return '\n'.join(rows+['end',''])

SAY=f'''int fcNumber
int fcIn
int fcPeople
int fcBeasts
int fcThings
int fcWalking
ref fcWho
float fcX
float fcY
float fcZ
begin function {{fcNumber,fcIn}}
    let fcPeople := GetNumRefs {NPC} 2
    let fcBeasts := GetNumRefs {CREATURE} 2
    let fcThings := GetNumRefs {STATIC} 2
    let fcWho := GetFirstRef {NPC} 2
    while eval IsReference fcWho
        if eval fcWho.IsMoving
            let fcWalking += 1
        endif
        let fcWho := GetNextRef
    loop
    let fcX := player.GetPos X
    let fcY := player.GetPos Y
    let fcZ := player.GetPos Z
    WriteStringToFile "{REPORT}" 1 "%.0f in %.0f people %.0f walking %.0f beasts %.0f statics %.0f at %.0f %.0f %.0f" fcNumber fcIn fcPeople fcWalking fcBeasts fcThings fcX fcY fcZ
end
'''

def plan(worlds,mods,towns):
    """Two scripts: one from the main menu up to the save, one from the loaded save to the end."""
    before,after=Script('Before',MENU),Script('After',JOURNEY);number=0
    def look(script,*said,**kinds):
        nonlocal number
        script.look(number,Look(*said,**kinds));number+=1
    for world in worlds:
        for x,y in spots(world,mods,towns):
            before.do(f'Console "cow {world.key} {x} {y}"',wait=JOURNEY);look(before,f'arrive at {x} {y}',world.key,crowd=True)
            before.do(f'let fcHigh := {DROP} + player.GetPos Z','player.SetPos Z fcHigh',wait=FALL);look(before,f'land at {x} {y}',world.key,lands=True)
    before.do(f'player.AuxiliaryVariableSetFloat "{SAVED}" 1',f'Console "save {SAVE}"',wait=8);before.end(f'Console "load {SAVE}"')
    look(after,'load the save',worlds[-1].key)
    for world in worlds:
        k=world.key;road=k+'Road'
        after.do(f'player.MoveTo {k}Gate1Walk',wait=JOURNEY);look(after,'stand at the first gate','WastelandNV')
        for gate,there,what in ((1,road,'out of the Mojave'),(3,k,'into the old land'),(4,road,'back to the road'),(2,'WastelandNV','back to the Mojave')):
            after.do(f'player.MoveTo {k}Gate{gate}Walk',wait=6);after.do(f'let fcRadio := {k}Gate{gate}Walk','fcRadio.Activate player 1',wait=JOURNEY);look(after,'gate '+what,there)
    after.end(f'WriteStringToFile "{REPORT}" 1 "done"','Console "qqq"')
    return before,after

def numbers(line):
    """number, whether in the right world, people, how many of them walk, beasts, statics, x, y, z"""
    return [float(n) for n in re.findall(r'-?\d+',line)]

def named(line,looks):
    return line if line=='done' else f'{looks[int(numbers(line)[0])].world}: {looks[int(numbers(line)[0])].what} | {line}'

def judge(said,looks,saved):
    """Every place reached, in the right world, on its ground, with its people, some of them on the move."""
    rows={int(numbers(l)[0]):numbers(l) for l in said if l!='done'};faults=[];walking={}
    for number,look in enumerate(looks):
        name=f'{look.world}: {look.what}'
        if number not in rows:faults.append(name+' was not reached');continue
        _,inside,people,walkers,_,things,_,_,z=rows[number]
        if not inside:faults.append(name+' ended somewhere else')
        if things<1:faults.append(name+' is empty')
        if look.crowd and people<1:faults.append(name+' has nobody')
        if z<-20000:faults.append(name+' fell through the ground')
        if look.crowd or look.lands:walking[look.world]=walking.get(look.world,0)+walkers
        if look.lands and number-1 in rows and abs(z-rows[number-1][-1])>SOFT:faults.append(f'{name} was dropped from {rows[number-1][-1]:.0f} and came to rest at {z:.0f}')
    faults+=[f'nobody walks in {world}' for world,n in walking.items() if not n]
    if not saved:faults.append('no save was written')
    if 'done' not in said:faults.append('the game did not get to the end')
    return faults

def main():
    a=argparse.ArgumentParser(description=__doc__.splitlines()[0]);a.add_argument('target',choices=flat.MASTERS);a.add_argument('mods',type=Path);a.add_argument('--waste',action='store_true')
    a.add_argument('--world',choices=[v.key for v in WORLDS],help='only this one')
    a.add_argument('--towns',type=int,default=3);a.add_argument('--minutes',type=float,default=7);a.add_argument('--keep',action='store_true',help='leave the pictures and the test folder');a=a.parse_args()
    mods=a.mods.resolve();worlds=[v for v in WORLDS if (mods/v.title/v.plugin).is_file() and a.world in (None,v.key)]
    if not worlds:raise SystemExit(f'{mods} holds no finished world')
    if a.waste and a.target!='ttw':raise SystemExit('The Waste needs Tale of Two Wastelands')
    before,after=plan(worlds,mods,a.towns);looks=before.looks+after.looks
    ours={v.title:mods/v.title for v in worlds};plugins=[v.plugin for v in worlds]
    if a.waste:
        ours={**{v.title+EXTRA:mods/(v.title+EXTRA) for v in worlds},**ours,'The Waste':ROOT/'build/waste/Data'}
        plugins=['FCTheWaste.esp',*plugins,*(v.plugin.replace('.esp','Waste.esp') for v in worlds)]
    try:
        profile=flat.organizer(a.target,ours,plugins,{'Before':before.text(),'After':after.text(),'Say':SAY},{'gr_test':flat.clock('Before',TICKS),'ln_test':flat.clock('After',TICKS,SAVED)})
        shots=flat.HOME/'shots';shots.mkdir()
        def told(line,number):
            print(f'  {time.strftime("%H:%M:%S")} {named(line,looks)}',flush=True)
            flat.picture(shots/f'{a.target}-{number:02}.png')
        said=flat.play(a.target,a.minutes,told)
        saves=list((profile/'saves').rglob(SAVE+'*.fos'));print('  saves:',[f'{p.name} {p.stat().st_size>>10} KB' for p in saves]);faults=judge(said,looks,saves)
    finally:
        if not a.keep:flat.clean()
    print('faults:',faults or 'none');return not faults

if __name__=='__main__':
    if sys.argv[1:2]==['clean']:sys.exit(flat.clean())
    sys.exit(0 if main() else 1)
