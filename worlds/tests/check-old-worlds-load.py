"""Load the finished Fallout 1 and 2 worlds in the flat game, stand in them, save, start again, load and cross their gates.

    python worlds/tests/check-old-worlds-load.py new-vegas D:/Mods
    python worlds/tests/check-old-worlds-load.py ttw D:/Mods
    python worlds/tests/check-old-worlds-load.py ttw D:/Mods --long-haul
    python worlds/tests/check-old-worlds-load.py clean

The same finished mods serve both games. --long-haul adds The Long Haul and the extras that join the worlds to it.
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
from worlds.crosscountry import records as R
from worlds.names import ROAD,ROAD_PLUGIN
from worlds.classic import by_number

EXTRA=f' to {ROAD}'
JOURNEY=22               # steps a new place gets to load and settle
OVER=60                  # units above somebody's feet, to come down beside them
DROP=300                 # units the player is let fall
FALL=8                   # steps that takes, and a moment more
SOFT=90                  # units one may land lower than before, on uneven ground. Higher is a roof
NPC,CREATURE,STATIC=42,43,32

@dataclass(frozen=True)
class Look:
    """One line of the report: what was done, and the world one must then be in."""
    what:str
    world:str
    lands:bool=False     # whether the player has just been dropped
    crowd:bool=False     # whether people have to be there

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
        rows+=['    '+l for l in flat.ANSWERED]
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
    """Two scripts, one for each start of the game: from the Mojave up to the save, and from the loaded save to the end."""
    before,after=Script('Before',2),Script('After',JOURNEY);number=0
    def look(script,*said,**kinds):
        nonlocal number
        script.look(number,Look(*said,**kinds));number+=1
    for world in worlds:
        for x,y,(east,north,high) in flat.towns(mods/world.title/world.plugin,world.key,towns):
            before.do(flat.travel(world.key,east,north,high+OVER),wait=JOURNEY);look(before,f'arrive at {x} {y}',world.key,crowd=True)
            before.do(f'let fcHigh := {DROP} + player.GetPos Z','player.SetPos Z fcHigh',wait=FALL);look(before,f'land at {x} {y}',world.key,lands=True)
    before.do('Autosave',wait=8);before.end(f'WriteStringToFile "{REPORT}" 1 "{flat.DONE}"')
    look(after,'load the save',worlds[-1].key)
    for world in worlds:
        k=world.key;road=k+'Road'
        after.do(f'player.MoveTo {k}Gate1Walk',wait=JOURNEY);look(after,'stand at the first gate','WastelandNV')
        for gate,there,what in ((1,road,'out of the Mojave'),(3,k,'into the old land'),(4,road,'back to the road'),(2,'WastelandNV','back to the Mojave')):
            after.do(f'player.MoveTo {k}Gate{gate}Walk',wait=6);after.do(f'let fcRadio := {k}Gate{gate}Walk','fcRadio.Activate player 1',wait=JOURNEY);look(after,'gate '+what,there)
    after.end(f'WriteStringToFile "{REPORT}" 1 "{flat.DONE}"')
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
        if look.lands and number-1 in rows and rows[number-1][-1]-z>SOFT:faults.append(f'{name} was dropped from {rows[number-1][-1]:.0f} and came to rest at {z:.0f}')
    faults+=[f'nobody walks in {world}' for world,n in walking.items() if not n]
    if not saved:faults.append('no save was written')
    if said.count(flat.DONE)<2:faults.append('the game did not get to the end')
    return faults

def main():
    a=argparse.ArgumentParser(description=__doc__.splitlines()[0]);a.add_argument('target',choices=flat.MASTERS);a.add_argument('mods',type=Path);a.add_argument('--long-haul',action='store_true')
    a.add_argument('--world',choices=[v.key for v in WORLDS],help='only this one')
    a.add_argument('--towns',type=int,default=3);a.add_argument('--minutes',type=float,default=7);a.add_argument('--keep',action='store_true',help='leave the pictures and the test folder');a=a.parse_args()
    mods=a.mods.resolve();worlds=[v for v in WORLDS if (mods/v.title/v.plugin).is_file() and a.world in (None,v.key)]
    if not worlds:raise SystemExit(f'{mods} holds no finished world')
    if a.long_haul and a.target!='ttw':raise SystemExit(f'{ROAD} needs Tale of Two Wastelands')
    before,after=plan(worlds,mods,a.towns);looks=before.looks+after.looks
    known=by_number.names([(v.plugin,(mods/v.title/v.plugin).read_bytes()) for v in worlds])
    ours={v.title:mods/v.title for v in worlds};plugins=[v.plugin for v in worlds]
    if a.long_haul:
        ours={**{v.title+EXTRA:mods/(v.title+EXTRA) for v in worlds},**ours,ROAD:R.DATA}
        plugins=[ROAD_PLUGIN,*plugins,*(v.plugin.replace('.esp','LongHaul.esp') for v in worlds)]
    try:
        begin,starts=flat.beginning('Before',TICKS);begins={'Before':before.text(),'Say':SAY,**begin},starts
        profile=flat.organizer(a.target,ours,plugins,*begins)
        shots=flat.HOME/'shots';shots.mkdir()
        def told(line,number):
            print(f'  {time.strftime("%H:%M:%S")} {named(line,looks)}',flush=True)
            flat.picture(shots/f'{a.target}-{number:02}.png')
        shelf=flat.Shelf(profile/'saves');said=flat.play(a.target,a.minutes/2,told);shelf.keep('first',0)
        press,starts=flat.resuming('After',TICKS);flat.scripts({'After':by_number.numbered(after.text(),known),'Say':SAY,**press},starts)
        def after_load(line,number):
            if line==flat.SWAP:shelf.lay('first',0)
            else:told(line,len(before.looks)+number)
        said+=[line for line in flat.play(a.target,a.minutes/2,after_load) if line!=flat.SWAP]
        saves=list((profile/'saves').rglob('*.fos'));print('  saves:',[f'{p.name} {p.stat().st_size>>10} KB' for p in saves]);faults=judge(said,looks,saves)
    finally:
        if not a.keep:flat.clean()
    print('faults:',faults or 'none');return not faults

if __name__=='__main__':
    if sys.argv[1:2]==['clean']:sys.exit(flat.clean())
    sys.exit(0 if main() else 1)
