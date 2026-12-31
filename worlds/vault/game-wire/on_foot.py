"""Goes through a place as a player does: his own walking key, over the game's own walkable surfaces, and his own Use key on what he looks at.

The test turns the head, where a player has the mouse. It never moves him and never uses a thing for him: what cannot be reached is an error.
"""
import math
from pathlib import Path
import sys
import time

import eyes
import private_keys
import wire
from locker import require
from room import do

ROOT = next(folder for folder in Path(__file__).resolve().parents if (folder / 'worlds/tests').is_dir())
sys.path[:0] = [str(ROOT), str(ROOT / 'worlds/tests')]
from tactics_route import Routes, surfaces

FORWARD, BACK, LEFT, RIGHT, USE = 0, 1, 2, 3, 5
EYE = 118                                   # how high the eyes are over the feet
PLACES = {'hall': ('OpenNV.esp', {0x000800}), 'house': ('FalloutNV.esm', {0x103DF9}),
          'town': ('FalloutNV.esm', {0x0DAEBA, 0x0DAEBB, 0x0DAEBC, 0x0DAEBD})}


def say(*words):
    print('On foot', *words, flush=True)


def routes(place):
    name, cells = PLACES[place]
    root = wire.WIRE.parent
    plugin = next(p for folder in ('organizer', 'game') for p in (root / folder).rglob(name))
    return Routes(surfaces(plugin, cells=cells))


def hold(control, seconds=None):
    """Hold the key a player has on this control. Without a time it stays down until let go."""
    private_keys.set_key(private_keys.binding(control))
    if seconds:
        time.sleep(seconds)
        let_go()


def let_go():
    private_keys.set_key(0)


def thing(number, plugin='OpenNV.esp'):
    return f'(GetFormFromMod "{plugin}" "{number}")'


def where(it='player'):
    return [float(a) for a in wire.script(f'sv_Construct "%.1f %.1f %.1f" ({it}.GetPos X) ({it}.GetPos Y) ({it}.GetPos Z)').split()]


def face(spot, here):
    do(f'player.SetAngle Z {math.degrees(math.atan2(spot[0] - here[0], spot[1] - here[1])) % 360:.2f}')


def walk(place, goal, near=60, longest=90):
    """Walk there. True on arrival, False when something of the game's own (a talk, a question) opened on the way.

    On every look the way over the walkable surfaces is worked out again from where he stands, and the rays turn him round whatever is in it.
    Without a place there is no such way, and he goes by the rays alone.
    """
    ways = routes(place) if place else None
    seen = eyes.look(things=False)
    began = moved = time.monotonic()
    stood, heading, turned = seen['at'], None, 0
    say('walk', place, [round(a) for a in stood], 'to', [round(a) for a in goal])
    do('player.SetAngle X 0')
    hold(FORWARD)
    try:
        while time.monotonic() - began < longest:
            here = seen['at']
            if seen['menu']:
                say('stopped by menu', seen['menu'], 'at', [round(a) for a in here])
                return False
            if math.dist(goal[:2], here[:2]) < near:
                say('there', [round(a) for a in here], 'after', round(time.monotonic() - began, 1), 's, stuck', turned)
                return True
            way = (ways.way(here, goal) if ways else None) or [goal]
            spot = next((spot for spot in way if math.dist(spot[:2], here[:2]) > 30), goal)
            heading = eyes.open_way(seen, eyes.bearing(here, spot), math.dist(here[:2], spot[:2]), heading)
            if math.dist(stood[:2], here[:2]) > 40:
                stood, moved = here, time.monotonic()
            elif time.monotonic() - moved > 1.2:
                turned += 1
                say('stuck', [round(a) for a in here], 'towards', round(heading), 'sees', seen['aim'], 'rays', [round(a) for a in seen['rays'][::4]])
                require(turned < 8, True, 'a way on')
                hold(BACK, .25)
                hold(LEFT if turned % 2 else RIGHT, .45)
                hold(FORWARD)
                moved = time.monotonic()
            seen = eyes.look(heading)
        raise RuntimeError(f'Still on the way after {longest} s, at {here}')
    finally:
        let_go()


def look_at(number, plugin='OpenNV.esp'):
    """Turn the head to a thing until it is what the Use key would take."""
    it = thing(number, plugin)
    wanted = wire.script(it)
    here, there = where(), where(it)
    turn = math.degrees(math.atan2(there[0] - here[0], there[1] - here[1]))
    level = math.degrees(math.atan2(here[2] + EYE - there[2], max(1, math.dist(here[:2], there[:2]))))
    for nod in (0, 4, -4, 8, -8, 13, -13, 19, -19, 26, -26):
        for side in (0, 5, -5, 11, -11, 18, -18):
            do(f'player.SetAngle Z {turn + side:.2f}', f'player.SetAngle X {max(-80, min(80, level + nod)):.2f}')
            time.sleep(.05)
            if wire.script('GetCrosshairRef') == wanted:
                return True
    say('nothing to use there', number, 'from', [round(a) for a in here], 'at', [round(a) for a in there], 'seen', wire.script('GetCrosshairRef'))
    return False


def use(number, plugin='OpenNV.esp'):
    """Press Use on a thing, after a step or two closer if it is out of reach."""
    require(wire.state().get('any_menu'), '0', f'nothing open before using {number}')
    steps = 0
    while not look_at(number, plugin):
        require(steps < 4, True, f'{number} in reach and in sight')
        steps += 1
        face(where(thing(number, plugin)), where())
        hold(FORWARD, .12)
        time.sleep(.2)
    say('use', number, 'after', steps, 'steps closer')
    hold(USE, .14)
    time.sleep(.55)
