"""The extra that joins a finished world to The Long Haul: python -m worlds.classic.waste_link fallout-1

Black Cable is a dead end in The Long Haul. With this extra the fence there has a way through, on foot or by car. The world
itself does not change: this is one small plugin and one script beside it. Whoever has the plugin has Tale of Two
Wastelands, so this is the only part of the builder that may lean on it.
"""
import math
import sys
import textwrap
from ..names import MAKER,ROAD
from ..crosscountry import records as R
from ..crosscountry.atlas import REGIONS,Surface
from ..crosscountry.records import ref,marker,group,children,records,fields,body,text
from . import by_number,california,gates,waiting
from .build import BOOKS,GATES,ground,join,payload,plugin
from .check import unknown
from .gates import Crossing,WASTE_PUSH,crossings
from .source import Land,output
from .target import BASE,BUILT,GAME,MASTERS,named

YARD=REGIONS[0]
ROAD_DATA=named('FC_ROAD',R.DATA)
CAR_ZONES={'FCF1':20,'FCF2':22}                     # what The Long Haul calls the road; the land behind it is one more
DRIVING=('UmDrivingVIIIb.esp','000ADE')           # the driving mod and its quest: by number, because a name nobody knows stops the whole script
BESIDE,DEEP,AHEAD=760,3600,-420                     # a car covers ten metres between two looks, so its gate is a deep strip

def extra(campaign):
    """The plugin's name and the folder it is made in."""
    esp=gates.link(BOOKS[campaign][0])
    return esp,BUILT/(campaign+'-waste')/'Data'

def yard(road):
    """Where the gate stands in Sandy Valley: sensor, where one arrives, the desk, the way out and the way in."""
    up=1 if road.first else -1;x,y=YARD.end_x,YARD.town_y;s=Surface(YARD);at=lambda a,b:(a,b,float(s.ground(a,b)))
    # One arrives on the valley's own road, facing down it. Facing back from the gate would point a car at the other world's gate.
    return at(x,y+up*2050),at(x-1100,y+up*240),at(x+430,y+up*1500),0 if up>0 else 180,270

def with_gate(waste,refs):
    """Sandy Valley as The Long Haul has it, with one more gate."""
    held={i:waste[p-24:p+n] for t,i,fl,p,n,path in records(waste) if i in (YARD.world,YARD.world+1)}
    return held[YARD.world]+group(YARD.world,1,held[YARD.world+1]+children(YARD.world+1,8,refs))

def gate(road,own,core):
    """The radio in Sandy Valley, its sign and its posts."""
    k=road.key;sensor,home,desk,out,face=yard(road);title=road.title+' to '+('the Hub and Southern California' if road.first else 'NCR and New California')
    refs=ref(own|0xb00,0x34,sensor,out,name=k+'GateYard',persist=True)+ref(own|0xb01,0x34,(home[0],home[1],home[2]+16),face,name=k+'GateYardHome',persist=True)
    refs+=ref(own|0xb02,own|0xa00,desk,out+180,name=k+'GateYardWalk',persist=True)+marker(own|0xb03,'Gate - '+title,(desk[0],desk[1],desk[2]+50),icon=3)
    refs+=ref(own|0xb04,gates.LAMP,(desk[0]+110,desk[1]+40,desk[2]),0,persist=True)+gates.posts(own|0xb05,sensor,out)
    return gates.pushed(k,WASTE_PUSH[0],own|0x900,core|0x800),gates.radio(k+'PanelYard',own|0xa00,own|0x900,title,gates.radio_model()),refs

def by_car(road,places):
    """Which gate the player's car stands in. ``places``: world, sensor, the way out, where one comes out, The Long Haul's number."""
    rows=''
    for n,(world,(x,y,_),out,name,dest,zone) in enumerate(places):
        a=math.radians(out);c,d=round(math.sin(a),5),round(math.cos(a),5)
        rows+=f'''{'if' if n==0 else 'elseif'} eval player.GetInWorldspace {world}
    let fcAhead := (fcX - ({x:.0f})) * ({c}) + (fcY - ({y:.0f})) * ({d})
    let fcAside := abs ((fcX - ({x:.0f})) * ({d}) - (fcY - ({y:.0f})) * ({c}))
    if eval fcAhead > {AHEAD} && fcAhead < {DEEP} && fcAside < {BESIDE}
        let fcSensor := {name}
        let fcDest := {dest}
        let fcNext := {zone}
    endif
'''
    # The road has a gate at each end, so the same world comes twice.
    return rows.replace(f'''elseif eval player.GetInWorldspace {road.world}''',f'''endif
if eval player.GetInWorldspace {road.world}''').rstrip()+'\nendif'

def watching(road,ways,sensor,out):
    """The running script that takes the place of the world's own one: the same radios, two more, and cars."""
    k=road.key;zone=CAR_ZONES[k];on_road=f'{k}Gate2Home';home=k+'GateYardHome'
    here,back=WASTE_PUSH
    more=(Crossing(here,YARD.key,k+'GateYardWalk',on_road),Crossing(back,road.world,k+'GateWasteWalk',home))
    zones={1:zone,2:-1,3:zone+1,4:zone,here:zone,back:1}
    numbers='\n'.join(f"{'if' if n==0 else 'elseif'} fcPush == {push}\n    let fcNext := {z}" for n,(push,z) in enumerate(zones.items()))+'\nendif'
    places=((YARD.key,sensor,out,k+'GateYard',on_road,zone),(road.world,ways[1][1],ways[1][4],k+'Gate2',home,1),
            (road.world,ways[2][1],ways[2][4],k+'Gate3',k+'Gate4Home',zone+1),(k,ways[3][1],ways[3][4],k+'Gate4',k+'Gate3Home',zone))
    # The Long Haul minds a trip that began in it. Whoever walked in from the Mojave is on no such trip.
    return f'''int fcHere
int fcPush
int fcNext
float fcAngle
float fcX
float fcY
float fcAhead
float fcAside
ref fcCar
ref fcSensor
ref fcDest
begin function {{}}
    set {k}Alive to 1
    if eval FCWLock || (player.GetDead) || FCWTrack == 0
        return
    endif
    if {k}GateWasteWalk.GetDisabled
        {k}GateWasteWalk.Enable
    endif
{textwrap.indent(gates.rolled(road),'    ')}
    let fcPush := {k}Action
    if fcPush
        set {k}Action to 0
{textwrap.indent(gates.used((*crossings(road),*more)),'        ')}
{textwrap.indent(numbers,'        ')}
        if eval !fcDest
            return
        endif
        if eval FCWActive || fcPush >= {here}
            Call (CompileScript "FCTheLongHaul/Move.txt") 0 fcNext fcDest 0
        else
            player.MoveTo fcDest
        endif
        return
    endif
    if eval !FCWActive || !(IsModLoaded "{DRIVING[0]}")
        return
    endif
    let fcCar := GetRefVariable "CurrentCarRef" (GetFormFromMod "{DRIVING[0]}" "{DRIVING[1]}")
    if eval !fcCar || !(IsFormValid fcCar) || !(IsReference fcCar)
        return
    endif
    if eval fcCar.GetDead || fcCar.GetDisabled
        return
    endif
    if eval (fcCar.GetVariable "Driving") != 3 || (fcCar.GetParentWorldspace) != (player.GetParentWorldspace)
        return
    endif
    let fcX := fcCar.GetPos X
    let fcY := fcCar.GetPos Y
{textwrap.indent(by_car(road,places),'    ')}
    if eval !fcDest
        return
    endif
    let fcAngle := abs ((fcCar.GetAngle Z) - (fcSensor.GetAngle Z))
    if eval fcAngle > 84 && fcAngle < 276
        return
    endif
    Call (CompileScript "FCTheLongHaul/Move.txt") 0 fcNext fcDest fcCar
end'''

def build(campaign):
    """One plugin and two scripts. The world must have been built already."""
    core_esp,key,title,_=BOOKS[campaign];esp,data=extra(campaign);data.mkdir(parents=True,exist_ok=True)
    if not (output(campaign)/core_esp).is_file():raise SystemExit(f'Build {campaign} first')
    waste=(ROAD_DATA/R.ESP).read_bytes()
    masters=(*(text(v) for t,i,fl,p,n,_ in records(waste) if t==b'TES4' for k,v in fields(body(waste,fl,p,n)) if k==b'MAST'),R.ESP,core_esp)
    core,own=len(masters)-1<<24,len(masters)<<24
    land=Land(campaign);road=california.Road(campaign);strip=california.Strip(road)
    ways=gates.spots(road,land,ground(land,key),strip,join(land,GATES[campaign])[[0,6]])
    script,panel,refs=gate(road,own,core);sensor,_,_,out,_=yard(road)
    made=b''.join(group(t,0,d) for t,d in (('SCPT',script),('ACTI',panel),('WRLD',with_gate(waste,refs))))
    (data/esp).write_bytes(plugin(made,0xc00,f'{MAKER} | {title}: a second way in, from {ROAD}. Needs Tale of Two Wastelands.',masters,flags=0))
    gates.save(data,'NVSE/Plugins/Scripts','ln_'+esp[:-4],gates.starter(esp,f'{road.title} and {ROAD}',key+'Waste'))
    gates.save(data,gates.UDF,key+'Waste',watching(road,ways,sensor,out))
    by_number.rewrite(data,tuple((f.name,f.read_bytes()) for f in (ROAD_DATA/R.ESP,output(campaign)/core_esp,data/esp)),(BASE,(GAME/'Data'/BASE).read_bytes()))
    waiting.follow(data,output(campaign))
    return check(campaign,waste,masters)

def check(campaign,waste,masters):
    """The masters in order, and every name the scripts call in one of the three plugins."""
    esp,data=extra(campaign);core_esp,key=BOOKS[campaign][:2];names=set()
    for raw in (waste,(output(campaign)/core_esp).read_bytes(),(data/esp).read_bytes()):
        names|={text(v).lower() for t,i,fl,p,n,_ in records(raw) for k,v in fields(body(raw,fl,p,n)) if k==b'EDID'}
    files={p.relative_to(data):p for p in data.rglob('*') if p.is_file()}
    lost=unknown(files,names,key.lower())
    print(f'  {esp}: {len(masters)} masters, names not found {sorted(lost)}',flush=True)
    return not lost and masters[-1]==core_esp and set(MASTERS)<=set(masters)

if __name__=='__main__':sys.exit(0 if build(sys.argv[1]) else 1)
