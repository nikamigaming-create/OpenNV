"""The first run: two on one line, everything given back after each way a fight can end."""
import time
from ring_room import *
from wire import stop
HOW = {'x': 'player.GetPos X', 'y': 'player.GetPos Y', 'z': 'player.GetPos Z', 'down': 'player.GetAngle X', 'turn': 'player.GetAngle Z', 'first': 'IsPC1stPerson', 'wide': 'GetCameraFOV',
       'armed': 'player.IsWeaponOut', 'idles': 'GetNumericINISetting "bDisableAutoVanityMode:General"', **{f'no{k}': 'GetPlayerControlsDisabled ' + ' '.join('1' if j == k else '0' for j in range(7)) for k in range(7)}}
def how(): return {key: number(what) for key, what in HOW.items()}
def told(title, before, after):
    print(title, 'all as before' if before == after else {k: (before[k], after[k]) for k in before if before[k] != after[k]}, flush=True)
def fighters():
    return [number(f'(BuildRef (GetModIndex "FCRing.esp") {0x860 + k}).GetPos {axis}') for k in (0, 1) for axis in 'XYZ'] + [number(f'(BuildRef (GetModIndex "FCRing.esp") {0x860 + k}).GetAngle Z') for k in (0, 1)]
def begin(rival=0):
    print('fight', ask('fight 0 1'))
    time.sleep(.6)
    ask(f'rival 1 {rival}')
    time.sleep(2.2)

enter()
print('ready', LOG.read_text(errors='replace')[-300:])
do('SetGodMode 1')
print(do('ToggleFirstPerson 0', 'player.SetPos X 40', 'player.SetPos Y -330', 'player.SetAngle Z 31', 'player.SetAngle X 4', 'DisablePlayerControls 0 1 0 0 0 0 0'))
time.sleep(1.5)
before = how()
print('before', before)
shot('room')
begin()
print('while', how())
shot('stand')
for words in ('hold 0 f 1.2', 'hold 0 b 2.5', 'hold 0 d 1.5', 'hold 0 u 0.2', 'type 0 h', 'type 0 ffh'):
    ask(words)
    time.sleep(.35)
    shot('do-' + words.split()[2])
    print(words, fighters(), flush=True)
    time.sleep(1.4)
ask('stop')
time.sleep(1)
told('stopped:', before, how())
shot('back')
begin()
do('MessageBoxEx "A box"')
time.sleep(1)
print('box', state().get('any_menu'))
do('CloseActiveMenu')
time.sleep(1)
told('menu:', before, how())
begin(1)
ask('rival 0 1')
time.sleep(3)
shot('fight')
time.sleep(12)
shot('fight2')
ask('stop')
time.sleep(1)

begin(1)
print('leaves', order('console', 'coc GSProspectorSaloonInterior'))
time.sleep(8)
quiet()
after = how()
told('left the room:', before, after)
print('fights', number('player.AuxVarGetFlt "*FCRing"'))
print(LOG.read_text(errors='replace')[-6000:])
stop()
(WIRE / 'end').touch()
