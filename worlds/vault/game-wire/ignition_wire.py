"""Start a real new game and observe the privately rendered opening."""
import time
import os

import wire
import license_wire
import machine_wire as desk
from locker import require
from origin import click
from room import do
from studio_road import shot
from studio_take import record
from studio_walk import menus
from eye_check import lens, sim


def begin(profile):
    require(not list((profile / 'saves').glob('*.fos')), True, 'empty isolated profile')
    require(wire.wait('main_menu', '1', 70), True, 'start menu')
    time.sleep(8)
    license_wire.notice()
    # Wait for the title to accept focus before clicking through its own menu.
    time.sleep(57)
    print('First title', wire.state(), flush=True)
    menus(23)
    do('SetCursorPos 36 42')
    shot('title', 1)
    require(do('player.AuxVarSetFlt "*FCTitleCue" 1'), '1', 'original title motif')
    time.sleep(.1)
    print('First title motif', desk.value('*FCTitleCue'), desk.value('*FCScoreVoice'), flush=True)
    try:
        with record('Title', 23, keep=True):
            time.sleep(2.25)
            click('main', 'new', 14)
            time.sleep(2.7)
    except ValueError as why:
        print('First title picture rejected', why, flush=True)
    if wire.state().get('main_menu') == '1' and wire.alive():
        print('First confirmation', wire.script('GetActiveMenuMode'), flush=True)
        shot('new-game', .2)
        click('confirm', 'yes', 6)
    require(wire.wait('cell', '000A00 kind 57', 64), True, 'highway at New')
    require(wire.wait('loading', '0', 12), True, 'windshield visible')
    sim('hand l grip pose -0.33 0.78 -0.09 12 -53 6',
        'hand r grip pose 0.33 0.78 -0.09 -12 -53 -6',
        'spectator pose 0 1.39 -.06 0 -3 0')
    lens(18)
    try:
        with record('FirstLight', 40, keep=True):
            prev = None
            start = time.monotonic()
            while time.monotonic() - start < 33:
                now = wire.state()
                if now.get('loading') == '1' or now.get('cell', '').endswith('000800 kind 57'):
                    break
                t = float(desk.value('*FCFirstTime'))
                if int(t) != prev:
                    print('First road', round(time.monotonic()-start, 2), t,
                          desk.value('*FCFirst'), desk.value('*FCScoreVoice'), desk.value('*FCRoadLoop'), flush=True)
                    prev = int(t)
                if t >= 23.6:
                    break
                time.sleep(.19)
    except ValueError as why:
        print('First road picture rejected', why, flush=True)
    require(wire.wait('cell', '000800 kind 57', 16), True, 'arrival at RobCo')
    require(wire.wait('loading', '0', 8), True, 'lighting ready')
    sim('spectator pose 0 1.24 -.35 0 -17 0')
    lens(21)
    time.sleep(2)
    print('First stand', [desk.value(k) for k in ('*FCFirst','_FCFirstCab','*FCFirstStand',
          '*FCLMode','*FCLSlide','*FCScoreVoice','*FCWrenVoice','_FCDeskLine')], wire.state(), flush=True)
    shot('initial-plate', .45)
    require(desk.exits(), ['1'] * 3, 'all exits held')
    require(desk.card_count(), '0', 'no card yet')
    require(desk.value('*FCLMode'), '1', 'mandatory issue')


def controls(profile):
    import dial_check
    desk.identify()
    menus(16)
    desk.portrait()
    sim('spectator pose -.14 1.19 -.49 0 -29 0')
    lens(22)
    shot('reset-before', .85)
    try:
        dial_check.initial(profile, method=os.environ.get('FC_DIAL_TEST', 'xr'))
    finally:
        print('First dials', desk.score('*FCLDraft'), desk.value('*FCLPoints'), flush=True)
        shot('reset-end')
