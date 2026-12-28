"""The faces and clothes of everybody who has a part, in daylight: each whole, then close while talking; and both shops. ``cast.py Skillet Mags``: only those."""
import sys, time
from room import SHOTS, do, enter
from wire import WIRE, order, script, sight, stop
from people import choose, look
AT = (1500, -300, 20)
def them(k, *what): return do(f'let rThem := GetFormFromMod "OpenNV.esp" "{0xE10 + k:06X}"', *what, refs='ref rThem\n')
if __name__ == '__main__':
    enter('FCStop'); order('console', 'set gamehour to 10.5'); time.sleep(3)
    for k, (who, sells) in enumerate((('Skillet', 1), ('Mags', 0), ('Tully', None), ('June', None), ('Harlan', None), ('Dot', None))):
        if sys.argv[1:] and who not in sys.argv[1:]: continue
        order('console', 'tm'); order('console', 'tcl')
        do(f'player.SetPos X {AT[0]}', f'player.SetPos Y (0 - {-AT[1]})', 'player.SetPos Z 20'); time.sleep(.5)
        them(k, 'rThem.Enable', 'rThem.SetRestrained 1', 'rThem.MoveTo player 0 (0 - 170) 0', 'rThem.SetAngle Z 20'); time.sleep(3); look(who, AT[0], AT[1] + 20, 125, (AT[0], AT[1] - 170, 62))
        order('console', 'tcl'); order('console', 'tm'); them(k, 'rThem.SetRestrained 0', 'rThem.Activate player 1'); time.sleep(3.5); print(sight(SHOTS / f'cast-{who}-face.png'), flush=True)
        if sells is not None: time.sleep(5); choose(sells); time.sleep(9); print(who, 'shop', script('MenuMode 1053', 3), sight(SHOTS / f'cast-{who}-shop.png'), flush=True);  do('CloseActiveMenu'); time.sleep(1.5)
        for _ in range(2): do('CloseActiveMenu'); time.sleep(1)
        them(k, f'rThem.MoveTo player {600 + 90 * k} 0 0')
    stop(); (WIRE / 'end').touch()
