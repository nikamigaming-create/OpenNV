"""A made-up conversation with too many independent questions to follow one by one. No game installation is needed."""
from itertools import product
import struct
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from worlds.classic import intcode, speech

OP = {name: op for op, (name, *_) in intcode.OPS.items()}
EQUAL, ADD, IF_NOT_GO, GET, PUT, END = 0x8033, 0x8039, 0x802f, 0x8012, 0x8013, 0x801c
SUM = 0                                                    # the script's own variable for what the man thinks
OPINIONS = {10: 5, 11: 10, 12: 20, 13: -40}                # a global variable, and what it adds when it is 1
ANSWERS = {20: 200, 21: 201, 22: 202, 23: 203, 24: 204}    # a global variable, and the line it offers when it is 1


def words(*parts):
    """Numbers are pushed, names and other operations are run."""
    return b''.join(struct.pack('>Hi', 0xc001, part[0]) if isinstance(part, tuple)
                    else struct.pack('>H', OP.get(part, part)) for part in parts)


def when_one(at, variable, body):
    """``body`` only if that global variable is 1, as code that starts at ``at``."""
    test = words((variable,), 'global_var', (1,), EQUAL, IF_NOT_GO)
    return struct.pack('>Hi', 0xc001, at + 6 + len(test) + len(body)) + test + body


def conversation(both=False, asks_again=False):
    """A man who adds up his opinion and then finds his answers, which are all independent of each other.
    ``both`` offers one more only to who has the first two, ``asks_again`` looks at the sum after the talk began."""
    raw = bytearray(2) + words((1,), 'local_var', (SUM,), PUT)
    for variable, much in OPINIONS.items():
        raw += when_one(len(raw), variable, words((SUM,), GET, (much,), ADD, (SUM,), PUT))
    raw += words((0,), (SUM,), GET, 'set_local_var')
    raw += words((1,), (0,), (4,), (-1,), (-1,), 'start_gdialog', (1,), (100,), 'gsay_reply')
    for variable, line in ANSWERS.items():
        raw += when_one(len(raw), variable, words((4,), (1,), (line,), (1,), (50,), 'giq_option'))
    if both:
        test = words((20,), 'global_var', (1,), EQUAL, (21,), 'global_var', (1,), EQUAL, 0x803e, IF_NOT_GO)
        body = words((4,), (1,), (205,), (1,), (50,), 'giq_option')
        raw += struct.pack('>Hi', 0xc001, len(raw) + 6 + len(test) + len(body)) + test + body
    if asks_again:
        test = words((SUM,), GET, (30,), 0x8038, IF_NOT_GO)
        body = words((1,), (7,), 'set_global_var')
        raw += struct.pack('>Hi', 0xc001, len(raw) + 6 + len(test) + len(body)) + test + body
    raw += words((4,), (1,), (206,), (1,), (50,), 'giq_option', END)
    leave = len(raw)
    raw += words((1,), (101,), 'gsay_reply', END)
    program = intcode.Program.__new__(intcode.Program)
    program.raw, program.name, program.globals = bytes(raw), 'man', [0]
    program.procs = [('talk_p_proc', 2, 0), ('leave', leave, 0)]
    program.index = {name: n for n, (name, *_) in enumerate(program.procs)}
    return program


def converted(program, most, crowded):
    """The converter after this conversation, with every response it made."""
    lines = {n: f'line {n}' for n in (100, 101, *range(200, 207))}
    game = dict(programs=['man'], messages=lines, beginnings=(), natures={}, maps={})
    made = {}
    with patch.multiple(speech.owned, **{name: (lambda *_, answer=answer: answer) for name, answer in game.items()}), \
            patch.object(speech.wares, 'own', lambda *_: {}), patch.object(intcode, 'program', lambda *_: program), \
            patch.multiple(speech, MOST=most, CROWDED=crowded):
        talk = speech.Speech('fallout-2', 'TEST', 0x5000000, {}, {})
        response = talk.response

        def note(topic, conditions, parts, options, now, after, *rest):
            made.setdefault(topic, []).append(SimpleNamespace(
                conditions=b''.join(conditions), said=[text for text, _ in parts], options=options, steps=now.said))
            return response(topic, conditions, parts, options, now, after, *rest)
        talk.response = note
        talk.talk('man', 'map')
    return talk, made


class Branches(unittest.TestCase):
    def fits(self, one, state):
        """Whether the game would take this response. These conditions all have to hold, none is one of several."""
        for at in range(0, len(one.conditions), 34):
            kind, value, asked, variable = struct.unpack_from('<IfII', one.conditions, at + 6)
            self.assertFalse(kind & 5)
            if asked == speech.GLOBAL:
                answers = state.get(variable, 0) == value
                self.assertIn(kind >> 5, (0, 1))
                if answers == bool(kind >> 5):
                    return False
        return True

    def greet(self, talk, made, yes):
        """What he says, thinks and offers when exactly the variables in ``yes`` are 1."""
        state = {talk.world(n): 1 for n in yes}
        greetings = [one for one in made['GREETING'] if self.fits(one, state)]
        self.assertEqual(len(greetings), 1)
        words_of = {number: (name, key[1]) for key, (number, name) in talk.dials.items()}
        shown = [words_of[option] for option in greetings[0].options]
        return greetings[0], [said for name, said in shown if any(self.fits(one, state) for one in made[name])]

    def opinion(self, talk, one, yes):
        """What he then thinks of the player, who began with 100."""
        known = {talk.world(n): 1 for n in yes} | {talk.var('L_man_1'): 100}
        (_, _, value), = [step for step in one.steps if step[1] == talk.var('L_man_0')]

        def worth(e):
            if isinstance(e, int):
                return e
            if e[0] == 'form':
                return known.get(e[1], 0)
            return intcode.DO[e[0]](worth(e[1]), worth(e[2]))
        return worth(value)

    def check(self, both):
        talk, made = converted(conversation(both), most=100, crowded=8)
        self.assertEqual([what for what in talk.lost if what.startswith('skipped')], [])
        self.assertEqual(len(made['GREETING']), 1)
        for bits in product((False, True), repeat=len(OPINIONS) + len(ANSWERS)):
            yes = [n for n, bit in zip((*OPINIONS, *ANSWERS), bits) if bit]
            one, shown = self.greet(talk, made, yes)
            expected = [f'line {line}' for n, line in ANSWERS.items() if n in yes]
            expected += ['line 205'] * (both and 20 in yes and 21 in yes) + ['line 206']
            self.assertEqual((one.said, shown), (['line 100'], expected))
            self.assertEqual(self.opinion(talk, one, yes), 100 + sum(much for n, much in OPINIONS.items() if n in yes))

    def test_independent_questions_are_not_multiplied(self):
        self.check(both=False)

    def test_an_answer_for_two_things_at_once(self):
        self.check(both=True)

    def test_a_sum_that_is_asked_about_later_is_not_forgotten(self):
        talk, _ = converted(conversation(asks_again=True), most=300, crowded=8)
        self.assertEqual([what for what in talk.lost if what.startswith('skipped')],
                         ['skipped man.talk_p_proc TooMany'])

    def test_a_small_conversation_keeps_a_response_for_each_choice_of_answers(self):
        talk, made = converted(conversation(), most=10000, crowded=1000)
        self.assertEqual(len(made['GREETING']), 2 ** len(ANSWERS))
        self.assertEqual(len(talk.dials), len(ANSWERS) + 1)


class Joining(unittest.TestCase):
    def test_both_and_not_both_make_everything(self):
        a, b = ('==', ('global_var', 1), 1), ('==', ('global_var', 2), 1)
        self.assertEqual(speech.joined([{('and', a, b): False}, {a: True, b: True}]), [[]])
        self.assertEqual(speech.joined([{a: False, b: False}, {('or', a, b): True}]), [[]])
        self.assertEqual(speech.joined([{('and', a, b): False}, {a: True, b: False}]),
                         [[(('and', a, b), False)], [(a, True), (b, False)]])

    def test_answers_keep_every_order(self):
        self.assertEqual(speech.woven(['ac', 'abc', 'cd']), list('abcd'))
        self.assertIsNone(speech.woven(['ab', 'ba']))


if __name__ == '__main__':
    unittest.main()
