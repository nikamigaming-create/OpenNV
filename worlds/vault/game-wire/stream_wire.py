"""How fast one can cross the Mojave before New Vegas breaks up, in the private flat game. The first two tests of "One map without cells" in docs/plan.md.

The driver is carried in a straight line at one speed after another, and then in a circle over land that is already there. The game's own
clock is not asked: the wire measures every picture and tells the slowest of each quarter of a second.
"""
import time
from pathlib import Path

import room
import wire
from room import do

PLUGINS, EXTRA_MODS = (), ()
SPEEDS = 1000, 2000, 4000, 8000, 16000                  # units a second. 1000 are 51 km/h
START, HIGH, SOUTH = (-20000, 62000), 17000, -46000     # Along the middle of the Mojave, over every roof
SECONDS = 9
FLY = 'FCStream/Fly.txt'
SCRIPT = Path(__file__).with_name('fly.txt')
COUNTS = '*FCFlyCount', '*FCFlySum', '*FCFlyWorst', '*FCFlyLate', '*FCFlyStuck'


def prepare(root):
    mod = root / 'stream'
    target = mod / 'NVSE/user_defined_functions' / FLY
    target.parent.mkdir(parents=True)
    target.write_text(SCRIPT.read_text('ascii'), encoding='ascii')
    return {'Stream': mod}


def say(*words):
    print('Fly', *words, flush=True)


def fly(how, speed, x, y):
    """Quarter seconds of flight: the mean and the worst picture of each, in milliseconds."""
    do('player.AuxVarSetFlt "*FCFly" 0', f'player.AuxVarSetFlt "*FCFlyX" {x}', f'player.AuxVarSetFlt "*FCFlyY" {y}', 'player.AuxVarSetFlt "*FCFlyTurn" 0',
       f'player.AuxVarSetFlt "*FCFlySpeed" {speed}', f'player.SetPosEx {x} {y} {HIGH}', 'player.SetAngle Z 180', 'player.SetAngle X 18')
    time.sleep(7)                                       # the land here comes in before the clock runs
    do(*(f'player.AuxVarSetFlt "{name}" 0' for name in COUNTS), f'player.AuxVarSetFlt "*FCFly" {how}')
    end, seen, told = time.monotonic() + SECONDS, None, []
    while time.monotonic() < end:
        now = wire.state()
        if now.get('frame') != seen and now.get('slowest_ms'):
            seen = now['frame']
            told.append((1000 / max(1, float(now['fps'])), float(now['slowest_ms'])))
        if how == 1 and float(wire.script('player.AuxVarGetFlt "*FCFlyY"')) < SOUTH:
            break
        time.sleep(.05)
    do('player.AuxVarSetFlt "*FCFly" 0')
    told = told[2:]
    means, worst = sorted(a for a, _ in told), sorted((b for _, b in told), reverse=True)
    say(('', 'straight', 'circle')[how], speed, 'units a second', round(speed * .01428 * 3.6), 'km/h', len(told), 'quarters, mean', f'{sum(means) / len(means):.1f}',
        'ms, worst pictures', ' '.join(f'{b:.0f}' for b in worst[:6]), 'quarters with one over 25 ms:', sum(b > 25 for b in worst), 'over 50 ms:', sum(b > 50 for b in worst))
    frames, spent, slowest, late, stuck = (float(wire.script(f'player.AuxVarGetFlt "{name}"')) for name in COUNTS)
    say('   as the script saw it:', int(frames), 'pictures, mean', f'{1000 * spent / max(1, frames):.1f} ms, worst {1000 * slowest:.0f} ms, over 25 ms: {late:.0f}, over 50 ms: {stuck:.0f}')


def run(profile):
    room.enter('Goodsprings')
    say('started', do('player.SetGhost 1', 'DisablePlayerControls 1 1 1 1 1 1 1', f'let rFly := CompileScript "{FLY}"', 'SetGameMainLoopCallback rFly 1 1 1', refs='ref rFly\n'),
        wire.state())
    for speed in SPEEDS:
        fly(1, speed, *START)
    for speed in SPEEDS:
        fly(2, speed, -20000, 20000)
