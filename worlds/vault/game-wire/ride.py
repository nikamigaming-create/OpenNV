"""The leaving place in Goodsprings: how it stands by the pumps, whether Dot answers, and whether she drives one to the stop and Tully back."""
import math, time
from room import SHOTS, do, enter
from wire import WIRE, order, script, sight, state, stop
from people import choose, look
def talk(number, name, key):
    print(name, 'spoken to', do(f'let rThem := GetFormFromMod "OpenNV.esp" "{number}"', 'rThem.Activate player 1', refs='ref rThem\n')); time.sleep(9)
    print('menu', state().get('any_menu'), sight(SHOTS / f'ride-{name}.png'), flush=True); choose(key)
    for _ in range(40):
        time.sleep(1); now = state()
        if now.get('any_menu') == '0' and script('player.AuxVarGetFlt "*FCRide"', 3) in ('0', '0.0') and _ > 10: break
        if _ == 12: do('CloseActiveMenu')
    time.sleep(4); print(name, 'brought us to', {k: state().get(k) for k in ('cell', 'x', 'y', 'z', 'hour')}, sight(SHOTS / f'ride-{name}-there.png'), flush=True)
def where(number): return [script(f'ref rThem\nbegin function {{}}\nlet rThem := GetFormFromMod "OpenNV.esp" "{number}"\nSetFunctionValue (rThem.GetPos {a})\nend', 5) for a in 'XYZ']
if __name__ == '__main__':
    enter('Goodsprings'); time.sleep(6); print('set out', script('player.AuxVarGetFlt "*FCPlaces"', 3)); do('let rThem := GetFormFromMod "OpenNV.esp" "000B24"', 'player.MoveTo rThem', refs='ref rThem\n'); time.sleep(12)
    order('console', 'tm'); order('console', 'tcl'); [print(n, where(n), flush=True) for n in ('000B20', '000B21', '000E15')]
    look('gs0', -73900, 3300, 8950, (-74700, 4000, 8830)); look('gs1', -74300, 4350, 8930, (-74600, 3650, 8830)); look('gs2', -74450, 3950, 8900, (-74600, 3800, 8850)); look('gs3', -73700, 4400, 9000, (-75000, 4100, 8850))
    order('console', 'tcl'); order('console', 'tm'); do('player.SetPos X -74500'.replace(' -', ' (0 - ') + ')', 'player.SetPos Y 3830', 'player.SetPos Z 8775', 'player.SetAngle Z 255'); time.sleep(2)
    talk('000E15', 'dot', 0); talk('000E12', 'tully', 2); stop(); (WIRE / 'end').touch()
