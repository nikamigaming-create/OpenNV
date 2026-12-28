"""The Mojave's story on the vault's map: nothing, then beat after beat, a lost town, and each of the four endings, with a picture of each."""
import sys, time
from room import SHOTS, do, enter, quiet
from wire import WIRE, order, script, sight, stop
LOG = 'D:/SteamLibrary/steamapps/common/Fallout New Vegas/OpenNVStage.log'
def seen(): return [(k, script(f'player.AuxVarGetFlt "*FCTale_mojave_{k}"', 5)) for k in ('goodsprings', 'primm', 'novac', 'strip', 'dam', 'ncr', 'legion', 'house', 'free')]
def back():                                                     # out of the room and in again: the map is asked anew
    order('console', 'coc FCStop'); time.sleep(6); order('console', 'coc FCVault'); time.sleep(6)
def shot(name): return sight(SHOTS / f'tale-{name}.png')
def look(wide=24): do('if IsPC1stPerson == 0\nToggleFirstPerson 1\nendif', 'player.SetPos X 0', 'player.SetPos Y (0 - 1721)', 'player.SetAngle Z 339', 'player.SetAngle X 14', f'SetCameraFOV {wide}'); time.sleep(.8)      # from the stand to the Mojave
if __name__ == '__main__':
    only = sys.argv[1:]
    enter('FCVault'); order('console', 'tm'); do('SetNumericGameSetting iMaxCharacterLevel 1', 'SetNumericINISetting "bDisableAutoVanityMode:General" 1');      # neither the next level's menu nor the camera that circles round whoever stands still
    print('at first', repr(seen()), flush=True)
    quest = lambda number, *lines: do(f'let rQ := GetFormFromMod "FalloutNV.esm" "{number}"', *lines, refs='ref rQ\n')
    for name, change in (('goodsprings', lambda: quest('104C1C', 'SetStage rQ 200')), ('primm', lambda: quest('0842DD', 'StartQuest rQ', 'SetObjectiveDisplayed rQ 40 1')), ('strip', lambda: quest('0842DD', 'SetObjectiveDisplayed rQ 50 1', 'CompleteQuest rQ')),
                         ('lost', lambda: quest('15EC5B', 'SetStage rQ 100')), ('ncr', lambda: order('console', 'set VStoryState to 61')), ('legion', lambda: order('console', 'set VStoryState to 62')), ('house', lambda: order('console', 'set VStoryState to 63')), ('free', lambda: order('console', 'set VStoryState to 64'))):
        if only and name not in only: continue
        change()
        time.sleep(2.5); do('if MenuMode 1001\nCloseActiveMenu\nendif'); back(); look()
        if name == 'strip': time.sleep(3); print(shot('strip-rising'))
        time.sleep({'goodsprings': 11, 'primm': 6, 'strip': 11, 'ncr': 24}.get(name, 12) + (30 if [name] == only[:1] else 0)); print(name, shot(name), 'menu', script('MenuMode', 5), repr(seen()), flush=True)
    order('console', 'coc Goodsprings'); time.sleep(20); order('console', 'coc FCVault'); time.sleep(8); look(); time.sleep(4); print(shot('again')); look(75); print(shot('room')); print(open(LOG).read()[-2600:]); stop(); (WIRE / 'end').touch()
