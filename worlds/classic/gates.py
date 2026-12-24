"""Four gates for each optional world, and the few short functions that run them.

Black Cable is a dead end in The Waste. With an add-on installed the fence there has a way through:
Sandy Valley <-> the California road <-> the old land. Nothing here exists unless the add-on is loaded.
"""
import math,textwrap
from ..crosscountry import records as R
from ..crosscountry.records import sub,rec,ref,marker,group,children,glob
from ..crosscountry.dialogue import assign
from ..crosscountry.atlas import REGIONS,Surface
from .california import GATE,SPOTS,FIRE,ROADBLOCK
YARD=REGIONS[0]

def spots(road,land,g,strip,entry):
    """World, sensor, where one arrives, the desk, and the name of the way out."""
    up=1 if road.first else -1;x,y=YARD.end_x,YARD.town_y;s=Surface(YARD);z=lambda a,b:float(s.ground(a,b));old='the Hub and Southern California' if road.first else 'NCR and New California'
    # One arrives on Sandy Valley's own road, facing down it. Facing back from the gate would point a car at the other game's gate.
    ex,ey=land.world(entry[0]);nx,ny=land.world(entry[1]);a=math.atan2(ny-ey,nx-ex);c,n=math.cos(a),math.sin(a);inward=(90-math.degrees(a))%360;f=lambda u,v:(ex+c*u-n*v,ey+n*u+c*v);lz=lambda p:(*p,float(g.z(*p)))
    r=lambda u,v:(u,road.way(u,0)+v,float(strip.z(u,road.way(u,0)+v)))
    return ((YARD.key,(x,y+up*2050,z(x,y+up*2050)),(x-1100,y+up*240,z(x-1100,y+up*240)),(x+430,y+up*1500,z(x+430,y+up*1500)),0 if up>0 else 180,270,road.title+' to '+old),
            (road.world,r(GATE,0),r(GATE-1500,0),r(GATE-700,520),90,270,'Sandy Valley and The Waste'),
            (road.world,r(-GATE,0),r(-GATE+1500,0),r(-GATE+700,520),270,90,old[0].upper()+old[1:]),
            (road.key,lz(f(0,0)),lz(f(1500,0)),lz(f(700,520)),(inward+180)%360,inward,road.title+' to The Waste'))

def records(road,ways,own,number):
    """Globals, scripts, switches, and the references each world must hold."""
    k=road.key;raw=(R.DATA/R.ESP).read_bytes();model={}
    for src in R.sources():
        for i,row in src.named(b'ACTI'):
            if i==0xe7953:model=dict(row)
    variables=glob(k+'Action',own|0x800)+glob(k+'Here',own|0x801)+glob(k+'Trip',own|0x802,0,'l')+glob(k+'Slide',own|0x803)+b''.join(glob(f'{k}Spot{n}',own|0x810+n) for n in range(len(SPOTS)))
    scripts=acts=b'';held={}
    for n,(world,sensor,home,desk,out,face,title) in enumerate(ways):
        name=f'{k}Push{n+1}';scripts+=rec('SCPT',own|0x900+n,sub('EDID',name)+assign(k+'Action',own|0x800,n+1,event=name))
        acts+=rec('ACTI',own|0xa00+n,sub('EDID',f'{k}Panel{n+1}')+sub('OBND',model[b'OBND'])+sub('FULL','On foot - '+title)+sub('MODL',model[b'MODL'])+sub('SCRI',own|0x900+n))
        b=own|0xb00+16*n;gate=f'{k}Gate{n+1}';data=ref(b,0x34,sensor,out,name=gate,persist=True)+ref(b+1,0x34,(home[0],home[1],home[2]+16),face,name=gate+'Home',persist=True)+ref(b+2,own|0xa00+n,desk,out+180,name=gate+'Walk',persist=True)
        data+=marker(b+3,'Gate - '+title,(desk[0],desk[1],desk[2]+50),icon=3)+ref(b+4,0x1dd62,(desk[0]+110,desk[1]+40,desk[2]),0,persist=True)
        a=math.radians(out);side=(math.cos(a),-math.sin(a))
        for m,v in enumerate((-620,-460,460,620)):data+=ref(b+5+m,0xbe80b,(sensor[0]+side[0]*v,sensor[1]+side[1]*v,sensor[2]),out+90,persist=True)
        held[world]=held.get(world,b'')+data
    got={i:raw[p-24:p+n] for t,i,fl,p,n,path in R.records(raw) if i in (YARD.world,YARD.world+1)}
    yard=got[YARD.world]+group(YARD.world,1,got[YARD.world+1]+children(YARD.world+1,8,held.pop(YARD.key)))
    return variables,scripts,acts,yard,held

def functions(road,scene,data,esp,ways):
    k=road.key
    def save(folder,name,text):
        path=data/folder/(name+'.txt');path.parent.mkdir(parents=True,exist_ok=True);made=textwrap.dedent(text).strip()
        if len(made)>24000 or any(len(l)>440 for l in made.splitlines()):raise ValueError(name)
        path.write_bytes((made+'\n').replace('\n','\r\n').encode('cp1252'))
    here='FCWorlds';udf='NVSE/user_defined_functions/'+here
    save('NVSE/Plugins/Scripts','ln_'+esp[:-4],f'''
if IsModLoaded "{esp}"
    ref tracker = CompileScript "{here}/{k}Main.txt"
    if eval IsFormValid tracker
        SetGameMainLoopCallback tracker 1 2 9
        PrintToConsole "{road.title} - ready"
    else
        PrintToConsole "{k} main loop did not compile"
    endif
endif''')
    link=(2,1,4,3);zone=(1,20 if road.first else 22)
    near='\n'.join(f'''    {'if' if n==0 else 'elseif'} eval fcHere == {(1,2,2,3)[n]} && (fcWho.GetDistance {k}Gate{n+1}{{}}) < {{}}
        let fcGate := {n+1}
        let fcSensor := {k}Gate{n+1}
        let fcDest := {k}Gate{link[n]}Home
        let fcNext := {(zone[1],1,zone[1]+1,zone[1])[n]}''' for n in range(4))+'\n    endif'
    # A car can cover ten metres between two looks, so its gate is a deep strip over the whole road, not a point.
    cars=''
    for n,(_,(x,y,_z),_home,_desk,out,_face,_title) in enumerate(ways):
        a=math.radians(out);c,d=round(math.sin(a),5),round(math.cos(a),5)
        cars+=f'''    {'if' if n==0 else 'elseif'} fcHere == {(1,2,2,3)[n]}
        let fcAhead := (fcX - ({x:.0f})) * ({c}) + (fcY - ({y:.0f})) * ({d})
        let fcAside := abs ((fcX - ({x:.0f})) * ({d}) - (fcY - ({y:.0f})) * ({c}))
        if eval fcAhead > -420 && fcAhead < 3600 && fcAside < 760
            let fcGate := {n+1}
            let fcSensor := {k}Gate{n+1}
            let fcDest := {k}Gate{link[n]}Home
            let fcNext := {(zone[1],1,zone[1]+1,zone[1])[n]}
        endif
    endif
'''
    cars=cars.replace('    endif\n    elseif','    endif\n    if').rstrip()
    save(udf,k+'Main',f'''int fcHere
int fcGate
int fcNext
int fcPush
float fcAngle
float fcX
float fcY
float fcAhead
float fcAside
ref fcWho
ref fcCar
ref fcSensor
ref fcDest
begin function {{}}
    if eval FCWLock || (player.GetDead) || FCWTrack == 0
        return
    endif
    if eval player.GetInWorldspace {YARD.key}
        let fcHere := 1
    elseif eval player.GetInWorldspace {road.world}
        let fcHere := 2
    elseif eval player.GetInWorldspace {k}
        let fcHere := 3
    endif
    if {k}Here != fcHere
        set {k}Here to fcHere
        if fcHere == 2
            Call (CompileScript "{here}/{k}Roll.txt")
        endif
    endif
    if eval !fcHere
        return
    endif
    let fcPush := {k}Action
    if fcPush
        set {k}Action to 0
        let fcWho := player
{textwrap.indent(near.replace('{}','Walk',1).replace('Gate2{}','Gate2Walk').replace('Gate3{}','Gate3Walk').replace('Gate4{}','Gate4Walk').replace('{}','420'),'    ')}
        if eval fcGate == fcPush
            Call (CompileScript "FCTheWaste/Move.txt") 0 fcNext fcDest 0
        endif
        return
    endif
    if eval !(IsModLoaded "UmDrivingVIIIb.esp")
        return
    endif
    let fcCar := GetRefVariable "CurrentCarRef" UmDriveQuest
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
{cars}
    if eval !fcGate
        return
    endif
    let fcAngle := abs ((fcCar.GetAngle Z) - (fcSensor.GetAngle Z))
    if eval fcAngle > 84 && fcAngle < 276
        return
    endif
    Call (CompileScript "FCTheWaste/Move.txt") 0 fcNext fcDest fcCar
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
        roll+=f'''    let fcPick := ((GetRandomPercent) + FCWSeed + {7+n} * {k}Trip) % 4
    if eval {k}Trip > 1 && fcPick == {k}Spot{n}
        let fcPick := (fcPick + 1 + ((GetRandomPercent) % 3)) % 4
    endif
    let {k}Spot{n} := fcPick
    Call (CompileScript "{here}/{k}Spot{n}.txt") fcPick
'''
        spot='int fcPick\nint fcOn\nbegin function {fcPick}\n'
        for v in range(4):spot+=f'    if fcPick == {v}\n        {k}Spot{n}V{v}.Enable\n    else\n        {k}Spot{n}V{v}.Disable\n    endif\n'
        for g,name in scene.actors:
            if g.startswith(f'{k}Spot{n}V'):spot+=f'    let fcOn := fcPick == {g[-1]}\n    Call (CompileScript "FCTheWaste/Reinforce.txt") {name} {name}Home fcOn\n'
        save(udf,f'{k}Spot{n}',spot+'end')
    for c in scene.crates:roll+=f'    let fcPick := GetRandomPercent\n    Call (CompileScript "{here}/{k}Fill.txt") {c} fcPick\n'
    roll+=f'''    if {k}Slide == 0
        MessageEx "{road.title}. The hill is down across the cut. Take the lake track."
    elseif {k}Slide == 1
        MessageEx "{road.title}. Wrecks across the lake track. Stay on the interstate."
    else
        MessageEx "{road.title}. Both ways are open today."
    endif
end'''
    save(udf,k+'Roll',roll)
    save(udf,k+'Fill','''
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
