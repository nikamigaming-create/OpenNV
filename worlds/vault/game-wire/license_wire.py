"""Exercise the real scene callbacks and their private save. Use New for the first screen."""
import os
import time

from boxes import buttons, press
from locker import require
from origin import click
from room import do, enter
from wire import script, state, wait, order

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
    require(press(words), True, words)


def first():
    require(wait('main_menu', '1', 70), True, 'start menu')
    time.sleep(65)
    do('SetCursorPos 1210 320')
    time.sleep(.5)
    click('main', 'new', 14)
    time.sleep(3)
    if state().get('main_menu') == '1':
        click('confirm', 'yes', 6)
    require(wait('cell', '000800 kind 57', 65), True, 'new in vault')
    time.sleep(6)


def run(profile):
    fresh = os.environ.get('FC_LICENSE_TRIAL') == 'new'
    if fresh:
        first()
    else:
        enter()
    for fn in ('License', 'LicenseStats', 'LicenseShow', 'LicensePick', 'LicenseSign', 'Enter'):
        print(fn, script(f'CompileScript "FCVault/{fn}.txt"', 3), flush=True)
    before = current()
    print('base', before, 'dressed', script('player.GetEquippedObject 2 != 0'), flush=True)
    if not fresh:
        require(call(1), '1', 'open first issue by script')
    if fresh and sum(before) == 35:
        expect('Add a point')
        expect('Luck')
        expect('Spread remaining')
    expect('Move a point')
    expect('Strength')
    expect('Agility')
    draft = score('*FCLDraft')
    print('draft', draft, flush=True)
    require(current(), before, 'no changes until signing')
    require(sum(draft), 40 if fresh else sum(before), 'budget')
    expect('Sign license')
    require(script('player.AuxVarGetFlt "_FCLIssued"'), '1', 'issued')
    require(current(), draft, 'signed base')
    require(score('_FCLScores'), draft, 'saved scores')
    name = script('player.GetName')
    print('name present', bool(name), flush=True)
    require(bool(name), True, 'named driver')
    require(script('player.AuxVarGetStr "_FCLName"'), name, 'signed name')
    require(call(1), '0', 'refuse second first issue')
    require(call(2), '1', 'read-only scene')
    expect("That's me")
    require(script('player.AuxVarGetFlt "_FCLResult"'), '1', 'accepted')
    require(call(3), '1', 'allow correction')
    for action in ('Move a point', 'Agility', 'Strength', 'Cancel'):
        expect(action)
    require(current(), draft, 'cancel preserved base')
    require(score('_FCLScores'), draft, 'cancel preserved card')
    print(order('console', 'save LicenseCheck'), flush=True)
    time.sleep(4)
    require(len(list((profile / 'saves').glob('LicenseCheck.fos'))), 1, 'own save')
    require(call(3), '1', 'allow second correction')
    for action in ('Move a point', 'Agility', 'Strength', 'Sign license'):
        expect(action)
    changed = current()
    require(changed != draft and sum(changed) == sum(draft), True, 'updated')
    print(order('console', 'load LicenseCheck', 10), flush=True)
    time.sleep(8)
    require(current(), draft, 'reloaded scores')
    require(score('_FCLScores'), draft, 'reloaded license')
    require(script('player.AuxVarGetStr "_FCLName"'), name, 'reloaded name')
    require(call(2), '1', 'identify after load')
    expect("Something's off")
    require(script('player.AuxVarGetFlt "_FCLResult"'), '2', 'declined')
    require(script('player.AuxVarGetFlt "*FCLMode"'), '0', 'editor closed')
    require(current(), draft, 'read-only refusal')
