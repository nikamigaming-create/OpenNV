"""Small diagnostic sample of each real screen in the private compositor."""
import base64
from pathlib import Path
import time

from boxes import press
import machine_wire as desk
from eye_check import composing, sim, lens, photo
from locker import require, query
from room import do
import wire

LIGHTING = Path(__file__).resolve().parents[1] / 'asterisk-build/lighting'


def check(label, delay=1.25):
    time.sleep(delay)
    print('Studio', label, wire.state().get('cell'), wire.script('GetActiveMenuMode'), flush=True)
    photo(LIGHTING / f'rt-{label}.png')


def position():
    sim('hand l grip pose -0.33 0.78 -0.09 12 -53 6',
        'hand r grip pose 0.33 0.78 -0.09 -12 -53 -6',
        'spectator pose 0 1.5 -0.16 0 -16 0')
    lens(16)


def menus(mm=16):
    sim('spectator off', 'head pose 0 1.55 0 0 0 0')
    lens(mm)


def inspect_portrait():
    from trip_wire import FRESH
    n = int(wire.script('player.AuxVarSize "_FCLPhotoData"', 3))
    if not 1 <= n <= 48:
        raise ValueError('Portrait unavailable')
    code = ''.join(wire.script(f'player.AuxVarGetStr "_FCLPhotoData" {i}', 3) for i in range(n))
    if not code.startswith("J1:"):
        raise ValueError('Photo format')
    data = base64.b64decode(code[3:], validate=True)
    if FRESH:
        with (wire.WIRE.parent / 'portrait.jpg').open('xb') as shot:
            shot.write(data)
    else:
        prior = LIGHTING / 'rt-portrait.jpg'
        if prior.exists():
            require(prior.read_bytes() == data, True, 'same fixture portrait')
        else:
            prior.write_bytes(data)


def run(profile):
    LIGHTING.mkdir(parents=True, exist_ok=True)
    log = wire.WIRE.parent / 'game/FCLicensePhoto.log'
    if not log.is_file() or 'Private simulator portrait ready' not in log.read_text(errors='replace'):
        raise RuntimeError('Private portrait plugin did not verify the simulator')
    with composing():
        position()
        check('desk', 3)
        desk.readout()
        desk.take_action('000A75')
        desk.until('MenuMode 1051', '1')
        require(do('SetTextInputString "Frankie West"'), '1', 'name')
        menus()
        check('name')
        require(do('ClickMenuButton "TextEditMenu#1"'), '1', 'accept name')
        desk.until('player.AuxVarGetStr "*FCLApplicant"', 'Frankie West')
        sim('head pose 0 1.14 0 0 0 0')
        desk.take_action('000A73')
        require(wire.wait('race_menu', '1', 10), True, 'face')
        do('SetCursorPos 80 50')
        check('mirror', 2)
        sim('head pose -.063 1.052 -.65 0 -4 0')
        check('face-driver')
        sim('head pose -.071 1.05 -.89 0 -4 0')
        check('close')
        print('Draft outcome', desk.value('*FCLPhotoState'), flush=True)
        for page in range(4):
            require(do(f'ClickMenuButton "{desk.FACE}/RSM_next_button" 1'), '1', 'appearance page')
            time.sleep(.9)
            if page == 0:
                sim('head pose 0 1.05 -.43 0 -4 0')
                check('face-edit')
            elif page < 3:
                check('face-step' + str(page))
        require(wire.wait('message', '1', 6) and press('Yes') is True, True, 'confirm')
        require(wire.wait('race_menu', '0', 8), True, 'face closed')
        desk.until('player.AuxVarGetFlt "*FCLNative"', '0')
        menus()
        sim('spectator pose 0 1.20 -0.54 0 -32 0')
        lens(26)
        check('dials')
        desk.dials()
        check('numbers', .5)
        desk.readout()
        desk.printer()
        inspect_portrait()
        sim('spectator pose -0.04 1.22 -0.4 0 -41 0')
        lens(29)
        check('tray', 2.2)
        menus()
        desk.take_action('000A52')
        require(wire.wait('message', '1', 6), True, 'card on screen')
        check('card', 2)
        lens(23)
        check('card-macro')
        menus(16)
        desk.expect('Put away')
        require(desk.card_count(), '1', 'one card')
        require(desk.exits(), ['0'] * 3, 'doors clear')
        print('SIMULATOR DESK FLOW', flush=True)


def motion(tracing):
    from PIL import Image, ImageChops, ImageStat
    print('Control state', wire.state(), desk.value('*FCLSlide'), desk.value('*FCLMode'),
          wire.script('GetPlayerControlsDisabled'), wire.script('MenuMode'), flush=True)
    with composing():
        sim('spectator off', 'head pose 0 1.55 0 0 -10 0',
            'hand l grip pose -0.33 0.78 -0.09 12 -53 6',
            'hand r grip pose 0.33 0.78 -0.09 -12 -53 -6')
        lens(17)
        check('cold-default' if tracing else 'unlit-default', 2)
        if not tracing:
            return
        sim('head pose 0 1.55 0 45 -10 0')
        check('cold-head')
        do('player.SetAngle Z 40')
        print('Facing', wire.script('player.GetAngle Z'), flush=True)
        check('cold-turn')
        sim('spectator pose 0 1.53 0 0 -16 0')
        lens(32)
        check('cold-camera')
        do('let rMarker := GetFormFromMod "OpenNV.esp" "000A01"',
           'player.MoveTo rMarker', refs='ref rMarker\n')
        print('Highway', wire.wait('cell', '000A00 kind 57', 10), wire.state(), flush=True)
        check('cold-road', 3)
        sim('spectator pose 0 1.55 0 -45 0 0')
        lens(14)
        check('cold-road2')
    for name in ('head', 'turn', 'camera', 'road', 'road2'):
        with Image.open(LIGHTING / 'rt-cold-default.png') as original, Image.open(
                LIGHTING / ('rt-cold-' + name + '.png')) as frame:
            print('View delta', name, ImageStat.Stat(ImageChops.difference(original, frame)).mean, flush=True)


def audio_trial(profile):
    from studio_take import record
    # The audio adapter opens lazily. Give the mixer one small pre-roll
    # click before opening the bounded process-only loopback stream.
    position()
    do('player.AuxVarSetFlt "*FCDeskFX" 1')
    time.sleep(.7)
    with record('desk_sound', 18, 'WrenDispatch', 'WrenDesk', 'WrenLens'):
        sim('spectator to 0 1.55 0 0 -9 0 4600')
        for index, effect in ((1, 1), (4, 3), (5, 2)):
            require(do(f'player.AuxVarSetFlt "*FCWrenSay" {index}',
                       f'player.AuxVarSetFlt "*FCDeskFX" {effect}'), '1', 'request voice')
            desk.until('player.AuxVarGetFlt "*FCWrenVoice"', str(index), 3)
            if index == 4:
                sim('spectator to -0.11 1.6 -0.41 -4 -11 0 3800')
            if index == 5:
                sim('spectator to 0 1.47 -0.6 0 1 0 3100')
            desk.until('player.AuxVarGetFlt "*FCWrenVoice"', '0', 7)
            time.sleep(.22)
        time.sleep(.65)
