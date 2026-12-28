"""Down the hatch and up the ladder, with the use key's own work: does each lead to the other's side, and is the ladder there only after the stop was found?"""
import math, sys, time
from room import SHOTS, do, enter
from wire import WIRE, order, script, sight, state, stop
NUMBERS = 'ref rDoor\n'
def there(number): return script(NUMBERS + f'begin function {{}}\nlet rDoor := GetFormFromMod "OpenNV.esp" "{number}"\nSetFunctionValue (rDoor.GetDisabled)\nend', 5)
def use(number): return do(f'let rDoor := GetFormFromMod "OpenNV.esp" "{number}"', 'rDoor.Activate player 1', refs=NUMBERS)
def look(name, x=None, y=None, z=None, turn=None, tip=0):
    if x is not None: do(f'player.SetPos X {x}', f'player.SetPos Y {y}', f'player.SetPos Z {z}', f'player.SetAngle Z {turn}', f'player.SetAngle X {tip}')
    time.sleep(2); now = state(); print(name, {k: now.get(k) for k in ('cell', 'x', 'y', 'z', 'facing')}, sight(SHOTS / f'hatch-{name}.png'), flush=True)
enter(); order('console', 'tm'); print('ladder away before the stop was found', there('000D03'), flush=True)
order('console', 'coc FCStop'); time.sleep(8); print('ladder away after it', there('000D03'), flush=True)
look('0', 250, 215, 24, 270, 14); print('down', use('000D02')); time.sleep(8); look('1'); look('2', 60, -1760, 4, 90, 0)
print('up', use('000D03')); time.sleep(8); look('3'); stop(); (WIRE / 'end').touch()
