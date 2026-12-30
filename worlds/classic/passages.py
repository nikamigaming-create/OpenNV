"""The ways between floors that only the old scripts know: ladders, holes and doors that move whoever uses them.

An edge or a stair of the old maps says itself where it leads. In the first game most ladders say nothing: their script
does, once they are used. A script names a tile of its own map, or another map and a number, by which that map's own
script chooses where one comes in.
"""
import struct
from functools import lru_cache

from . import intcode as I
from . import owned, quests
from .events import NUMBERS, THING, deeds, map_script, places

CHOSEN = {'fallout-1': 32, 'fallout-2': 27}                 # the variable that says where one comes into the next map
USED = ('use', 'timed_event')                               # a ladder may first let the picture go dark
WHO = (('dude',), ('source',))                              # the player, by name or as whoever uses the thing
MAP_ENTER = next(number for number, event in NUMBERS.items() if event == 'map_enter')
WIDTH = 200
MOST = 3000


@lru_cache(None)
def ladders(campaign, stem):
    """{script: where it takes who uses it} for the things of a map, as (map, elevation, tile, rotation)."""
    out = {}
    for number, script in owned.scripts(campaign, stem).items():
        goal = number >> 24 == THING and _leads(campaign, stem, script)
        if goal:
            out[script] = goal
    return out


@lru_cache(None)
def led(campaign, stem):
    """Where the people of a map take the player who asks them to, as (map, elevation, tile, rotation). Only maps on which something of
    the quest list is settled: the others are chance meetings on the road."""
    goals = set()
    for script in owned.scripts(campaign, stem).values():
        program = I.program(campaign, script)
        for deed in deeds(campaign, script) if program else ():
            if deed.event == 'talk' and deed.what[0] == 'load_map' and isinstance(deed.what[2], int):
                there = map_name(campaign, program, deed.what[1])
                if there and _settles(campaign, there):
                    goals.add((there, *arrival(campaign, there, deed.what[2])))
    return goals


def _settles(campaign, stem):
    """Whether something that happens on a map finishes a task of the quest list."""
    done = {(variable, value) for rows in quests.tasks(campaign).values() for _, variable, _, value in rows}
    return any(deed.what[0] == 'set_global_var' and deed.what[1:3] in done for script, maps in places(campaign).items() if stem in {name for name, _ in maps} for deed in deeds(campaign, script))


def _leads(campaign, stem, script):
    """A script with several goals takes the first it names. What talks is no ladder."""
    program = I.program(campaign, script)
    done = list(deeds(campaign, script)) if program else ()
    if 'use' not in {deed.event for deed in done} or any(deed.what[0].startswith(('gsay', 'giq')) for deed in done):
        return None
    goals = (_goal(campaign, stem, program, deed.what) for deed in done if deed.event in USED)
    return next(filter(None, goals), None)


def _goal(campaign, stem, program, what):
    if what[0] == 'move_to' and what[1] in WHO and all(isinstance(n, int) for n in what[2:4]):
        return stem, what[3], what[2], 0
    if what[0] == 'load_map' and isinstance(what[2], int):
        there = map_name(campaign, program, what[1])
        return there and (there, *arrival(campaign, there, what[2]))
    return None


def map_name(campaign, program, named):
    """The short name of a map that a script gives by its number or its file."""
    if isinstance(named, int):
        return {number: name for name, number in owned.maps(campaign).items()}.get(named)
    if named[0] in ('name', 'str'):
        word = named[1] if named[0] == 'str' else program.text(program.words + named[1])
        return word.rsplit('.', 1)[0].strip().lower()
    return None


@lru_cache(None)
def arrival(campaign, stem, chosen):
    """The elevation, tile and rotation where one comes into a map that is asked for by this number."""
    program = I.program(campaign, map_script(campaign, stem) or '')
    for spot in _starts(program, CHOSEN[campaign], chosen) if program else ():
        return spot
    return _beginning(campaign, stem)


def _starts(program, variable, chosen):
    """Every place where the map's script may put the player who came by this number."""
    own = program.index.get('map_enter_p_proc')
    first = 'map_enter_p_proc' if own is not None and program.procs[own][1] > 0 else 'start'
    event = {('==', ('script_action',), n): n == MAP_ENTER for n in NUMBERS}
    try:
        ways = I.paths(program, first, event, MOST, inline=lambda name: first == 'start', given={('global_var', variable): chosen})
    except (I.TooMany, ValueError, IndexError, KeyError):
        return
    for way in ways:
        for what in way.then:
            if what[0] == 'override_map_start' and all(isinstance(n, int) for n in what[1:5]):
                x, y, elevation, rotation = what[1:5]
                yield elevation, y * WIDTH + x, rotation


def _beginning(campaign, stem):
    """Where one stands on a map if nobody says otherwise."""
    tile, elevation, rotation = struct.unpack_from('>3i', owned.read(campaign, f'maps\\{stem}.map'), 20)
    return elevation, tile, rotation
