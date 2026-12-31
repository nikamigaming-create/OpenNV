"""Native control checks shared by the private application and opening tests."""
import os
import time

from boxes import LIST, buttons
from locker import query, require
from origin import click
from room import do, enter
from wire import script, state, wait

SPECIAL = ('Strength', 'Perception', 'Endurance', 'Charisma', 'Intelligence', 'Agility', 'Luck')


def current():
    return [int(float(script('player.GetBaseAV ' + key, 3))) for key in SPECIAL]


def score(key):
    return [int(float(script(f'player.AuxVarGetFlt "{key}" {k}', 3))) for k in range(7)]


def call(mode):
    return script(f'''ref rCard
begin function {{}}
let rCard := CompileScript "FCVault/License.txt"
SetFunctionValue (Call rCard {mode})
end''', 5)


def expect(words):
    wait('message', '1', 5)
    labels = buttons()
    if not any(words in label for label in labels):
        status = {key: script(f'player.AuxVarGetFlt "{key}"', 3) for key in
                  ('*FCLMode', '*FCLNext', '*FCLPage', '*FCLNew', '*FCVaultEntered', '*FCVaultSeen', '_FCLResult')}
        print('card status', status, state(), flush=True)
        raise RuntimeError(f'Expected {words} in {labels}')
    print('page', labels, flush=True)
    row = next(index for index, value in enumerate(labels) if words in value)
    require(do(f'ClickMenuButton "{LIST}/*:{row}"'), '1', words)
    time.sleep(.65)


def notice():
    if state().get('message') == '1':
        from boxes import press
        text = script('GetUIString "MessageMenu/NOGLOW_BRANCH/MM_MainRect/MM_MessageText/string"', 4)
        if text.startswith('Turn off 360 Controller') and buttons() == ['Ok']:
            require(press('Ok'), True, 'closed controller notice')


def first():
    require(wait('main_menu', '1', 70), True, 'start menu')
    time.sleep(8)
    notice()
    time.sleep(57)
    do('SetCursorPos 1210 320')
    time.sleep(.5)
    click('main', 'new', 14)
    time.sleep(3)
    if state().get('main_menu') == '1':
        click('confirm', 'yes', 6)
    require(wait('cell', '000800 kind 57', 65), True, 'new in vault')
    time.sleep(6)


def panel():
    require(wait('message', '1', 8), True, 'card menu')
    time.sleep(.55)
    root = 'MessageMenu/FCVaultLicense'
    old = 'MessageMenu/NOGLOW_BRANCH/MM_MainRect'
    for path in (root, old):
        print(path, [script(f'GetUIFloat "{path}/{t}"') for t in ('x', 'y', 'width', 'height')], flush=True)
    print('draw state', script('player.AuxVarGetFlt "*FCLPaint"'), flush=True)
    fields = ['Driver', 'Issue', *(f'Score{k}' for k in range(7))]
    return [script(f'GetUIString "{root}/{f}/string"') for f in fields]


def exits():
    return [query(n, 'rThing.GetInteractionDisabled') for n in ('001001', '001404', '000D03')]


def vigor(paths=False):
    require(script('MenuMode 1074'), '1', 'native Vigor Tester')
    names = ('next_page', 'previous_page', 'increase_value', 'decrease_value', 'exit_menu')
    for step, key in enumerate([2, 0, 2, 0, 2, 0, 2, 0, 2, 4]):
        if script('MenuMode 1074') != '1':
            break
        button = '/' + names[key] if paths else '#' + str(key)
        require(do(f'ClickMenuButton "LoveTesterMenu{button}"'), '1', f'press {step}')
        time.sleep(1.5 if key == 0 else 1)
        if step in (0, 2, 8):
            print('step', step, 'actor', script('player.GetAV Strength'), script('player.GetAV Perception'),
                  'button', script('GetUIFloat "LoveTesterMenu/increase_value/id"'), flush=True)
    time.sleep(1)
    print('after Vigor Tester', script('GetActiveMenuMode'), state().get('message'), current(), flush=True)
    if state().get('message') == '1':
        print('native buttons', buttons(), flush=True)
        if 'Yes' in buttons():
            expect('Yes')
    require(script('MenuMode 1074'), '0', 'closed native tester')
    return current()


def run(profile):
    mode = os.environ.get('FC_LICENSE_TRIAL')
    if mode == 'native':
        enter()
        for trial, use_paths in [('ShowLoveTesterMenuParams 40', True), ('ShowLoveTesterMenu', False),
                                 ('ShowLoveTesterMenuParams 5', False)]:
            print('native device', trial, do(trial), 'paths', use_paths, flush=True)
            time.sleep(2)
            values = vigor(use_paths)
            print('allocation', trial, values, flush=True)
            if sum(values) == 40:
                return
        raise RuntimeError('The tester did not allocate the five remaining points')
    raise RuntimeError('Use the machine_wire trial for the complete application')
