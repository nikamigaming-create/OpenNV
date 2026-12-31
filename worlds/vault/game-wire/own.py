"""The player's own room in the game: through the crew's door and back, both looks, the bed, and whether the chest keeps what is in it."""
import time
from room import SHOTS, do, enter
from wire import WIRE, order, script, sight, state, stop
OURS = 'let rThing := GetFormFromMod "OpenNV.esp" "{}"'
def use(number): return do(OURS.format(number), 'rThing.Activate player 1', refs='ref rThing\n')
def ask(number, what): return script('ref rThing\nref rItem\nbegin function {}\n' + OURS.format(number) + '\nlet rItem := GetFormFromMod "FalloutNV.esm" "00000F"\nSetFunctionValue (' + what + ')\nend', 5)
def look_like(place): return do('let rCall := CompileScript "FCVault/OwnRoom.txt"', f'Call rCall {place}', refs='ref rCall\n')
def stand(x, y, turn, tip): do('if IsPC1stPerson == 0\nToggleFirstPerson 1\nendif', f'player.SetPos X {x}' if x >= 0 else f'player.SetPos X (0 - {-x})', f'player.SetPos Y {y}' if y >= 0 else f'player.SetPos Y (0 - {-y})', f'player.SetAngle Z {turn}', f'player.SetAngle X {tip}'); time.sleep(1.2)
def shot(name): print(name, sight(SHOTS / f'own-{name}.png'), flush=True)
def where(): now = state(); return {k: now.get(k) for k in ('cell', 'x', 'y', 'z', 'facing')}
VIEWS = {'west': (190, -40, 290, 6), 'south': (120, 170, 205, 6), 'north': (-60, -200, 25, 4), 'east': (-190, 40, 105, 4), 'near': (0, -205, 190, 30), 'bed': (-20, 190, 285, 14), 'table': (-40, -70, 180, 38)}
enter(); order('console', 'tm'); do('SetNumericINISetting "bDisableAutoVanityMode:General" 1')
stand(-480, -1280, 270, 0); shot('hall'); print('in', use('001001')); time.sleep(7); print(where(), flush=True)
print('chest', do(OURS.format('001088'), 'let rItem := GetFormFromMod "FalloutNV.esm" "00000F"', 'rThing.AddItem rItem 77', refs='ref rThing\nref rItem\n'))
for place, name in ((1, 'mojave'), (2, 'vault')):
    print('look', place, look_like(place)); time.sleep(2)
    for view, at in VIEWS.items(): stand(*at); shot(f'{name}-{view}')
print('out', use('001002')); time.sleep(7); print(where(), flush=True)
print('in', use('001001')); time.sleep(7); print(where()); print('chest holds', ask('001088', 'rThing.GetItemCount rItem'))
print('marks', [ask(k, 'rThing.GetDisabled') for k in ('001021', '001022')], flush=True)
print('Kit 1 gives', do('let rCall := CompileScript "FCVault/Kit.txt"', 'Call rCall 1', refs='ref rCall\n')); time.sleep(1); print('marks', [ask(k, 'rThing.GetDisabled') for k in ('001021', '001022')], flush=True)
print('bed', use('00108D')); time.sleep(3); print('asked how long to sleep', script('MenuMode 1012', 5)); shot('bed'); do('CloseActiveMenu')
stop(); (WIRE / 'end').touch()
