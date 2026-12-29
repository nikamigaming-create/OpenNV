"""Start New and select a map label. Inspect the live kit, quest and room state."""
import time

from locker import query, require
from room import do
from wire import script, state, wait


def click(menu, text, rows):
    for row in range(rows):
        path = f'StartMenu/NOGLOW_BRANCH/{menu}_container/*:{row}'
        value = script(f'GetUIString "{path}/string"', 4)
        if value.strip().lower() == text:
            print(text, script(f'ClickMenuButton "{path}"', 8), flush=True)
            return
    raise RuntimeError(f'No {text} button')


def run(profile):
    capital = profile.name == 'ttw'
    require(wait('main_menu', '1', 70), True, 'start menu')
    time.sleep(65)
    do('SetCursorPos 1210 320')
    time.sleep(.5)
    click('main', 'new', 14)
    time.sleep(3)
    if state().get('main_menu') == '1':
        click('confirm', 'yes', 6)
    require(wait('cell', '000800 kind 57', 65), True, 'new in vault')
    time.sleep(7)
    require(script('player.GetEquippedObject 2 != 0'), '1', 'dressed')
    label = '000C5B' if capital else '000C5A'
    base = '0009A1' if capital else '0009A0'
    require(query(label, 'rThing.GetBaseForm')[7:], base + ' kind 21', 'label base')
    # Some starts play the opening movie before the script can return.
    activated = script(f'''ref rName
begin function {{}}
let rName := GetFormFromMod "OpenNV.esp" "{label}"
rName.Activate player 1
SetFunctionValue 1
end''', 95)
    print('after activation', state(), flush=True)
    require(activated, '1', 'map')
    quest = '01F388' if capital else '102037'
    for _ in range(30):
        time.sleep(4)
        now = state()
        if now.get('loading') != '0':
            continue
        cell = now.get('cell', '')
        print('cell', cell, 'frame', now.get('frame'), flush=True)
        if cell.startswith('form ') and '000800 kind' not in cell:
            break
    else:
        raise RuntimeError('Never left the vault')
    time.sleep(6)
    print('destination', script('GetEditorID (player.GetParentCell)', 5), flush=True)
    require(script(f'GetQuestRunning (GetFormFromMod "FalloutNV.esm" "{quest}")', 5),
            '1', 'opening quest')
    require(script('player.AuxVarGetFlt "*FCKitPlace"', 5), '2' if capital else '1', 'origin')
    marks = [query(k, 'rThing.GetDisabled') for k in ('001021', '001022')]
    require(marks, ['1', '0'] if capital else ['0', '1'], 'room disabled marks')
