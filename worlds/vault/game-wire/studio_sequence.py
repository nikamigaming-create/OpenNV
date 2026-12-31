"""Film the player's opening on the actual, fully composed right eye."""
import time

import wire
import machine_wire as desk
from boxes import press
from eye_check import sim, lens, composing
from locker import require
from room import do
from studio_take import record
from studio_walk import menus, check, inspect_portrait


def announced(index):
    desk.until('player.AuxVarGetFlt "_FCDeskLine"', str(index), 12)
    desk.until('player.AuxVarGetFlt "*FCWrenSay"', '0', 4)
    desk.until('player.AuxVarGetFlt "*FCWrenVoice"', '0', 12)
    time.sleep(.3)


def issue(profile, *, signed_in=False):
    if not signed_in:
        announced(4)
        desk.identify()
        announced(5)
    else:
        require(wire.script('player.AuxVarGetStr "*FCLApplicant"'), 'Frankie West', 'same applicant')
        require(desk.value('_FCDeskLine'), '5', 'heard the camera direction')
    sim('spectator off', 'head pose 0 1.14 -.16 0 -1 0',
        'hand l grip pose -0.33 0.78 -0.09 12 -53 6',
        'hand r grip pose 0.33 0.78 -0.09 -12 -53 -6')
    lens(16)
    do('SetCursorPos 35 42')
    time.sleep(.4)
    with record('PhotoBooth', 29, 'WrenDials', keep=True):
        desk.take_action('000A73')
        require(wire.wait('race_menu', '1', 10), True, 'camera view')
        do('SetCursorPos 35 42')
        sim('head to -.01 1.052 -.68 0 -4 0 2800')
        desk.until('player.AuxVarGetFlt "*FCLPhotoState"', '1')
        time.sleep(2.45)
        for page in range(4):
            require(do(f'ClickMenuButton "{desk.FACE}/RSM_next_button" 1'), '1', 'appearance page')
            if page == 0:
                sim('head to .008 1.067 -.55 0 -4 0 5200')
            time.sleep(1.28 if page < 3 else .28)
        require(wire.wait('message', '1', 6) and press('Yes') is True, True, 'confirm identity')
        require(wire.wait('race_menu', '0', 8), True, 'face closed')
        sim('spectator pose 0 1.25 -.43 0 -13 0')
        lens(21)
        sim('spectator to 0 1.20 -.61 0 -29 0 2900')
        announced(6)
        time.sleep(.5)
    sim('spectator pose 0 1.18 -.48 0 -29 0')
    lens(25)
    with record('SevenSwitches', 39, 'WrenLever', keep=True):
        if signed_in:
            sim('spectator to -.065 1.17 -.51 2 -32 0 3500')
            for i in (1, 2):
                desk.take_action('000A64')
                desk.until('player.AuxVarGetFlt "*FCLPoints"', str(5-i))
                time.sleep(.65)
            require(desk.score('*FCLDraft'), [7] + [5]*6, 'two wrong clicks')
            time.sleep(.9)
            desk.take_action('000A77')
            desk.until('player.AuxVarGetFlt "*FCLPoints"', '5')
            require(desk.score('*FCLDraft'), [5]*7, 'all five after RESET')
            time.sleep(1.15)
        sim('spectator to .025 1.17 -.55 -2 -32 0 6200')
        time.sleep(.6)
        for i in range(5):
            desk.take_action(f'{0xA64+i:06X}')
            desk.until('player.AuxVarGetFlt "*FCLPoints"', str(4-i))
        announced(7)
        require(desk.score('*FCLDraft'), [6]*5+[5]*2, 'all seven scores')
        desk.take_action('000A6C')
        sim('spectator to -.035 1.22 -.49 0 -43 0 2450')
        desk.until('player.AuxVarGetFlt "_FCLTray"', '2', 12)
        desk.until('player.AuxVarGetFlt "*FCLPrintState"', '3', 6)
        time.sleep(2)
    inspect_portrait()
    require(desk.exits(), ['1'] * 3, 'held until pickup')
    sim('spectator pose -0.04 1.22 -0.4 0 -41 0')
    lens(30)
    with record('Pocket', 26, 'WrenMap', keep=True):
        sim('spectator to -0.047 1.07 -0.65 0 -46 0 2950')
        time.sleep(3.2)
        desk.take_action('000A52')
        menus(16)
        require(wire.wait('message', '1', 6), True, 'carried card')
        desk.until('player.AuxVarGetFlt "*FCLPaint"', '3')
        sim('head to 0 1.54 -.33 0 0 0 3050')
        time.sleep(3.5)
        require(press('Put away'), True, 'put away')
        sim('spectator pose .07 1.44 -.24 0 -22 0')
        lens(17)
        sim('spectator to .58 1.47 -.45 52 -21 0 3300')
        announced(8)
        time.sleep(1.15)
    require(desk.card_count(), '1', 'carried license')
    require(desk.exits(), ['0'] * 3, 'released')
    require(desk.score('_FCLScores'), desk.current(), 'stat receipt')
    print('LICENSE FILMED', flush=True)
    with composing():
        check('map', .75)
