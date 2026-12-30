"""The trips in the simulated headset, through the VR kit.

  python -B vr_trips.py stage <hall> <folder>      the hall and the sound of the road in one folder for kit.py
  python -B vr_trips.py drive <trip> [trip ...]    hill, capital, midwest, florida, fly. Runs beside an open kit

What a hand does is done with the hand: it is pointed at the thing until the game sees it, and then A is pressed. Only the ways between are cut short.
"""
import shutil
import sys
import time
from pathlib import Path

NEAR = ('capture size 1920 1440', 'capture lens 40 32.18', 'fov eye l -51 51 40 -40', 'fov eye r -51 51 40 -40',
        'hand l grip pose -.30 .60 -.20 0 12 0', 'hand r grip pose .30 .60 -.20 0 -12 0')
SEAT = 1.15                                             # how high the eyes of somebody who sits are
CAPITAL, MIDWEST, FLORIDA = 2, 5, 7


def stage(hall, folder):
    import dispatch_stage
    folder = Path(folder)
    if folder.exists():
        shutil.rmtree(folder)
    dispatch_stage._write_new(folder)
    shutil.copytree(hall, folder, dirs_exist_ok=True)
    fly = folder / 'nvse/user_defined_functions/FCStream/Fly.txt'
    fly.parent.mkdir(parents=True)
    shutil.copyfile(Path(__file__).with_name('fly.txt'), fly)
    # The console takes no script of its own, so the flight waits for its mark from the start of the game.
    (folder / 'nvse/plugins/scripts/gr_FCStream.txt').write_text('ref rFly\nlet rFly := CompileScript "FCStream/Fly.txt"\nSetGameMainLoopCallback rFly 1 1 1\n', 'ascii')
    print(sum(1 for f in folder.rglob('*') if f.is_file()), 'files staged')


def mark(name):
    return float(kit.ask(f'player.AuxVarGetFlt "{name}"')[0])


def head(side=0, down=6):
    kit.xr(f'head pose 0 {SEAT} 0 {-side} {-down} 0')


def look(name, side=0, down=6):
    kit.xr('spectator off', *NEAR)
    head(side, down)
    time.sleep(.4)
    print(name, kit.picture('trip-' + name), 'phase', mark('_FCTripPhase'), 'time', mark('_FCTripTime'), 'left', mark('_FCTripLeft'),
          kit.ask('player.GetPos X', 'player.GetPos Y', 'player.GetPos Z', 'IsPC1stPerson'), flush=True)


def until(name, wanted, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if mark(name) in (wanted if isinstance(wanted, tuple) else (wanted,)):
            return True
        time.sleep(.3)
    print('waited in vain for', name, wanted, 'it is', mark(name), flush=True)
    return False


def pedal(push):
    kit.do('player.AuxVarSetFlt "*FCRoadTrial" 1', f'player.AuxVarSetFlt "*FCRoadTrial" {push} 1', 'player.AuxVarSetFlt "*FCRoadTrial" 0 2')


def take(name, form, side, down):
    """The right hand looks for the thing round about where it should be, and A takes it."""
    for lower in (0, 60, 30, 45, 15):                   # the ray leaves the hand lower than the hand is held, as each headset has it
        for aside in (0, -8, 8, -16, 16):
            for deeper in (0, -8, 8):
                kit.xr(*(f'hand r {part} pose .05 {SEAT - .1} -.05 {-side + aside} {-down + deeper + lower} 0' for part in ('grip', 'aim')))
                time.sleep(.12)
                if str(kit.ask('GetCrosshairRef')[0])[-6:].upper() == form:
                    kit.xr('btn a press 150')
                    print(name, 'found by the hand at', aside, deeper, lower, 'and taken with A', flush=True)
                    return True
    print(name, 'was not found by the hand, the last thing seen was', kit.ask('GetCrosshairRef'), flush=True)
    return False


def signed():
    """The arrival compares the license with the driver, so it is signed for whoever is in this save."""
    kit.do('coc FCVault')
    time.sleep(8)
    ours = int(kit.ask('GetModIndex "OpenNV.esp"')[0])
    kit.do(f'player.AddItem {ours:02X}000A50 1', 'player.AuxVarSetFlt "_FCLIssued" 1')
    kit.do('player.AuxVarSetStr "_FCLName" (player.GetName)', 'player.AuxVarSetRef "_FCLRace" (player.GetRace)',
           *(f'player.AuxVarSetFlt "_FCLScores" (player.GetBaseAV {name}) {k}' for k, name in enumerate(
               ('Strength', 'Perception', 'Endurance', 'Charisma', 'Intelligence', 'Agility', 'Luck'))))
    time.sleep(1)


def go(land):
    kit.do(f'player.AuxVarSetFlt "_FCTripTo" {land}', 'player.AuxVarSetFlt "_FCTripDraw" 1', 'player.AuxVarSetFlt "_FCTripFamily" 0', 'player.AuxVarSetFlt "_FCTripPhase" 2')
    if not until('_FCTripPhase', 3, 25):
        raise RuntimeError('No cab')


def at_second(second, clock='_FCTripTime'):
    while mark(clock) < second and mark('_FCTripPhase') in (3, 5):
        time.sleep(.05)


def woken(name, pictures=2):
    until('_FCTripPhase', (0, -7, -8), 60)
    for k in range(pictures):
        time.sleep(5)
        look(f'{name}-woken-{k}')


def hill():
    go(1)
    pedal(.7)
    time.sleep(4)
    look('hill-cab')
    while mark('_FCTripLeft') > 4200:
        time.sleep(.1)
    pedal(-.8)
    until('_FCHillStep', 2, 40)
    pedal(0)
    time.sleep(2)
    look('hill-window', -70, 14)
    if not take('the door handle', '001C49', -57, 44):
        kit.do('player.AuxVarSetFlt "_FCTripTime" 0', 'player.AuxVarSetFlt "_FCHillStep" 3')
    until('_FCHillStep', 4, 8)
    time.sleep(1.5)
    look('hill-outside')
    if not take('the lamp', '0018B0', 0, 16):
        kit.do('player.AuxVarSetFlt "_FCTripTime" 0', 'player.AuxVarSetFlt "_FCHillStep" 5')
    until('_FCHillStep', 20, 60)
    for second in (1.8, 7.8, 14):
        at_second(second)
        look(f'hill-cross-{second}')
    woken('hill')


def capital():
    """The bridge, her door and the machine, and the birth."""
    go(CAPITAL)
    pedal(.7)
    time.sleep(4)
    look('capital-cab')
    while mark('_FCTripLeft') > 2600:
        time.sleep(.1)
    pedal(-.8)
    until('_FCBirthStep', (1, 2), 40)
    time.sleep(1.4)
    look('capital-fold')
    until('_FCBirthStep', 3, 12)
    pedal(0)
    time.sleep(1.2)
    look('capital-her', 62, 22)
    take('her door', '0018B2', 71, 19)
    for k in range(4):
        if mark('_FCTripPhase') != 5:
            break
        look(f'capital-dark-{k}')
        time.sleep(2)
    until('_FCEastStep', 2, 75)
    for k in range(2):
        time.sleep(5)
        look(f'capital-born-{k}')


def midwest():
    go(MIDWEST)
    pedal(.8)
    time.sleep(4)
    look('midwest-road')
    kit.do('player.AuxVarSetFlt "_FCTripLeft" 3200')
    until('_FCLandStep', 1, 25)
    for second in (1.5, 4):
        at_second(second)
        look(f'midwest-ship-{second}', 0, -4)
    until('_FCLandBeat', 2, 9)
    time.sleep(1.2)
    look('midwest-chain', 0, -14)
    look('midwest-boots', 0, 62)
    pedal(1)
    time.sleep(5)
    look('midwest-climb', 0, -30)
    until('_FCLandBeat', 3, 25)
    pedal(0)
    woken('midwest')


def florida():
    go(FLORIDA)
    pedal(.8)
    time.sleep(4)
    look('florida-road')
    kit.do('player.AuxVarSetFlt "_FCTripLeft" 3200')
    until('_FCLandStep', 1, 25)
    time.sleep(2.6)
    look('florida-sign')
    take('the door handle', '001C49', -57, 30)
    pedal(0)
    woken('florida')


def fly():
    """How fast the headset can cross the Mojave. The script times every picture. stream_wire.py holds it against a real clock in the flat game."""
    counts = ('*FCFlyCount', '*FCFlySum', '*FCFlyWorst', '*FCFlyLate', '*FCFlyStuck')
    kit.do('coc Goodsprings')
    time.sleep(10)
    kit.do('player.SetGhost 1')
    for how, (x, y) in ((1, (-20000, 62000)), (2, (-20000, 20000))):
        for speed in (1000, 2000, 4000, 8000, 16000):
            kit.do('player.AuxVarSetFlt "*FCFly" 0', f'player.AuxVarSetFlt "*FCFlyX" {x}', f'player.AuxVarSetFlt "*FCFlyY" {y}', 'player.AuxVarSetFlt "*FCFlyTurn" 0',
                   f'player.AuxVarSetFlt "*FCFlySpeed" {speed}', f'player.SetPosEx {x} {y} 17000', 'player.SetAngle Z 180')
            time.sleep(7)
            kit.do(*(f'player.AuxVarSetFlt "{name}" 0' for name in counts), f'player.AuxVarSetFlt "*FCFly" {how}')
            begun = time.time()
            time.sleep(min(9, 100000 / speed))
            kit.do('player.AuxVarSetFlt "*FCFly" 0')
            spent = time.time() - begun
            frames, told, worst, late, stuck = map(mark, counts)
            print('Fly', ('straight', 'circle')[how - 1], speed, 'units a second,', int(frames), 'pictures in', f'{told:.1f} s by the script and {spent:.1f} s by the clock, mean',
                  f'{1000 * told / max(1, frames):.1f} ms, worst {1000 * worst:.0f} ms, over 25 ms: {late:.0f}, over 50 ms: {stuck:.0f}', flush=True)
        look(f'fly-{how}', 0, 18)


def drive(*trips):
    signed()
    for trip in trips:
        print('try', trip, flush=True)
        try:
            globals()[trip]()
        except RuntimeError as wrong:
            print(trip, 'broke off:', wrong, flush=True)


if __name__ == '__main__':
    if sys.argv[1] == 'stage':
        stage(*sys.argv[2:])
    else:
        import kit
        drive(*sys.argv[2:])
