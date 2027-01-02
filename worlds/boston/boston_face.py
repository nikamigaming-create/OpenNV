"""Looks the converted people in the face, from across the street to an arm's length, and one of New Vegas's own beside them to compare.
private_run.py starts it, face.cmd starts that.

New Vegas moves a face only when the player is near. So a face that is right from four metres away can still be wrong at one.
"""
import json
import math
import os
from pathlib import Path
import sys
import time

import room
import wire
from stream_wire import WIRE_MOD                                     # noqa: F401  (private_run reads it)

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worlds.boston import person
from worlds.boston.block import LIFT
from worlds.boston.person import do, here, put, settled

FOLK, OUT = Path(os.environ['FC_BOSTON_FOLK']), Path(os.environ['FC_BOSTON_OUT'])
PLUGINS, EXTRA_MODS, WISHES = ('FCBoston.esp', 'FCBostonFolk.esp'), (), (('fDefaultMasterVolume', 0),)
DISPLAY = (1920, 1080)
STREET = 27200, -14300, LIFT + 520                                          # the open street in the sun
UNIT, FROM = 70, (4, 1.8, 1, .7)                                     # game units in a metre, and how many metres away he stands


def prepare(root):
    OUT.mkdir(parents=True, exist_ok=True)
    return {'Boston': Path(os.environ['FC_BOSTON']), 'Folk': FOLK}


def say(what, **told):
    person.write(OUT / 'face.txt', what, told)


def asked(number, what):
    return float(wire.script(f'ref rWho\nbegin function {{}}\nlet rWho := GetFormFromMod "FCBostonFolk.esp" "{number:06X}"\nSetFunctionValue (rWho.{what})\nend'))


def told(number, *orders):
    wire.script('\n'.join(['ref rWho', 'begin function {}', f'let rWho := GetFormFromMod "FCBostonFolk.esp" "{number:06X}"', *(f'rWho.{order}' for order in orders), 'SetFunctionValue 1', 'end']))


def looked_at(number, name):
    """The one person alone in the open street, standing still, and the player in front."""
    x, y, z = STREET
    told(number, 'SetRestrained 1', f'SetPos X {x}', f'SetPos Y {y}', f'SetPos Z {z}', 'SetAngle Z 180')
    for metres in FROM:
        put((x, y - metres * UNIT, z))
        do('player.SetAngle Z 0', 'player.SetAngle X 0')
        time.sleep(2)
        at = [round(asked(number, f'GetPos {axis}')) for axis in 'XYZ']
        say('face', name=name, metres=metres, at=at, he=[round(a) for a in here()], loaded=asked(number, 'HasLoaded3D'), came=wire.sight(OUT / f'face-{name}-{metres}.png'))
    told(number, 'SetPos Y ' + str(y + 20 * UNIT))


def run(profile):
    person.asked_about(play, OUT)


def play():
    (OUT / 'face.txt').unlink(missing_ok=True)
    who = json.loads((FOLK / 'about-folk.json').read_text())['who']
    guests = [w for w in who if w[1] == 'guest']
    room.enter('FCVault')
    do('SetInCharGen 0', 'set GameHour to 12', 'player.SetGhost 1', person.NO_FALLS)
    x, y, z = STREET
    wire.order('console', f'cow FCBostonBlock {x // 4096} {y // 4096}')
    settled(STREET)
    put(STREET)
    time.sleep(6)
    for k, (number, *_) in enumerate([*guests, next(w for w in who if w[1] == 'talk')]):
        looked_at(number, f'guest{k}' if k < len(guests) else 'native')
    say('complete')
    if os.environ.get('FC_BOSTON_ASK'):
        raise RuntimeError('All faces were looked at')
