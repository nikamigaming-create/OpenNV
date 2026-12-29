"""Private smoke test of driver's license physical controls and dispatch UDFs."""
import os
import time
import machine_wire as desk
from room import do, enter
from locker import query
from wire import script

PLUGINS = ()
EXTRA_MODS = desk.EXTRA_MODS
WISHES = desk.WISHES
from pathlib import Path

BEGIN = Path(__file__).resolve().parents[1] / 'map-world/begin'
PROBES = tuple('Enter Choose ChooseBoth Kit Driver LicenseShow LicensePick Dispatch DeskVoice TripScene TripSound TripDrive TripTick TripMap TripPick TripPages DriverQuests ArrivalWest ArrivalEast Recover TruckBody TruckInspect TruckPick Family Hazard Crossing Cast Ambush TruckReturn Road Clinic ClinicStage FirstLight Revise RevisePick ClinicPick ClinicPaper ClinicEnvelope ClinicChart CapitalChart CourierCopy LicensePaint DialPaint DialStep LicenseDesk LicenseMachine LicenseScreen'.split())


def prepare(root):
    mod = desk.prepare(root)
    area = root / 'diagnose'
    path = area / 'nvse/user_defined_functions/FCProbe'
    path.mkdir(parents=True)
    for name in PROBES:
        src = (BEGIN / (name + '.txt')).read_text().splitlines()
        end = []
        for i, line in enumerate(src):
            head = line.strip().split(' ')[0].lower()
            if head == 'begin':
                end.append('end')
            elif head == 'if':
                end.append('endif')
            elif head == 'while':
                end.append('loop')
            elif head in ('endif', 'loop', 'end'):
                assert end.pop() == head
            if not head or head.startswith(';'):
                continue
            body = src[:i+1] + (end[::-1] if end or head == 'end' else ['begin function {}', 'end'])
            (path / f'{name}{i}.txt').write_text(chr(10).join(body + ['']))
    mod['Compilation'] = area
    return mod


def diagnose(name):
    src = (BEGIN / (name + '.txt')).read_text().splitlines()
    indices = [i for i, row in enumerate(src) if row.strip() and not row.strip().startswith(';')]
    def ok(i):
        return script(f'CompileScript "FCProbe/{name}{indices[i]}.txt"', 3).endswith('kind 17')
    if ok(-1):
        print('Also compiled', name, flush=True)
        return
    lo, hi = -1, len(indices) - 1
    while hi - lo > 1:
        i = (lo + hi) // 2
        if ok(i):
            lo = i
        else:
            hi = i
    print('First refusal', name, indices[hi] + 1, src[indices[hi]], flush=True)


def udf(name, args=''):
    return script(f'''ref rCall
begin function {{}}
let rCall := CompileScript "FCVault/{name}.txt"
SetFunctionValue (Call rCall {args})
end''', 4)


def run(profile):
    enter()
    refused = []
    for name in PROBES:
        if not script(f'CompileScript "FCVault/{name}.txt"', 4).endswith('kind 17'):
            refused.append(name)
            diagnose(name)
        else:
            print('Compiled', name, flush=True)
    if refused:
        raise RuntimeError('Game compiler refused ' + ', '.join(refused))
    if os.getenv('FC_MACHINE') != 'desk':
        return
    print('Armed', do('player.AuxVarSetFlt "_FCLApplication" 1'), desk.call(1))
    desk.readout()
    print('Scores', desk.score('*FCLDraft'), desk.value('*FCLRedraw'))
    for expr in ('HasLoaded3D', 'GetNifBlockFlag "FCLDial5" 0', 'GetNifBlockFlag "FCLDial3" 0'):
        print('A98', expr, query('000A98', 'rThing.' + expr))
    print('Paint 1', udf('DialPaint', '1'), 'left', desk.value('*FCLPoints'))
    print('Show 5', query('000A98', 'rThing.GetNifBlockFlag "FCLDial5" 0'))
    desk.take_action('000A64')
    print('press strength', desk.value('*FCLRedraw'), desk.score('*FCLDraft'))
    desk.readout()
    print('Paint 2', udf('DialPaint', '1'), 'left', desk.value('*FCLPoints'))
    print('Show 6', query('000A98', 'rThing.GetNifBlockFlag "FCLDial6" 0'))
    do('player.SetAngle X 32')
    time.sleep(.5)
    desk.diagnostic_frame('counters')
