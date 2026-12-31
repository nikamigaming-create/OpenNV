"""Exercise the real RobCo controls. A room jump is explicitly a diagnostic."""
import hashlib
import os
from pathlib import Path
import shutil
import time

from boxes import press
from license_wire import call, current, exits, expect, first, panel, score, vigor
from locker import query, require
from room import do, enter
from wire import order, script, state, wait

PLUGINS = []
EXTRA_MODS = ('JohnnyGuitar Settings', 'JohnnyGuitar NVSE')
WISHES = (('fDefaultMasterVolume', 0),)
CONTROLS = Path(__file__).resolve().parents[3] / 'ttwvr-seated-controls'
PHOTO = Path('NVSE/Plugins/FCLicensePhoto.dll')
FACE = 'RaceSexMenu/NOGLOW_BRANCH/RSM_Background'
FIELDS = '*FCLMode *FCLBusy *FCLNative *FCLFlash *FCLWait *FCLPoints *FCLTested *FCLSigning *FCLPhotoState *FCLPrintState *FCLError _FCLIssued _FCLTray *FCLFeed'


def prepare(root):
    mod = root / 'portraits'
    source = CONTROLS / 'build/license-photo/mod' / PHOTO
    if not source.exists():
        source = CONTROLS.with_name(CONTROLS.name + '-arcade') / 'build/license-photo/mod' / PHOTO
    (mod / PHOTO).parent.mkdir(parents=True)
    shutil.copyfile(source, mod / PHOTO)
    print('Portrait build', hashlib.sha256((mod / PHOTO).read_bytes()).hexdigest()[:16], flush=True)
    return {'Portrait': mod}


def value(key):
    return script(f'player.AuxVarGetFlt "{key}"', 4)


def readout():
    print('Desk', {f: value(f) for f in FIELDS.split()}, 'screen', script('GetActiveMenuMode', 3),
          'cell', state().get('cell'), flush=True)


def diagnostic_frame(label):
    import wire
    from flat_desktop import guard
    guard()
    scratch = Path(__file__).resolve().parents[1] / 'asterisk-build' / 'lighting'
    if wire.WIRE.parent.parent != scratch.parents[1] or not wire.WIRE.parent.name.startswith('private-wire-'):
        raise RuntimeError('Not in a private desk trial')
    series = os.environ.get('FC_DIAGNOSTICS', '')
    if series == 'off':
        return
    if series:
        if not series.replace('-', '').isalnum() or not label.replace('-', '').replace('.', '').replace('_', '').isalnum():
            raise ValueError('Invalid diagnostic name')
        scratch = scratch / series
    if scratch.resolve() != scratch:
        raise RuntimeError('Unexpected diagnostic folder')
    scratch.mkdir(parents=True, exist_ok=True)
    target = scratch / ('diagnostic-' + label + '.png')
    if target.resolve() != target:
        raise RuntimeError('Unexpected diagnostic destination')
    require(wire.sight(target), True, 'single diagnostic frame')


def take_action(number):
    require(do(f'let rDevice := GetFormFromMod "OpenNV.esp" "{number}"',
               'rDevice.Activate player 1', refs='ref rDevice\n'), '1', f'activate {number}')
    time.sleep(.55)


def until(expression, wanted, timeout=8):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        found = script(expression, 4)
        if found == wanted:
            return
        time.sleep(.12)
    raise RuntimeError(f'{expression} expected {wanted}, got {found}')


def identify():
    previous = script('player.GetName')
    take_action('000A75')
    until('MenuMode 1051', '1')
    require(do('SetTextInputString "Frankie West"'), '1', 'test driver')
    time.sleep(.4)
    require(do('ClickMenuButton "TextEditMenu#1"'), '1', 'enter name')
    until('player.AuxVarGetStr "*FCLApplicant"', 'Frankie West')
    require(script('player.GetName'), previous, 'unchanged until signed')


def portrait():
    take_action('000A73')
    require(wait('race_menu', '1', 8), True, 'native face')
    until('player.AuxVarGetFlt "*FCLPhotoState"', '1')
    time.sleep(1)
    for _ in range(4):
        require(do(f'ClickMenuButton "{FACE}/RSM_next_button" 1'), '1', 'next appearance page')
        time.sleep(.9)
    require(wait('message', '1', 6) and press('Yes') is True, True, 'accept appearance')
    require(wait('race_menu', '0', 10), True, 'close face')
    until('player.AuxVarGetFlt "*FCLNative"', '0')
    time.sleep(.5)
    require(value('*FCLPhotoState'), '1', 'portrait ready')


def dials():
    before = current()
    require(score('*FCLDraft'), [5] * 7, 'seven counters')
    for key in range(5):
        take_action(f'{0xA64 + key:06X}')
        require(script('MenuMode 1074'), '0', 'board stays in view')
        until('player.AuxVarGetFlt "*FCLPoints"', str(4 - key))
        until('player.AuxVarGetFlt "*FCLHeld"', '0')
        until('player.AuxVarGetFlt "*FCLRedraw"', '0')
        require(query(f'{0xA98 + key:06X}', 'rThing.GetNifBlockFlag "FCLDial6" 0'), '0', 'lit score')
        require(query('000AA0', f'rThing.GetNifBlockFlag "FCLDial{4 - key}" 0'), '0', 'remaining')
    until('player.AuxVarGetFlt "*FCLTested"', '1')
    require(current(), before, 'uncommitted actor')
    require(score('*FCLDraft'), [6, 6, 6, 6, 6, 5, 5], 'draft')


def card_count():
    return query('000A50', 'player.GetItemCount rThing')


def printer():
    take_action('000A6C')
    until('player.AuxVarGetFlt "_FCLTray"', '2', 12)
    require(value('_FCLIssued'), '1', 'print signed')
    require(current(), [6, 6, 6, 6, 6, 5, 5], 'signed base')
    require(score('_FCLScores'), current(), 'matching record')
    require(script('player.AuxVarGetStr "_FCLName"'), 'Frankie West', 'signed name')
    require(script('player.GetName'), 'Frankie West', 'actor name')
    require(script('player.AuxVarGetRef "_FCLRace"'), script('player.GetRace'), 'issued race')
    require(card_count(), '0', 'nothing in pocket until collected')
    require(exits(), ['1'] * 3, 'doors held while in tray')
    require(query('000A52', 'rThing.GetDisabled'), '0', 'card in slot')
    print('card y', query('000A52', 'rThing.GetPos Y'), 'printed', value('*FCLPrintState'), flush=True)
    if os.environ.get('FC_MACHINE') == 'desk':
        require(do('player.SetAngle X 43'), '1', 'look down at tray')
        print(order('console', 'fov 32'), flush=True)
        time.sleep(.8)
        diagnostic_frame('tray')
        print(order('console', 'fov 75'), flush=True)
        require(do('player.SetAngle X 15'), '1', 'restore desk angle')


def restart_tray(profile):
    """Cross a real save boundary while the license is out of reach of inventory."""
    name = 'PrintInSlot'
    record = profile / 'saves' / (name + '.fos')
    if record.exists():
        raise RuntimeError('Expected an empty private profile')
    count = int(script('player.AuxVarSize "_FCLPhotoData"'))
    if not 1 <= count <= 48:
        raise RuntimeError('Signed portrait absent')

    def signature():
        blocks = (script(f'player.AuxVarGetStr "_FCLPhotoData" {i}', 4) for i in range(count))
        return hashlib.sha256(''.join(blocks).encode('ascii')).hexdigest()

    original = signature()
    print(order('console', 'save ' + name), flush=True)
    time.sleep(4)
    require(record.is_file(), True, 'tray save')
    take_action('000A52')
    expect('Put away')
    require(card_count(), '1', 'first pickup')
    print(order('console', 'load ' + name, 15), flush=True)
    time.sleep(7)
    until('player.AuxVarGetFlt "_FCLTray"', '2')
    require(card_count(), '0', 'restored unclaimed tray')
    require(exits(), ['1'] * 3, 'reloaded exits held')
    require(original == signature(), True, 'portrait unchanged on disk')
    require(query('000A52', 'rThing.GetDisabled'), '0', 'printed card restored')
    require(query('000A52', 'rThing.GetInteractionDisabled'), '0', 'can collect after reload')


def pickup():
    take_action('000A52')
    require(wait('message', '1', 6), True, 'picked up card')
    time.sleep(1)
    print('visible card', panel(), 'photo', value('*FCLPhotoState'), flush=True)
    diagnostic_frame('card')
    expect('Put away')
    require(card_count(), '1', 'exactly one license')
    require(exits(), ['0'] * 3, 'doors released')
    require(call(1), '0', 'no second first issue')


def correction():
    original = score('_FCLScores')
    require(call(3), '1', 'story permits correction')
    expect('Review dials')
    until('MenuMode 1074', '1')
    for target in ('decrease_value', 'next_page', 'increase_value', 'exit_menu'):
        require(do(f'ClickMenuButton "LoveTesterMenu/{target}"'), '1', target)
        time.sleep(1.2)
    until('MenuMode 1074', '0')
    require(score('*FCLDraft') != original, True, 'edited draft')
    expect('Cancel')
    require(score('_FCLScores'), original, 'cancel kept card')
    require(current(), original, 'cancel kept actor')


def checks():
    for name in ('LicenseDesk', 'LicenseFeed', 'LicenseNative', 'LicenseMachine', 'LicenseSign', 'LicenseScreen',
                 'License', 'LicenseGate', 'LicenseHold', 'LicenseName', 'LicenseStats',
                 'LicenseUsed', 'LicensePaint', 'LicenseShow', 'LicensePick', 'Enter'):
        require(script(f'CompileScript "FCVault/{name}.txt"', 4).endswith('kind 17'), True, name)


def through_opening():
    """New plays the map and the first drive before the desk. No dialog of any plugin may open on the way."""
    began, last = time.monotonic(), None
    while time.monotonic() - began < 240:
        now = state()
        if now.get('message') == '1' and value('*FCLMode') != '1':
            text = script('GetUIString "MessageMenu/NOGLOW_BRANCH/MM_MainRect/MM_MessageText/string"', 4)
            raise RuntimeError(f'A dialog opened over the opening: {text[:80]}')
        here = now.get('cell'), value('*FCMapState'), value('*FCLMode')
        if here != last:
            print('Opening', round(time.monotonic() - began), *here, flush=True)
            last = here
        if value('*FCLMode') == '1' and value('*FCLSlide') == '1':
            return
        time.sleep(.5)
    raise RuntimeError('The opening never reached the desk')


def run(profile):
    diagnostic = os.environ.get('FC_MACHINE', 'desk') != 'new'
    if diagnostic:
        enter()
    else:
        first()
    try:
        checks()
        if diagnostic:
            require(do('player.AuxVarSetFlt "_FCLApplication" 1'), '1', 'diagnostic application')
            require(state().get('message'), '0', 'no creation dialog')
        else:
            through_opening()
            require(value('_FCLApplication'), '1', 'new application')
            require(script('player.GetEquippedObject 2 != 0'), '1', 'dressed')
            diagnostic_frame('desk')
        require(card_count(), '0', 'no free card')
        take_action('000A6C')
        require(value('_FCLIssued'), '0', 'premature print refused')
        require(exits(), ['1'] * 3, 'licensed exits held')
        identify()
        portrait()
        dials()
        printer()
        if not diagnostic:
            restart_tray(profile)
        pickup()
        require(call(2), '1', 'scripted identification')
        expect("That's me")
        require(value('_FCLResult'), '1', 'identity accepted')
        require(do('let rID := GetFormFromMod "OpenNV.esp" "000A50"', 'player.EquipItem rID',
                   refs='ref rID\n'), '1', 'inventory use')
        expect('Put away')
        require(value('_FCLResult'), '1', 'reader preserved choice')
        require(card_count(), '1', 'inventory card remains')
        correction()
        print('KIOSK FLOW', 'diagnostic jump' if diagnostic else 'new game', flush=True)
    except Exception:
        readout()
        raise
