"""Diagnostic test of the actual Lost and Found buttons and a disk reload."""
import time

from boxes import buttons, press
from room import do, enter
from wire import order, script, state


def require(value, expected, label):
    print(label, value, flush=True)
    if value != expected:
        raise RuntimeError(f'{label} expected {expected}, received {value}')


def query(number, expression):
    return script(f'''ref rThing
ref rCaps
begin function {{}}
let rThing := GetFormFromMod "OpenNV.esp" "{number}"
let rCaps := GetFormFromMod "FalloutNV.esm" "00000F"
SetFunctionValue ({expression})
end''', 5)


def count():
    return int(float(query('001089', 'rThing.GetItemCount rCaps')))


def add(amount):
    require(do('let rBox := GetFormFromMod "OpenNV.esp" "001089"',
               'let rCaps := GetFormFromMod "FalloutNV.esm" "00000F"',
               f'rBox.AddItem rCaps {amount}', refs='ref rBox\nref rCaps\n'), '1', 'deposit')


def run(profile):
    enter()
    require(do('let rSlip := GetFormFromMod "OpenNV.esp" "000E3E"',
               'player.AddItem rSlip 1 1', 'player.EquipItem rSlip 0 1',
               refs='ref rSlip\n'), '1', 'use slip')
    time.sleep(3)
    print('menu', buttons(), flush=True)
    require(press('My room'), True, 'room page')
    for label, marks in [('Vault 101', ['1', '0']), ('Mojave', ['0', '1'])]:
        require(press(label), True, label)
        require([query(k, 'rThing.GetDisabled') for k in ('001021', '001022')], marks, 'disabled')
    require(press('Back'), True, 'back')
    require(press('Take me'), True, 'travel')
    require(press('My room'), True, 'destination')
    time.sleep(6)
    require(state().get('cell', '')[7:], '001000 kind 57', 'room')
    before = count()
    add(37)
    require(count(), before + 37, 'before save')
    name = 'WireLocker'
    print(order('console', 'save ' + name), flush=True)
    time.sleep(5)
    saves = list((profile / 'saves').glob('*.fos'))
    require(len(saves), 1, 'private saves')
    add(9)
    require(count(), before + 46, 'after save')
    print(order('console', 'load ' + name, 10), flush=True)
    time.sleep(9)
    require(state().get('cell', '')[7:], '001000 kind 57', 'loaded room')
    require(count(), before + 37, 'restored locker')
