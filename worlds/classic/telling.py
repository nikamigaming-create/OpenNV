"""What happens to somebody or something in the old games, step by step, as scripts of New Vegas.

``structure`` reads a step as it was written. Here each becomes one function with the same questions, turns and calls. Every
function gets the same five things, whatever the event: whom it happens to, who does it, the old number of the thing that was
used, the old number of the skill, and the number that a timer was set with.
"""
import re
from functools import lru_cache

from . import intcode as I
from . import structure as S
from .asking import Asking
from .brought import is_somebody, key_of
from .events import deeds, places
from .passages import arrival, map_name
from .speech import ASIDE as UNSAID
from .speech import SKILL, STEPS

GIVEN = ('rSelf', 'rWho', 'iThing', 'iSkill', 'iTimer')
KINDS = {'r': 'ref', 'i': 'int', 'f': 'float'}
SELF, DUDE, SOURCE = ('self',), ('dude',), ('source',)
USED = ('used_with',)
LIVE = {'&': 'and', '|': 'or'}                          # signs that make no name for a function
SEEN = 666                                              # the old number for whether somebody can be seen
ANSWERS = {('obj_pid', USED): 'iThing', ('action_being_used',): 'iSkill', ('fixed_param',): 'iTimer'}
PLACES = {('metarule', 14, 0): 'New', ('days_since_visited',): 'Away', ('map_index',): 'Map', ('elevation', DUDE): 'Level', ('elevation', SELF): 'Level'}
ALIVE = ('is_locked', 'random', 'in_combat', 'has_trait', 'can_see', 'can_hear', 'obj_distance', 'tile_num', 'tile_distance', 'tile_in_direction', 'tile_in_rect',
         'game_time', 'game_ticks', 'get_month', 'carries', 'get_critter_stat', 'obj_pid', 'item_subtype', 'party_member', '&', '|')
ALWAYS = {('anim_busy', SELF): 0, ('is_fleeing', SELF): 0, ('on_screen', SELF): 1}
LONGEST = 200                                           # turns of one loop. An endless one would stop the whole game
WORN = 'obj_pid', ('critter_inven_obj', DUDE, 0)          # the old number of what the player wears
WEAPON = 3                                               # the old number for this kind of thing
STATS = {7: 'GetBaseActorValue Health', 34: 'GetIsSex Female', 35: 'GetActorValue Health'}
SKILLS = {'roll_vs_skill': (SKILL, 'Roll'), 'do_check': ({n: 5 + n for n in range(7)}, 'RollTen')}
GOOD, BEST, WORST = 2, 3, 0                              # what a roll answers. One is a plain failure
WIDE = 200                                              # tiles in a row of an old map
TILES = 40000                                           # on one level of an old map
TILE = 70                                               # units from one tile to the next
TICKS = 10                                              # in a second
PLAYER = 0x1000000                                      # the old number for the player's own kind
PACE = 1200                                             # the old clock's ticks in an hour of New Vegas, which lasts two minutes
DAY = 864000                                            # the old clock's ticks in a day
MOST, WORTH_IT = 22000, 1500                              # signs in one script, and in a part that is worth a function of its own
CAPS = 41                                               # the old number of money
SECONDS_IN_HOUR = 3600
# What cannot be seen here, or what New Vegas does by itself.
TALK = {'start_gdialog', 'gsay_start', 'gsay_reply', 'gsay_option', 'gsay_message', 'giq_option'}
UNSEEN = {'script_overrides', 'debug_msg', 'fade_in', 'fade_out', 'anim', 'anim_stand', 'anim_stand_reverse', 'reg_anim_func', 'reg_anim_animate', 'reg_anim_reverse',
          'reg_anim_sfx', 'reg_anim_forever', 'play_sfx', 'terminate_combat', 'critter_add_trait', 'critter_rm_trait', 'set_light_level', 'obj_set_light',
          'ui_disable', 'ui_enable', 'jam_lock', 'inven_unwield', 'wield', 'print', 'set_map_music', 'override_map_start', 'set_exit_grids', 'critter_injure', 'play_movie', 'set_barter_mod'}


def of_the_moment(e):
    """Whether a value belongs to the event itself, so that nothing about it is settled beforehand."""
    return isinstance(e, tuple) and (e in ANSWERS or e in PLACES or e[0] in ('own', 'answer', *ALIVE, *SKILLS) or any(map(of_the_moment, e[1:])))


def about_player(e):
    """Whether a value depends on who or where the player is."""
    return e == DUDE or isinstance(e, tuple) and any(map(about_player, e[1:]))


@lru_cache(None)
def walking(e):
    """The same question, once the person it is about has started to walk."""
    if e == ('anim_busy', SELF):
        return 1
    return tuple(walking(part) for part in e) if isinstance(e, tuple) else e


def pointers(campaign):
    """Whom the old scripts call by a name: {name: the one script that gives itself this name}."""
    found = {}
    for script in places(campaign):
        for deed in deeds(campaign, script):
            if deed.what[0] == 'set_extern' and deed.what[2] == SELF:
                found.setdefault(deed.what[1].lower(), set()).add(script)
    return {name: scripts.pop() for name, scripts in found.items() if len(scripts) == 1}


class Untold(Exception):
    """A value that has no counterpart here."""


class Telling(Asking):
    def __init__(self, speech, save, stage=None):
        """``save``: writes a script by its name. ``stage``: where the maps and people are, as ``happening`` knows them."""
        super().__init__(speech)
        self.save, self.stage = save, stage
        self.thing = False                              # whether the scripts belong to things, not to people
        self.keeps = {}                                 # {script: what ``kept_in`` found}
        self.done = {}                                  # {(script, step): the function's name, or nothing}

    # ---- where things are
    def spot(self, tile, level=None):
        """A tile of the map this script stands on, as a point of the new game with the room it lies in, or nothing."""
        floors = {n: ground for (stem, n), ground in self.stage.grounds.items() if stem == self.s.map} if self.stage else {}
        ground = floors.get(level) or floors and floors[min(floors)]
        if not ground or not isinstance(tile, int) or not 0 < tile < TILES:
            return None
        return (*ground.spot(tile), ground.at(tile).room)

    def pointer(self, name):
        """The reference behind one of the old names for somebody, or nothing."""
        script = pointers(self.s.campaign).get(name.lower())
        return self.stage and script and self.stage.one(script)

    def newcomer(self, e):
        """The reference of somebody whom this script brings, by the call that brings them or by a variable that only they are kept in."""
        if self.stage and isinstance(e, tuple):
            made = e if is_somebody(e) else self.kept_in().get(e[:2])
            return made and self.stage.brought.get((self.s.map, *key_of(self.s.campaign, self.s.script, made)))

    def kept_in(self):
        """The variables of this script in which only one newcomer is ever kept: {variable: the call that brings them}."""
        if self.s.script not in self.keeps:
            found = {}
            for deed in deeds(self.s.campaign, self.s.script):
                if deed.what[0].startswith('set_') and len(deed.what) == 3 and is_somebody(deed.what[2]):
                    found.setdefault((deed.what[0][len('set_'):], deed.what[1]), set()).add(deed.what[2])
            self.keeps[self.s.script] = {variable: made.pop() for variable, made in found.items() if len(made) == 1}
        return self.keeps[self.s.script]

    # ---- functions
    def event(self, script, where, event):
        """The name of the function for what happens at an event, or nothing when nothing does that can be told."""
        program = self.s.enter(script, where)
        steps, first = S.event(program, event)
        return self.function(f'{script}_{event}', steps, first, 0)

    def after(self, script, where, deeds, number):
        """The name of the function for what a talk leads to, or nothing."""
        self.s.enter(script, where)
        return self.function(f'{script}_after{number}', [('do', *deed) for deed in deeds], {}, 0)

    def step(self, number):
        """The name of the function for another step of the script, or nothing."""
        key = self.s.script, number
        if key not in self.done:
            called, _, given = self.s.program.procs[number]
            self.done[key] = self.title(f'{self.s.script}_{number}')      # it may call itself
            self.done[key] = self.function(f'{self.s.script}_{number}', *S.step(self.s.program, number), given)
        return self.done[key]

    def later(self):
        """The name of the function for what happens when a timer of the script runs out, or nothing."""
        key = self.s.script, 'timed_event'
        if key not in self.done:
            name = f'{self.s.script}_timed_event'
            self.done[key] = self.title(name)
            self.done[key] = self.function(name, *S.event(self.s.program, 'timed_event'), 0)
        return self.done[key]

    def title(self, name):
        return f'{self.s.key}On_{name}'

    def function(self, name, steps, first, given):
        writer = Writer(self, first, given)
        lines = writer.told(steps)
        if not lines:
            return None
        # A procedure used solely for its effects needs no shared return
        # slot. Keep the slot whenever even one path reads it.
        result = re.compile(r'^(\t*)let fAnswer := (Call .+)$')
        actions = [result.sub(r'\1\2', line) for line in lines]
        if not any(re.search(r'\bfAnswer\b', line) for line in actions):
            lines = actions
            writer.more.remove('float fAnswer')
        own = [f'fOwn{n}' for n in range(given)]
        kinds = [*(f'{KINDS[one[0]]} {one}' for one in (*GIVEN, *own)), *(f'float fOwn{n}' for n in sorted(writer.own) if n >= given), *writer.more]
        begins = [f'let fOwn{n} := {text}' for n, text in sorted(writer.begins.items())] + [f'let {ours} := {text}' for ours, text in writer.names.items()]
        ours = {kind.split()[1]: kind for kind in kinds[len(GIVEN):]}
        lines = self.shortened(name, [*begins, *lines], ours, len('\n'.join(kinds)))
        body = '\n'.join('\t' + line for line in lines)
        self.save(self.title(name), '\n'.join(kinds) + f'\nbegin function {{{", ".join((*GIVEN, *own))}}}\n{body}\nend')
        return self.title(name)

    def shortened(self, name, lines, ours, head):
        """New Vegas compiles only so much in one script, so the longest turns of a long one become functions of their own.
        ``ours``: the variables of this function. A turn that uses one of them, or that answers something, has to stay."""
        # Generated transaction temporaries are assigned afresh immediately
        # before use. A cut may enclose both operations but never separate
        # them. Procedure arguments, script locals and return values stay.
        scratch = {key for key in ours if key in {'iMuch', 'fWait', 'iNext', 'iChecked', 'iGlobal'}
                   or key.startswith(('fOperand', 'iTurns'))}
        stays = re.compile(r'\b(' + '|'.join(map(re.escape, ['SetFunctionValue', *(k for k in ours if k not in scratch)])) + r')\b')
        part = 0
        while head + len('\n\t'.join(lines)) > MOST:
            cuts = safe_cuts(lines, scratch)
            turns = complete_ranges(lines, cuts, stays)
            size, a, b = max(turns, default=(0, 0, 0))
            if size < WORTH_IT:
                raise ValueError(f'{name} is too long and cannot be cut')
            body = '\n'.join(lines[a:b])
            needed = [kind for key, kind in ours.items() if key in scratch and re.search(rf'\b{key}\b', body)]
            call = self.part(f'{name}_part{part}', lines[a:b], needed)
            lines = [*lines[:a], *(indent(lines[a]) + line for line in call), *lines[b:]]
            part += 1
        return lines

    def part(self, name, lines, needed=()):
        """Saves one turn as a function. Answers the lines that call it: when the turn ends the event, the caller ends too."""
        title, deep = self.title(name), len(indent(lines[0]))
        kinds = '\n'.join([*(f'{KINDS[one[0]]} {one}' for one in GIVEN), *needed])
        own = [line[deep:] for line in lines]
        call = f'Call (CompileScript "FCWorlds/{title}.txt") {" ".join(GIVEN)}'
        ends = any(line.strip() == 'return' for line in own)
        if ends:
            own = [row for line in own for row in ([f'{indent(line)}SetFunctionValue 1', line] if line.strip() == 'return' else [line])]
        self.save(title, f'{kinds}\nbegin function {{{", ".join(GIVEN)}}}\n' + '\n'.join('\t' + line for line in own) + '\nend')
        return [f'if eval ({call}) == 1', '\treturn', 'endif'] if ends else [call]


def indent(line):
    return line[:len(line) - len(line.lstrip('\t'))]


def safe_cuts(lines, scratch):
    """Never cut a calculated count, delay or arithmetic operand off from its consumer."""
    cuts = set(range(len(lines) + 1))
    for key in scratch:
        use = re.compile(rf'\b{key}\b')
        define = re.compile(rf'\s*let {key} :=')
        start = None
        for i, line in enumerate(lines):
            if define.match(line):
                start = i
            elif use.search(line):
                if start is None:
                    raise ValueError(f'Uninitialised event temporary {key}')
                cuts.difference_update(range(start + 1, i + 1))
    return cuts


def complete_ranges(lines, cuts, stays):
    """An independent sequence of sibling if statements, including intervening assignments.

    Restocking a shop can require hundreds of small transactions. No one
    branch is large enough to extract, and all must keep their original order.
    """
    starts = {}
    blocked = [0]
    lengths = [0]
    for i, line in enumerate(lines):
        word = line.lstrip().split(None, 1)[0]
        blocked.append(blocked[-1] + bool(stays.search(line)))
        lengths.append(lengths[-1] + len(line) + 2 + 28 * (word == 'return'))
        if word in ('else', 'elseif', 'endif', 'loop'):
            for depth in list(starts):
                if depth > len(indent(line)):
                    del starts[depth]
        if word == 'if' and i in cuts:
            starts.setdefault(len(indent(line)), []).append(i)
        if word == 'endif' and i + 1 in cuts:
            for a in starts.get(len(indent(line)), ()):
                length = lengths[-1] - lengths[a]
                if length < MOST - 512 and blocked[-1] == blocked[a]:
                    yield length, a, i + 1
                    break


def whole_turns(lines):
    """Every ``if`` with its ``endif``: (first line, line after the last)."""
    opened = []
    for n, line in enumerate(lines):
        word = line.split(None, 1)[0]
        if word == 'if':
            opened.append(n)
        elif word == 'endif':
            yield opened.pop(), n + 1


class Writer:
    """One function."""

    def __init__(self, telling, first, given):
        self.t, self.s = telling, telling.s
        self.own = set(range(given))
        self.things = {}                                # variables that stand for something one can hold
        self.more = ['float fAnswer']
        self.names = {}                                 # people whom the old scripts know by a name: {ours: how to find them}
        self.begins = {}
        for n, value in first.items():
            if isinstance(value, (int, float)) and value:
                self.begins[n] = self.t.number(value)
                self.own.add(n)

    # ---- values
    def value(self, e):
        """An old value as text."""
        text = self.said(e)
        if text is None:
            raise Untold(I.show(e))
        return text

    def said(self, e):
        if e in ANSWERS:
            return ANSWERS[e]
        if not isinstance(e, tuple):
            return self.t.value(e)
        if e[0] == 'own':
            return f'fOwn{e[1]}' if e not in self.things and e[1] in self.own else None
        if e[0] == 'answer':
            return 'fAnswer'
        if e[0] in SKILLS:
            return self.roll(e)
        if e in PLACES and self.t.stage:
            self.s.var(PLACES[e])
            return self.s.key + PLACES[e]
        if e in ALWAYS:
            return str(ALWAYS[e])
        if e == ('/', ('game_time',), DAY):
            return self.s.key + self.days()
        if e[0] in ALIVE and (text := getattr(self, 'live_' + LIVE.get(e[0], e[0]))(*e[1:])):
            return text
        if e[0] in I.DO and e[0] not in ('and', 'or'):
            a, b = self.said(e[1]), self.said(e[2])
            return None if a is None or b is None else f'({a} {e[0]} {b})'
        return self.t.value(e)

    # ---- values of the moment
    def days(self):
        """The variable for the days since the player first came to this land."""
        return 'Days' if self.s.var('Days') else ''

    def live_is_locked(self, what):
        return self.object(what) and f'({self.object(what)}.GetLocked)'

    def live_random(self, low, high, *_):
        return self.helped('Random', low, high)

    def live_in_combat(self):
        return '(player.IsInCombat)'

    def live_has_trait(self, kind, who, which):
        """The only one that is ever asked for: whether somebody can be seen at all."""
        return self.object(who) and (kind, which) == (1, SEEN) and f'({self.object(who)}.GetDisabled == 0)'

    def live_can_see(self, one, other):
        both = self.object(one), self.object(other)
        return all(both) and both[0] != both[1] and self.spatial('Sight', *both)

    live_can_hear = live_can_see

    def live_obj_distance(self, one, other):
        both = self.object(one), self.object(other)
        if not all(both):
            return None
        if self.t.stage and any(g.houses for (stem, _), g in self.t.stage.grounds.items() if stem == self.s.map):
            return self.spatial('BetweenRefs', *both)
        return f'({self.spatial("Distance", *both)} / {TILE})'

    def spatial(self, name, one, other):
        """Ask about two live references in their current cell or world."""
        return f'(Call (CompileScript "FCWorlds/{self.s.key}{name}.txt") {one} {other})'

    # Tiles are numbers here too: these functions turn them into places on the floor where the player is, and back.
    def helped(self, name, *given):
        texts = [self.said(e) for e in given]
        return None if None in texts else f'(Call (CompileScript "FCWorlds/{self.s.key}{name}.txt") {" ".join(texts)})'

    def live_tile_num(self, who):
        return self.object(who) and f'(Call (CompileScript "FCWorlds/{self.s.key}Tile.txt") {self.object(who)})'

    def live_tile_distance(self, one, other):
        if all(isinstance(t, tuple) and t[0] == 'tile_num' for t in (one, other)):
            both = self.object(one[1]), self.object(other[1])
            if all(both):
                return self.spatial('BetweenRefs', *both)
        return self.helped('Between', one, other)

    def live_tile_in_direction(self, tile, way, far):
        return self.helped('Step', tile, way, far)

    def live_tile_in_rect(self, *given):
        *corners, tile = given
        if not all(isinstance(c, int) for c in corners):
            return None
        across, down = [c % WIDE for c in corners], [c // WIDE for c in corners]
        return self.helped('Inside', tile, min(across), max(across), min(down), max(down))

    def live_game_time(self):
        """The old clock ran as fast as ours. Within a day ``PACE`` keeps to that, so that a fuse burns as long as it did."""
        return f'({self.s.key}{self.days()} * {DAY} + GameHour * {PACE})'

    def live_game_ticks(self, seconds):
        return f'({self.value(seconds)} * {TICKS})'

    def live_get_month(self):
        return '(GameMonth + 1)'

    def live_get_critter_stat(self, who, stat):
        return self.object(who) and stat in STATS and f'({self.object(who)}.{STATS[stat]})'

    def live_obj_pid(self, who):
        """The old number for what kind of person somebody is."""
        if who in (DUDE, SOURCE):
            return str(PLAYER)
        kinds = {p.kind for p in self.t.stage.people if p.script == self.s.script} if self.t.stage and who == SELF else ()
        return str(kinds.pop()) if len(kinds) == 1 else None

    def live_item_subtype(self, what):
        """Of all that somebody holds, a drawn weapon is what people ask about. New Vegas knows one hand only."""
        return {('critter_inven_obj', DUDE, 1): f'({WEAPON} * (player.IsWeaponOut))', ('critter_inven_obj', DUDE, 2): '0'}.get(what)

    def live_and(self, whole, part):
        """Some of many yes-or-no answers in one number. Those the whole game shares have a variable for each."""
        if not isinstance(part, int) or part <= 0 or isinstance(whole, tuple) and whole[0] == 'global_var':
            return None
        text = self.said(whole)
        return text and f'({text} & {part})'

    def live_or(self, whole, part):
        text = isinstance(part, int) and part > 0 and self.said(whole)
        return text and f'({text} | {part})'

    def live_party_member(self, who):
        """Whether whoever has this script goes with the player."""
        return self.s.key + 'X_join_' + self.s.script if who == SELF and self.s.joined() else None

    def live_carries(self, who, number):
        """What somebody else than the player has with them."""
        form = isinstance(number, int) and who != DUDE and self.object(who) and self.form(str(number))
        return form and f'({self.object(who)}.GetItemCount {form})'

    def roll(self, e):
        """The dice against a skill or one of the seven."""
        known, dice = SKILLS[e[0]]
        if e[1] not in (DUDE, SOURCE) or e[2] not in known:
            return None
        better = self.said(e[3])
        skill = self.t.measured(14, known[e[2]])
        return better and f'(Call (CompileScript "FCWorlds/{self.s.key}{dice}.txt") ({skill} + {better}))'

    def wears(self, number, yes):
        """Whether the player wears this. What New Vegas does not have, nobody wears."""
        form = self.form(str(number))
        return f'(player.GetEquipped {form}) == {int(yes)}' if form else not yes

    def asked(self, e, yes=True):
        """One question as text, or True or False when its answer is settled."""
        if isinstance(e, (int, float)):
            return bool(e) == yes
        if e[0] == 'not':
            return self.asked(e[1], not yes)
        if e[0] in ('and', 'or'):
            both = (e[0] == 'and') == yes
            parts = [self.asked(x, yes) for x in e[1:]]
            if (not both) in parts:
                return not both
            parts = [x for x in parts if x is not both]
            return '(' + (' && ' if both else ' || ').join(parts) + ')' if parts else both
        if e[0] in ('is_success', 'is_critical'):
            return self.luck(e, yes)
        if e[0] in ('==', '!=') and (who := [self.object(x) for x in e[1:]])[0] and who[1]:
            return f'{who[0]} {e[0] if yes else I.OPPOSITE[e[0]]} {who[1]}' if who[0] != who[1] else (e[0] == '==') == yes
        if e[0] in ('==', '!=') and e[1] == WORN and isinstance(e[2], int):
            return self.wears(e[2], (e[0] == '==') == yes)
        op, a, b = e if e[0] in I.OPPOSITE else ('!=', e, 0)
        if self.object(a) and b == 0:
            return (op == '!=') == yes                  # somebody who is there
        a, b = ALWAYS.get(a, a), ALWAYS.get(b, b)
        if isinstance(a, int) and isinstance(b, int):
            return bool(I.DO[op](a, b)) == yes
        a, b = self.said(a), self.said(b)
        if a is None or b is None:
            self.t.lost['ask ' + I.show(e)[:60]] += 1
            return not yes
        if not of_the_moment(e) and (settled := self.t.settled(e)) is not None:
            return settled == yes
        return f'{a} {op if yes else I.OPPOSITE[op]} {b}'

    def luck(self, e, yes):
        roll = self.said(e[1])
        if roll is None:
            self.t.lost['ask ' + I.show(e)[:60]] += 1
            return not yes
        if e[0] == 'is_success':
            return f'{roll} {">=" if yes else "<"} {GOOD}'
        return f'({roll} == {WORST} || {roll} == {BEST})' if yes else f'({roll} != {WORST} && {roll} != {BEST})'

    def object(self, e):
        """Somebody or something as text, or nothing."""
        e = self.things.get(e, e) if isinstance(e, tuple) else e
        ref = e[0] == 'extern' and self.t.pointer(e[1]) if isinstance(e, tuple) else None
        if ref := ref or self.t.newcomer(e):
            name = f'r{ref & 0xffffff:06X}'
            if f'ref {name}' not in self.more:
                self.more.append(f'ref {name}')
                self.names[name] = self.t.stage.ref(ref)
            return name
        return {SELF: 'rSelf', DUDE: 'player', SOURCE: 'rWho'}.get(e)

    def ware(self, e):
        """The old number of something one can hold, as text: made on the spot, carried, or just used."""
        e = self.things.get(e, e)
        if e == USED:
            return 'iThing'
        if isinstance(e, tuple) and e[0] in ('create_object', 'carried_obj') and not is_somebody(e):
            return self.said(e[2] if e[0] == 'carried_obj' else e[1])
        return None

    def form(self, number):
        """Something one can hold, as New Vegas knows it, from its old number as text."""
        if number.isdigit():
            return self.t.item(self.s.item(int(number)))
        if 'ref rThing' not in self.more:
            self.more.append('ref rThing')
        return f'(Call (CompileScript "FCWorlds/{self.s.key}Thing.txt") {number})'

    def text(self, e):
        """Words with numbers in them: the text and the numbers."""
        if isinstance(e, tuple) and e[0] == '+':
            (a, first), (b, then) = self.text(e[1]), self.text(e[2])
            return a + b, first + then
        if isinstance(e, tuple) and e[0] in ('msg', 'str', 'name'):
            # xNVSE can treat a literal semicolon inside MessageEx as a
            # comment. Keep it as an ASCII argument at this point in the
            # expression, before values concatenated on the right.
            line = self.s.words(e)[0][1].replace('%', '%%').replace('"', '%q')
            line = line.replace('\r\n', '\n').replace('\r', '\n').replace('\n', '%r')
            return line.replace(';', '%a'), [str(ord(';'))] * line.count(';')
        return '%.0f', [self.value(e)]

    # ---- steps
    def told(self, steps):
        """The lines for a list of steps."""
        lines = []
        for row in steps:
            try:
                lines += getattr(self, 'tell_' + row[0])(*row[1:])
            except Untold as what:
                self.t.lost[f'{row[0]} {row[1] if row[0] == "do" else ""} {str(what)[:50]}'] += 1
            if row[0] == 'return':
                break
        return lines[:-1] if lines and lines[-1] == 'return' and 'return' not in lines[:-1] and len(lines) == 1 else lines

    def condition(self, question, asked):
        """Split oversized predicates without evaluating a short-circuited call."""
        if len(asked) <= 340:
            return [], asked
        if 'int iChecked' not in self.more:
            self.more.append('int iChecked')

        def evaluate(test):
            if isinstance(test, tuple) and test[0] in ('or', 'and'):
                rows = evaluate(test[1])
                for right in test[2:]:
                    rows.append(f'if iChecked == {int(test[0] == "and")}')
                    rows.extend('\t' + line for line in evaluate(right))
                    rows.append('endif')
                return rows
            if isinstance(test, tuple) and test[0] == 'not':
                return [*evaluate(test[1]), 'let iChecked := 1 - iChecked']
            value = self.asked(test)
            if isinstance(value, bool):
                value = int(value)
            return [f'let iChecked := ({value})']

        return evaluate(question), 'iChecked'

    def tell_if(self, question, yes, no):
        asked = self.asked(question)
        if isinstance(asked, bool):
            return self.told(yes if asked else no)
        prefix, asked = self.condition(question, asked)
        kept = dict(self.things)
        good = self.told(yes)
        self.things = kept
        bad = self.told(no)
        inner = lambda lines: ['\t' + line for line in lines]
        if not good:
            opposite = 'iChecked == 0' if prefix else self.asked(question, False)
            return [*prefix, f'if eval {opposite}', *inner(bad), 'endif'] if bad else []
        # A single conditional on the false branch is a chain. Expressing
        # every arm as a nested block exhausts the native compiler's stack.
        if bad and bad[0].startswith('if eval ') and (0, len(bad)) in whole_turns(bad):
            return [*prefix, f'if eval {asked}', *inner(good), 'else' + bad[0], *bad[1:]]
        return [*prefix, f'if eval {asked}', *inner(good), *(['else', *inner(bad)] if bad else []), 'endif']

    def tell_while(self, question, steps):
        """A loop that always ends. Many of the old ones send somebody off until they walk, and here they walk at once."""
        asked = self.asked(walking(question))
        if asked is False:
            return []
        if asked is True:
            raise Untold(I.show(question))
        turns = f'iTurns{sum(kind.startswith("int iTurns") for kind in self.more)}'
        self.more.append(f'int {turns}')
        lines = self.told(steps)
        if not lines:
            self.more.remove(f'int {turns}')
            return []
        return [f'let {turns} := 0', f'while eval {turns} < {LONGEST} && {asked}', f'\tlet {turns} += 1',
                *('\t' + line for line in lines), 'loop']

    def tell_return(self, value):
        text = self.said(value)
        return [f'SetFunctionValue ({text})', 'return'] if text not in (None, '0') else ['return']

    def tell_call(self, number, *values):
        called = self.s.program.procs[number][0].lower() if isinstance(number, int) else ''
        if called in STEPS:
            raise Untold(called)
        if called and speaks(self.s.program, number):
            return self.do_dialogue_system_enter()
        name = called and called not in UNSAID and self.t.step(number)
        if not name:
            return []
        return [f'let fAnswer := Call (CompileScript "FCWorlds/{name}.txt") {" ".join((*GIVEN, *(self.said(v) or "0" for v in values)))}']

    def tell_put(self, what, value):
        if value == USED or isinstance(value, tuple) and value[0] in ('create_object', 'carried_obj'):
            self.things[what] = value
            return self.brings(what, value) if is_somebody(value) else []
        self.things.pop(what, None)
        if what[0] == 'own':
            self.own.add(what[1])
            return self.assign(f'fOwn{what[1]}', value)
        return self.assign(self.t.name(self.s.memory(what)), value)

    def assign(self, target, value):
        """Type independent arithmetic operands before combining function results."""
        lines = []

        def numeric(e):
            if isinstance(e, tuple) and e[0] in ('+', '-', '*', '/', '%'):
                return f'({numeric(e[1])} {e[0]} {numeric(e[2])})'
            text = self.value(e)
            if text.startswith('(Call '):
                name = f'fOperand{len(lines)}'
                if 'float ' + name not in self.more:
                    self.more.append('float ' + name)
                lines.append(f'let {name} := {text}')
                return name
            return text

        text = self.value(value)
        if text.count('(Call ') > 1 and isinstance(value, tuple) and value[0] in ('+', '-', '*', '/', '%'):
            text = numeric(value)
        return [*lines, f'let {target} := {text}']

    def tell_do(self, name, *values):
        if name in UNSEEN:
            return []
        tell = getattr(self, 'do_' + name, None)
        if not tell:
            raise Untold('')
        return tell(*values)

    def brings(self, what, made):
        """Somebody new comes up, and the variable that keeps them says that there is somebody."""
        lines = self.do_create_object(*made[1:])
        if lines and what[0] != 'own':
            lines.append(f'let {self.t.name(self.s.memory(what))} := 1')
        return lines

    def do_create_object(self, *made):
        """A thing is made when somebody gets it. Whoever a script brings stands ready, hidden."""
        made = ('create_object', *made)
        if not is_somebody(made):
            return []
        lines = [f'{self.held_by(made)}.Enable']
        return [*lines, *self.do_move_to(made, *made[2:4])] if isinstance(made[2], int) and made[2] > 0 else lines

    # ---- memory
    def remember(self, kind, number, value):
        if is_somebody(value):
            return self.brings((kind, number), value)
        flags = isinstance(value, tuple) and value[0] in ('|', '&') and isinstance(value[2], int)
        if flags and kind != 'global_var':              # New Vegas counts these too
            memory, bits = self.t.name(self.s.memory((kind, number))), value[2]
            if value[1] != (kind, number):
                raise Untold(I.show(value))
            return [f'let {memory} := {memory} | {bits}' if value[0] == '|' else f'let {memory} := {memory} & {bits}' if bits > 0 else f'let {memory} := {memory} - ({memory} & {~bits})']
        if flags:                                       # many yes-or-no answers in one number, each a variable of its own here
            yes = value[0] == '|'
            before = self.remember(kind, number, value[1]) if value[1] != (kind, number) else []
            bits = value[2] if yes else ~value[2]
            if isinstance(number, int):
                return [*before, f'let {self.t.name(self.s.var(f"G{number}_{bits}"))} := {int(yes)}']
            # A script may address a family of globals by adding a local
            # offset to the first index. Evaluate it once, at event time.
            index = self.value(number)
            count = self.s.indexed_flags(bits)
            if 'int iGlobal' not in self.more:
                self.more.append('int iGlobal')
            return [*before, f'let iGlobal := {index}',
                    f'if iGlobal < 0 || iGlobal >= {count}',
                    f'\tPrintToConsole "{self.s.key} invalid global index %.0f" iGlobal',
                    '\treturn', 'endif',
                    f'SetGlobalValue (sv_Construct "{self.s.key}G%.0f_{bits}" iGlobal) {int(yes)}']
        memory = self.s.memory((kind, number))
        if not memory:
            raise Untold(I.show((kind, number)))
        return self.assign(self.t.name(memory), value)

    def do_set_global_var(self, number, value):
        return self.remember('global_var', number, value)

    def do_set_map_var(self, number, value):
        return self.remember('map_var', number, value)

    def do_set_local_var(self, number, value):
        return self.remember('local_var', number, value)

    def do_set_extern(self, name, value):
        if is_somebody(value):
            return self.do_create_object(*value[1:])
        if name.lower().endswith('ptr'):
            return []                                   # who somebody is: everybody has a name here
        return self.remember('extern', name, value)

    # ---- the player
    def do_give_exp(self, much):
        if isinstance(much, int):
            return [f'player.RewardXP {self.s.experience(much)}']
        text = self.value(much)
        self.more += [] if 'int iMuch' in self.more else ['int iMuch']
        return [f'let iMuch := {text} * 0.4', 'player.RewardXP iMuch']

    def do_caps_adjust(self, who, much):
        return self.hand(self.held_by(who), 'Caps001', self.value(much), isinstance(much, int) and much < 0, much)

    def do_add_to_inven(self, who, what):
        return self.do_add_mult(who, what, 1)

    def do_add_mult(self, who, what, many):
        number = self.ware(what)
        if number is None:
            raise Untold(I.show(what))
        form = 'Caps001' if number == str(CAPS) else self.form(number)
        if not form:
            raise Untold(f'thing {number}')
        return self.hand(self.held_by(who), form, self.value(many), False, many)

    def do_rm_from_inven(self, who, what):
        return self.do_rm_mult(who, what, 1)

    def do_rm_mult(self, who, what, many, *_):
        number = self.ware(what)
        form = number and self.form(number)
        if not form:
            raise Untold(I.show(what))
        return self.hand(self.held_by(who), form, self.value(many), True, many)

    def do_destroy_mult(self, what, many, *_):
        return self.do_rm_mult(DUDE, what, many)

    def held_by(self, who):
        somebody = self.object(who)
        if not somebody:
            raise Untold(I.show(who))
        return somebody

    def hand(self, who, form, many, away, plain):
        """Give or take something. What a thing without pockets gets is gone."""
        many = str(abs(plain)) if isinstance(plain, int) else many
        lines = [f'let rThing := {form}'] if form.startswith('(') else []
        if not many.isdigit():
            self.more += [] if 'int iMuch' in self.more else ['int iMuch']
            lines, many = [*lines, f'let iMuch := {many}'], 'iMuch'
        line = f'{who}.{"RemoveItem" if away else "AddItem"} {"rThing" if form.startswith("(") else form} {many}'
        if who == 'rSelf':
            return [*lines, 'if eval (rSelf.IsActor) || (GetType (rSelf.GetBaseObject)) == 27', '\t' + line, 'endif']
        return [*lines, line]

    def do_game_time_advance(self, ticks):
        if not isinstance(ticks, tuple) or ticks[0] != 'game_ticks' or not isinstance(ticks[1], int):
            raise Untold(I.show(ticks))
        return [f'Call (CompileScript "FCVault/ClockTo.txt") (GameHour + {ticks[1] / SECONDS_IN_HOUR:.4f})']

    def do_critter_dmg(self, who, much, *_):
        return [f'{self.held_by(who)}.DamageActorValue Health {self.value(much)}']

    def do_critter_heal(self, who, much):
        return [f'{self.held_by(who)}.RestoreActorValue Health {self.value(much)}']

    def do_radiation_inc(self, who, much):
        return [f'{self.held_by(who)}.DamageActorValue RadiationRads {self.value(much)}']

    def do_radiation_dec(self, who, much):
        return [f'{self.held_by(who)}.RestoreActorValue RadiationRads {self.value(much)}']

    # ---- words
    def do_display_msg(self, words):
        text, numbers = self.text(words)
        if not text.strip() or 'experience' in text.lower() or ' exp' in text.lower():
            return []                                   # New Vegas counts these points itself
        return [' '.join([f'MessageEx "{text.strip()}"', *numbers])]

    def do_float_msg(self, who, words, *_):
        """What somebody says in passing. Things only show their words."""
        text, numbers = self.text(words)
        somebody = self.object(who)
        if not text.strip() or not somebody:
            return []
        plain = ' '.join([f'MessageEx "{text.strip()}"', *numbers])
        lines = ['if eval (rSelf.IsActor)', '\t' + ' '.join([f'MessageEx "%n: {text.strip()}" {somebody}', *numbers]), 'else', '\t' + plain, 'endif'] if somebody == 'rSelf' else [plain]
        return self.beside_player(somebody, lines)

    def beside_player(self, somebody, lines):
        """Scripts reach the people in every house. What those do to the player has to stop at the walls."""
        if somebody == 'player' or not (self.t.stage and self.t.stage.has_houses()):
            return lines
        question = f'if eval {self.spatial("SameSpace", somebody, "player")}'
        return [question, *('\t' + line for line in lines), 'endif']

    # ---- the thing or the person itself
    def do_destroy_object(self, what):
        number = self.ware(what)
        if number:
            return self.do_rm_mult(DUDE, what, 1)
        return [f'{self.held_by(what)}.Disable']

    def do_set_visibility(self, what, hidden):
        """The old games counted from the other side: one hides."""
        if not isinstance(hidden, int):
            raise Untold(I.show(hidden))
        return [f'{self.held_by(what)}.{"Disable" if hidden else "Enable"}']

    def do_unlock(self, what):
        return self.both_sides(what, 'Unlock')

    def do_lock(self, what):
        """Only the street side locks. Whoever is inside can always walk out, as in the Mojave."""
        return [f'{self.held_by(what)}.Lock 50']

    def do_open(self, what):
        return self.both_sides(what, 'SetOpenState 1')

    def do_close(self, what):
        return self.both_sides(what, 'SetOpenState 0')

    def both_sides(self, what, order):
        """The door of a house stands in the street and again inside. What happens to one happens to the other."""
        door = self.held_by(what)
        lines = [f'{door}.{order}']
        if not (self.t.stage and self.t.stage.pairs):
            return lines
        if 'ref rOther' not in self.more:
            self.more.append('ref rOther')
        return [*lines, f'let rOther := Call (CompileScript "FCWorlds/{self.s.key}Other.txt") {door}',
                'if eval IsReference rOther', f'\trOther.{order}', 'endif']

    def do_party_add(self, who):
        """From now on somebody goes where the player goes, through every door as well."""
        somebody = self.held_by(who)
        return [f'{somebody}.SetPlayerTeammate 1', f'{somebody}.AddScriptPackage DefaultFollowPlayerClose', *self.joins(who, 1)]

    def do_party_remove(self, who):
        somebody = self.held_by(who)
        return [f'{somebody}.SetPlayerTeammate 0', f'{somebody}.RemoveScriptPackage', *self.joins(who, 0)]

    def joins(self, who, whether):
        if who != SELF:
            return []
        self.s.joined()
        return [f'let {self.s.key}X_join_{self.s.script} := {whether}']

    def do_kill_critter(self, who, *_):
        return [f'{self.held_by(who)}.Kill']

    def do_attack(self, who, *_):
        if who == DUDE:
            return self.beside_player('rSelf', ['rSelf.StartCombat player'])
        raise Untold(I.show(who))

    def do_dialogue_system_enter(self):
        """A conversation begins. A thing that talks does so when it is touched, but for the script that holds it back."""
        if not self.t.thing:
            return self.beside_player('rSelf', ['rSelf.StartConversation player GREETING'])
        talks = self.t.name(self.s.var('Talks'))
        return [f'let {talks} := 1', 'rSelf.Activate player', f'let {talks} := 0']

    # ---- places
    def do_move_to(self, who, tile, level=0, *_):
        """Off the map means gone."""
        if self.catches_up(who, tile):
            return []
        somebody = self.held_by(who)
        if tile == 0:
            return [f'{somebody}.Disable']
        spot = self.t.spot(tile, level) if isinstance(level, int) else None
        if not spot:
            return [f'Call (CompileScript "FCWorlds/{self.s.key}Put.txt") {somebody} {self.value(tile)} {self.value(level)}']
        self.more += [] if 'ref rRoom' in self.more else ['ref rRoom']
        return [f'let rRoom := {self.t.stage.ref(spot[3]) if spot[3] is not None else self.t.stage.world}', f'{somebody}.MoveToCell rRoom {" ".join(self.t.number(n) for n in spot[:3])}']

    do_attempt_placement = do_move_to

    def catches_up(self, who, tile):
        """The old maps fetched every companion to the player's side. In New Vegas they come along by themselves."""
        beside = isinstance(tile, tuple) and tile[0] == 'tile_in_direction' and tile[1] == ('tile_num', DUDE)
        return beside and (who[0] == 'party_member' or who[0] == 'extern' and not self.t.pointer(who[1]))

    def do_load_map(self, named, chosen):
        """The player is taken to another map."""
        stem = map_name(self.s.campaign, self.s.program, named)
        if not stem or not isinstance(chosen, int):
            raise Untold(I.show(named))
        level, tile, _ = arrival(self.s.campaign, stem, chosen)
        ground = self.t.stage and self.t.stage.grounds.get((stem, level))
        if not ground:
            raise Untold(stem)
        ground = ground.at(tile)
        if ground.room is None:                         # on the land a leap needs something to land on
            if stem not in self.t.stage.marks:
                raise Untold(stem)
            return [f'player.MoveTo {self.t.stage.marks[stem]}']
        self.more += [] if 'ref rRoom' in self.more else ['ref rRoom']
        return [f'let rRoom := {self.t.stage.ref(ground.room)}', f'player.MoveToCell rRoom {" ".join(self.t.number(n) for n in ground.spot(tile))}']

    def do_walk_to_tile(self, who, tile, *_):
        somebody = self.held_by(who)
        lines = [f'Call (CompileScript "FCWorlds/{self.s.key}Walk.txt") {somebody} {self.value(tile)}']
        return self.beside_player(somebody, lines) if about_player(tile) else lines

    do_reg_walk_to_tile = do_reg_run_to_tile = do_walk_to_tile

    def do_reg_walk_to_obj(self, who, whom, *_):
        somebody = self.held_by(who)
        lines = [f'{somebody}.TravelToRef {self.held_by(whom)}']
        return self.beside_player(somebody, lines) if about_player(whom) else lines

    def do_kill_critter_type(self, kind, *_):
        """Everybody of one kind on this map."""
        fallen = [p.ref for p in self.t.stage.people if p.floor[0] == self.s.map and p.kind == kind] if self.t.stage else []
        self.more += ['ref rFallen'] if fallen and 'ref rFallen' not in self.more else []
        return [line for ref in fallen for line in (f'let rFallen := {self.t.stage.ref(ref)}', 'if eval IsReference rFallen', '\trFallen.Kill', 'endif')]

    def do_attack_setup(self, who, whom):
        actor, target = self.held_by(who), self.held_by(whom)
        return [f'if eval {self.spatial("SameSpace", actor, target)}',
                f'\t{actor}.StartCombat {target}', 'endif']

    def do_add_timer_event(self, who, ticks, number):
        """Something that happens to the same one later on."""
        if who != SELF:
            raise Untold(I.show(who))
        name = self.t.later()
        if not name:
            return []
        self.more += [] if 'float fWait' in self.more else ['float fWait', 'int iNext']
        index = self.s.files.index(self.s.script) + 1
        return [f'let fWait := ({self.value(ticks)}) / {TICKS}', f'let iNext := {self.value(number)}',
                f'Call (CompileScript "FCWorlds/{self.s.key}Alarm.txt") rSelf rWho iThing iSkill iNext {index} fWait']

    def do_rm_timer_event(self, who):
        if who != SELF:
            raise Untold(I.show(who))
        return [f'Call (CompileScript "FCWorlds/{self.s.key}Cancel.txt") rSelf']


def converses(program):
    """Whether a script has a conversation, with something to say or to answer."""
    return bool(I.way_in(program, 'talk_p_proc')) and any(speaks(program, number) for number in range(len(program.procs)) if program.procs[number][1] > 0)


def speaks(program, number):
    """Whether a step is one of a conversation."""
    return any(row[0] == 'do' and row[1] in TALK for row in S.walk(S.step(program, number)[0]))
