"""A new game from the start menu on: is the driver dressed in the vault, clothed at the doctor's, and do the bag, the note and the first quest work?"""
import time
from room import SHOTS, do
from wire import WIRE, order, script, sight, state, stop, up
MENU = 'StartMenu/NOGLOW_BRANCH/main_container'; OURS = '(GetFormFromMod "OpenNV.esp" "000B{}")'.format
def ask(text): return script(f'begin function {{}}\nSetFunctionValue ({text})\nend', 5)
def rows(menu, count): return {k: str(ask(f'GetUIString "{menu}/*:{k}/string"')).strip() for k in range(count)}
def kit(): return {name: (ask(f'player.GetItemCount {OURS(f"1{k}")}'), ask(f'player.GetEquipped {OURS(f"1{k}")}')) for k, name in enumerate(('clothes', 'cap', 'shades', 'road gear', 'road cap', 'road goggles'))}
def told(name): now = state(); print(name, {k: now.get(k) for k in ('cell', 'x', 'y', 'z', 'any_menu')}, 'kit', kit(), 'stage', ask('player.AuxVarGetFlt "*FCKit"'), 'body', ask('player.GetEquippedObject 2 != 0'), 'picture', sight(SHOTS / f'begin-{name}.png'), flush=True)

if not up(1200): raise SystemExit('no game')
for _ in range(60):
    found = rows(MENU, 14)
    if 'New' in found.values(): break
    time.sleep(1)
time.sleep(55); row = next(k for k, word in found.items() if word == 'New')      # pressed earlier, New never comes back
do('SetCursorPos 1530 320'); time.sleep(.5); print('new', script(f'ClickMenuButton "{MENU}/*:{row}"', 8), flush=True); time.sleep(3)
asked = MENU.replace('main_', 'confirm_'); found = rows(asked, 6); yes = next((k for k, word in found.items() if word.casefold() == 'yes'), None)
if state().get('main_menu') == '1' and yes is not None: print('yes', script(f'ClickMenuButton "{asked}/*:{yes}"', 8), flush=True)
time.sleep(10)
if not up(60): stop(); (WIRE / 'end').touch(); raise SystemExit('the new game never answered')
time.sleep(4); told('vault')
do('ToggleFirstPerson 0'); time.sleep(1.5); sight(SHOTS / 'begin-behind.png'); do('ToggleFirstPerson 1')
print('chosen', do(f'let rName := GetFormFromMod "OpenNV.esp" "000C5A"', 'rName.Activate player 1', refs='ref rName\n'), flush=True)
for _ in range(100):                                                         # the game's own film, then the doctor's bed
    time.sleep(2)
    if up(5) and ask('player.GetInCell GSDocMitchellHouse') in ('1', '1.0'): break
time.sleep(15); told('doctor'); print('bag', [ask(f'{OURS("19")}.GetPos {axis}') for axis in 'XYZ'], 'holds the note', ask(f'{OURS("19")}.GetItemCount {OURS("1B")}'), flush=True)
do('let rDoor := GetFormFromMod "FalloutNV.esm" "103E61"', 'player.MoveTo rDoor -230 90 10', 'player.SetAngle Z 75', 'player.SetAngle X 18', 'EnablePlayerControls', refs='ref rDoor\n'); time.sleep(4); told('door')
print('taken', do(f'let rBag := GetFormFromMod "OpenNV.esp" "000B19"', 'rBag.RemoveAllItems player', refs='ref rBag\n'), flush=True); time.sleep(3); told('taken')
print('quest', ask(f'GetQuestRunning {OURS("1C")}'), 'stage', ask(f'GetStage {OURS("1C")}'), 'goal shown', ask(f'GetObjectiveDisplayed {OURS("1C")} 10'), 'note', ask(f'player.GetHasNote {OURS("1B")}'), flush=True)
do(*(line for k in (3, 4, 5) for line in (f'let rThing := GetFormFromMod "OpenNV.esp" "000B1{k}"', 'player.EquipItem rThing 0 1')), 'let rThing := GetFormFromMod "OpenNV.esp" "000B1A"', 'player.MoveTo rThing', refs='ref rThing\n'); time.sleep(12); up(60); time.sleep(3)
do('ToggleFirstPerson 0'); time.sleep(2); told('road'); print('quest', 'stage', ask(f'GetStage {OURS("1C")}'), 'done', ask(f'GetQuestCompleted {OURS("1C")}'), flush=True)
stop(); (WIRE / 'end').touch()
