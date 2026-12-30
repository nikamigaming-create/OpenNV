"""What a player can bring about in a finished Fallout 1 or 2 land, worked out from its files and without the game.

Reads the plugin and its scripts back from the bytes. Everything that can happen is an operator: what it asks, what it
sets and what it gives. Starting with what is there at the beginning, operators are taken until nothing new comes up.
Each value is remembered by itself and not together with the others, so the answer is generous: what does not come up
here can never happen in the game, and what does come up still has to be played.
"""
import re
import struct
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from worlds.classic.target import OWN
from worlds.crosscountry import records as R

GREETING = 0xc8
GLOBAL, CARRIES, MEMBER, IS = 74, 47, 71, 72                # conditions by number
SPEAKER = {MEMBER, IS}                                  # those that ask who is speaking
ROOM = -1                                           # and one of our own: the player can be in a room
COMPARE = {0: '==', 1: '!=', 2: '>', 3: '>=', 4: '<', 5: '<='}
HOLDS = {'==': lambda a, b: a == b, '!=': lambda a, b: a != b, '>': lambda a, b: a > b, '>=': lambda a, b: a >= b,
         '<': lambda a, b: a < b, '<=': lambda a, b: a <= b}
SUMS = {**HOLDS, '+': lambda a, b: a + b, '-': lambda a, b: a - b, '*': lambda a, b: a * b, '/': lambda a, b: a / b if b else 0}
ANY = None                                          # a variable that may hold anything
MANY = 40                                           # more values than this count as anything
AWAY = 0x800                                        # a reference that is not there at the beginning
ADD, TAKE, SET, BY = 0x1002, 0x1052, 0x15, 0x1c     # steps of a compiled script
# The loop that watches the player keeps these; every value comes up sooner or later.
WATCHED = re.compile(r'(Dice|Ten|Third|Charm|Hurt|Health|Purse|Armed|Sneaking|Stat\d|Karma)')


@dataclass
class Operator:
    """Something that can happen: what it needs, what it sets, and what the player gets."""
    title: str
    who: tuple = ()                                 # one of these people has to stand somewhere the player can go
    after: object = None                            # the topic that has to be offered before, or the script that has to be called
    where: int | None = None                        # something or somebody, or a room, that has to be where the player can go
    asks: list = field(default_factory=list)        # each a list of which one is enough: (kind, form, sign, value)
    sets: list = field(default_factory=list)        # (variable, sum)
    gives: list = field(default_factory=list)
    offers: tuple = ()                              # topics, and scripts that are called


class Plugin:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.file = next(p for p in self.folder.glob('FCFallout?.esp'))
        self.key = 'FCF' + self.file.stem[-1]
        self.names, self.start, self.titles = {}, {}, {}
        self.sides, self.carried, self.topics = {}, defaultdict(set), {}
        self.placed, self.doors, self.cells = [], {}, {}
        self.positions = {}
        self.goals, self.operators = {}, []
        self._read(self.file.read_bytes())
        self.numbers = {name: form for form, name in self.names.items()}
        self.lines = {i: words for i, words in self.words}
        self._scripts()

    # ---- the records
    def _read(self, raw):
        self.words = []
        for tag, form, flags, at, size, where in R.records(raw):
            if tag not in KEPT:
                continue
            row = list(R.fields(R.body(raw, flags, at, size)))
            said = dict(row)
            if b'EDID' in said:
                self.names[form] = R.text(said[b'EDID'])
            if b'FULL' in said:
                self.titles[form] = R.text(said[b'FULL'])
            KEPT[tag](self, form, flags, row, said, where)

    def _global(self, form, flags, row, said, where):
        self.start[form] = struct.unpack('<f', said[b'FLTV'])[0]

    def _person(self, form, flags, row, said, where):
        self.sides[form] = [R.ui(v[:4]) for k, v in row if k == b'SNAM' and len(v) == 8]
        self._box(form, flags, row, said, where)

    def _box(self, form, flags, row, said, where):
        self.carried[form] |= {R.ui(v[:4]) for k, v in row if k == b'CNTO'}

    def _cell(self, form, flags, row, said, where):
        self.cells[form] = bool(said.get(b'DATA', b'\0')[0] & 1)

    def _placed(self, form, flags, row, said, where):
        cell = R.ui(where[-1][1])
        self.placed.append((form, R.ui(said[b'NAME']), cell, flags))
        if b'DATA' in said:
            self.positions[form] = struct.unpack_from('<3f', said[b'DATA'])
        if b'XTEL' in said:
            self.doors[form] = cell, R.ui(said[b'XTEL'][:4])

    def speakers(self, script):
        """By what a talk knows that somebody with an old script is speaking: a faction, or each form of a thing that talks."""
        side = self.numbers.get(f'{self.key}Is_{script}')
        return {side} if side else {form for name, form in self.numbers.items() if name.endswith('_' + script)}

    def _topic(self, form, flags, row, said, where):
        self.topics[form] = self.titles.get(form, '')

    def _quest(self, form, flags, row, said, where):
        goals, number = {}, None
        for k, v in row:
            if k == b'QOBJ':
                number = R.ui(v)
            elif k == b'NNAM' and number is not None:
                goals[number] = R.text(v)
        self.goals[self.names.get(form)] = goals

    def _answer(self, form, flags, row, said, where):
        """One response, as an operator."""
        topic = R.ui(where[-1][1])
        asks, offers, scripts, some, words = [], [], [], [], []
        for k, v in row:
            if k == b'CTDA':
                kind, value, fn, arg, _, _, _ = struct.unpack('<I4s5I', v)
                some.append((fn, arg, COMPARE[kind >> 5], ('form', R.ui(value)) if kind & 4 else struct.unpack('<f', value)[0]))
                if not kind & 1:
                    asks.append(some)
                    some = []
            elif k == b'TCLT':
                offers.append(R.ui(v))
            elif k == b'SCDA':
                scripts.append([v, []])
            elif k == b'SCRO':
                scripts[-1][1].append(R.ui(v))
            elif k == b'NAM1':
                words.append(R.text(v).strip())
        who = tuple(some[1] for a in asks for some in a if some[0] in SPEAKER)
        one = Operator(f'talk {form:08x}', who, None if topic == GREETING else topic, asks=[a for a in asks if a[0][0] not in SPEAKER], offers=tuple(offers))
        for code, refs in scripts:
            compiled(code, refs, one)
        self.words.append((one.title, ' '.join(words)))
        self.operators.append(one)

    # ---- the scripts beside the plugin
    def _scripts(self):
        """The land's own scripts, each change of a variable with the questions that stand before it."""
        folder = self.folder / 'NVSE/user_defined_functions/FCWorlds'
        texts = {p.stem[len(self.key):]: p.read_text(encoding='cp1252') for p in folder.glob(self.key + '*.txt')}
        whose = defaultdict(set)
        for name, text in texts.items():
            if re.fullmatch(r'Dead\d+', name):
                for faction, body in re.findall(r'GetInFaction (?:at)?(\w+)\n(.*?)endif', text, re.S):
                    for part in re.findall(rf'{self.key}(\w+)\.txt', body):
                        whose[part].add(self.numbers.get(faction))
        self.floors = dict(re.findall(r'"(\w+)"\)\s+let iNow := (\d+)', texts.get('Where', '')))
        self.floors = {number: int(form, 16) | OWN for form, number in self.floors.items()}
        self.wares = dict(re.findall(r'iOld == (\d+)\s+SetFunctionValue (\w+)', texts.get('Thing', '')))
        called = {other for name, text in texts.items() for other in self._named(text) if other != name}
        for name, text in texts.items():
            if name.startswith('Death'):
                for who in whose[name]:
                    self.operators += self._changes(f'death {self.names.get(who)} {name}', text, (who,))
            elif name not in ('Mind', 'Dead') and not re.match(r'(Quests|Dead)\d*$', name):
                self.operators += self._changes('script ' + name, text, (), ('script', name) if name in called else None)

    def _named(self, line):
        """The scripts of ours that a text names."""
        return re.findall(rf'FCWorlds/{self.key}(\w+)\.txt', line)

    def _changes(self, title, text, who, after=None):
        """Every change and every call in a script text, as operators."""
        asks, fresh, spot = [], {}, None
        one = lambda **does: Operator(title, who, after, spot, [a for some in asks for a in some], **does)
        for line in text.splitlines():
            line = line.split(';')[0].strip()
            if m := re.match(r'(else)?if (?:eval )?(.*)', line):
                if m[1]:
                    asks.pop()
                asks.append(self._question(m[2]))
            elif line == 'else':
                asks[-1] = []
            elif line == 'endif':
                asks.pop()
            elif m := re.match(r'let (?:rSelf|rThing) := GetFormFromMod "[^"]+" "(\w+)"', line):
                spot = int(m[1], 16) | OWN
            elif 'SetEventHandler "OnActivate"' in line:
                yield one(offers=tuple(('script', name) for name in self._named(line)))
                continue
            if names := self._named(line):
                yield one(offers=tuple(('script', name) for name in names))
            if m := re.match(r'(?:set (\w+) to|let (\w+) :=) (.*)', line):
                name, value = m[1] or m[2], self._sum(m[3], fresh)
                if name in self.numbers:
                    yield one(sets=[(self.numbers[name], value)])
                else:
                    fresh[name] = value
            elif m := re.match(r'(?:player|rDead)\.AddItem (\w+)', line):
                yield one(gives=[self.called(m[1])])

    def called(self, name):
        """The number of a thing that scripts call by its own name, or through a reference named after it. New Vegas's own things have none here."""
        return self.numbers.get(name.removeprefix('at'), 0)

    def _question(self, text):
        """The parts of a question that ask for one of our variables, for something carried, or for the floor. The rest is taken to come true some day."""
        out = []
        if '||' in text:
            return out
        for part in text.split('&&'):
            m = re.fullmatch(r'\s*\(*(\w+) (==|!=|>=|<=|>|<) (-?\d+(?:\.\d+)?|\(0 - \d+\))\)*\s*', part)
            carried = re.fullmatch(r'\s*\(*player\.GetItemCount (\w+)\)*(?: (?:>=|>|!=) \d+\)*)?\s*', part)
            if m and m[1] == 'iFloor' and m[3] in self.floors:
                out.append([(ROOM, self.floors[m[3]], '==', 1.)])
            elif m and m[1] == 'iThing' and m[2] == '==' and m[3] in self.wares:
                out.append([(CARRIES, self.called(self.wares[m[3]]), '>=', 1.)])
            elif m and m[1] == 'iWhich':                    # what a talk leads to, by the number that it left
                out.append([(GLOBAL, self.numbers[self.key + 'After'], m[2], float(m[3]))])
            elif m and m[1] in self.numbers:
                out.append([(GLOBAL, self.numbers[m[1]], m[2], float(re.sub(r'\(0 - (\d+)\)', r'-\1', m[3])))])
            elif carried:
                out.append([(CARRIES, self.called(carried[1]), '>=', 1.)])
        return out

    def _sum(self, text, fresh):
        """A sum as nested tuples, or nothing when it asks the game for something."""
        words = re.findall(r'[A-Za-z_]\w*|\d+(?:\.\d+)?|[=!<>]=|[-+*/()<>]', text)
        if ' '.join(words).replace(' ', '') != text.replace(' ', ''):
            return ('any',)
        order = (('==', '!=', '<', '>', '<=', '>='), ('+', '-'), ('*', '/'))

        def whole(level):
            if level == len(order):
                word = words.pop(0) if words else '0'
                if word == '(':
                    inner = whole(0)
                    if words:
                        words.pop(0)
                    return inner
                if word[0].isdigit():
                    return float(word)
                return fresh.get(word) or (('form', self.numbers[word]) if word in self.numbers else ('any',))
            left = whole(level + 1)
            while words and words[0] in order[level]:
                sign = words.pop(0)
                left = (sign, left, whole(level + 1))
            return left
        return whole(0)


KEPT = {b'GLOB': Plugin._global, b'FACT': lambda *a: None, b'MISC': lambda *a: None, b'NPC_': Plugin._person, b'CREA': Plugin._person,
        b'CONT': Plugin._box, b'CELL': Plugin._cell, b'WRLD': lambda *a: None, b'REFR': Plugin._placed, b'ACHR': Plugin._placed, b'ACRE': Plugin._placed,
        b'DIAL': Plugin._topic, b'INFO': Plugin._answer, b'QUST': Plugin._quest, b'ACTI': lambda *a: None, b'TACT': lambda *a: None, b'DOOR': lambda *a: None}


def compiled(code, refs, one):
    """Adds what a compiled result script does to an operator."""
    p = 0
    while p < len(code):
        op, size = struct.unpack_from('<HH', code, p)
        p += 4
        if op == BY:
            op, size = struct.unpack_from('<HH', code, p)
            p += 4
        body = code[p:p+size]
        p += size
        if op == SET:
            one.sets.append((refs[struct.unpack_from('<H', body, 1)[0]-1], polish(body[5:], refs)))
        elif op == ADD:
            one.gives.append(refs[struct.unpack_from('<H', body, 3)[0]-1])


def polish(code, refs):
    """A compiled sum, whose signs come after what they join."""
    stack, p = [], 0
    while p < len(code):
        p += 1
        if code[p:p+1] == b'G':
            stack.append(('form', refs[struct.unpack_from('<H', code, p+1)[0]-1]))
            p += 3
            continue
        word = re.match(rb'[^ ]+', code[p:]).group().decode()
        p += len(word)
        if re.fullmatch(r'[\d.]+', word):
            stack.append(float(word))
        else:
            b, a = stack.pop(), stack.pop()
            stack.append((word, a, b))
    return stack[0]


class Reach:
    """All that can come about in a land."""
    def __init__(self, plugin):
        self.p = plugin
        self.values = {form: {value} for form, value in plugin.start.items()}
        for form in plugin.start:
            if WATCHED.search(plugin.names[form][4:].split('_')[0] if not plugin.names[form][4:5] == 'G' else ''):
                self.values[form] = ANY
        self.floors = self._floors()
        self.people, self.items = self._there()
        self.near = {n for form, base, cell, _ in plugin.placed if cell in self.floors for n in (form, base)}
        self.topics, self.taken, self.how = set(), set(), {}
        self._run()

    def _floors(self):
        """Every cell that can be walked to from the land. The floors of one lift are one."""
        plugin = self.p
        outside = {cell for _, _, cell, _ in plugin.placed if not plugin.cells.get(cell)}
        ways = defaultdict(set)
        home = {form: cell for form, _, cell, _ in plugin.placed}
        for cell, there in plugin.doors.values():
            ways[cell].add(home.get(there))
        lifts = defaultdict(set)
        for _, base, cell, _ in plugin.placed:
            if plugin.names.get(base, '').startswith(plugin.key + 'Lift'):
                lifts[base].add(cell)
        for cells in lifts.values():
            for cell in cells:
                ways[cell] |= cells
        seen, todo = set(outside), list(outside)
        while todo:
            for there in ways[todo.pop()] - seen:
                if there is not None:
                    seen.add(there)
                    todo.append(there)
        return seen

    def _there(self):
        """The factions of everybody who can be met, and everything that can be picked up."""
        people, items = defaultdict(set), set()
        for form, base, cell, flags in self.p.placed:
            if cell not in self.floors:
                continue
            for side in (base, *self.p.sides.get(base, ())):
                people[side].add(cell)
            items |= {base} | self.p.carried.get(base, set())
        return people, items

    def _run(self):
        waiting, more = list(self.p.operators), True
        while more:
            more, still = False, []
            for one in waiting:
                if not self.can(one):
                    still.append(one)
                    continue
                more = True
                self._take(one)
            # What sets a variable from another one may set more later on, so those that count are asked again.
            waiting = still
            for one in self.p.operators:
                if one.sets and id(one) in self.taken and self._change(one):
                    more = True

    def can(self, one):
        if one.who and not any(who in self.people for who in one.who):
            return False
        if one.after is not None and one.after not in self.topics or one.where is not None and one.where not in self.near:
            return False
        return all(any(self.holds(a) for a in some) for some in one.asks)

    def holds(self, ask):
        """Whether one condition can come true."""
        fn, form, sign, wanted = ask
        if fn == ROOM:
            return form in self.floors
        if fn == CARRIES:
            return self.obtainable(form) or HOLDS[sign](0, wanted if isinstance(wanted, float) else 0)
        if fn != GLOBAL:
            return True
        have = self.values.get(form, ANY)
        others = self.values.get(wanted[1], ANY) if isinstance(wanted, tuple) else {wanted}
        return have is ANY or others is ANY or any(HOLDS[sign](a, b) for a in have for b in others)

    def obtainable(self, form):
        """New Vegas's own things can be found or bought anywhere. Ours have to be here."""
        return form < OWN or form in self.items

    def _take(self, one):
        self.taken.add(id(one))
        self.topics |= set(one.offers)
        self.items |= {g for g in one.gives if isinstance(g, int)}
        self._change(one)

    def _change(self, one):
        new = False
        for form, value in one.sets:
            have, more = self.values.get(form, ANY), self.sum(value)
            if have is ANY:
                continue
            if more is ANY or len(have | more) > MANY and not self.p.names[form].endswith('After'):
                self.values[form], new = ANY, True
                self.how.setdefault((form, ANY), one)
            elif more - have:
                for v in more - have:
                    self.how[form, v] = one
                self.values[form], new = have | more, True
        return new

    def sum(self, e):
        """Every number that a sum can come to."""
        if isinstance(e, (int, float)):
            return {float(e)}
        if e[0] == 'form':
            return self.values.get(e[1], ANY)
        if e[0] == 'any':
            return ANY
        a, b = self.sum(e[1]), self.sum(e[2])
        if a is ANY or b is ANY:
            return {0., 1.} if e[0] in HOLDS else ANY
        out = {float(SUMS[e[0]](x, y)) for x in a for y in b}
        return out if len(out) <= MANY else ANY

    def comes_to(self, form, sign, wanted):
        """Whether a variable can get there, and through what: an operator, True from the start, or nothing."""
        have = self.values.get(form, set())
        if have is ANY:
            return self.how.get((form, ANY), True)
        found = [v for v in have if HOLDS[sign](v, wanted)]
        return next((self.how.get((form, v), True) for v in sorted(found)), None)


if __name__ == '__main__':
    land = Plugin(sys.argv[1])
    reach = Reach(land)
    print(land.file.name, len(land.operators), 'operators,', len(reach.taken), 'can be taken;', len(reach.floors), 'cells of', len(land.cells), 'can be reached')
