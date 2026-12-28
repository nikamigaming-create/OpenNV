"""The dams on the vault's map from three sides: the small one that always stands there, and the game's own that rises for the battle."""
import time
from room import SHOTS, do, enter
from tale import LOG, back
from wire import WIRE, order, sight, stop
SIDES = {'left': (-115, -1700, 354.3, 18.5, 13), 'middle': (0, -1721, 334.1, 16.5, 12), 'right': (110, -1720, 319.1, 14, 11)}      # where one stands on the step, where one looks, how wide
def look(name):
    for side, (x, y, turn, down, wide) in SIDES.items():
        do('if IsPC1stPerson == 0\nToggleFirstPerson 1\nendif', f'player.SetPos X ({x})', f'player.SetPos Y ({y})', f'player.SetAngle Z {turn}', f'player.SetAngle X {down}', f'SetCameraFOV {wide}'); time.sleep(1.2)
        print(side, sight(SHOTS / f'dam-{name}-{side}.png'), flush=True)
if __name__ == '__main__':
    order('console', 'set VStoryState to 61'); enter('FCVault'); order('console', 'tm'); do('SetNumericINISetting "bDisableAutoVanityMode:General" 1'); time.sleep(48); look('first')
    back(); time.sleep(5); look('back'); order('console', 'coc Goodsprings'); time.sleep(20); order('console', 'coc FCVault'); time.sleep(8); look('again'); print(open(LOG).read()[-1500:]); stop(); (WIRE / 'end').touch()
