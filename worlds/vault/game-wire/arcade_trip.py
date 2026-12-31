"""Enter by the yard hatch. Exercise the three real repair handlers and reload."""
import os
from pathlib import Path
import shutil
import sys
import time

from locker import require
from room import do, enter
import wire
from wire import order, script, state, wait

LOCAL = Path(__file__).resolve().parents[1]
PINBALL = LOCAL.parents[1] / 'ttwvr-seated-controls/pinball'
TESTS = Path(os.environ.get('FC_TEST_PINBALL_TESTS', PINBALL.parent / 'tests/pinball-game'))
WIRE_MOD = TESTS / 'build/mod'
EXTRA_MODS = ('JohnnyGuitar Settings', 'JohnnyGuitar NVSE')
PLUGINS = ['FCPinball.esp', 'FCArcade.esp']
sys.path.insert(0, str(LOCAL / 'map-world'))
import arcade_link

PARTS = [(0x22102, 0x22109, 0x13B2B1), (0x22112, 0x220FF, 0x13B2B2),
         (0x9A808, 0x22113, 0x34062)]
HALL = 'OpenNV.esp'
ARCADE = 'FCArcade.esp'


def prepare(root):
    hall = Path(sys.argv[sys.argv.index('--hall') + 1])
    folder = root / 'machines'
    dll = Path(os.environ['FC_TEST_PINBALL_DLL'])
    # The package is read-only. Give this one session a different DLL without
    # making another copy of the cabinet art.
    shutil.copytree(PINBALL / 'build/mod', folder, copy_function=os.link,
                    ignore=shutil.ignore_patterns('FCPinball.dll'))
    (folder / 'NVSE/Plugins/FCPinball.dll').hardlink_to(dll)
    patch = root / 'room'
    arcade_link.write(hall / HALL, folder / 'FCPinball.esp', patch)
    return {'Cabinets': folder, 'Arcade': patch}


def query(plugin, number, expression):
    return script(f'''ref rObj
begin function {{}}
let rObj := GetFormFromMod "{plugin}" "{number:06X}"
SetFunctionValue ({expression})
end''', 5)


def use(plugin, number):
    require(do(f'let rObj := GetFormFromMod "{plugin}" "{number:06X}"',
               'rObj.Activate player', refs='ref rObj\n'), '1', f'use {number:06X}')
    time.sleep(1.5)


def marks():
    return [query(ARCADE, ref, 'rObj.AuxVarGetFlt "_FCPinballRepaired"')
            for ref in range(0x810, 0x813)]


def power(opened, flip=True):
    if flip:
        use(HALL, 0x1507)
    flags = [query(HALL, ref, 'rObj.GetDisabled') for ref in (0x1508, 0x1510, 0x1511, 0x1550, 0x1551)]
    require(flags, ['0' if opened else '1'] * 5, 'breaker, guests and lamps disabled')


def count(number):
    return int(float(query('FalloutNV.esm', number, 'player.GetItemCount rObj')))


def repair(index):
    number = 0x810 + index
    required = PARTS[index]
    initial = [count(k) for k in required]
    require(initial, [0, 0, 0], 'no parts yet')
    before = count(15)
    use(ARCADE, number)
    require(marks()[index], '0', 'missing parts')
    for part in required:
        require(do(f'let rPart := BuildRef 0 {part}', 'player.AddItem rPart 2 1',
                   refs='ref rPart\n'), '1', 'supply two')
    use(ARCADE, number)
    require([count(k) for k in required], [1, 1, 1], 'one of each left')
    require(count(15), before, 'no cap charge')
    require(marks(), ['1'] * (index + 1) + ['0'] * (2 - index), 'repaired')
    power(index == 2)


def play(log, suite):
    if suite == 'repair':
        return
    sys.path.insert(0, str(TESTS))
    from play import round_on
    require(do('let rCap := GetFormFromMod "FalloutNV.esm" "00000F"',
               'player.AddItem rCap 10 1', refs='ref rCap\n'), '1', 'game money')
    rounds = {'boxing': [2], 'pinball': [1, 0], 'all': [2, 1, 0]}
    for index in rounds[suite]:
        before = count(15)
        print('starting cabinet', index, 'caps', before, flush=True)
        score = round_on(wire, log, index, 200)
        print(score, flush=True)
        time.sleep(1)
        require(count(15), before - 1 + score.caps, 'purse after round')
        require(marks(), ['1'] * 3, 'still repaired')


def run(profile):
    enter('FCStop')
    game = profile.parents[2] / 'game'
    log = game / 'FCPinball.log'
    try:
        require(query(HALL, 0x1501, 'rObj.GetDisabled'), '0', 'hatch enabled')
        use(HALL, 0x1501)
        require(wait('cell', '001500 kind 57', 20), True, 'Funhouse')
        time.sleep(4)
        print('render', state().get('fps'), 'fps', flush=True)
        require(marks(), ['0'] * 3, 'all broken')
        power(False)
        for index in range(3):
            repair(index)
        print(order('console', 'save ArcadeTest'), flush=True)
        time.sleep(5)
        require(len(list((profile / 'saves').glob('ArcadeTest.fos'))), 1, 'save')
        use(HALL, 0x1502)
        require(wait('cell', '000D00 kind 57', 20), True, 'back at stop')
        print(order('console', 'load ArcadeTest', 10), flush=True)
        require(wait('cell', '001500 kind 57', 25), True, 'reloaded')
        time.sleep(4)
        require(marks(), ['1'] * 3, 'repairs after load')
        power(True, flip=False)
        play(log, os.environ.get('FC_TEST_ARCADE_SUITE', 'repair'))
    finally:
        if log.is_file():
            print(log.read_text(errors='replace')[-1300:], flush=True)
