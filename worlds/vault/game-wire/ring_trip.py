"""Exercise the vault link and bell with the local ring build. Diagnostic inputs only."""
from pathlib import Path
import sys
import time

from boxes import press
from locker import require
from room import do, enter
from wire import script, wait

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL / 'map-world'))
import ring_link

PLUGINS = ['FCRing.esp', ring_link.PATCH]


def prepare(root):
    hall = Path(sys.argv[sys.argv.index('--hall') + 1])
    ring = LOCAL / 'ring/mod'
    patch = root / 'vault-ring'
    ring_link.write(hall / 'OpenNV.esp', ring / 'FCRing.esp', patch)
    return {'Ring': ring, 'Door': patch}


def use(plugin, number):
    require(do(f'let rObject := BuildRef (GetModIndex "{plugin}") {number}',
               'rObject.Activate player 1', refs='ref rObject\n'), '1', f'activate {number:06X}')


def door(number, plugin):
    destination = script(f'GetFormFromMod "{plugin}" "000800"', 5)
    if not destination.startswith('form ') or not destination.endswith(' kind 57'):
        raise RuntimeError(f'Missing destination in {plugin}')
    use(ring_link.PATCH, number)
    require(wait('cell', destination, 16), True, destination)
    time.sleep(3)


def ask(command, delay=1.2):
    require(do(f'player.AuxVarSetStr "*FCRingAsk" "{command}"'), '1', command)
    time.sleep(delay)


def purse():
    return int(float(script('player.GetItemCount (BuildRef 0 15)', 4)))


def fight(first, second, winner):
    before = purse()
    use('FCRing.esp', 0x813)
    time.sleep(3)
    ask('answer Settle a matter')
    ask('answer ' + first)
    ask('answer ' + second, .3)
    ask('rival 1 0', .3)
    ask('skip', 3)
    require(script('player.AuxVarGetFlt "*FCRing"'), '1', 'fighting')
    ask(f'end {winner}', .4)
    ask(f'hold {winner} f 1', 1.3)
    ask(f'type {winner} p', 3.6)
    ask(f'type {winner} fdp', 6)
    for _ in range(30):
        if script('player.AuxVarGetFlt "*FCRing"') == '0':
            break
        time.sleep(.5)
    require(script('player.AuxVarGetFlt "*FCRing"'), '0', 'settled')
    time.sleep(2.5)
    require(purse() - before, 25 if winner == 0 else -25, 'net caps')
    ask('answer Good' if winner == 0 else 'answer I accept')


def run(profile):
    enter()
    require(do('let rObject := BuildRef 0 15', 'player.AddItem rObject 100 1',
               'let rObject := GetFormFromMod "OpenNV.esp" "000E3E"',
               'player.AddItem rObject 1 1', 'player.EquipItem rObject 0 1',
               refs='ref rObject\n'), '1', 'slip')
    time.sleep(3)
    for label in ('Things of our', 'All four ring speakers', 'That is all'):
        require(press(label), True, label)
    require(script('player.AuxVarGetFlt "_FCRingSpeakers"'), '15', 'speakers')
    door(0x800, 'FCRing.esp')
    fight('Agnes', 'Deacon', 0)
    fight('Deacon', 'Wick', 1)
    door(0x801, 'OpenNV.esp')
