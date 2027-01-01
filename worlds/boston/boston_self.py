"""Makes a character with the Reflectron at the vault's license desk, as every start of the game does, and looks whether the same one arrives in
Boston and comes back out of a save there. private_run.py starts it, self.cmd starts that.

The pages of the face maker are clicked by the trial. Nothing about the character is set by a script.
"""
import os
from pathlib import Path
import sys
import time

import machine_wire as desk
import room
import wire
from stream_wire import WIRE_MOD                                     # noqa: F401  (private_run reads it)

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worlds.boston import person
from worlds.boston.person import do, put, settled

OUT = Path(os.environ['FC_BOSTON_OUT'])
STREET = 27200, -14300, 560                                          # in the open, with the sun from the front
PLUGINS, EXTRA_MODS, WISHES = ('FCBoston.esp',), desk.EXTRA_MODS, desk.WISHES
DISPLAY = (1920, 1080)
SAVE = 'FCBostonSelf'
LINES, PAGES = 1194, dict(sex=470, race=470, face=554, hair=None)      # where the second line stands, and the line Randomize
ASKS = dict(name='player.GetName', woman='player.GetIsSex Female', race='player.GetRace', hair='GetHair rBase', eyes='GetEyes rBase', length='GetHairLength rBase')
NEXT = f'ClickMenuButton "{desk.FACE}/RSM_next_button" 1'


def prepare(root):
    OUT.mkdir(parents=True, exist_ok=True)
    return {'Boston': Path(os.environ['FC_BOSTON']), **desk.prepare(root)}


def say(what, **told):
    person.write(OUT / 'self.txt', what, told)


def who():
    return {name: wire.script(f'ref rBase\nbegin function {{}}\nlet rBase := player.GetBaseObject\nSetFunctionValue ({ask})\nend') for name, ask in ASKS.items()}


def portrait(name):
    """A picture of him from the front, in third person."""
    do('ToggleFirstPerson 0', 'player.SetAngle X 0')
    time.sleep(1.5)
    say('picture', name=name, came=wire.sight(OUT / f'self-{name}.png'))
    do('ToggleFirstPerson 1')


def choose(y):
    """Points at a line of the face maker's list, 1920 by 1080, and presses the left mouse button (256 among the script extender's keys)."""
    before = who()
    do(f'SetCursorPos {LINES} {y}')
    time.sleep(.5)
    lit = wire.script('GetActiveUIComponentFullName')
    for way in ('TapKey 256', f'ClickMenuButton "{lit}"', 'TapKey 28'):
        do(way)
        time.sleep(.8)
        now = who()
        if now != before:
            return dict(lit=lit, way=way, changed=[k for k in now if now[k] != before[k]])
        if y == PAGES['face']:                                   # a face by chance shows in the picture only
            return dict(lit=lit, way=way)
    return dict(lit=lit, way=None)


def made():
    """Opens the face maker at the desk, becomes an Asian woman with a face by chance, and says yes at the end."""
    desk.take_action('000A73')
    desk.require(wire.wait('race_menu', '1', 8), True, 'the face maker')
    time.sleep(1.5)
    for page, y in PAGES.items():
        if y:
            say('page', page=page, **choose(y))
        wire.sight(OUT / f'self-page-{page}.png')
        wire.script(NEXT)
        time.sleep(1)
    desk.require(wire.wait('message', '1', 6) and desk.press('Yes') is True, True, 'this is me')
    desk.require(wire.wait('race_menu', '0', 10), True, 'the face maker closes')


def same(where, character):
    now = who()
    say(where, **now)
    if now != character:
        raise RuntimeError(f'Somebody else stands {where}: {now} instead of {character}')


def run(profile):
    person.asked_about(play, OUT)


def play():
    (OUT / 'self.txt').unlink(missing_ok=True)
    room.enter('FCVault')
    do('SetInCharGen 0', 'set GameHour to 13', person.NO_FALLS)
    first = who()
    say('before', **first)
    desk.identify()
    made()
    character = who()
    say('made', **character)
    if character == first:
        raise RuntimeError('The face maker changed nothing')
    portrait('vault')
    wire.order('console', f'cow FCBostonBlock {STREET[0] // 4096} {STREET[1] // 4096}')
    settled(STREET)
    put(STREET)
    same('in Boston', character)
    portrait('boston')
    wire.order('console', f'save {SAVE}')
    time.sleep(4)
    wire.order('console', f'load {SAVE}', 15)
    time.sleep(5)
    settled(STREET)
    same('after the save', character)
    say('complete', whole=True)
