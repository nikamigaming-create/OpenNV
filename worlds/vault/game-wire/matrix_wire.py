"""One character, every land after every other land, by truck 77 and through the home each time. In the private flat game.

    python private_run.py matrix_wire --target ttw --hall <hall>          run by local/bench/lane.sh

FC_MATRIX: "chain" goes through all pairs of lands in one walk, FC_PART "1/2" only its first half. "route:131" goes there by plate,
"boxed:131" does it with a message popping up in the cab, as the add-ons send them. "fresh" is the other half of the question: somebody
who began in one land comes into another for the first time. The drives are cut short, as in second_wire. Everything after them is the mod's own.
"""
import collections
import os
import time

import land_wire
import machine_wire as desk
import second_wire as trips
import trip_wire
import wire
from room import do

LANDS = {1: 'mojave', 2: 'capital', 3: 'vault13', 4: 'arroyo', 5: 'midwest', 7: 'florida'}
HOME, SEATED_OUT = '000D00', 45
NEVER = 0xF00000                                # far above any number that the game has come to
EXTRA_MODS, WISHES, before_launch, prepare = land_wire.EXTRA_MODS, land_wire.WISHES, land_wire.before_launch, land_wire.prepare
PLUGINS = (*trip_wire.PLUGINS, *land_wire.PLUGINS)


def chain(lands):
    """A walk that uses every ordered pair once, and every land twice in a row (Hierholzer's way through a complete graph)."""
    left = {land: list(reversed(lands)) for land in lands}
    path, walk = [lands[0]], []
    while path:
        if left[path[-1]]:
            path.append(left[path[-1]].pop())
        else:
            walk.append(path.pop())
    return walk[::-1]


def where():
    state = wire.state()
    return state.get('world'), state.get('cell')


def words():
    """What the open box tells the player."""
    return wire.script('begin function {}\nSetFunctionValue (GetUIString "MessageMenu/NOGLOW_BRANCH/MM_MainRect/MM_MessageText/string")\nend')


def until_world(wanted, seconds):
    """Waits for a place that passes the test and has done loading."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        state = wire.state() if wire.alive() else {}
        if state.get('message') == '1':
            trips.say('a box says', words())
            trips.answered()                    # it may come at any time, and everything waits until somebody clicks
        elif state.get('loading') == '0' and wanted(state.get('world'), state.get('cell')):
            return True
        time.sleep(.3)
    return False


def at_home(_, cell): return HOME in str(cell)


def marks(when):
    """In which world the truck and the place to get out at are. The game can be late with a thing that changes worlds."""
    trips.say('marks', when, *(f'{name} {trips.query(number, "rThing.GetParentWorldspace")} {trips.query(number, "rThing.GetPos X")}'
                               for name, number in (('truck', trips.ANCHOR), ('out', trips.THERE))))


def parked():
    """77 stands at the road. Her door comes from the land before, and whoever goes to it too early goes back there."""
    end = time.monotonic() + 40
    while time.monotonic() < end:
        if wire.state().get('message') == '1':
            trips.say('a box says', words())
            trips.answered()
        elif desk.value('*FCLandParked') == '2' and trips.query(trips.DOOR, 'rThing.GetParentWorldspace') == where()[0]:
            return True
        time.sleep(.4)
    return False


def into_the_cab():
    """The door of 77. If something wants to be read just then, it is read first, and the door is used again."""
    for _ in range(3):
        desk.take_action(trips.DOOR)
        for _ in range(16):
            state = wire.state()
            if trips.ROAD in str(state.get('cell')):
                return
            if state.get('message') == '1':
                trips.say('a box says', words())
                trips.answered()
                break
            time.sleep(.5)


def go_and_return(land, boxed=False):
    """There and back. Gives what went wrong, or nothing."""
    trips.pick(land)
    if boxed:
        do('MessageBoxEx "A new radio broadcast has been heard."')
        time.sleep(4)
    marks('after the plate')
    trips.answered()                            # a land may say something of its own before the road begins, and the ride waits for it
    trips.cut_short()
    if not until_world(lambda world, cell: not at_home(world, cell) and trips.ROAD not in str(cell), SEATED_OUT):
        trips.say('still on the road', *(f'{name} {desk.value(name)}' for name in ('_FCLiveOn', '_FCLiveStep', '_FCLiveRow', '_FCLiveCount', '_FCLiveLeft', '*FCRoadSpeed')), 'menu', wire.script('GetActiveMenuMode'))
        return 'never arrived'
    trips.answered()
    marks('at the other end')
    mark = trips.query(trips.ANCHOR, 'rThing.GetDistance player')
    there = where()
    if float(mark) > 6000:
        return f'77 is {mark} units away'
    if not parked():
        return 'nobody set 77 down'
    trips.at_door(LANDS[land] + '-door')
    into_the_cab()
    trips.cut_short()
    if not until_world(at_home, SEATED_OUT):
        return 'never came home'
    trips.say('there and back', LANDS[land], 'was in', *there, 'fps', wire.state().get('fps'))
    return None


def walk():
    """All pairs of lands for one driver who has seen them all."""
    lands = [land for land, name in LANDS.items() if land < 3 or name in land_wire.TRIED]
    steps = chain(lands)
    part, parts = map(int, os.environ.get('FC_PART', '1/1').split('/'))
    size = -(-len(steps) // parts)
    follow(steps[max(0, (part - 1) * size - 1):part * size], lands)


def there(first, last, test, done):
    """What ``done`` leaves of the numbers from ``first`` to ``last`` that pass the test, out of those the game gives to what it makes itself. 0 for none."""
    # BuildRef makes a reference out of any number, so it has to be tested. The game takes no reference called r.
    return int(float(wire.script(f'int i\nint iLast\nref rThing\nbegin function {{}}\nlet i := {first}\nwhile i <= {last}\nlet rThing := BuildRef 255 i\n'
                                 f'if {test} rThing\n{done}\nendif\nlet i += 1\nloop\nSetFunctionValue iLast\nend')))


def newest(last=0):
    """The last number that the game has given to something it made itself, from one that it is known to have reached."""
    if there(NEVER, NEVER + 999, 'IsFormValid', 'let iLast := i'):
        raise RuntimeError('The game says that every number exists')
    first, empty = last + 1, 0
    while empty < 4:
        found = there(first, first + 999, 'IsFormValid', 'let iLast := i')
        first += 1000
        last, empty = (found, 0) if found else (last, empty + 1)
    return last


def made(since):
    """What the game has put into its lands since a number of its own, counted by what it is. Says the last number too."""
    # Every question asked here makes something new as well. So the end is settled first, and only what stands somewhere counts.
    found, last, number = collections.Counter(), newest(since), since
    while number < last:
        until = min(number + 1000, last)
        thing = there(number + 1, until, 'IsReference', 'SetFunctionValue i\nreturn')
        number = thing or until
        if thing:
            found[wire.script(f'ref rThing\nbegin function {{}}\nlet rThing := BuildRef 255 {thing}\nSetFunctionValue (rThing.GetBaseForm)\nend')] += 1
    return last, found


def follow(steps, lands, boxed=False):
    trips.been(steps[0], *lands)
    wrong, last = [], 0
    if telling := os.environ.get('FC_MADE'):
        last = newest()
        trips.say('made before', last)
    for before, land in zip([None, *steps], steps):
        pair = f'{LANDS.get(before, "home")} > {LANDS[land]}'
        fault = go_and_return(land, boxed)
        trips.say('PAIR', pair, fault or 'good')
        if telling:
            last, found = made(last)
            trips.say('made', last, sum(found.values()), *(f'{name} x{many}' for name, many in found.most_common(12)))
        if fault:
            wrong.append((pair, fault))
            break
    trips.say('WALK', len(steps), 'trips', 'wrong', wrong)
    if wrong:
        raise RuntimeError(wrong)


def fresh():
    """Began in one land, and comes into another for the first time."""
    for began, land in ((3, 1), (5, 1), (7, 2), (4, 2)):
        trips.been(began)
        trips.arrival(land, f'{LANDS[began]}-to-{LANDS[land]}', land)
        trips.say('FRESH', LANDS[began], '>', LANDS[land], *where(), 'seen', desk.value('_FCLandSeen'), 'origin', desk.value('_FCTripOrigin'))
        do('player.AuxVarErase "_FCLandTruck"')
        wire.order('console', 'coc FCStop')
        until_world(at_home, SEATED_OUT)


def run(profile):
    trip_wire.verify_issued(profile)
    for name in os.environ.get('FC_MATRIX', 'chain').split():
        if name.startswith(('route:', 'boxed:')):
            follow([int(plate) for plate in name[6:]], list(LANDS), name.startswith('boxed'))
        else:
            {'chain': walk, 'fresh': fresh}[name]()
