"""Where does the bag lie beside the doctor's door? Seen from three sides, in his house."""
import math, sys, time
from room import SHOTS, do, enter
from wire import WIRE, order, sight, state, stop
enter(); order('console', 'coc GSDocMitchellHouse'); time.sleep(12); order('console', 'tm'); order('console', 'tcl')
print('laid out', do('let rKit := CompileScript "FCVault/Kit.txt"', 'Call rKit 1', 'EnablePlayerControls', refs='ref rKit\n'), flush=True); time.sleep(2)
for k, (x, y) in enumerate(((2230, 1690), (2300, 1800), (2380, 1880))):
    turn = math.degrees(math.atan2(2378 - x, 1674 - y)) % 360
    do(f'player.SetPos X {x}', f'player.SetPos Y {y}', 'player.SetPos Z 7362', f'player.SetAngle Z {turn:.1f}', 'player.SetAngle X 30', 'player.PlaceAtMe 0' if False else 'SetFunctionValue 1'); time.sleep(1.5)
    now = state(); print(k, {q: now.get(q) for q in ('cell', 'x', 'y', 'z')}, sight(SHOTS / f'bag-{k}.png'), flush=True)
stop(); (WIRE / 'end').touch()
