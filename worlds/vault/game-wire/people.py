"""The people of the stop: is everybody there and dressed, do they walk and sit, does each answer when spoken to, and does the shop open?"""
import math, sys, time
from pathlib import Path
from room import SHOTS, do, enter
from wire import WIRE, order, script, sight, state, stop
WHO = ('Skillet', 'Mags', 'Tully', 'June', 'Harlan', 'Dog')
def ask(k, what): return script(f'ref rThem\nbegin function {{}}\nlet rThem := GetFormFromMod "OpenNV.esp" "{0xE10 + k:06X}"\nSetFunctionValue ({what})\nend', 5)
def signed(v): return v if v >= 0 else f'(0 - {-v})'
def look(name, x, y, z, to):
    turn = math.degrees(math.atan2(to[0] - x, to[1] - y)) % 360; tip = math.degrees(math.atan2(z - to[2], math.hypot(to[0] - x, to[1] - y)))
    do(f'player.SetPos X {signed(x)}', f'player.SetPos Y {signed(y)}', f'player.SetPos Z {z - 110}', f'player.SetAngle Z {turn:.1f}', f'player.SetAngle X {tip:.1f}' if tip >= 0 else f'player.SetAngle X (0 - {-tip:.1f})'); time.sleep(1.5); print(name, sight(SHOTS / f'{Path(sys.argv[0]).stem}-{name}.png'), flush=True)
LIST = 'DialogMenu/NOGLOW_BRANCH/DM_TopicList'
def choose(k):
    """The answer with this number, from 0 on, as a click on it does. The lines of the list have no names of their own, so they are looked for."""
    said = [str(script(f'begin function {{}}\nSetFunctionValue (GetUIString "{LIST}/*:{n}/string")\nend', 4)) for n in range(9)]; lines = [n for n, what in enumerate(said) if len(what.strip(' 0.')) > 3][::-1]                       # the list counts from below
    print('lines', said, flush=True)
    if len(lines) > k: print('clicked', do(f'ClickMenuButton "{LIST}/*:{lines[k]}"'), flush=True)
def all_of_them(): print([(who, *(round(float(ask(k, f'rThem.GetPos {a}') or 'nan')) for a in 'XYZ'), 'sits', ask(k, 'rThem.GetSitting')) for k, who in enumerate(WHO)], flush=True)
if __name__ == '__main__':
    enter('FCStop'); order('console', 'tm'); order('console', 'tcl'); time.sleep(4); all_of_them()
    look('garage', 420, 215, 150, (0, 190, 80)); look('counter', 440, 1900, 160, (100, 2120, 110)); look('diner', 420, 1560, 170, (200, 2500, 90)); look('truck', 1150, -950, 140, (800, -1300, 90)); time.sleep(25); all_of_them()
    look('diner2', 60, 2780, 180, (330, 2000, 80)); look('front', 1050, 1500, 170, (420, 2150, 120)); order('console', 'set gamehour to 21.5'); time.sleep(6); look('night', 1500, 1000, 190, (300, 1500, 130)); look('night2', 1250, -250, 150, (100, 200, 120))
    order('console', 'set gamehour to 12'); order('console', 'tcl'); order('console', 'tm')
    for k, who, x, y, z, turn in ((0, 'Skillet', 300, 2100, 40, 270), (1, 'Mags', 300, 130, 20, 270)):
        do(f'player.SetPos X {x}', f'player.SetPos Y {y}', f'player.SetPos Z {z}', f'player.SetAngle Z {turn}', 'player.SetAngle X 0'); time.sleep(1.5)
        print(who, 'spoken to', do(f'let rThem := GetFormFromMod "OpenNV.esp" "{0xE10 + k:06X}"', 'rThem.Activate player 1', refs='ref rThem\n'), flush=True); time.sleep(2.5); print(sight(SHOTS / f'people-{who}-says.png'), 'menu', state().get('any_menu'), flush=True)
        time.sleep(5); print(sight(SHOTS / f'people-{who}-asked.png'), flush=True); choose(1 if k == 0 else 0); time.sleep(7); print('after the choice', sight(SHOTS / f'people-{who}-shop.png'), 'shop', script('MenuMode 1053', 3), flush=True)
        do('CloseActiveMenu'); time.sleep(2); do('CloseActiveMenu'); time.sleep(1)
    stop(); (WIRE / 'end').touch()
