"""Emit short, readable xNVSE functions for this atlas. No permanent DLL hooks."""
from pathlib import Path
import json
import textwrap
from .records import DATA,WORK
from .. import options
from ..names import ROAD_PLUGIN
from .identity import OPTIONS
from .atlas import REGIONS
from .stories import JOBS
from .gates import GATES,ORDERS,beyond

UDF=DATA/'NVSE/user_defined_functions/FCTheLongHaul'
RUN=DATA/'NVSE/Plugins/Scripts'
SOURCE=Path(__file__).with_name('scripts')
DISPATCH={g.idx+1:g for g in GATES}

def save(name,script):
    path=(RUN if name.startswith('ln_') else UDF)/(name+'.txt')
    path.parent.mkdir(parents=True,exist_ok=True)
    # The native dialog belongs to the game. Never edit globals() or a
    # shared XML file. Darken only the instance with our own text.
    lines=[]
    for line in script.splitlines():
        lines.append(line)
        if line.strip().startswith('MessageBoxExAlt '):
            lines.append(line[:len(line)-len(line.lstrip())]+
                         'CallAfterFrames 2 (CompileScript "FCTheLongHaul/Readout.txt") 1')
    script='\n'.join(lines)
    data=textwrap.dedent(script).strip().replace('\r','').replace('\n','\r\n').encode('cp1252')
    if len(data)>24500 or any(len(l)>450 for l in data.splitlines()):raise ValueError(name)
    path.write_bytes(data+b'\r\n')

def choose(rows,other=''):
    # A strict final else prevents fallthrough into unrelated map IDs.
    return '\n'.join([('if' if i==0 else 'elseif')+' eval '+key+'\n'+textwrap.indent(action,'    ')
                      for i,(key,action) in enumerate(rows)]+(['else\n    '+other] if other else [])+['endif'])

def emit(name,args,locals,body):
    save(name,locals+'\nbegin function {'+args+'}\n'+textwrap.indent(body.strip(),'    ')+'\nend')

ORDER=f'let fcOrder := FCWSeed % {len(ORDERS)}\n'        # the trip's own dice, so the save keeps it
def onward(gate):
    """Sets where a gate leads to on this trip."""
    ways={}
    for trip in ORDERS:ways.setdefault(beyond(gate,trip),[]).append(trip)
    rows=[(' || '.join(f'fcOrder == {trip}' for trip in trips),f'let fcTarget := {there.key}Arrival\nlet fcNext := {there.area or -1}')
          for there,trips in ways.items()]
    return rows[0][1] if len(rows)==1 else choose(rows)

def generate_gates(info):
    names=[info['mojave'],*[r.key for r in REGIONS],info['capital']]
    emit('Zone','','',choose([(f'player.GetInWorldspace {n}',f'SetFunctionValue {i}') for i,n in enumerate(names)],'SetFunctionValue -1'))
    rows=[]
    for i,g in DISPATCH.items():
        # Pass -1 to Landing for the Mojave. Zero means restoring a save.
        rows.append((f'fcIndex == {i} && FCWRegion == {g.area}',
           f'let fcSensor := {g.key}Sensor\nlet fcDesk := {g.key}Walk\n'+onward(g)))
    check=choose(rows,'return')
    emit('Cross','fcIndex,fcCar','int fcIndex\nref fcCar\nref fcSensor\nref fcTarget\nref fcDesk\nint fcNext\nint fcOrder\nfloat fcAngle',ORDER+check+'''
if eval fcCar && (IsFormValid fcCar)
    if eval (fcCar.GetDistance fcSensor) > 510
        return
    endif
    let fcAngle := abs ((fcCar.GetAngle Z) - (fcSensor.GetAngle Z))
    if eval fcAngle > 84 && fcAngle < 276
        return
    endif
elseif eval (player.GetDistance fcDesk) > 450
    return
endif
SetFunctionValue (Call (CompileScript "FCTheLongHaul/Move.txt") fcIndex fcNext fcTarget fcCar)
''')
    select=choose([(f'FCWRegion == {k}',choose([(f'(player.GetDistance {g.key}Walk) < 480',
            f'let fcIndex := {i}\nlet fcStart := {g.key}Arrival\nlet fcSensor := {g.key}Sensor')
                      for i,g in DISPATCH.items() if g.area==k])) for k in range(10)])
    emit('Dispatch','fcAction','int fcAction\nint fcIndex\nref fcStart\nref fcSensor\nref fcLoan',select+'''
if eval !fcIndex || FCWLock
    return
endif
if fcAction == 1
    set FCWMap to fcIndex
    if eval FCWRegion == 0 || FCWRegion == 9
        MessageBoxExAlt (CompileScript "FCTheLongHaul/Confirm.txt") "THE LONG HAUL   /   FOOT PASSAGE%rEight districts. Leave your car here. Use the World Map to find a crossing and watch for closed roads. Turn back with your salvage or make it all the way for 240 caps.|Set out on foot|Stay here"
    else
        MessageBoxExAlt (CompileScript "FCTheLongHaul/Confirm.txt") "THE LONG HAUL   /   DISTRICT LINE%rWalking leaves your vehicle and its contents here. Drive through the barrels to take your car across.|Walk to the next district|Stay here"
    endif
elseif eval fcAction == 2 || fcAction == 3 || fcAction == 11
    if IsModLoaded "UmDrivingVIIIb.esp"
        let fcLoan := player.AuxVarGetRef "_FCWLoan"
        if eval fcAction == 3 && (!(IsFormValid fcLoan) || !fcLoan || fcLoan.GetDead)
            set FCWMap to fcIndex
            MessageBoxExAlt (CompileScript "FCTheLongHaul/Loan.txt") "THE LONG HAUL   /   MOTOR POOL%rSign out a roadster for 75 caps. Bring it to the far coast for a refund. Breakdowns can strand you. Carry scrap metal or pay for a tow.|Pay the 75 cap deposit|Cancel"
        elseif eval fcAction == 11 || fcAction == 3
            Call (CompileScript "FCTheLongHaul/Hire.txt") fcIndex fcStart fcSensor
        else
            set FCWAtGate to fcIndex
            MessageEx "Car registered. Drive past the dispatch fire toward the end of the road."
        endif
    elseif IsModLoaded "New Vegas Drivables.esm"
        MessageEx "Drive through the gate to take your vehicle across."
    else
        MessageEx "Motor pool closed. Use the dispatch controls on foot."
    endif
endif
''')
    inside=[]
    for r in REGIONS:
        inside.append((f'fcZone == {r.number}',choose([(f'(fcCar.GetDistance {k.key}Sensor) < 520',f'let fcIndex := {k.idx+1}')
                                                         for k in GATES if k.area==r.number])))
    near=choose([('FCWAtGate > 0','let fcIndex := FCWAtGate'),*inside],'return')
    emit('Drive','fcZone','int fcZone\nref fcCar\nref fcLost\nint fcIndex',r'''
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
ref fcWearOwner = player.AuxVarGetRef "_FCWWearOwner"
if eval fcWearOwner != fcCar
    let FCWWear := fcCar.AuxVarGetFlt "_FCWWear"
    player.AuxVarSetRef "_FCWWearOwner" fcCar
endif
if eval FCWRecovery || FCWWear >= 100
    let fcLost := player.AuxVarGetRef "_FCWLost"
    if eval fcLost == fcCar || FCWWear >= 100
        if eval (fcCar.GetVariable "Dismount") == 1
            return
        endif
        if eval (player.GetItemCount SpareParts) >= 3
            player.RemoveItem SpareParts 3 1
            set FCWWear to 74
            fcCar.AuxVarSetFlt "_FCWWear" FCWWear
            if eval fcLost == fcCar
                set FCWRecovery to 0
            endif
            MessageEx "Roadside repair. Spent three scrap metal. Get to a garage."
        else
            let FCWWear := 100
            set FCWRecovery to 1
            player.AuxVarSetRef "_FCWLost" fcCar
            fcCar.SetVariable "Dismount" 1
            MessageEx "Axle seized. Board again with three scrap metal or call a tow at a garage."
            return
        endif
        return
    endif
endif
if eval FCWActive && (fcZone > 0) && (fcZone < 9)
    player.AuxVarSetRef "_FCWCar" fcCar
endif
'''+near+'''
if fcIndex
    Call (CompileScript "FCTheLongHaul/Cross.txt") fcIndex fcCar
endif
''')
    # A vehicle of New Vegas Drivables goes through any gate at the wheel. It has to come nearer: whoever has just arrived drives away.
    rows=[(f'FCWRegion == {k}',choose([(f'(fcCar.GetDistance {g.key}Sensor) < 520',
            f'let fcIndex := {i}\nlet fcSensor := {g.key}Sensor\n'+onward(g))
            for i,g in DISPATCH.items() if g.area==k])) for k in range(10)]
    emit('Wheel','','int fcIndex\nint fcNext\nint fcOrder\nref fcCar\nref fcSensor\nref fcTarget\nfloat fcFar\nfloat fcWas','''
let fcCar := DrvGetPlayerVehicle
if eval !(IsReference fcCar)
    player.AuxVarErase "*FCWNear"
    return
endif
'''+ORDER+choose(rows)+'''
if fcIndex == 0
    player.AuxVarErase "*FCWNear"
    return
endif
let fcFar := fcCar.GetDistance fcSensor
let fcWas := player.AuxVarGetFlt "*FCWNear"
player.AuxVarSetFlt "*FCWNear" fcFar
if eval fcWas > 0 && fcFar < 420 && fcFar < fcWas - 1
    player.AuxVarErase "*FCWNear"
    Call (CompileScript "FCTheLongHaul/Ferry.txt") fcIndex fcNext fcTarget fcCar fcSensor
endif
''')
    emit('Local','fcZone,fcAction','int fcZone\nint fcAction',
         choose([(f'fcZone == {r.number}',f'Call (CompileScript "FCTheLongHaul/Road{r.number}.txt") fcAction') for r in REGIONS]))
    emit('Arrive','fcZone,fcArriving','int fcZone\nint fcArriving',
         choose([(f'fcZone == {r.number}',f'Call (CompileScript "FCTheLongHaul/Roll{r.number}.txt") fcArriving') for r in REGIONS]))

def generate():
    info=json.loads((WORK/'roads.json').read_text())
    page=options.begin(ROAD_PLUGIN,OPTIONS,'FCTheLongHaul/Options.txt')
    for p in SOURCE.glob('*.txt'):save(p.stem,p.read_text(encoding='utf8')+(page if p.stem.startswith('ln_') else ''))
    save('Options',options.page(ROAD_PLUGIN,'FCW'))
    generate_gates(info)
    from .rules import generate_jobs
    generate_jobs(info)
    from .episodes import generate as generate_episodes
    generate_episodes()
    from .witnesses import generate as generate_evidence
    generate_evidence()
    print('Wrote',sum(1 for _ in UDF.glob('*.txt')),'native functions and the load/new game runner')

if __name__=='__main__':generate()
