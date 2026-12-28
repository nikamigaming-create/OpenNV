"""The Mojave's story on the vault's map: nothing, then beat after beat, a lost town, and each of the four endings, with a picture of each."""
import sys, time
from room import SHOTS, do, enter, quiet
from wire import WIRE, order, script, sight, stop
LOG = 'D:/SteamLibrary/steamapps/common/Fallout New Vegas/OpenNVStage.log'
def seen(): return script('begin function {}\nSetFunctionValue (player.AuxVarGetStr "*FCTalemojave")\nend', 5)
def back():                                                     # out of the room and in again: the map is asked anew
    order('console', 'coc FCStop'); time.sleep(6); order('console', 'coc FCVault'); time.sleep(6)
def shot(name): return sight(SHOTS / f'tale-{name}.png')
def look(wide=40): do('player.SetPos X 0', 'player.SetPos Y (0 - 1721)', 'player.SetAngle Z 338', 'player.SetAngle X 12', f'SetCameraFOV {wide}'); time.sleep(.8)      # from the stand to the Mojave
if __name__ == '__main__':
    only = sys.argv[1:]
    enter('FCVault'); order('console', 'tm'); print('at first', repr(seen()), flush=True)
    for name, orders in (('goodsprings', ('CompleteQuest VCG01',)), ('strip', ('CompleteQuest VMQ01',)), ('dam', ('set VStoryEventHooverDamBattleStarted to 1', 'set VStoryState to 61')), ('legion', ('set VStoryState to 62',)), ('house', ('set VStoryState to 63',)), ('free', ('set VStoryState to 64',))):
        if only and name not in only: continue
        for what in orders: order('console', what)
        time.sleep(2.5); back(); look()
        if name == 'strip': time.sleep(3); print(shot('strip-rising'))
        time.sleep(16 if name in ('strip', 'dam') else 8); print(name, shot(name), repr(seen()), flush=True); look(75); print(shot(name + '-room'))
    print(open(LOG).read()[-1500:]); stop(); (WIRE / 'end').touch()
