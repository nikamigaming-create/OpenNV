"""The bridge, her door, the machine and the birth, in the private flat game with Tale of Two Wastelands. FC_BIRTH says what is tried."""
import os
import time

import hill_wire
import machine_wire as desk
import trip_wire
import wire
from room import do

PLUGINS, EXTRA_MODS, WISHES = trip_wire.PLUGINS, trip_wire.EXTRA_MODS, trip_wire.WISHES
prepare, before_launch = hill_wire.prepare, trip_wire.before_launch
MARKS = '_FCTripPhase _FCBirthStep _FCTripTime _FCTripLeft *FCRoadSpeed *FCRoadSide _FCTripRadio *FCWrenVoice *FCNoRadio _FCEastStep *FCEastGate *FCEastBirth _FCEastRecord'


def say(*words):
    print('Birth', *words, flush=True)


def look(label):
    say('state', label, ' '.join(f'{k.strip("*_")[2:]}={desk.value(k)}' for k in MARKS.split()), 'at',
        *(wire.script('player.GetPos ' + axis) for axis in 'XYZ'), wire.state().get('fps'))
    desk.diagnostic_frame('birth-' + label)


def step(number, seconds):
    desk.until('player.AuxVarGetFlt "_FCBirthStep"', str(number), seconds)


def go():
    """Diagnostic: the first trip begins as if the load had just been taken."""
    say('go', do('player.AuxVarSetFlt "_FCTripTo" 2', 'player.AuxVarSetFlt "_FCTripDraw" 1',
                 'player.AuxVarSetFlt "_FCTripFamily" 0', 'player.AuxVarSetFlt "_FCTripPhase" 2'))
    if not wire.wait('cell', '000A00 kind 57', 20):
        raise RuntimeError('No cab')
    desk.until('player.AuxVarGetFlt "_FCTripPhase"', '3', 8)


def river(name, by_hand):
    step(1, 45)
    time.sleep(1.6)
    look(name + '-fold')
    step(3, 9)
    time.sleep(1.5)
    look(name + '-afloat')
    do('player.SetAngle Z 62', 'player.SetAngle X 26')
    time.sleep(.5)
    look(name + '-her')
    if by_hand:
        for turn, down in ((71.9, 18.4), (69, 17), (74, 19), (71, 21)):
            do(f'player.SetAngle Z {turn}', f'player.SetAngle X {down}')
            time.sleep(.35)
            say('crosshair', turn, down, wire.script('GetCrosshairRef'))
            do('TapControl 5')
            time.sleep(.3)
            if desk.value('_FCBirthStep') != '3':
                say('door taken by hand')
                break
        else:
            look(name + '-door')
    # Asking takes time, so from here on the test only looks: the scene does not wait for it.
    end = time.monotonic() + 40
    k = 0
    while time.monotonic() < end:
        try:
            if desk.value('_FCTripPhase') != '5':
                break
            desk.diagnostic_frame(f'birth-{name}-dark-{k}')
            say('dark', k, desk.value('_FCBirthStep'), desk.value('_FCTripTime'))
        except RuntimeError as busy:
            say('busy', busy)
            break
        k += 1
        time.sleep(1.2)


def answer(name):
    """A mark of ours, or nothing while the game loads."""
    try:
        return desk.value(name)
    except RuntimeError:
        return None


def born(name):
    end = time.monotonic() + 75
    while time.monotonic() < end and answer('_FCEastStep') != '2':
        time.sleep(.5)
    look(name + '-born')
    say('black left on the road', wire.script('(GetFormFromMod "OpenNV.esp" "001F51").GetPos Z'), 'truck', desk.value('_FCTruckState'))
    for k in range(4):
        time.sleep(5)
        look(f'{name}-born-{k}')


def brake(profile):
    go()
    hill_wire.pedal(.7)
    time.sleep(5)
    look('brake-road')
    end = time.monotonic() + 40
    while float(desk.value('_FCTripLeft')) > 2600 and time.monotonic() < end:
        time.sleep(.1)
    look('brake-near')
    hill_wire.pedal(-.8)
    river('brake', True)
    hill_wire.pedal(0)
    born('brake')


def wait(profile):
    """Foot on the pedal to the end, and nobody opens her door."""
    go()
    hill_wire.pedal(1)
    river('wait', False)
    born('wait')


def run(profile):
    trip_wire.verify_issued(profile)
    names = 'BirthRoad BirthClear BirthUsed ArrivalEast TripDrive TripTick TripScene TripMap Fresh'.split()
    say('scripts that do not compile', [name for name in names if wire.script(f'CompileScript "FCVault/{name}.txt"') in ('0', '<null>', 'form 00000000 kind 0', '')])
    for name in os.environ['FC_BIRTH'].split():
        say('try', name)
        globals()[name](profile)
