"""What the old scripts do, and what has to happen to whom for it: read off the scripts without following any branch.

``intcode`` follows one conversation down every path, which is exact and slow. This looks at every script of every map
once and answers a simpler question: which event leads to which step.
"""
import struct
from collections import defaultdict
from dataclasses import dataclass, field
from functools import lru_cache
from . import intcode as I
from . import owned
from .ways import Ways

# The events by the number that the oldest scripts ask for. All others have a procedure of the same name for each.
NUMBERS = {2: 'spatial', 3: 'description', 4: 'pickup', 5: 'drop', 6: 'use', 7: 'use_obj_on', 8: 'use_skill_on', 11: 'talk',
           12: 'critter', 13: 'combat', 14: 'damage', 15: 'map_enter', 16: 'map_exit', 18: 'destroy', 21: 'look_at',
           22: 'timed_event', 23: 'map_update', 24: 'push'}
ENDING = '_p_proc'
MAP, SPATIAL, THING, PERSON, MADE = 0, 1, 3, 4, -1    # the kinds of script on a map, and those that another one brings in
WORDS = {'gsay_option': 2, 'giq_option': 3}         # where an answer names the step it leads to
UNKNOWN = ('?',)


@dataclass
class Step:
    """One procedure: what it does, in the order it is written, and which others it leads to."""
    does: list = field(default_factory=list)
    leads: set = field(default_factory=set)


@lru_cache(None)
def steps(program):
    """Every procedure of a script by its number."""
    return {n: _read(program, n) for n, (_, body, _) in enumerate(program.procs) if body > 0}


def _read(program, number):
    raw, step, stack = program.raw, Step(), []
    p = program.procs[number][1]
    end = min([b for _, b, _ in program.procs if b > p] + [len(raw)])
    take = lambda: stack.pop() if stack else UNKNOWN
    while p + 1 < end:
        op, = struct.unpack_from('>H', raw, p)
        p += 2
        if op in (0xc001, 0xa001, 0x9001, 0x9801):
            value, = struct.unpack_from('>f' if op == 0xa001 else '>i', raw, p)
            stack.append(program.word(op, value))
            p += 4
        elif op in I.TWO:
            b, a = take(), take()
            stack.append(I.fold(I.TWO[op], a, b))
        elif op == 0x8028:                                  # a step by its name
            name = take()
            text = name[1] if name[0] == 'str' else program.text(program.words + name[1]) if name[0] == 'name' else ''
            stack.append(program.index.get(str(text).lower(), UNKNOWN))
        elif op == 0x8005:
            which, args = take(), take()
            if isinstance(which, int):
                step.leads.add(which)
            if isinstance(args, int) and 0 < args <= len(stack):
                del stack[-args:]
            stack.append(UNKNOWN)
        elif op == 0x8014:
            name = take()
            stack.append(('extern', program.text(program.ids + (name[1] if isinstance(name, tuple) and len(name) > 1 else name))) if name != UNKNOWN else UNKNOWN)
        elif op == 0x8015:
            name, value = take(), take()
            if name != UNKNOWN:
                step.does.append(('set_extern', program.text(program.ids + (name[1] if isinstance(name, tuple) else name)), value))
        elif op == 0x8012:
            stack.append(('script_var', take()))
        elif op == 0x8013:
            step.does.append(('set_script_var', take(), take()))
        elif op == 0x8032:
            take()
            stack.append(UNKNOWN)
        elif op == 0x8045:
            stack.append(I.no(take()))
        elif op == 0x8046:
            value = take()
            stack.append(-value if isinstance(value, (int, float)) else UNKNOWN)
        elif op == 0x801b:
            stack.append(stack[-1] if stack else UNKNOWN)
        elif op in (0x801a, 0x802f, 0x8030, 0x8031, 0x800d):
            take()
        elif op in I.OPS:
            name, wants, answers = I.OPS[op]
            args = tuple(stack[-wants:]) if wants else ()
            args = (UNKNOWN,) * (wants - len(args)) + args
            if wants:
                del stack[-wants:]
            if name in WORDS and isinstance(args[WORDS[name]], int):
                step.leads.add(args[WORDS[name]])
            step.does.append((name, *args))
            if answers:
                stack.append((name, *args))
    return step


@lru_cache(None)
def entries(program):
    """Where the game enters a script: the event, the procedures it starts with, and what it does before any of them."""
    found = {name.lower()[:-len(ENDING)]: ({n}, ()) for n, (name, body, _) in enumerate(program.procs)
             if body > 0 and name.lower().endswith(ENDING) and name.lower()[:-len(ENDING)] in NUMBERS.values()}
    if 'start' not in program.index or struct.pack('>H', I.ACTION) not in program.raw:
        return found
    for number, event in NUMBERS.items():
        known = {('==', ('script_action',), n): n == number for n in range(1, 30)}
        try:
            ways = I.paths(program, 'start', known, inline=lambda name: False)
        except (I.TooMany, ValueError, IndexError):
            continue
        does = dict.fromkeys(t for w in ways for t in w.then)
        calls = {program.index[t[1].lower()] for t in does if t[0] == 'call' and t[1].lower() in program.index}
        if event not in found and (calls or does):
            found[event] = calls, tuple(t for t in does if t[0] != 'call')
    return found


@lru_cache(None)
def reached(program, event):
    """Every procedure that an event can lead to, with the one that led there."""
    known = steps(program)
    came = {n: None for n in entries(program).get(event, ((), ()))[0]}
    todo = list(came)
    while todo:
        n = todo.pop(0)
        for other in known[n].leads if n in known else ():
            if other in known and other not in came:
                came[other] = n
                todo.append(other)
    return came


@dataclass(frozen=True)
class Deed:
    """A step that some event leads to."""
    script: str
    event: str
    step: str                                               # the procedure
    what: tuple


def deeds(campaign, script):
    """Everything that a script does, by event."""
    program = I.program(campaign, script)
    if not program:
        return
    for event, (_, first) in entries(program).items():
        for what in first:
            yield Deed(script, event, 'start', what)
        for n in reached(program, event):
            for what in steps(program)[n].does if n in steps(program) else ():
                yield Deed(script, event, program.procs[n][0], what)


def map_script(campaign, stem):
    """The script of the map itself, if it has one."""
    raw = owned.read(campaign, f'maps\\{stem}.map')
    number = struct.unpack_from('>I16s9i', raw, 0)[6]
    known = owned.programs(campaign)
    return known[number - 1] if 0 < number <= len(known) else None


@lru_cache(None)
def places(campaign):
    """The maps that each script stands on, as {script: {(map, kind of script)}}."""
    found = defaultdict(set)
    for row in Ways(campaign).maps:
        stem = row['map'].split('/')[-1].rsplit('.', 1)[0]
        for number, script in owned.scripts(campaign, stem).items():
            found[script].add((stem, number >> 24))
        own = map_script(campaign, stem)
        if own:
            found[own].add((stem, MAP))
    waiting = list(found)
    while waiting:
        maker = waiting.pop()
        for script in made(campaign, maker) - set(found):
            found[script] = {(stem, MADE) for stem, _ in found[maker]}
            waiting.append(script)
    return dict(found)


def made(campaign, script):
    """The scripts of the people and things that a script brings into the world."""
    known = owned.programs(campaign)
    numbers = {d.what[4] for d in deeds(campaign, script) if d.what[0] == 'create_object' and isinstance(d.what[4], int)}
    return {known[(n & 0xffffff) - 1] for n in numbers if 0 < n & 0xffffff <= len(known) and n > 0}
