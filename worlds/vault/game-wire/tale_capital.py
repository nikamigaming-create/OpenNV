"""The Capital Wasteland's story on the vault's map, in Tale of Two Wastelands: beat after beat, a lost town, and both endings, with a picture of each."""
import sys, time
from room import do, enter
from tale import LOG, back, shot
from wire import WIRE, order, script, stop
PLACES = ('vault101', 'megaton', 'gnr', 'rivetcity', 'citadel', 'memorial', 'pure', 'poisoned')
def seen(): return [(k, script(f'player.AuxVarGetFlt "*FCTale_capital_{k}"', 5)) for k in PLACES]
def look(wide=30): do('if IsPC1stPerson == 0\nToggleFirstPerson 1\nendif', 'player.SetPos X 0', 'player.SetPos Y (0 - 1721)', 'player.SetAngle Z 20', 'player.SetAngle X 14', f'SetCameraFOV {wide}'); time.sleep(.8)      # from the stand to the East Coast
def quest(number, *lines): return do(f'let rQ := GetFormFromMod "Fallout3.esm" "{number}"', 'StartQuest rQ', *lines, refs='ref rQ\n')
def burn():
    """The town goes up while one stands at Tenpenny Tower, as in the game."""
    order('console', 'coc TenpennyExterior01'); time.sleep(15); print('burns', quest('014E9E', 'SetStage rQ 60')); time.sleep(30); return script('player.GetLevel', 5)
STEPS = {
    'vault101': (lambda: quest('014E86', 'CompleteQuest rQ'), 11),
    'megaton': (lambda: quest('014E87', 'SetObjectiveDisplayed rQ 40 1'), 11),
    'gnr': (lambda: quest('014E88', 'CompleteQuest rQ'), 11),
    'rivetcity': (lambda: quest('014E89', 'SetObjectiveDisplayed rQ 30 1'), 11),
    'citadel': (lambda: quest('014E8B', 'CompleteQuest rQ'), 11),
    'pure': (lambda: quest('014E91', 'CompleteQuest rQ'), 16),
    'poisoned': (lambda: quest('014E93', 'SetStage rQ 100'), 12),
    'lost': (burn, 12)}
if __name__ == '__main__':
    only = sys.argv[1:]
    enter('FCVault'); order('console', 'tm'); do('SetNumericGameSetting iMaxCharacterLevel 1', 'SetNumericINISetting "bDisableAutoVanityMode:General" 1'); print('at first', seen(), flush=True)
    for name, (change, wait) in STEPS.items():
        if only and name not in only: continue
        print(name, change()); time.sleep(2.5); do('if MenuMode 1001\nCloseActiveMenu\nendif'); back(); look(); time.sleep(wait + (36 if [name] == only[:1] else 0))
        print(shot('capital-' + name), 'menu', script('MenuMode', 5), seen(), flush=True)
    order('console', 'coc TenpennyExterior01'); time.sleep(20); order('console', 'coc FCVault'); time.sleep(8); look(); time.sleep(4); shot('capital-again'); look(11); do('player.SetAngle Z 31.5', 'player.SetAngle X 17'); time.sleep(.6); shot('capital-near'); look(75); shot('capital-room'); print(open(LOG).read()[-2600:]); stop(); (WIRE / 'end').touch()
