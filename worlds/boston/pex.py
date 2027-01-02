"""Reads the compiled Papyrus scripts of Fallout 4 (.pex): what a script holds, and what each of its functions does, step by step.

The layout is the published one of version 3.9, checked against every script of the game: each file has to end exactly where the reader ends.
"""
import struct
from dataclasses import dataclass, field

MAGIC, FALLOUT4 = 0xFA57C0DE, 2
GLOBAL, NATIVE = 1, 2                                # flags of a function
READS, WRITES, AUTO = 1, 2, 4                        # flags of a property

# The steps by number: name and how many values follow. A star: a counted row of further values comes after them.
STEPS = [step.split(':') for step in (
    'nop:0 iadd:3 fadd:3 isub:3 fsub:3 imul:3 fmul:3 idiv:3 fdiv:3 imod:3 not:2 ineg:2 fneg:2 assign:2 cast:2 eq:3 lt:3 le:3 gt:3 ge:3 '
    'jump:1 jumpif:2 jumpunless:2 call:3* callparent:2* callstatic:3* return:1 join:3 get:3 set:3 array:2 length:2 item:3 setitem:3 '
    'find:4 rfind:4 is:3 struct:1 member:3 setmember:3 findstruct:5 rfindstruct:5 add:3 insert:3 removelast:1 remove:3 clear:1').split()]


@dataclass(frozen=True)
class Name:
    """A name in the script, unlike a text that it says."""
    word: str

    def __str__(self):
        return self.word


@dataclass
class Function:
    name: str
    gives: str
    flags: int
    takes: list                                     # (name, type)
    locals: list
    steps: list                                     # (name of the step, its values)
    lines: tuple = ()


@dataclass
class Property:
    name: str
    type: str
    flags: int
    behind: str = ''                                # the variable of an automatic one
    reader: Function | None = None
    writer: Function | None = None


@dataclass
class Object:
    name: str
    parent: str
    begins: str                                     # the state it begins in
    const: bool
    structs: dict = field(default_factory=dict)
    variables: dict = field(default_factory=dict)   # name: (type, first value)
    properties: dict = field(default_factory=dict)
    states: dict = field(default_factory=dict)      # name: {function's name: Function}. '' holds what is always there

    def functions(self):
        for state, some in self.states.items():
            for function in some.values():
                yield state, function


class Reader:
    def __init__(self, raw):
        self.raw, self.at, self.words = raw, 0, []

    def take(self, form):
        value, = struct.unpack_from('<' + form, self.raw, self.at)
        self.at += struct.calcsize('<' + form)
        return value

    def text(self):
        size = self.take('H')
        self.at += size
        return self.raw[self.at - size:self.at].decode('cp1252', 'replace')

    def word(self):
        return self.words[self.take('H')]

    def many(self, read):
        return [read() for _ in range(self.take('H'))]

    def value(self):
        kind = self.take('B')
        if kind == 0:
            return None
        if kind in (1, 2):
            word = self.word()
            return Name(word) if kind == 1 else word
        if kind == 5:
            return bool(self.take('B'))
        if kind not in (3, 4):
            raise ValueError(f'Unknown value {kind} at {self.at}')
        return self.take('i' if kind == 3 else 'f')

    def pair(self):
        return self.word(), self.word()

    def step(self):
        number = self.take('B')
        if number >= len(STEPS):
            raise ValueError(f'Unknown step {number} at {self.at}')
        name, count = STEPS[number]
        values = [self.value() for _ in range(int(count.rstrip('*')))]
        if count.endswith('*'):
            values.append([self.value() for _ in range(self.value())])
        return name, values

    def function(self, name):
        gives, _, _, flags = self.word(), self.word(), self.take('I'), self.take('B')
        return Function(name, gives, flags, self.many(self.pair), self.many(self.pair), self.many(self.step))

    def variable(self):
        name, kind, _, value, _ = self.word(), self.word(), self.take('I'), self.value(), self.take('B')
        return name, (kind, value)

    def member(self):
        name, row = self.variable()
        self.word()
        return name, row

    def property(self):
        name, kind, _, _, flags = self.word(), self.word(), self.word(), self.take('I'), self.take('B')
        made = Property(name, kind, flags)
        if flags & AUTO:
            made.behind = self.word()
        else:
            made.reader = self.function('get') if flags & READS else None
            made.writer = self.function('set') if flags & WRITES else None
        return name, made

    def named_function(self):
        name = self.word()
        return name.lower(), self.function(name)

    def object(self):
        name = self.word()
        end = self.at + self.take('I')
        parent, _, const, _, begins = self.word(), self.word(), bool(self.take('B')), self.take('I'), self.word()
        made = Object(name, parent, begins, const)
        made.structs = dict(self.many(lambda: (self.word(), dict(self.many(self.member)))))
        made.variables = dict(self.many(self.variable))
        made.properties = dict(self.many(self.property))
        for state, functions in self.many(lambda: (self.word(), self.many(self.named_function))):
            made.states[state] = dict(functions)
        if self.at != end:
            raise ValueError(f'{name} ends at {self.at}, not at {end}')
        return made

    def notes(self):
        """The lines of the source that each step came from: {(object, state, function): lines}."""
        lines = {}
        if self.take('B'):
            self.take('Q')
            for _ in range(self.take('H')):
                key = self.word(), self.word(), self.word(), self.take('B')
                lines[key[:3]] = tuple(self.many(lambda: self.take('H')))
            self.many(lambda: (self.pair(), self.word(), self.take('I'), self.many(self.word)))
            self.many(lambda: (self.pair(), self.many(self.word)))
        return lines


def read(raw):
    """The object of one compiled script."""
    r = Reader(raw)
    if r.take('I') != MAGIC or r.take('B') != 3 or r.take('B') != 9 or r.take('H') != FALLOUT4:
        raise ValueError('No script of Fallout 4')
    r.take('Q')
    for _ in range(3):                              # where, by whom and on which PC it was made
        r.text()
    r.words = r.many(r.text)
    lines = r.notes()
    r.many(lambda: (r.word(), r.take('B')))
    objects = r.many(r.object)
    if r.at != len(raw) or len(objects) != 1:
        raise ValueError(f'{len(objects)} objects, {len(raw) - r.at} bytes left over')
    for state, function in objects[0].functions():
        function.lines = lines.get((objects[0].name, state, function.name), ())
    return objects[0]
