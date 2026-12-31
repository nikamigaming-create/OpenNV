"""New, the film on the map, the drive and the license, in the private flat game.

FC_INTRO=watch  the whole film, then a license from a machine that has no camera, then the first load picked at the map
FC_INTRO=skip   a key in the eleventh second of the film, then a license with its picture
"""
import os
import time

import dispatch_stage
import license_wire
import machine_wire as desk
import wire
from locker import query, require
from room import do

PLUGINS = ()
EXTRA_MODS = desk.EXTRA_MODS
WISHES = (('fDefaultMasterVolume', 0), ('bDisable360Controller', 1), ('bMultiThreadAudio', 0))
WATCH = os.environ.get('FC_INTRO', 'watch') == 'watch'
SHOTS = (3, 10, 14, 18, 21, 26, 32, 36, 44, 50, 57, 62, 71, 75)
SPACE = 57


def prepare(root):
    mods = {} if WATCH else desk.prepare(root)
    mods['Dispatch'] = dispatch_stage.stage(root / 'dispatch')
    return mods


def say(*words):
    print('Intro', *words, flush=True)


def press(code):
    require(do(f'TapKey {code}'), '1', 'one key')


def here(number):
    return wire.state().get('cell', '').endswith(number + ' kind 57')


def film():
    """Follows the film by its own clock. Gives the second it was left at."""
    end, last, todo = time.monotonic() + 130, 0, list(SHOTS)
    while time.monotonic() < end:
        if desk.value('*FCMapState') not in ('1', '2', '3'):
            return last
        last = float(desk.value('*FCMapTime')) or last
        if not WATCH and last >= 11:
            press(SPACE)
        elif todo and last >= todo[0]:
            at = todo.pop(0)
            desk.diagnostic_frame(f'intro-{at:02d}')
            say('film', round(last, 2), 'score', desk.value('*FCScoreVoice'), 'engine', desk.value('*FCRoadLoop'))
        time.sleep(.1)
    raise RuntimeError('The film never ended')


def drive():
    began = time.monotonic()
    while not here('000A00'):
        if time.monotonic() - began > 15:
            raise RuntimeError('Never reached the road')
        time.sleep(.1)
    began = time.monotonic()
    time.sleep(1.5)
    require(wire.script('IsPC1stPerson'), '1', 'first person')
    do('player.SetAngle Z 40')
    time.sleep(.5)
    say('driver looks aside', wire.script('player.GetAngle Z'), 'score', desk.value('*FCScoreVoice'))
    require(abs(float(wire.script('player.GetAngle Z')) - 40) < 2, True, 'nobody turned the head back')
    do('player.SetAngle Z 0')
    time.sleep(.2)
    desk.diagnostic_frame('intro-drive')
    while not here('000800'):
        if time.monotonic() - began > 25:
            raise RuntimeError('Never reached the machine')
        time.sleep(.1)
    say('on the road for', round(time.monotonic() - began, 1))


def plain_license():
    """The machine without FCLicensePhoto.dll."""
    desk.identify()
    desk.take_action('000A73')
    require(wire.wait('race_menu', '1', 8), True, 'native face')
    time.sleep(1)
    for _ in range(4):
        require(do(f'ClickMenuButton "{desk.FACE}/RSM_next_button" 1'), '1', 'next appearance page')
        time.sleep(.9)
    require(wire.wait('message', '1', 6) and desk.press('Yes') is True, True, 'accept appearance')
    require(wire.wait('race_menu', '0', 10), True, 'close face')
    desk.until('player.AuxVarGetFlt "*FCLNoCamera"', '1')
    desk.dials()
    desk.take_action('000A6C')
    desk.until('player.AuxVarGetFlt "_FCLTray"', '2', 12)
    desk.take_action('000A52')
    require(wire.wait('message', '1', 6), True, 'picked up card')
    time.sleep(1.5)
    say('paint', desk.value('*FCLPaint'), wire.script('GetUIString "MessageMenu/FCVaultLicense/Pending/string"'))
    desk.diagnostic_frame('intro-card')
    require(desk.value('*FCLPaint'), '3', 'the card counts')
    desk.expect('Put away')


def first_load():
    """The Mojave's name on the map, with the license in the pocket."""
    require(desk.exits(), ['0'] * 3, 'doors released')
    desk.take_action('000C5A')
    time.sleep(2)
    say('after the pick', {k: desk.value(k) for k in ('_FCTripPhase', '_FCTripTo', '_FCTripDraw')}, wire.state().get('message'))
    desk.diagnostic_frame('intro-pick')


def run(profile):
    require(not list((profile / 'saves').glob('*.fos')), True, 'empty profile')
    license_wire.first()
    began = time.monotonic()
    while desk.value('*FCMapState') != '3':
        if time.monotonic() - began > 45:
            raise RuntimeError('The film never began')
        time.sleep(.1)
    left = film()
    say('film left at', round(left, 2))
    if WATCH:
        drive()
    else:
        require(left < 13, True, 'skipped at once')
        time.sleep(1.5)
        require(here('000800'), True, 'straight to the machine')
    time.sleep(1.5)
    require(wire.script('IsPC1stPerson'), '1', 'first person at the machine')
    require(desk.value('*FCLSlide'), '1', 'first page')
    desk.diagnostic_frame('intro-machine')
    if WATCH:
        plain_license()
    else:
        desk.identify()
        desk.portrait()
        desk.dials()
        desk.printer()
        desk.pickup()
    require(query('000A50', 'player.GetItemCount rThing'), '1', 'one license')
    first_load()
