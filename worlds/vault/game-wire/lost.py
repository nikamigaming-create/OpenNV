"""The cheat menu: does the slip open it, does it hand things out, and does it take one somewhere?"""
import time
from room import SHOTS, do, enter
from wire import WIRE, script, sight, state, stop
def has(number): return script(f'ref rThing\nbegin function {{}}\nlet rThing := GetFormFromMod "OpenNV.esp" "{number}"\nSetFunctionValue (player.GetItemCount rThing)\nend', 4)
def page(): return script('player.AuxVarGetFlt "*FCPage"', 4)
def press(button): do('CloseActiveMenu'); time.sleep(1); return do('let rPick := CompileScript "FCVault/SuppliesPick.txt"', f'Call rPick {button}', refs='ref rPick\n')
if __name__ == '__main__':
    enter('FCStop'); print('slip', do('let rSlip := GetFormFromMod "OpenNV.esp" "000E3E"', 'player.AddItem rSlip 1 1', 'player.EquipItem rSlip 0 1', refs='ref rSlip\n'), flush=True); time.sleep(3)
    print('page', page(), 'menu', state().get('any_menu'), 'slips', has('000E3E'), sight(SHOTS / 'lost-start.png'), flush=True)
    said = [n for n in range(6)]
    for k in said: print(k, script(f'begin function {{}}\nSetFunctionValue (GetUIString "MessageMenu/NOGLOW_BRANCH/MM_MainRect/MM_ButtonList/*:{k}/string")\nend', 4), flush=True)
    print('press 0', press(0)); time.sleep(2.5); print('page', page(), sight(SHOTS / 'lost-driver.png'), flush=True)
    print('press 1', press(1)); time.sleep(2.5); print('road gear', has('000B13'), has('000B14'), has('000B15'), 'page', page(), sight(SHOTS / 'lost-given.png'), flush=True)
    print('press 3', press(3)); time.sleep(2.5); print('page', page()); print('press 3', press(3)); time.sleep(2.5); print('page', page(), sight(SHOTS / 'lost-mods.png'), flush=True)
    print('press 0', press(0)); time.sleep(2); print('missing mod', sight(SHOTS / 'lost-missing.png'), 'page', page(), flush=True); press(4); time.sleep(2.5); press(4); time.sleep(2.5); print('places', page(), sight(SHOTS / 'lost-places.png'), flush=True)
    print('press 1', press(1)); time.sleep(6); print('now in', state().get('cell'), sight(SHOTS / 'lost-vault.png'), flush=True); stop(); (WIRE / 'end').touch()
