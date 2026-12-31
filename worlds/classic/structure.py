"""The old scripts as they were written: steps with questions, turns and calls inside each other.

``intcode`` follows one conversation down every path. Whatever else happens to somebody or something is not a
conversation, and has far too many paths for that. Here a step is read once, from its first word to its last.

A step is a list of these:
    ('do', name, *values)      something happens
    ('put', what, value)       a variable of the step or of the script changes
    ('if', question, yes, no)  two lists of the same kind
    ('while', question, body)
    ('call', number, *values)  another step of this script; ('called', value) for a number that only the running game knows
    ('return', value)
Values are nested tuples, as in ``intcode``. ``('own', n)`` is a variable of the step, the values it was called with first.
"""
import struct
from functools import lru_cache

from . import intcode as I
from .events import ENDING, NUMBERS

PUSH = (0xc001, 0xa001, 0x9001, 0x9801)
JUMP, IF, WHILE, CALL = 0x8004, 0x802f, 0x8030, 0x8005
STARTED, OWN, PUT_OWN = 0x802b, 0x8032, 0x8031
SCRIPT, PUT_SCRIPT, SHARED, PUT_SHARED = 0x8012, 0x8013, 0x8014, 0x8015
ASIDE, BACK = 0x800d, 0x800c                            # a value put by, and taken up again
LEAVE, ANSWER = 0x801c, 0x8019
DROP, AGAIN, NOT, MINUS, STEP = 0x801a, 0x801b, 0x8045, 0x8046, 0x8028
COUNTED = 0x8027                                        # makes sure that a step gets as many values as it wants
NOTHING = (0x8044, 0x8003, 0x8002, 0x802c, 0x802a, 0x8029, 0x8010)
STOP = 0x800f
JUMPS = struct.Struct('>HiH')                           # a place and the jump to it
DOES_AND_ANSWERS = {'caps_adjust', 'rm_mult', 'set_critter_stat', 'critter_add_trait', 'critter_rm_trait', 'mod_skill', 'create_object', 'move_to', 'attempt_placement', 'destroy_mult'}


class Unread(Exception):
    """A step that was not written the way the others are."""


class Reader:
    def __init__(self, program, number):
        self.program, self.raw = program, program.raw
        _, self.start, self.given = program.procs[number]
        self.stack, self.aside = [('own', n) for n in range(self.given)], []
        self.first = {}                                 # what the step's own variables start as

    def name(self, value):
        """The name that a value stands for."""
        number = value[1] if isinstance(value, tuple) else value
        return number if isinstance(number, str) else self.program.text(self.program.ids + number)

    def take(self):
        if not self.stack:
            raise Unread((self.program.name, 'nothing to take'))
        return self.stack.pop()

    def end(self):
        """Where the step stops: at the next one, or at the end of the script."""
        return min([body for _, body, _ in self.program.procs if body > self.start] + [len(self.raw)])

    def jump(self, at):
        """The place that the jump just before ``at`` leads to, or nothing when there is no jump."""
        push, goal, op = JUMPS.unpack_from(self.raw, at - JUMPS.size)
        return goal if push == PUSH[0] and op == JUMP else None

    def block(self, at, end):
        """The steps between two places."""
        out = []
        while at < end:
            op, = struct.unpack_from('>H', self.raw, at)
            at += 2
            if op in PUSH:
                value, = struct.unpack_from('>f' if op == PUSH[1] else '>i', self.raw, at)
                self.stack.append(self.program.word(op, value))
                at += 4
            elif op == IF:
                question, goal = self.take(), self.take()
                at = self.fork(out, question, at, goal, end)
            elif op == WHILE:
                question, goal = self.take(), self.take()
                out.append(('while', question, self.block(at, goal - JUMPS.size)))
                at = goal
            elif op == JUMP:
                goal = self.take()
                if goal > end:                          # out of everything
                    out.append(('return', 0))
                    return out
                if goal != at:
                    raise Unread((self.program.name, 'a jump on its own', hex(at)))
            elif op in (LEAVE, ANSWER, STOP):
                out.append(('return', self.answer(op)))
                return out
            else:
                self.one(op, out)
        return out

    def answer(self, op):
        """What a step that ends here answers."""
        if op == ANSWER and self.aside:
            return self.aside[-1]
        return self.stack[-1] if op == LEAVE and len(self.stack) > self.room() else 0

    def room(self):
        """How many values belong to the step itself."""
        return max([self.given, *(n + 1 for n in self.first)])

    def fork(self, out, question, at, goal, end):
        """A question with what follows from yes, and from no where that is something. Answers where both meet again."""
        after = self.jump(goal) if at <= goal - JUMPS.size else None
        both = after is not None and goal <= after <= end
        height, aside = len(self.stack), list(self.aside)
        yes = self.block(at, goal - JUMPS.size if both else goal)
        left = self.stack[height:]
        del self.stack[height:]
        self.aside = aside
        no = self.block(goal, after) if both else []
        if left and len(self.stack) == height + 1 and not yes and not no:
            self.stack[-1] = ('either', question, left[-1], self.stack[-1])
            return after
        del self.stack[height:]
        out.append(('if', question, yes, no))
        return after if both else goal

    def one(self, op, out):
        """A word that neither jumps nor stops."""
        stack, take = self.stack, self.take
        if op in NOTHING or op == STARTED:
            return
        if op in I.TWO:
            b, a = take(), take()
            stack.append(I.fold(I.TWO[op], a, b))
        elif op == NOT:
            stack.append(I.no(take()))
        elif op == MINUS:
            value = take()
            stack.append(-value if isinstance(value, (int, float)) else ('-', 0, value))
        elif op == DROP:
            if stack:
                take()
        elif op == COUNTED:
            take(), take()
        elif op == AGAIN:
            stack.append(stack[-1])
        elif op == ASIDE:
            self.aside.append(take())
        elif op == BACK:
            stack.append(self.aside.pop() if self.aside else 0)
        elif op == OWN:
            stack.append(self.own(take()))
        elif op == PUT_OWN:
            what = self.own(take())
            out.append(('put', what, take()))
        elif op == SCRIPT:
            stack.append(('script_var', take()))
        elif op == PUT_SCRIPT:
            what = take()
            out.append(('put', ('script_var', what), take()))
        elif op == SHARED:
            stack.append(('extern', self.name(take())))
        elif op == PUT_SHARED:
            name = self.name(take())
            out.append(('do', 'set_extern', name, take()))
        elif op == STEP:
            stack.append(self.step_called(take()))
        elif op == CALL:
            self.call(out)
        elif op in I.OPS:
            self.deed(op, out)
        else:
            raise Unread((self.program.name, 'an unknown word', hex(op)))

    def step_called(self, word):
        """The number of the step that a word names, or the word itself when only the running game knows which it is.
        Some compilers keep such names with the phrases, others with the names."""
        program = self.program
        if word[0] not in ('str', 'name'):
            return 'called', word
        names = [word[1]] if word[0] == 'str' else [program.text(place + word[1]) for place in (program.words, program.ids)]
        for name in names:
            if name.lower() in program.index:
                return program.index[name.lower()]
        raise Unread((program.name, 'no such step', names))

    def own(self, slot):
        """A variable of the step. What stood in its place before anything used it is what it starts as."""
        if not isinstance(slot, int) or slot >= len(self.stack):
            raise Unread((self.program.name, 'no such variable', slot))
        if slot >= self.given and slot not in self.first:
            self.first[slot] = self.stack[slot]
            self.stack[slot] = ('own', slot)
        return 'own', slot

    def call(self, out):
        """Another step of the script, whose answer is asked for or dropped."""
        which, many = self.take(), self.take()
        if self.aside:
            self.aside.pop()                            # where it goes on afterwards
        values = self.stack[len(self.stack) - many:]
        del self.stack[len(self.stack) - many:]
        out.append(('call', which, *values))
        self.stack.append(('answer', which, *values))

    def deed(self, op, out):
        """Something the old game did or answered."""
        name, wants, answers = I.OPS[op]
        if len(self.stack) < wants:
            raise Unread((self.program.name, 'too few values for', name))
        values = self.stack[len(self.stack) - wants:]
        del self.stack[len(self.stack) - wants:]
        if answers:
            self.stack.append((name, *values))
        if not answers or name in DOES_AND_ANSWERS:
            out.append(('do', name, *values))


@lru_cache(None)
def step(program, number):
    """What one step does, and what its own variables start as: (list, {variable: value})."""
    reader = Reader(program, number)
    if reader.start <= 0:
        return [], {}
    return reader.block(reader.start, reader.end()), reader.first


def walk(steps):
    """Every deed, change, question and call of a list, those inside others as well."""
    for row in steps:
        yield row
        if row[0] == 'if':
            yield from walk(row[2])
            yield from walk(row[3])
        elif row[0] == 'while':
            yield from walk(row[2])


def event(program, name):
    """What a script does when something happens to it, as ``step`` gives it. The oldest scripts start at the top and ask what is
    happening; only the answer for this event is kept."""
    number = program.index.get(name + ENDING)
    if number is not None and program.procs[number][1] > 0:
        return step(program, number)
    if 'start' not in program.index or struct.pack('>H', I.ACTION) not in program.raw:
        return [], {}
    steps, first = step(program, program.index['start'])
    code = next(code for code, called in NUMBERS.items() if called == name)
    return settle(steps, {('script_action',): code}), first


def settle(steps, known):
    """The steps with these values put in, without the turns that are then never taken."""
    out = []
    for row in steps:
        if row[0] in ('if', 'while'):
            question = worked_out(row[1], known)
            if question == 0:
                out += settle(row[3], known) if row[0] == 'if' else []
            elif row[0] == 'if' and isinstance(question, int):
                out += settle(row[2], known)
            else:
                out.append((row[0], question, *(settle(side, known) for side in row[2:])))
        else:
            out.append((row[0], *(worked_out(value, known) for value in row[1:])))
        if out and out[-1][0] == 'return':
            break
    return out


def worked_out(value, known):
    """A value with everything known put in and added up."""
    if not isinstance(value, tuple):
        return value
    if value in known:
        return known[value]
    parts = [worked_out(part, known) for part in value[1:]]
    if value[0] in I.DO:
        return I.fold(value[0], *parts)
    return I.no(parts[0]) if value[0] == 'not' else (value[0], *parts)
