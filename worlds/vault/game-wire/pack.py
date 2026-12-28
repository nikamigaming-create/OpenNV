"""The backpack of Kupo's mod in the flat game: opened, turned and used, and a picture of each. ``pack.py none``: without that mod nothing may happen."""
import sys, time
from room import SHOTS, do, enter
from wire import WIRE, script, sight, state, stop
GIVE = {'015169': 12, '015163': 4, '0151A3': 3, '0E3778': 1, '08ED03': 1, '092966': 1, '00434F': 1, '004241': 120, '004240': 60, '01519E': 2, '00001F': 0, '020420': 1, '034065': 5, '03404F': 3, '01A332': 1, '0F6240': 1}
LOG = 'D:/SteamLibrary/steamapps/common/Fallout New Vegas/FCBackpack.log'
def ask(words): return do(f'player.AuxVarSetStr "*FCPackAsk" "{words}"')
def number(what): return script(what, 5)
def on(): return script('begin function {}\nSetFunctionValue (GetUIString "HUDMainMenu/FCBackpack/Thing/string")\nend', 5)
def shot(name): time.sleep(.4); return sight(SHOTS / f'pack-{name}.png')
if __name__ == '__main__':
    enter('FCStop'); print('ground', do(*(f'let rThing := GetFormFromMod "FalloutNV.esm" "{k}"\nif IsFormValid rThing\nplayer.AddItem rThing {n} 1\nendif' for k, n in GIVE.items() if n), refs='ref rThing\n'), 'carried', number('player.GetNumItems'), flush=True)
    print('open', ask('open')); time.sleep(4); print('is open', number('player.AuxVarGetFlt "*FCPack"'), shot('open'), flush=True)
    if sys.argv[1:] != ['none']:
        for name, words in (('left', 'turn 65 0'), ('back', 'turn 115 0'), ('right', 'turn 90 0'), ('above', 'turn 45 25')): ask(words); print(name, shot(name), flush=True)
        ask('turn 45 -25'); ask('nearer 12'); print('near', shot('near'))
        for x, y in ((.40, .83), (.47, .83), (.53, .83), (.60, .83), (.40, .67), (.47, .67), (.53, .67), (.60, .67), (.40, .55)): ask(f'point {x} {y}'); time.sleep(.4); print((x, y), on(), flush=True)
        ask('point .40 .64'); time.sleep(.4); what = on(); print('before the click', what, shot('point')); ask('click'); time.sleep(1.2); print('after it', on(), shot('used'), flush=True)
        ask('drop'); time.sleep(1.2); print('after dropping one', on()); ask('close'); time.sleep(1); print('closed', number('player.AuxVarGetFlt "*FCPack"'), shot('closed'))
    print(open(LOG).read()); stop(); (WIRE / 'end').touch()
