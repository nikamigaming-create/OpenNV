"""Works out what is certain in a function before the game runs, and leaves out the ways that it can then never go.

The default scripts of Fallout 4 ask about many things that nobody filled in for the thing at hand: no list of places, no message, no other
quest. With those answers known, most of such a script is dead, and what New Vegas cannot do often lies only there.
"""
from dataclasses import replace

from .attached import Thing
from .pex import Name

UNKNOWN = object()
ARGUMENTS = dict(call=3, callstatic=3, callparent=2)
INTO = dict(call=2, callstatic=2, callparent=1, get=2, find=1, rfind=1, findstruct=1, rfindstruct=1)
WRITES_NOTHING = ('nop', 'set', 'jump', 'jumpif', 'jumpunless', 'return', 'setitem', 'setmember', 'add', 'insert', 'removelast', 'remove', 'clear')
COMPARED = dict(eq=lambda a, b: a == b, lt=lambda a, b: a < b, le=lambda a, b: a <= b, gt=lambda a, b: a > b, ge=lambda a, b: a >= b)


def target(step, values):
    """The name that a step writes to, or None."""
    if step in WRITES_NOTHING:
        return None
    into = values[INTO.get(step, 0)]
    return into if isinstance(into, Name) else None


def same(a, b):
    return type(a) is type(b) and a == b


def truth(value):
    return True if isinstance(value, Thing) else bool(value)


def result(step, values, know, kinds):
    """What a step gives, if that is certain."""
    if step in ('assign', 'cast'):
        value = know(values[1])
        kind = kinds.get(values[0].word.lower(), '').lower()
        if value is UNKNOWN or step == 'assign':
            return value
        if kind == 'bool':
            return truth(value)
        if kind in ('int', 'float'):
            return {'int': int, 'float': float}[kind](value) if isinstance(value, (bool, int, float)) else UNKNOWN
        return UNKNOWN if kind == 'string' else value
    if step == 'not':
        value = know(values[1])
        return value if value is UNKNOWN else not truth(value)
    if step == 'length':
        value = know(values[1])
        return 0 if value is None else len(value) if isinstance(value, list) else UNKNOWN
    if step in COMPARED:
        a, b = know(values[1]), know(values[2])
        if UNKNOWN in (a, b) or isinstance(a, Thing) and isinstance(b, Thing):
            return UNKNOWN
        if step == 'eq' and (a is None or b is None):
            return a is b
        if all(isinstance(x, (bool, int, float)) for x in (a, b)):
            return COMPARED[step](a, b)
    return UNKNOWN


def settled(function, given, outside):
    """The function without the ways it never goes. ``given``: what is certain of what it takes. ``outside``: of the script's own values."""
    steps, kinds = function.steps, {n.lower(): t for n, t in (*function.takes, *function.locals)}
    before, ahead = {0: {n.lower(): v for n, v in given.items()}}, [0]

    def knowing(now):
        def know(value):
            if not isinstance(value, Name):
                return value
            word = value.word.lower()
            return now.get(word, UNKNOWN) if word in kinds else UNKNOWN if word == 'self' else outside(word)
        return know

    def ways(i):
        """Where a step can lead."""
        step, values = steps[i]
        if step == 'return':
            return []
        if step == 'jump':
            return [i + values[0]]
        if step in ('jumpif', 'jumpunless'):
            value = knowing(before[i])(values[0])
            if value is UNKNOWN:
                return [i + 1, i + values[1]]
            return [i + values[1] if truth(value) == (step == 'jumpif') else i + 1]
        return [i + 1]

    while ahead:
        i = ahead.pop()
        if i >= len(steps):
            continue
        step, values = steps[i]
        now = dict(before[i])
        if into := target(step, values):
            now[into.word.lower()] = result(step, values, knowing(before[i]), kinds)
        now = {word: value for word, value in now.items() if value is not UNKNOWN}
        for way in ways(i):
            met = before.get(way)
            both = now if met is None else {w: v for w, v in met.items() if w in now and same(now[w], v)}
            if met is None or len(both) < len(met):
                before[way] = both
                ahead.append(way)

    kept, moved = [], {}
    for i in range(len(steps) + 1):                          # first which steps stay: a way that leads to the next living step is none
        moved[i] = len(kept)
        if i not in before or i == len(steps):
            continue
        step, values = steps[i]
        if step in ('jump', 'jumpif', 'jumpunless') and len(ways(i)) == 1:
            way = ways(i)[0]
            if way > i and not any(k in before for k in range(i + 1, min(way, len(steps)))):
                continue
            step, values = 'jump', [way - i]
        elif step in ARGUMENTS:
            at = ARGUMENTS[step]
            said = [v if (sure := knowing(before[i])(v)) is UNKNOWN or isinstance(sure, Thing) or sure and isinstance(sure, list) else sure for v in values[at]]
            values = [*values[:at], said, *values[at + 1:]]
        kept.append((i, step, values))
    fresh = []
    for i, step, values in kept:
        if step == 'jump':
            values = [moved[i + values[0]] - moved[i]]
        elif step in ('jumpif', 'jumpunless'):
            values = [values[0], moved[i + values[1]] - moved[i]]
        fresh.append((step, values))
    return replace(function, steps=fresh)
