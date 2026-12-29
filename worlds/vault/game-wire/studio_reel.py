"""Direct the live right eye at the same controls used in a flat game."""
import time

from eye_check import lens, sim, composing
from locker import require
import machine_wire as desk
from room import do
from studio_take import record
from studio_walk import check, menus
import wire


def say(index, effect=0):
    desk.until('player.AuxVarGetFlt "*FCWrenVoice"', '0', 7)
    require(do(f'player.AuxVarSetFlt "*FCWrenSay" {index}',
               f'player.AuxVarSetFlt "*FCDeskFX" {effect}'), '1', 'radio')
    desk.until('player.AuxVarGetFlt "*FCWrenVoice"', str(index), 3)


def finish_line():
    desk.until('player.AuxVarGetFlt "*FCWrenVoice"', '0', 7)
    time.sleep(.35)


def opening():
    require(desk.value('*FCLSlide'), '1', 'live name plate')
    sim('head pose 0 1.55 0 0 0 0',
        'hand l grip pose -0.33 0.78 -0.09 12 -53 6',
        'hand r grip pose 0.33 0.78 -0.09 -12 -53 -6',
        'spectator pose -0.88 1.61 -0.19 -44 -10 0')
    lens(15)
    do('player.AuxVarSetFlt "*FCDeskFX" 1')
    time.sleep(1)
    with record('FirstShift', 26, 'WrenDispatch', 'WrenDesk', 'WrenLens', keep=True):
        sim('spectator to 0.07 1.54 -0.15 2 -14 0 4800')
        time.sleep(.35)
        say(1)
        finish_line()
        sim('spectator to 0 1.42 -0.61 0 -15 0 3260')
        say(4)
        finish_line()
        do('player.AuxVarSetFlt "*FCDeskFX" 1')
        desk.take_action('000A75')
        desk.until('MenuMode 1051', '1')
        menus(22)
        name = 'Frankie West'
        for count in range(1, len(name) + 1):
            do(f'SetTextInputString "{name[:count]}"')
            time.sleep(.055)
        time.sleep(.6)
        require(do('ClickMenuButton "TextEditMenu#1"'), '1', 'name entered')
        desk.until('player.AuxVarGetStr "*FCLApplicant"', name)
        sim('spectator pose 0 1.43 -0.35 0 -9 0')
        lens(20)
        sim('spectator to 0 1.55 -0.71 0 5 0 3800')
        say(5)
        finish_line()
        time.sleep(.38)
    with composing():
        sim('spectator off', 'head pose 0 1.14 0 0 0 0')
        lens(16)
        desk.take_action('000A73')
        require(wire.wait('race_menu', '1', 10), True, 'face')
        do('SetCursorPos 80 50')
        check('mirror', 2)
        sim('head pose -.063 1.052 -.65 0 -4 0')
        check('face')
        sim('head pose -.071 1.05 -.89 0 -4 0')
        check('close')
