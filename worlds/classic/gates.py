"""Four gates for each optional world, and the few short functions that run them.

A road radio in the Mojave <-> the California road <-> the old land. It is walked. Nothing here exists unless the
world is switched on, and nothing asks for more than New Vegas. ``waste_link`` adds a second way in, by car, for those
who have The Long Haul: for that the road holds one more radio, which stays away until the extra shows it.
"""
import math,textwrap
from dataclasses import dataclass
from pathlib import Path
from ..names import ROAD
from ..crosscountry import records as R
from ..crosscountry.records import sub,rec,ref,marker,glob
from ..crosscountry.dialogue import assign
from ..crosscountry.survey import parent,world_parents
from .california import GATE,SPOTS
from .. import options
from .target import sources
SCRIPTS=Path(R.__file__).with_name('scripts')
UDF='NVSE/user_defined_functions/FCWorlds'
RADIO=0xe7953
LAMP,POST=0x1dd62,0xbe80b
AWAY=0x800                                          # a reference that is not there until a script shows it
NEAR=420
OPTIONS=0xc10                                        # the first of three forms for the page in the Mod Configuration Menu

@dataclass(frozen=True)
class Gate:
    """A flat place beside an old road out of the Mojave."""
    sensor:tuple
    home:tuple      # where one arrives
    desk:tuple
    out:int         # the way out, in degrees

MOJAVE='WastelandNV'
MOJAVE_GATES={'FCF1':Gate((-60120,-13544,7000),(-60800,-13152,7064),(-60210,-13112,7018),120),    # Jean, where the interstate leaves for California
              'FCF2':Gate((-68400,23184,8992),(-68400,22400,9120),(-68035,22690,9030),0)}          # the west pass above Goodsprings
WASTE_PUSH=(5,6)                                    # the extra's two radios: in The Long Haul, and on the road

@dataclass(frozen=True)
class Crossing:
    """One way through a gate: which radio, in which of the worlds, and where one comes out."""
    push:int
    world:str
    desk:str
    dest:str

def crossings(road):
    """What each radio of the core does."""
    k=road.key
    return tuple(Crossing(n,world,f'{k}Gate{n}Walk',f'{k}Gate{to}Home') for n,world,to in ((1,MOJAVE,2),(2,road.world,1),(3,road.world,4),(4,k,3)))

def road_radio(road,strip):
    """Where the extra's radio stands on the road: on the far side of the way to the Mojave."""
    x=GATE-700;y=road.way(x,0)-520
    return x,y,float(strip.z(x,y))

def spots(road,land,g,strip,entry):
    """World, sensor, where one arrives, the desk, and the name of the way out."""
    old='the Hub and Southern California' if road.first else 'NCR and New California'
    ex,ey=land.world(entry[0]);nx,ny=land.world(entry[1]);a=math.atan2(ny-ey,nx-ex);c,n=math.cos(a),math.sin(a);inward=(90-math.degrees(a))%360;f=lambda u,v:(ex+c*u-n*v,ey+n*u+c*v);lz=lambda p:(*p,float(g.z(*p)))
    r=lambda u,v:(u,road.way(u,0)+v,float(strip.z(u,road.way(u,0)+v)))
    there=MOJAVE_GATES[road.key]
    return ((MOJAVE,there.sensor,there.home,there.desk,there.out,(there.out+180)%360,road.title+' to '+old),
            (road.world,r(GATE,0),r(GATE-1500,0),r(GATE-700,520),90,270,'the Mojave'),
            (road.world,r(-GATE,0),r(-GATE+1500,0),r(-GATE+700,520),270,90,old[0].upper()+old[1:]),
            (road.key,lz(f(0,0)),lz(f(1500,0)),lz(f(700,520)),(inward+180)%360,inward,road.title+' to the Mojave'))

def radio_model():
    """The box and the model of New Vegas's own road radio."""
    for src in sources():
        for i,row in src.named(b'ACTI'):
            if i==RADIO:model=dict(row)
    return model

def radio(name,form,script,title,model):
    return rec('ACTI',form,sub('EDID',name)+sub('OBND',model[b'OBND'])+sub('FULL','On foot - '+title)+sub('MODL',model[b'MODL'])+sub('SCRI',script))

def pushed(k,n,form,action):
    """The script of a radio: it says which one was used, and the running script does the rest."""
    name=f'{k}Push{n}'
    return rec('SCPT',form,sub('EDID',name)+assign(k+'Action',action,n,event=name))

def posts(first,sensor,out):
    """Four posts across the way out, two on each side."""
    a=math.radians(out);side=(math.cos(a),-math.sin(a))
    return b''.join(ref(first+m,POST,(sensor[0]+side[0]*v,sensor[1]+side[1]*v,sensor[2]),out+90,persist=True) for m,v in enumerate((-620,-460,460,620)))

NAVARRO=0x167f11
def landmark(road,first,way,g):
    """What stands before whoever comes into Fallout 2's land: a vertibird of Navarro, down beside the road."""
    if road.first:return b''
    (x,y,_),face=way[1],way[5];a=math.radians(face);s,c=math.sin(a),math.cos(a);at=lambda ahead,right:(x+s*ahead+c*right,y+c*ahead-s*right)
    ground=lambda p,up=0:(*p,min(float(g.z(p[0]+u,p[1]+v)) for u in (-350,0,350) for v in (-350,0,350))+up)
    return ref(first,NAVARRO,ground(at(1900,-1250),-40),face+38,persist=True)+ref(first+1,LAMP,ground(at(1500,-560)),0,persist=True)

def records(road,ways,own,strip,g):
    """Globals, scripts, switches, and the references each world must hold."""
    k=road.key;model=radio_model();action=own|0x800
    variables=glob(k+'Action',action)+glob(k+'Here',own|0x801)+glob(k+'Trip',own|0x802,0,'l')+glob(k+'Slide',own|0x803)+b''.join(glob(f'{k}Spot{n}',own|0x810+n) for n in range(len(SPOTS)))
    scripts=acts=b'';held={}
    for n,(world,sensor,home,desk,out,face,title) in enumerate(ways):
        scripts+=pushed(k,n+1,own|0x900+n,action)
        acts+=radio(f'{k}Panel{n+1}',own|0xa00+n,own|0x900+n,title,model)
        b=own|0xb00+16*n;gate=f'{k}Gate{n+1}';data=ref(b,0x34,sensor,out,name=gate,persist=True)+ref(b+1,0x34,(home[0],home[1],home[2]+16),face,name=gate+'Home',persist=True)+ref(b+2,own|0xa00+n,desk,out+180,name=gate+'Walk',persist=True)
        data+=marker(b+3,'Gate - '+title,(desk[0],desk[1],desk[2]+50),icon=3)+ref(b+4,LAMP,(desk[0]+110,desk[1]+40,desk[2]),0,persist=True)
        # The Mojave keeps its own roadside as it is.
        if world!=MOJAVE:data+=posts(b+5,sensor,out)
        held[world]=held.get(world,b'')+data
    held[road.key]+=landmark(road,own|0xb39,ways[3],g)
    push=WASTE_PUSH[1]
    scripts+=pushed(k,push,own|0x910,action)
    acts+=radio(f'{k}PanelWaste',own|0xa10,own|0x910,'Sandy Valley and '+ROAD,model)
    held[road.world]+=ref(own|0xb80,own|0xa10,road_radio(road,strip),270,name=k+'GateWasteWalk',persist=True,flags=AWAY)
    return variables,scripts,acts,parent(R.NV,world_parents(sources()),held.pop(MOJAVE)),held

def save(data,folder,name,text):
    """One script, short enough for the game to read."""
    path=data/folder/(name+'.txt');path.parent.mkdir(parents=True,exist_ok=True);made=textwrap.dedent(text).strip()
    if len(made)>24000 or any(len(l)>440 for l in made.splitlines()):raise ValueError(name)
    path.write_bytes((made+'\n').replace('\n','\r\n').encode('cp1252'))

def starter(esp,title,script,unless=''):
    """What the game runs once a save is loaded: it sets the running script going."""
    alone=f' && !(IsModLoaded "{unless}")' if unless else ''
    return f'''
if eval (IsModLoaded "{esp}"){alone}
    ref tracker = CompileScript "FCWorlds/{script}.txt"
    if eval IsFormValid tracker
        SetGameMainLoopCallback tracker 1 2 9
        PrintToConsole "{title} - ready"
    else
        PrintToConsole "{script} did not compile"
    endif
endif'''

def link(esp):
    """The name of the extra that joins a world to The Long Haul."""
    return esp.replace('.esp','LongHaul.esp')

def used(crossing_list):
    """Which radio was pushed, as the running script asks it."""
    rows=(f'''{'if' if n==0 else 'elseif'} eval fcPush == {c.push} && (player.GetInWorldspace {c.world}) && (player.GetDistance {c.desk}) < {NEAR}
    let fcDest := {c.dest}''' for n,c in enumerate(crossing_list))
    return '\n'.join(rows)+'\nendif'

def rolled(road):
    """A new look for the road each time somebody comes onto it."""
    k=road.key
    return f'''let fcHere := player.GetInWorldspace {road.world}
if {k}Here != fcHere
    set {k}Here to fcHere
    if fcHere
        Call (CompileScript "FCWorlds/{k}Roll.txt")
    endif
endif'''

def functions(road,scene,data,esp):
    k=road.key
    save(data,UDF,'Reinforce',(SCRIPTS/'Reinforce.txt').read_text(encoding='cp1252'))
    save(data,'NVSE/Plugins/Scripts','ln_'+esp[:-4],starter(esp,road.title,k+'Main',link(esp))+options.begin(esp,OPTIONS,f'FCWorlds/{k}Options.txt'))
    save(data,UDF,k+'Options',options.page(esp,k))
    save(data,UDF,k+'Main',f'''int fcHere
int fcPush
ref fcDest
begin function {{}}
    set {k}Alive to 1
    if eval player.GetDead
        return
    endif
{textwrap.indent(rolled(road),'    ')}
    if {k}Lift
        Call (CompileScript "FCWorlds/{k}Lift.txt")
    endif
    let fcPush := {k}Action
    if fcPush
        set {k}Action to 0
{textwrap.indent(used(crossings(road)),'        ')}
        if eval fcDest
            player.MoveTo fcDest
        endif
    endif
end''')
    roll=f'''int fcPick
begin function {{}}
    let {k}Trip := {k}Trip + 1
    let fcPick := ((GetRandomPercent) + 5 * {k}Trip) % 3
    if eval {k}Trip > 1 && fcPick == {k}Slide
        let fcPick := (fcPick + 1 + ((GetRandomPercent) % 2)) % 3
    endif
    let {k}Slide := fcPick
'''
    for n in (0,1):roll+=f'    if {k}Slide == {n}\n        {k}Slide{n}M.Enable\n    else\n        {k}Slide{n}M.Disable\n    endif\n'
    for n in range(len(SPOTS)):
        roll+=f'''    let fcPick := ((GetRandomPercent) + {7+n} * {k}Trip) % 4
    if eval {k}Trip > 1 && fcPick == {k}Spot{n}
        let fcPick := (fcPick + 1 + ((GetRandomPercent) % 3)) % 4
    endif
    let {k}Spot{n} := fcPick
    Call (CompileScript "FCWorlds/{k}Spot{n}.txt") fcPick
'''
        spot='int fcPick\nint fcOn\nbegin function {fcPick}\n'
        for v in range(4):spot+=f'    if fcPick == {v}\n        {k}Spot{n}V{v}.Enable\n    else\n        {k}Spot{n}V{v}.Disable\n    endif\n'
        for g,name in scene.actors:
            if g.startswith(f'{k}Spot{n}V'):spot+=f'    let fcOn := fcPick == {g[-1]} && !{k}{options.CALM.name}\n    Call (CompileScript "FCWorlds/Reinforce.txt") {name} {name}Home fcOn\n'
        save(data,UDF,f'{k}Spot{n}',spot+'end')
    for c in scene.crates:roll+=f'    let fcPick := GetRandomPercent\n    Call (CompileScript "FCWorlds/{k}Fill.txt") {c} fcPick\n'
    roll+=f'''    if {k}{options.QUIET.name}
        return
    endif
    if {k}Slide == 0
        MessageEx "{road.title}. The hill is down across the cut. Take the lake track."
    elseif {k}Slide == 1
        MessageEx "{road.title}. Wrecks across the lake track. Stay on the interstate."
    else
        MessageEx "{road.title}. Both ways are open today."
    endif
end'''
    save(data,UDF,k+'Roll',roll)
    save(data,UDF,k+'Fill','''
ref fcBox
int fcRoll
int fcCount
begin function {fcBox,fcRoll}
    let fcCount := 1 + (fcRoll % 3)
    if fcRoll < 25
        fcBox.AddItem WaterPurified fcCount 1
    elseif fcRoll < 45
        fcBox.AddItem Stimpak 1 1
    elseif fcRoll < 65
        fcBox.AddItem SpareParts fcCount 1
    elseif fcRoll < 80
        let fcCount := 12 + (fcRoll % 5) * 6
        fcBox.AddItem Ammo10mm fcCount 1
    else
        let fcCount := 8 + (fcRoll - 80) * 3
        fcBox.AddItem Caps001 fcCount 1
    endif
end''')
