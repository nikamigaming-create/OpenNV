"""Cross the crew doors with a temporary follower. No changes to saved games."""
from pathlib import Path
import sys
import time

from locker import require
from room import do, enter
from wire import script, state, wait

PLUGINS = ['Squad.esp']


def prepare(root):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'mods/squad'))
    import squad
    folder = root / 'orders'
    squad.build(folder)
    return folder


def actor(expression):
    return script(f'''ref rCrew
begin function {{}}
let rCrew := GetFormFromMod "OpenNV.esp" "000E12"
SetFunctionValue (rCrew.{expression})
end''', 4)


def cross(door, destination):
    print('activate', door, do(f'let rDoor := GetFormFromMod "OpenNV.esp" "{door:06X}"',
                               'rDoor.Activate player 1', refs='ref rDoor\n'), flush=True)
    expected = f'{destination:06X} kind 57'
    require(wait('cell', expected, 18), True, 'player ' + expected)
    time.sleep(2)
    for _ in range(8):
        if actor('GetParentCell')[7:] == expected:
            break
        time.sleep(1)
    print('follower', actor('GetParentCell'), actor('GetPos X'), actor('GetPos Y'), flush=True)
    return actor('GetParentCell')[7:] == expected


def walk_to(axis, target):
    start = float(actor('GetPos ' + axis))
    if abs(start - target) < 200:
        target = -target
    x = 144 if target < 0 and axis == 'Y' and '001000 kind' in state()['cell'] else 0
    if x:
        target = -180
    coordinate = str(target) if target > 0 else f'(0 - {-target})'
    require(do('let rCrew := GetFormFromMod "OpenNV.esp" "000E12"',
               'let rPack := GetFormFromMod "Squad.esp" "000811"',
               f'player.SetPos X {x}', 'player.SetPos Y 0', f'player.SetPos {axis} {coordinate}',
               'SetPackageLocationReference rPack player',
               'rCrew.RemoveScriptPackage', 'rCrew.AddScriptPackage rPack',
               'rCrew.EvaluatePackage', refs='ref rCrew\nref rPack\n'), '1', 'travel order')
    positions = [start]
    for _ in range(12):
        time.sleep(.35)
        positions.append(float(actor('GetPos ' + axis)))
        if abs(positions[-1] - target) < 115:
            break
    print('walk', axis, target, positions, flush=True)
    return abs(positions[-1] - target) < 115 and abs(positions[-1] - start) > 65


def sleep_test():
    def radio():
        require(do('let rRadio := GetFormFromMod "OpenNV.esp" "00140E"',
                   'rRadio.Activate player 1', refs='ref rRadio\n'), '1', 'crew radio')
    previous = actor('GetCurrentStablePackage')
    radio()
    time.sleep(1)
    print('resting', script('player.AuxVarGetRef "_FCCrewRest"'),
          actor('GetCurrentStablePackage'), flush=True)
    states = []
    for _ in range(18):
        time.sleep(.5)
        states.append(actor('GetSleeping'))
        if states[-3:] == ['3'] * 3:
            break
    print('sleep states', states, flush=True)
    radio()
    time.sleep(5)
    awake = actor('GetSleeping')
    restored = actor('GetCurrentStablePackage')
    print('after wake', awake, previous, restored, flush=True)
    return '3' in states and awake == '0' and previous == restored


def follow():
    do('let rCrew := GetFormFromMod "OpenNV.esp" "000E12"',
       'let rPack := GetFormFromMod "Squad.esp" "000800"',
       'rCrew.RemoveScriptPackage', 'rCrew.AddScriptPackage rPack',
       'rCrew.EvaluatePackage', refs='ref rCrew\nref rPack\n')


def run(profile):
    enter()
    require(do('let rCrew := GetFormFromMod "OpenNV.esp" "000E12"',
               'let rPack := GetFormFromMod "Squad.esp" "000800"',
               'rCrew.MoveTo player 110 0 0', 'rCrew.SetPlayerTeammate 1',
               'rCrew.AddScriptPackage rPack', 'rCrew.EvaluatePackage',
               refs='ref rCrew\nref rPack\n'), '1', 'diagnostic follower')
    time.sleep(3)
    print('starting cell', actor('GetParentCell'), flush=True)
    results = []
    walking = []
    for door, cell in [(0x1001, 0x1000), (0x1002, 0x800),
                       (0x1404, 0x1400), (0x1402, 0x1401),
                       (0x1403, 0x1400), (0x1405, 0x800)]:
        results.append(cross(door, cell))
        if cell == 0x1000:
            walking.append(walk_to('Y', 225))
            follow()
        if door == 0x1404:
            walking.append(walk_to('X', -180))
            follow()
        if cell == 0x1401:
            walking.append(walk_to('Y', 220))
            slept = sleep_test()
            follow()
    require(results, [True] * 6, 'follower transitions')
    require(walking, [True] * 3, 'walked')
    require(slept, True, 'sleep')
