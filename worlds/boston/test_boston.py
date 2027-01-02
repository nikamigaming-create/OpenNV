"""Checks the readers, the converter's sums and the translator on small things made here. No file of any game is needed.

python -m unittest worlds.boston.test_boston
"""
from dataclasses import replace
import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from PIL import Image

from worlds.boston import around, attached, bake, block, character, distant, journey, meld, meter, nv, owned, paths, people, pex, pixel, route, settled as settlements, shapes, solid, stuff
from worlds.boston.attached import Thing
from worlds.boston.certain import settled
from worlds.boston.pex import Function, Name, Object, Property
from worlds.boston.translate import Book, Context, given, translate
from worlds.cast import native, texture
from worlds.cast.piece import Piece
from worlds.plugin_records import fields

N = Name


class Journeys(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.file = Path(folder) / 'journey.json'
        self.cell = dict(name='megaton', order='coc SomeCell')

    def read(self, row):
        self.file.write_text(json.dumps(row), encoding='utf-8')
        return journey.read(self.file)

    def test_boston_is_the_default_journey(self):
        got = journey.boston(Path('baked/melded'))
        self.assertEqual(got.mods, {'Boston': Path('baked/melded')})
        self.assertEqual(got.plugins, ('FCBoston.esp',))
        self.assertEqual(got.places, (journey.Place('boston', 'cow FCBostonBlock 6 -4', (27200, -14300, 560)),))

    def test_an_order_needs_no_mods_or_coordinates(self):
        got = self.read(dict(places=[self.cell]))
        self.assertEqual((got.mods, got.plugins), ({}, ()))
        self.assertEqual(got.places, (journey.Place('megaton', 'coc SomeCell'),))

    def test_places_keep_their_order_and_negative_cells_round_down(self):
        at = [-1, -4097, 12.5]
        got = self.read(dict(mods={'Other World': '../mods/other'}, plugins=['First.esm', 'Other.esp'],
                             places=[dict(name='outside', world='OtherWorld', at=at), self.cell]))
        self.assertEqual(got.mods, {'Other World': self.file.parent.parent / 'mods/other'})
        self.assertEqual(got.plugins, ('First.esm', 'Other.esp'))
        self.assertEqual(got.places, (journey.Place('outside', 'cow OtherWorld -1 -2', tuple(at)), journey.Place('megaton', 'coc SomeCell')))

    def test_refuses_a_file_it_cannot_read(self):
        with self.assertRaisesRegex(ValueError, 'Cannot read journey'):
            journey.read(self.file)
        for raw, why in ((b'{', 'Cannot read journey'), (b'\xff', 'Cannot read journey'), (b'{"places": [], "places": []}', 'duplicate key')):
            with self.subTest(raw=raw):
                self.file.write_bytes(raw)
                with self.assertRaisesRegex(ValueError, why):
                    journey.read(self.file)

    def test_refuses_a_bad_journey(self):
        valid = dict(places=[self.cell])
        for row, why in (
            ([], 'journey must be an object'),
            ({**valid, 'extra': 0}, 'unknown keys: extra'),
            ({**valid, 'mods': []}, 'mods must map'),
            ({**valid, 'mods': {'': 'folder'}}, 'mods entry'),
            ({**valid, 'mods': {'Mod': 5}}, 'mods entry'),
            ({**valid, 'mods': {'Mod': ''}}, 'mods entry'),
            ({**valid, 'plugins': 'Other.esp'}, 'plugins must be a list'),
            ({**valid, 'plugins': [None]}, 'plugin file names'),
            ({**valid, 'plugins': ['../Other.esp']}, 'plugin file names'),
            ({}, 'places must be a non-empty list'),
            (dict(places={}), 'places must be a non-empty list'),
            (dict(places=[]), 'places must be a non-empty list'),
            (dict(places=[self.cell, self.cell]), 'duplicate place name'),
            (dict(places=[self.cell, {**self.cell, 'name': 'MEGATON'}]), 'duplicate place name'),
        ):
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, why):
                self.read(row)

    def test_refuses_a_bad_place(self):
        outside = dict(name='outside', world='OtherWorld', at=[0, 0, 0])
        for place, why in (
            ('megaton', 'place 1 must be an object'),
            ({**self.cell, 'extra': 0}, 'unknown keys: extra'),
            (dict(order='coc SomeCell'), 'name usable in a file name'),
            (dict(name='missing'), 'needs world and at, or order'),
            (dict(name='missing', world='OtherWorld'), 'needs world and at, or order'),
            (dict(name='missing', at=[0, 0, 0]), 'needs world and at, or order'),
            ({**outside, 'order': self.cell['order']}, 'cannot have order together'),
            ({**self.cell, 'world': None}, 'cannot have order together'),
            ({**self.cell, 'at': None}, 'cannot have order together'),
        ):
            with self.subTest(place=place), self.assertRaisesRegex(ValueError, why):
                self.read(dict(places=[place]))
        for place, key, why, values in (
            (self.cell, 'name', 'name usable in a file name', (None, '', '../cell', 'dir\\cell', 'a:b', 'cell.', 'cell ', 'NUL')),
            (self.cell, 'order', 'order must be one', (None, '', ' ', 'coc One\ncoc Two', 'coc \u2600')),
            (outside, 'world', 'world must be one', (None, '', 'Two Words', ' World', '\u2600')),
            (outside, 'at', 'at must be three finite numbers', (None, [0, 0], [0, 0, 0, 0], [0, 0, '0'], [0, 0, True], [0, 0, float('nan')], [0, 0, float('inf')])),
        ):
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaisesRegex(ValueError, why):
                    self.read(dict(places=[{**place, key: value}]))


class Compiled:
    """Writes a small compiled script, with the numbers of its words as the real ones have them."""

    def __init__(self):
        self.words = []

    def word(self, text):
        if text not in self.words:
            self.words.append(text)
        return struct.pack('<H', self.words.index(text))

    def value(self, v):
        if v is None:
            return b'\0'
        if isinstance(v, Name):
            return b'\1' + self.word(v.word)
        if isinstance(v, str):
            return b'\2' + self.word(v)
        if isinstance(v, bool):
            return struct.pack('<BB', 5, v)
        return struct.pack('<Bi', 3, v) if isinstance(v, int) else struct.pack('<Bf', 4, v)

    def many(self, rows):
        return struct.pack('<H', len(rows)) + b''.join(rows)

    def step(self, name, values):
        number = next(i for i, s in enumerate(pex.STEPS) if s[0] == name)
        *plain, more = values if pex.STEPS[number][1].endswith('*') else (*values, None)
        out = bytes((number,)) + b''.join(map(self.value, plain))
        return out if more is None else out + self.value(len(more)) + b''.join(map(self.value, more))

    def function(self, f):
        pairs = lambda rows: self.many([self.word(a) + self.word(b) for a, b in rows])
        return self.word(f.gives) + self.word('') + struct.pack('<IB', 0, f.flags) + pairs(f.takes) + pairs(f.locals) + self.many([self.step(*s) for s in f.steps])

    def file(self, o):
        inside = self.word(o.parent) + self.word('') + struct.pack('<BI', o.const, 0) + self.word(o.begins) + self.many([])
        inside += self.many([self.word(n) + self.word(k) + bytes(4) + self.value(v) + b'\0' for n, (k, v) in o.variables.items()])
        inside += self.many([self.word(p.name) + self.word(p.type) + self.word('') + struct.pack('<IB', 0, p.flags) + self.word(p.behind) for p in o.properties.values()])
        inside += self.many([self.word(s) + self.many([self.word(f.name) + self.function(f) for f in some.values()]) for s, some in o.states.items()])
        whole = self.many([self.word(o.name) + struct.pack('<I', len(inside) + 4) + inside])
        text = lambda t: struct.pack('<H', len(t)) + t.encode()
        return (struct.pack('<IBBHQ', pex.MAGIC, 3, 9, 2, 0) + text('here') * 3 + self.many([text(w) for w in self.words]) + b'\0' + self.many([]) + whole)


def script(name, parent='', properties=(), variables=None, states=None, **functions):
    """An object as the reader gives it."""
    made = Object(name, parent, '', False)
    made.variables = dict(variables or {})
    for prop, kind in properties:
        made.properties[prop] = Property(prop, kind, 7, f'::{prop}_var')
        made.variables[f'::{prop}_var'] = kind, None
    made.states = {'': functions, **(states or {})}
    return made


def function(name, *steps, takes=(), local=()):
    return Function(name, 'None', 0, list(takes), [('::nonevar', 'None'), *local], list(steps))


def translated(main, *others, values=None):
    known = {o.name.lower(): o for o in (main, script('Quest'), script('ObjectReference'), script('Actor', 'ObjectReference'), *others)}
    return translate(Context(Book(known.get), main.name, values))


class Reading(unittest.TestCase):
    def test_compiled_script(self):
        steps = ('callstatic', [N('game'), N('GetPlayer'), N('::temp0'), []]), ('call', [N('AddItem'), N('::temp0'), N('::nonevar'), [N('What'), 2, True]]), ('jump', [-2])
        made = script('Gift', 'Quest', [('What', 'form')], Give=function('Give', *steps, local=[('::temp0', 'actor')]))
        made.states = {'': {'give': made.states['']['Give']}}
        read = pex.read(Compiled().file(made))
        self.assertEqual((read.name, read.parent, read.properties['What'].behind), ('Gift', 'Quest', '::What_var'))
        self.assertEqual(read.states['']['give'].steps, [tuple(s) for s in steps])

    def test_a_script_that_ends_too_late_is_refused(self):
        with self.assertRaises(ValueError):
            pex.read(Compiled().file(script('Empty')) + b'\0')

    def test_scripts_on_a_quest(self):
        text = lambda t: struct.pack('<H', len(t)) + t.encode()
        one = lambda name, rows: text(name) + b'\0' + struct.pack('<H', len(rows)) + b''.join(text(n) + struct.pack('<BB', k, 1) + v for n, k, v in rows)
        raw = struct.pack('<hhH', 6, 2, 1) + one('Keeper', [('Stage', 3, struct.pack('<i', 50)), ('Who', 1, struct.pack('<HhI', 0, 4, 0x123)),
                                                          ('All', 13, struct.pack('<Iii', 2, 7, 8))])
        raw += b'\3' + struct.pack('<H', 1) + one('QF', []) + struct.pack('<HhiB', 40, 0, 0, 1) + text('QF') + text('Fragment_40')
        raw += struct.pack('<H', 1) + struct.pack('<HhI', 0, 42, 0) + struct.pack('<hhH', 6, 2, 1) + one('OnUse', [])
        got = attached.read(raw, True)
        self.assertEqual(got.scripts[0].values, dict(stage=50, who=Thing(0x123, 4), all=[7, 8]))
        self.assertEqual((got.fragments, got.aliases[42][0].name), ({(40, 0): 'Fragment_40'}, 'OnUse'))

    def test_archives(self):
        with tempfile.TemporaryDirectory() as folder:
            path, said = Path(folder) / 'a.ba2', b'hello ' * 20
            packed, names = zlib.compress(said), b''.join(struct.pack('<H', len(n)) + n for n in (b'Strings/A.txt', b'b.nif'))
            rows, at = b'', 24 + 72
            for raw, full, small in ((packed, len(said), len(packed)), (b'plain', 5, 0)):
                rows += bytes(16) + struct.pack('<QIII', at, small, full, 0xBAADF00D)
                at += len(raw)
            path.write_bytes(struct.pack('<4sI4sIQ', b'BTDX', 1, b'GNRL', 2, at) + rows + packed + b'plain' + names)
            got = owned.Archive(path)
            self.assertEqual([got.unpack(got.names[n]) for n in ('strings\\a.txt', 'b.nif')], [said, b'plain'])
            got.raw.close()

    def test_shared_geometry_reads_across_its_pieces(self):
        with tempfile.TemporaryDirectory() as folder:
            whole = np.random.default_rng(1).integers(0, 256, owned.PIECE + 900, 'u1').tobytes()
            packed = [zlib.compress(whole[:owned.PIECE]), zlib.compress(whole[owned.PIECE:])]
            at, rows = 12 + 16, b''
            for p in packed:
                rows, at = rows + struct.pack('<II', len(p), at), at + len(p)
            path = Path(folder) / 'a.csg'
            path.write_bytes(struct.pack('<4sII', b'bcsg', 1, 2) + rows + b''.join(packed))
            got = owned.Shared(path)
            self.assertEqual(got.read(owned.PIECE - 5, 300), whole[owned.PIECE - 5:owned.PIECE + 295])
            got.raw.close()

    def test_texts_by_number(self):
        def table(rows, sized):
            body, heads = b'', b''
            for number, line in rows:
                heads += struct.pack('<II', number, len(body))
                body += (struct.pack('<I', len(line) + 1) if sized else b'') + line + b'\0'
            return struct.pack('<II', len(rows), len(body)) + heads + body

        class Fake:
            def read(self, name):
                return {'.strings': table([(7, b'Door')], False), 'dlstrings': table([(8, b'A long text')], True), 'ilstrings': table([], True)}[name[-9:] if 'lst' in name else name[-8:]]
        self.assertEqual(owned.words(Fake()), {7: 'Door', 8: 'A long text'})

    def test_plain_pictures(self):
        row = owned.Picture(2, 1, 1, 87, False, ())
        self.assertEqual(stuff.pixels(row, bytes((1, 2, 3, 4, 5, 6, 7, 8))).getpixel((0, 0)), (3, 2, 1, 4))
        row, raw = owned.loose(stuff.dds(owned.Picture(8, 4, 1, 71, False, ()), bytes(16)))
        self.assertEqual((row.width, row.height, row.format, len(raw)), (8, 4, 71, 16))
        self.assertEqual(stuff.size(owned.Picture(8, 8, 2, 71, False, ())), 32 + 8)
        self.assertEqual(stuff.path('C:\\Work\\Data\\Materials\\a.BGSM'), 'materials\\a.bgsm')


class Solid(unittest.TestCase):
    def volume(self, made):
        p, t = made
        return np.einsum('ij,ij->i', p[t[:, 0]], np.cross(p[t[:, 1]], p[t[:, 2]])).sum() / 6

    def test_hull_of_a_box_with_points_inside(self):
        corners = np.array([[x, y, z] for x in (0, 2) for y in (0, 3) for z in (0, 4)], float)
        made = solid.hull(np.concatenate([corners, np.random.default_rng(2).uniform(.1, 1.9, (40, 3))]))
        self.assertAlmostEqual(self.volume(made), 24)
        self.assertEqual(len(made[1]), 12)

    def test_hull_of_a_sheet_has_two_sides(self):
        p, t = solid.hull([[0, 0, 0], [4, 0, 0], [4, 4, 0], [0, 4, 0]])
        ways = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])[:, 2]
        self.assertEqual((ways[ways > 0].sum(), ways[ways < 0].sum()), (32, -32))
        self.assertIsNone(solid.hull([[0, 0, 0], [1, 1, 1], [2, 2, 2]]))

    def test_boxes_of_a_search_tree(self):
        """Every step takes its square of a 226th off each side of the box before it. Convex pieces are written in these boxes."""
        package = solid.Package.__new__(solid.Package)
        head, left, right = (0, 0, 0, 2 | 1), (0x02, 0, 0, 5 << 1), (0x50, 0, 0, 6 << 1)      # the right one begins two nodes after the head
        nodes = bytes((*head, *left, *right))
        section = struct.pack('<QII', 0, 3, 0) + struct.pack('<8f', 0, 0, 0, 0, 226, 226, 226, 0)
        package.raw, package.base, package.links = section + nodes, 0, {0: len(section)}
        got = package.boxes(0)
        np.testing.assert_allclose(got[5], ([0, 0, 0], [222, 226, 226]))
        np.testing.assert_allclose(got[6], ([25, 0, 0], [226, 226, 226]))

    def test_too_many_triangles_become_several_bodies(self):
        corners = np.random.default_rng(3).uniform(0, 100, (9000, 3))
        faces = np.arange(9000 // 3 * 3).reshape(-1, 3).repeat(12, 0)
        parts = bake.bodies(corners, faces)
        self.assertEqual((len(parts), sum(len(t) for _, t in parts)), (2, len(faces)))
        self.assertAlmostEqual(sum(v[t].sum() for v, t in parts), corners[faces].sum(), 3)

    def test_a_turn_is_a_turn(self):
        np.testing.assert_allclose(np.array([1, 0, 0]) @ solid.turn((0, 0, 2 ** -.5, 2 ** -.5)), (0, 1, 0), atol=1e-12)


class Certain(unittest.TestCase):
    def test_a_dead_way_is_left_out(self):
        steps = [('length', [N('n'), N('list')]), ('gt', [N('some'), N('n'), 0]), ('jumpunless', [N('some'), 3]), ('call', [N('Bad'), N('self'), N('::nonevar'), []]),
                 ('jump', [2]), ('call', [N('Good'), N('self'), N('::nonevar'), [N('some')]]), ('return', [None])]
        f = function('F', *steps, takes=[('list', 'form[]')], local=[('n', 'Int'), ('some', 'Bool')])
        self.assertEqual([s[0] for s in settled(f, {'list': []}, lambda _: None).steps], ['length', 'gt', 'call', 'return'])
        self.assertEqual(settled(f, {'list': []}, lambda _: None).steps[2], ('call', [N('Good'), N('self'), N('::nonevar'), [False]]))
        self.assertEqual(settled(f, {}, lambda _: None).steps, [tuple(s) for s in steps])

    def test_what_a_loop_changes_is_not_certain(self):
        steps = [('assign', [N('i'), 0]), ('lt', [N('go'), N('i'), 3]), ('jumpunless', [N('go'), 3]), ('iadd', [N('i'), N('i'), 1]), ('jump', [-3])]
        f = function('F', *steps, local=[('i', 'Int'), ('go', 'Bool')])
        self.assertEqual(settled(f, {}, lambda _: None).steps, [tuple(s) for s in steps])


class Translating(unittest.TestCase):
    def test_what_the_compiler_of_new_vegas_refused(self):
        kept = script('Keeper', 'Quest', [('Friend', 'Actor')], Use=function(
            'Use', ('call', [N('Kill'), N('::Friend_var'), N('::nonevar'), [None]]), ('assign', [N('::Friend_var'), None]), local=[('::temp0', 'actor')]))
        text = '\n'.join(translated(kept).files.values())
        self.assertRegex(text, r'let (r\w+) := \(AuxVarGetRef [^\n]*\n\s*\1\.KillActor\n')       # an order goes to a name, and a killer of nobody is left out
        self.assertIn('AuxVarErase "fcb_keeper_friend_var"', text)                               # nobody cannot be kept as a thing
        empty = script('Empty', 'Quest', Use=function('Use', ('assign', [N('rows'), None]), ('cast', [N('some'), N('rows')]), local=[('rows', 'int[]'), ('some', 'bool')]))
        text = '\n'.join(translated(empty).files.values())
        self.assertRegex(text, r'let (a\w+) := Ar_Construct "array"\n\s*let i\w+ := \(Ar_Size \1\) > 0')
        anything = script('Anything', 'Quest', Use=function('Use', ('cast', [N('number'), N('any')]), takes=[('any', 'var')], local=[('number', 'int')]))
        self.assertEqual([why.kind for why in translated(anything).refused.values()], ['steps on lists and types'])

    STAGE = 'call', [N('SetStage'), N('::Hunt_var'), N('::nonevar'), [20]]

    def test_a_door_that_sets_a_stage(self):
        use = function('OnActivate', ('callstatic', [N('game'), N('GetPlayer'), N('::temp0'), []]), ('eq', [N('::temp1'), N('who'), N('::temp0')]),
                       ('jumpunless', [N('::temp1'), 2]), self.STAGE, takes=[('who', 'objectreference')], local=[('::temp0', 'actor'), ('::temp1', 'Bool')])
        made = translated(script('Door', 'ObjectReference', [('Hunt', 'quest')], onactivate=use))
        self.assertFalse(made.refused)
        text = next(t for n, t in made.files.items() if n != made.events['onactivate'])
        for line in ('if eval (iTemp12)', 'SetStage rForm0 20', 'endif', 'begin function {rWho0}'):
            self.assertIn(line, text)

    def test_what_new_vegas_cannot_do_is_refused_with_a_reason(self):
        slow = function('Slow', ('callstatic', [N('utility'), N('Wait'), N('::nonevar'), [1.5]]))
        after = function('After', ('call', [N('Slow'), N('self'), N('::nonevar'), []]))
        made = translated(script('Two', 'Quest', slow=slow, after=after))
        self.assertEqual(sorted(why.kind for why in made.refused.values()), ['needs a refused function', 'waits'])
        self.assertFalse(made.files)

    def test_a_shared_function_is_made_for_what_is_certain(self):
        """The place check cannot be translated, but with no list of places it never runs."""
        check = function('Check', ('length', [N('n'), N('places')]), ('gt', [N('b'), N('n'), 0]), ('jumpunless', [N('b'), 2]),
                         ('call', [N('IsChild'), N('::nonevar'), N('::nonevar'), []]), ('call', [N('SetStage'), N('q'), N('::nonevar'), [N('s')]]),
                         takes=[('q', 'quest'), ('s', 'Int'), ('places', 'location[]')], local=[('n', 'Int'), ('b', 'Bool')])
        call = function('OnActivate', ('callstatic', [N('Shared'), N('Check'), N('::nonevar'), [N('::Hunt_var'), -1, None]]))
        made = translated(script('Case', 'ObjectReference', [('Hunt', 'quest')], onactivate=call), script('Shared', check=check), values=dict(hunt=Thing(5)))
        self.assertFalse(made.refused)
        self.assertIn('(0 - 1)', ''.join(made.files.values()))      # a bare -1 would be taken away from what stands before it

    def test_a_loop(self):
        count = function('Count', ('assign', [N('i'), 0]), ('lt', [N('go'), N('i'), 3]), ('jumpunless', [N('go'), 4]), self.STAGE, ('iadd', [N('i'), N('i'), 1]), ('jump', [-4]),
                         local=[('i', 'Int'), ('go', 'Bool')])
        text = next(iter(translated(script('Loop', 'Quest', [('Hunt', 'quest')], count=count)).files.values()))
        self.assertEqual([w for line in text.split('\n') if (w := line.strip().split(' ')[0]) in ('while', 'if', 'break', 'endif', 'loop')], ['while', 'if', 'break', 'endif', 'loop'])

    def test_states_share_one_door(self):
        go = function('OnActivate', ('call', [N('GotoState'), N('self'), N('::nonevar'), ['Done']]))
        made = translated(script('Once', 'ObjectReference', states={'Done': {'onactivate': function('OnActivate')}}, onactivate=go))
        self.assertFalse(made.refused)
        self.assertIn('AuxVarGetFlt "fcb_once_state"', made.files[made.events['onactivate']])

    def test_a_script_speaks_to_another_and_both_find_the_same_value(self):
        raise_it = function('Raise', ('iadd', [N('::Alarm_var'), N('::Alarm_var'), N('much')]), takes=[('much', 'Int')])
        boss = script('Boss', 'Quest', [('Alarm', 'Int')], **{'raise': raise_it})
        use = function('OnActivate', ('call', [N('Raise'), N('::Chief_var'), N('::nonevar'), [-2]]), ('get', [N('Alarm'), N('::Chief_var'), N('now')]), local=[('now', 'Int')])
        made = translated(script('Bell', 'ObjectReference', [('Chief', 'Boss')], onactivate=use), boss, values=dict(chief=Thing(5)))
        self.assertFalse(made.refused)
        whole = ''.join(made.files.values())
        self.assertIn('Call rCode0 rForm0 (0 - 2)', whole)
        self.assertIn('AuxVarSetFlt "fcb_boss_alarm_var"', whole)
        self.assertIn('let iNow0 := (AuxVarGetFlt "fcb_boss_alarm_var" 0 rForm0)', whole)

    def test_a_thing_without_the_script_is_nothing(self):
        use = function('OnActivate', ('cast', [N('chief'), N('who')]), takes=[('who', 'objectreference')], local=[('chief', 'Boss')])
        made = translated(script('Bell', 'ObjectReference', onactivate=use), script('Boss', 'ObjectReference'))
        self.assertIn('if eval ((AuxVarGetFlt "fcb_is_boss" 0 rChief1) == 0)', ''.join(made.files.values()))

    def test_a_clock_that_was_stopped_does_not_ring(self):
        begin = function('OnInit', ('call', [N('StartTimer'), N('self'), N('::nonevar'), [3., 7]]), ('call', [N('CancelTimer'), N('self'), N('::nonevar'), [7]]))
        made = translated(script('Clock', 'Quest', oninit=begin, ontimer=function('OnTimer', takes=[('which', 'Int')])))
        ring = next(text for name, text in made.files.items() if '_ring_' in name)
        self.assertIn('if eval ((AuxVarGetFlt "fcb_clock_seconds_7" 0 rMe) != iTurn)', ring)
        self.assertEqual(''.join(made.files.values()).count('AuxVarSetFlt "fcb_clock_seconds_7"'), 2)

    def test_what_the_editor_set_is_laid_on_the_thing(self):
        bell = script('Bell', 'ObjectReference', [('Chief', 'quest'), ('Loud', 'Int'), ('Lost', 'quest')])
        text = given(Context(Book({'bell': bell}.get), 'Bell', dict(chief=Thing(5), loud=3, lost=Thing(9)), me=Thing(6), place=lambda form: None if form == 9 else ('X.esp', form)))
        self.assertIn('AuxVarSetFlt "fcb_bell_loud_var" (3) 0 rForm0', text)
        self.assertIn('AuxVarSetRef "fcb_bell_chief_var" (rForm2) 0 rForm0', text)
        self.assertNotIn('Lost', text)


class Settling(unittest.TestCase):
    def test_finds_the_stages_that_touch_settlements(self):
        made = script('Steps', properties=[('Parent', 'workshopparentscript')],
                      one=function('One', ('call', (Name('Go'), Name('::Parent_var'), Name('::n'), []))), two=function('Two', ('return', (1,))))
        self.assertEqual(settlements.stages(made, {(10, 0): 'One', (20, 0): 'Two', (30, 0): 'Gone'}), (2, [10]))

    def test_the_map_keeps_its_places(self):
        """A place has to lie on the same spot of the picture before and after the border of New Vegas."""
        edges = -33, 25, 28, -36
        whole = np.tile(np.linspace(0, 255, 248).astype('u1'), (248, 1))
        where, drawn = bake.fitted(bake.Image.fromarray(whole), edges)
        west, north, east, south = where
        self.assertEqual(east - west, north - south)
        for cell in (-20, 0, 7.6, 15):
            at = bake.MAP_BORDER + (1 - 2 * bake.MAP_BORDER) * (cell - west) / (east - west + 1)
            before = (cell + 33) / 62 * 255
            self.assertAlmostEqual(float(np.asarray(drawn)[124, int(at * 248)]), before, delta=3)


def wall(width, height, finish_repeats=1.):
    """A surface of two triangles that stands along x. Its picture repeats as often as asked."""
    v = np.float32([[0, 0, 0], [width, 0, 0], [width, 0, height], [0, 0, height]])
    uv = np.float32([[0, 0], [finish_repeats, 0], [finish_repeats, 1], [0, 1]])
    return v, np.float32([[0, -1, 0]] * 4), uv, np.ones((4, 4), 'f4'), np.int32([[0, 1, 2], [0, 2, 3]])


class Melding(unittest.TestCase):
    def meeting_walls(self, gap=0.):
        left, right = wall(10, 10), wall(10, 10)
        right[0][:, 0] += 10 + gap
        right[2][:, 0] += 1
        return left, right

    def test_welded_walls_share_the_join_without_changing_area_or_bounds(self):
        left, right = self.meeting_walls(-.04)
        right[1][:] *= 2
        right[2][:, 0] += .00002
        right[3][:, 0] -= 1 / 255
        row = nv.joined([right, left])
        v, n, _, _, t = nv.welded(row)
        self.assertEqual((len(v), len(t)), (6, 4))
        np.testing.assert_allclose(np.linalg.norm(n, axis=1), 1.)
        self.assertTrue((np.linalg.norm(v[t] - row[0][row[4]], axis=2) <= .05).all())
        for bound in (np.min, np.max):
            np.testing.assert_allclose(bound(v, axis=0), bound(row[0], axis=0), atol=.05)
        self.assertAlmostEqual(float(meld.area(v, t).sum()), float(meld.area(row[0], row[4]).sum()), delta=.05 * 10)

    def test_welding_leaves_edges_borders_and_picture_seams(self):
        for stream, change in ((1, (0, 1, 1)), (2, (.01, 0)), (3, (0, 0, 0, -.02))):
            with self.subTest(stream=stream):
                left, right = self.meeting_walls()
                right[stream][:] += change
                self.assertEqual(len(nv.welded(nv.joined([left, right]))[0]), 8)

    def test_welding_leaves_mirrored_tangents_apart(self):
        left, right = self.meeting_walls()
        right[2][:, 0] = 2 - right[2][:, 0]
        self.assertEqual(len(nv.welded(nv.joined([left, right]))[0]), 8)

    def test_welding_does_not_chain_along_a_curve(self):
        phi = np.arange(100) * .02
        points = np.float32([*zip(np.sin(phi), np.cos(phi), np.zeros_like(phi)), (0, 0, 5), (0, 0, 10)])
        faces = np.c_[np.arange(len(phi)), np.full((len(phi), 2), [100, 101])]
        row = points, np.float32([[1, 0, 0]] * len(points)), np.zeros((len(points), 2)), np.ones((len(points), 4)), faces
        v, _, _, _, t = nv.welded(row)
        self.assertGreater(len(v), 25)
        self.assertLess(len(v), len(points))
        self.assertEqual(len(t), len(faces))
        self.assertTrue((np.linalg.norm(v[t] - points[faces], axis=2) <= .05).all())

    def test_welding_checks_distance_in_three_dimensions(self):
        left, right = self.meeting_walls()
        right[0][:] += (.04, .04, .04)
        self.assertEqual(len(nv.welded(nv.joined([left, right]))[0]), 8)

    def test_degenerate_triangles_leave_no_corners_behind(self):
        row = wall(10, 10)
        v = np.r_[row[0], [[.01, 0, 0], [5, 0, 0]]]
        faces = np.r_[row[4], [[0, 4, 3], [0, 1, 5], [1, 2, 2]]]
        n, uv, c = (np.r_[a, a[[0, 0]]] for a in row[1:4])
        uv[4, 0] = .00001
        self.assertEqual(len(nv.welded((v, n, uv, c, faces))[4]), 2)
        # A small triangle with the same picture place at each corner can collapse too.
        row = wall(.02, 10, 0.)
        row[2][:] = 0
        self.assertEqual(tuple(len(a) for a in nv.welded(row)), (0, 0, 0, 0, 0))

    def test_a_sheet_keeps_a_separate_white_mesh_only_when_it_pays(self):
        white, tint = nv.Finish('white.dds', 'white_n.dds'), nv.Finish('tint.dds', 'tint_n.dds')
        places = {meld.entry_of(k): ('whole_plain_0', i, 0) for i, k in enumerate((white, tint))}
        colour = wall(10, 10)
        colour[3][0, :3] = .5
        for amount, expected in ((1, 1), (100, 2)):
            with self.subTest(amount=amount):
                walls = [wall(10, 10) for _ in range(amount)]
                for i, r in enumerate(walls):
                    r[0][:, 0] += i * 20
                meshes = meld.laid({white: nv.joined(walls), tint: colour}, (), places)
                self.assertEqual(len(meshes), expected)
                self.assertEqual(sum(len(m.t) for m in meshes), 2 * (amount + 1))
                self.assertIsNotNone(meshes[-1].c)
                if expected == 2:
                    self.assertIsNone(meshes[0].c)
                    self.assertEqual(len(meshes[1].t), 2)

    def test_a_sheet_does_not_weld_across_finishes(self):
        first = nv.Finish('wall.dds', 'wall_n.dds')
        second = first._replace(shiny=False)
        places = {meld.entry_of(first): ('whole_plain_0', 0, 0)}
        m, = meld.laid({first: wall(10, 10), second: wall(10, 10)}, (), places)
        self.assertEqual((len(m.v), len(m.t)), (8, 4))

    def test_a_repeating_picture_is_cut_at_its_edges(self):
        row = wall(300, 100, 3.5)
        cut = meld.cut(row, 256)
        self.assertAlmostEqual(float(meld.area(cut[0], cut[4]).sum()), 30000, delta=5)
        self.assertGreaterEqual(float(cut[2].min()), -.001)
        self.assertLessEqual(float(cut[2].max()), 1 + meld.EDGE / (256 - 2 * meld.EDGE))
        across = np.cross(cut[0][cut[4][:, 1]] - cut[0][cut[4][:, 0]], cut[0][cut[4][:, 2]] - cut[0][cut[4][:, 0]])
        self.assertTrue((across[:, 1] < 0).all(), 'every piece still faces the same way')

    def test_large_surfaces_keep_their_picture_and_small_ones_share_a_sheet(self):
        looks = [nv.Finish(f'{i}.dds', f'{i}_n.dds') for i in range(280)]
        sizes = {((0, 0), (0, 0)): {k: (10000. if i == 0 else 10., 1., 2, 8, 0.) for i, k in enumerate(looks)}}
        own, places = meld.sorted_out(sizes)
        self.assertEqual(own[(0, 0), (0, 0)], {looks[0]})
        self.assertEqual({p[0] for p in places.values()}, {'whole_plain_0', 'whole_plain_1'})
        self.assertEqual(len(set(places.values())), 279)
        meshes = meld.laid({k: wall(10, 10) for k in looks}, own[(0, 0), (0, 0)], places)
        self.assertEqual(len(meshes), 3)
        self.assertEqual(sum(len(m.t) for m in meshes), 560)

    def test_the_city_shares_its_pictures_too(self):
        near, far, endless, plain = (nv.Finish(f'{n}.dds', f'{n}_n.dds') for n in ('near', 'far', 'endless', 'textures\\boston\\white'))
        own, places = around.spots({(1, 0, 0): {near: wall(10, 10), plain: wall(10, 10)}, (4, 5, 5): {near: wall(10, 10), far: wall(10, 10), endless: wall(10, 10, 9000)}})
        self.assertEqual((own[1, 0, 0], own[4, 5, 5]), ({plain}, {endless}))
        self.assertEqual([places[meld.entry_of(k)][0] for k in (near, far)], ['city-whole_plain_0', 'city-whole_small_0'])
        self.assertEqual(len(meld.laid({near: wall(10, 10), far: wall(10, 10), endless: wall(10, 10)}, own[4, 5, 5], places)), 3)

    def test_a_small_surface_that_repeats_endlessly_is_not_cut(self):
        endless, plain = nv.Finish('a.dds', 'a_n.dds'), nv.Finish('b.dds', 'b_n.dds')
        self.assertGreater(meld.pieces(wall(10, 10, 9000)), meld.CUTS[1])
        sizes = {((0, 0), (0, 0)): {endless: (1., 1., 2, meld.pieces(wall(10, 10, 9000)), 0.), plain: (999., 1., 2, meld.pieces(wall(10, 10)), 0.)}}
        self.assertIn(endless, meld.sorted_out(sizes)[0][(0, 0), (0, 0)])

    def test_a_wide_picture_that_one_can_touch_gets_a_finer_place(self):
        self.assertAlmostEqual(meld.spread_out(wall(300, 300, 1.5), np.array([True, True])), 300 / 1.5 ** .5, delta=1)
        look = nv.Finish('a.dds', 'a_n.dds')
        for wide, name in ((200., 'whole_fine_0'), (0., 'whole_plain_0')):
            sizes = {((0, 0), (0, 0)): {look: (1., 1., 2, 8, wide), nv.Finish('b.dds', 'b_n.dds'): (999., 1., 2, 8, 0.)}}
            self.assertEqual(next(iter(meld.sorted_out(sizes)[1].values()))[0], name)

    def test_a_grille_stays_as_open_as_it_was(self):
        fine = np.zeros((64, 64), 'u1')
        fine[:, ::4] = 255
        small = fine.reshape(16, 4, 16, 4).mean((1, 3)) + np.arange(16)
        self.assertAlmostEqual(float((meld.as_open(fine, small, 128) >= 128).mean()), .25, delta=.05)

    def test_a_picture_place_that_is_no_number(self):
        row = wall(10, 10)
        row[2][1] = np.nan
        self.assertLess(meld.pieces(meld.sound(row)), 20)

    def test_what_stays_a_thing_of_its_own(self):
        self.assertTrue(meld.alone('DOOR', (0, 0, 0)))
        self.assertFalse(meld.alone('STAT', (0, 0, 0)))
        self.assertTrue(meld.alone('STAT', (*meld.KEPT[0], 0, 0, 0)))

    def test_the_nearest_place_to_look_from(self):
        far = meld.nearest(np.array([[0., 0, 0], [1000, 0, 0]]), np.array([[0., 0, 100], [5000, 0, 0]]))
        self.assertLess(abs(far[0] - 100), 60)
        self.assertLess(abs(far[1] - 1005), 60)

    def test_what_stands_behind_a_wall_is_not_seen(self):
        plate = lambda y, z: np.array([[[-900, y, z - 900], [900, y, z - 900], [900, y, z + 900]], [[-900, y, z - 900], [900, y, z + 900], [-900, y, z + 900]]], float)
        small = lambda y: plate(y, 0) * (.05, 1, .05)
        corners = np.concatenate([plate(500, 0), small(900), small(300)])
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            got = meld.seen(corners, np.ones(len(corners), bool), np.empty((0, 3, 3)), np.array([[0., 0, 0], [40, 0, 0]]), Path(folder))
        self.assertEqual(got.tolist(), [True, True, False, False, True, True])


class Measuring(unittest.TestCase):
    def test_a_pixel_names_the_file_that_made_it(self):
        flat = np.float32([(0, 0, 0), (9, 0, 0), (9, 9, 0), (0, 9, 0)])
        mesh = nv.Mesh(nv.Finish('a.dds', 'a_n.dds'), flat, np.float32([(0, 0, 1)] * 4), np.zeros((4, 2), 'f4'), None, np.array([(0, 1, 2), (0, 2, 3)]))
        raw, _ = nv.model('wall', [mesh])
        self.assertEqual(list(pixel.shapes(raw)), [(2, 4)])
        names = pixel.Names([('near.nif', raw)])
        touch = np.zeros(1, pixel.TOUCH)
        touch['triangles'], touch['corners'], touch['what'], touch['format'] = 2, 4, 2, 21
        touch['after'][0, :4] = 0, 51, 255, 255
        row, = pixel.told(touch, names)
        self.assertEqual((row['files'], row['after']), (['near.nif'], [1, .2, 0, 1]))

    def test_an_outline_lies_where_the_camera_sees_it(self):
        lens = np.array([(1.5, 0, 0), (0, 0, 2.5), (0, 0, 0), (0, 1, 0)])         # looks north
        shape = np.zeros(1, pixel.OUTLINE)[0]
        shape['corners'], shape['at'][:2] = 2, [(0, 0, 0), (64, 0, 0)]
        shape['matrix'] = np.c_[lens, lens @ (100, 200, -30) + (0, 0, -5, 0)]
        np.testing.assert_allclose(pixel.outline(shape), [(100, 200, -30), (164, 200, -30)], atol=1e-3)
        shape['matrix'] = 0
        self.assertIsNone(pixel.outline(shape))

    def test_a_question_about_a_pixel_fails_when_a_draw_was_lost(self):
        board = bytearray(pixel.SIZE)
        question = pixel.Question(board, 0)
        with self.assertRaises(RuntimeError):
            question.ask([(1, 2)], seconds=0)
        struct.pack_into('<5I', board, 0, 1, 2, 0, pixel.TOUCHES + 1, 0)     # the answer to the next question, with more touches than room
        with self.assertRaisesRegex(RuntimeError, 'Incomplete'):
            question.ask([(1, 2)])

    def test_summary(self):
        rows = np.zeros(100, meter.FRAME)
        rows['ms'], rows['work'], rows['draws'] = 10, 4, 500
        rows['ms'][7], rows['draws'][7] = 60, 900
        got = meter.summary(rows)
        self.assertEqual([got[k] for k in ('median', 'work', 'p99', 'worst', 'over25', 'over50', 'draws', 'most_draws')], [10, 4, 10, 60, 1, 1, 500, 900])
        self.assertEqual(meter.stutters(rows), [[.1, 60]])



def walkable(points, triangles, links=()):
    """A mesh of walking paths as Fallout 4 writes it. ``triangles``: (corners, sides, marks)."""
    raw = struct.pack('<IIIhhI', 15, 0, 0x3c, 0, 0, len(points)) + np.float32(points).tobytes() + struct.pack('<I', len(triangles))
    raw += b''.join(struct.pack('<3H3hfBHH', *corners, *sides, 0., 0, marks, 0) for corners, sides, marks in triangles)
    return raw + struct.pack('<I', len(links)) + b''.join(struct.pack('<IIHB', *link) for link in links)


class Walking(unittest.TestCase):
    def setUp(self):
        square = [(0, 0, 0), (100, 0, 0), (100, 100, 0), (0, 100, 0)]
        first = walkable(square, [((0, 1, 2), (-1, 0, 1), 0x802), ((2, 3, 0), (1, -1, 0), 0x801)], [(0, 9, 0, 2), (1, 9, 0, 0)])
        second = walkable([(x + 100, y, 20) for x, y, _ in square], [((0, 1, 2), (-1, -1, -1), 0x840)])
        self.meshes = {8: paths.read(first, (0, 0), 8), 9: paths.read(second, (1, 0), 9)}

    def test_a_ledge_to_jump_over_is_an_edge_and_a_way_on_is_a_link(self):
        self.assertEqual(paths.neighbours(self.meshes[8], 0, self.meshes), [None, (9, 0), (8, 1)])
        self.assertEqual(paths.neighbours(self.meshes[8], 1, self.meshes), [None, None, (8, 0)])

    def test_a_way_to_a_mesh_that_is_not_there_ends(self):
        self.assertIsNone(paths.neighbours(self.meshes[8], 0, {8: self.meshes[8]})[1])

    def test_new_vegas_gets_every_corner_triangle_and_link(self):
        made, listing = paths.records(self.meshes, 5, {(0, 0): 6, (1, 0): 7}, {8: 108, 9: 109})
        said = dict(fields(made[0, 0][24:]))
        self.assertEqual(struct.unpack('<6I', said[b'DATA'])[:4], (6, 4, 2, 1))
        self.assertEqual(struct.unpack_from('<6hI', said[b'NVTR']), (0, 1, 2, -1, 0, 1, 0x802))
        self.assertEqual(struct.unpack('<IIH', said[b'NVEX']), (0, 109, 0))
        self.assertEqual(listing[:4], b'NAVI')

    def test_people_stand_on_the_path_and_not_beside_it(self):
        ground = people.Ground(self.meshes)
        self.assertAlmostEqual(ground.at(50, 20), 0)
        self.assertAlmostEqual(ground.at(180, 20), 20)
        self.assertIsNone(ground.at(500, 20))


def lod_blocks(raw):
    """Read the block directory independently of the writer."""
    at = raw.index(b'\n') + 1

    def take(fmt):
        nonlocal at
        values = struct.unpack_from('<' + fmt, raw, at)
        at += struct.calcsize('<' + fmt)
        return values

    _, _, _, count, _ = take('IBIII')
    for _ in range(3):
        take(f'{take("B")[0]}s')
    names = [take(f'{take("I")[0]}s')[0].decode() for _ in range(take('H')[0])]
    types, sizes = take(f'{count}H'), take(f'{count}I')
    strings, _ = take('2I')
    for _ in range(strings):
        take(f'{take("I")[0]}s')
    assert take('I') == (0,)
    blocks = [(names[i], take(f'{size}s')[0]) for i, size in zip(types, sizes)]
    assert take('Ii') == (1, 0) and at == len(raw)
    return blocks


def read_lod(raw):
    """Return world triangles by shape and cell. Segment offsets count indices, lengths count triangles."""
    blocks = lod_blocks(raw)
    root = blocks[0][1]
    count, = struct.unpack_from('<I', root, 76)
    box = blocks[struct.unpack_from('<i', root, -4)[0]][1]
    center, extent = np.frombuffer(blocks[struct.unpack('<i', box)[0]][1], '<f4').reshape(2, 3)
    for child in struct.unpack_from(f'<{count}i', root, 80):
        kind, shape = blocks[child]
        assert kind == 'BSSegmentedTriShape'
        origin = struct.unpack_from('<3f', shape, 16)
        props, = struct.unpack_from('<I', shape, 68)
        data = blocks[struct.unpack_from('<i', shape, 76 + props * 4)[0]][1]
        size, = struct.unpack_from('<H', data, 4)
        v = np.frombuffer(data, '<f4', 3 * size, 9).reshape(-1, 3) + origin
        assert (abs(v - center) <= extent).all()
        triangles, indices, present = struct.unpack_from('<HIB', data, 35 + 56 * size)
        assert present and indices == 3 * triangles and len(data) == 44 + 56 * size + 2 * indices
        t = np.frombuffer(data, '<u2', indices, 42 + 56 * size)
        assert struct.unpack_from('<I', shape, -148) == (16,)
        cells, cursor = [], 0
        for flag, start, length in struct.iter_unpack('<BII', shape[-144:]):
            assert flag == 0 and start == cursor
            cursor += 3 * length
            cells.append(v[t[start:cursor]].reshape(-1, 3, 3))
        assert cursor == indices
        yield cells


class Distance(unittest.TestCase):
    def test_the_memory_totals_count_blocks_that_were_written(self):
        row = wall(20, 40)
        m = nv.mesh(around.EARTH, row)
        with patch('worlds.classic.nif.mopp', return_value=((0, 0, 0), 1., b'code', [0, 0])), patch.object(nv, 'body', return_value={'bhkRigidBody': bytes(200)}):
            raw, about = nv.model('test', [m], (m.v, m.t), [m])
        blocks = lod_blocks(raw)
        body_bytes = sum(len(data) for k, data in blocks if k.startswith(('bhk', 'hkPacked')) or k == 'BSXFlags')
        shape_bytes = sum(len(data) for k, data in blocks if k in ('NiTriShapeData', 'NiTriShape', 'NiStencilProperty', 'NiMaterialProperty', 'BSShaderTextureSet', 'BSShaderPPLightingProperty'))
        self.assertEqual(about['geometry'], dict(near_shapes=dict(bytes=shape_bytes // 2, triangles=2, corners=4),
                                                 far_shapes=dict(bytes=shape_bytes // 2, triangles=2, corners=4),
                                                 solid_bodies=dict(bytes=body_bytes, triangles=2, corners=4)))

    def test_cells_in_file_order_including_empty_ones(self):
        cells = {}
        for x in range(-4, 0):
            for y in range(-8, -4):
                row = wall(100, 200)
                row[0][:] += (4096 * x, 4096 * y, 0)
                cells[x, y] = [] if (x, y) == (-3, -6) else [(around.EARTH, row)]
        cells[0, -4] = [(around.EARTH, wall(200, 100))]
        with patch.object(distant, 'sheet', return_value={}):
            files, _, told = distant.build('Town', cells, {}, True)
        prefix = 'landscape\\lod\\Town\\blocks\\Town.Level4.'
        self.assertEqual(set(files), {prefix + 'X-4.Y-8.nif', prefix + 'X0.Y-4.nif'})
        raw = files[prefix + 'X-4.Y-8.nif']
        self.assertEqual(told['lod_files'][prefix + 'X-4.Y-8.nif'], dict(triangles=30, before=30, times=1.))
        self.assertEqual((told['lod_triangles'], told['lod_shapes']), (32, 2))
        shape_bytes = sum(len(data) for file in files.values() for k, data in lod_blocks(file) if not k.startswith('BSMultiBound'))
        self.assertEqual(told['stand_ins'], dict(bytes=shape_bytes, triangles=32, corners=64))
        segments, = read_lod(raw)
        for i, faces in enumerate(segments):
            x, y = -4 + i // 4, -8 + i % 4
            self.assertEqual(len(faces), told['cell_triangles'][f'{x},{y}']['stand_in'])
            if i == 6:
                self.assertEqual(len(faces), 0)
            else:
                row = cells[x, y][0][1]
                np.testing.assert_array_equal(faces, row[0][row[4]])
        self.assertEqual(struct.unpack('<3I4hI', distant.settings(cells)), (4, 16, 64, -32, -32, 31, 31, 4))
        self.assertEqual(struct.unpack('<3I4hI', distant.settings([(-33, 0)]))[2], 128)

    def test_more_than_the_game_draws_is_refused(self):
        row = wall(20, 40)
        repeated = (*row[:4], np.tile(row[4], (32768, 1)))
        with self.assertRaises(ValueError):
            distant.one_shape({(False, 1): [repeated]}, (0, 0, 0))
        m, counts = distant.one_shape({(False, 1): [(*row[:4], repeated[4][:65535])]}, (0, 0, 0))
        self.assertEqual((len(m.t), counts[1], sum(counts)), (65535, 65535, 65535))

    def test_a_file_that_is_too_heavy_gets_coarser_until_it_fits(self):
        def crowd(number):
            """Walls that do not touch, from 100 to 1000 units wide. Only leaving some out makes them fewer."""
            walls = [wall(wide, 90) for wide in np.linspace(100, 1000, number)]
            return nv.joined([(w[0] + (0, 3 * i, 0), *w[1:]) for i, w in enumerate(walls)])
        skin = nv.Finish(bake.WHITE, bake.FLAT, shiny=False)
        for number, strained in ((1000, False), (20000, True)):
            with patch.object(distant, 'sheet', return_value={}):
                files, _, told = distant.build('Town', {(0, 0): [(skin, crowd(number))]}, {}, True)
            said, = told['lod_files'].values()
            self.assertEqual((said['before'], said['times'] > 1), (2 * number, strained))
            shape, = read_lod(*files.values())
            widths = np.ptp(shape[0][:, :, 0], axis=1)
            self.assertEqual(widths.max(), 1000)
            if strained:
                self.assertTrue(.9 * distant.LIMIT < 4 * len(shape[0]) / 2 <= distant.LIMIT)
                self.assertGreater(widths.min(), 200)
            else:
                self.assertEqual(len(shape[0]), 2 * number)

    def test_only_loose_parts_that_are_too_small_go(self):
        row = nv.joined([wall(500, 400), (wall(30, 20)[0] + (0, 900, 0), *wall(30, 20)[1:])])
        self.assertEqual([len(distant.large(row, least)[4]) for least in (0, 100, 1000)], [4, 2, 0])

    def test_what_lies_under_the_water_is_not_in_the_distance(self):
        deep, high = wall(200, 300), wall(200, 300)
        parts = {'brick': [(deep[0] - (0, 0, 400), *deep[1:]), high]}
        left, = around.afloat(parts, 10)['brick']
        np.testing.assert_array_equal(left[0][left[4]], high[0][high[4]])
        self.assertEqual(around.afloat(parts, 1000), {})

    def test_the_ground_from_afar_stays_under_the_real_one(self):
        self.assertGreater(around.SUNK, distant.FLAT)
        cell = SimpleNamespace(at=(0, 0), land=[(b'VHGT', bytes(1093))], water=8.)
        with patch.object(bake, 'game', return_value=({}, {})):
            _, _, far, _, _ = around.coarse((cell, [], [], {}, np.array((0, 0)), np.array((4096, 4096)), 1, False))
        (ground,), = far.values()
        self.assertEqual((ground.v[:, 2].min(), ground.v[:, 2].max(), len(ground.t)), (8 - around.SUNK, 8 - around.SUNK, 2))

    def test_small_surfaces_lose_their_picture_only_further_off(self):
        house, sign = nv.Finish('house.dds', bake.FLAT), nv.Finish('sign.dds', bake.FLAT)
        parts = {house: [wall(2000, 2000)], sign: [wall(100, 100)]}
        for gap, pictures in ((0, {'house.dds', 'sign.dds'}), (8192, {'house.dds', bake.WHITE})):
            with patch.object(bake, 'tone', return_value=np.full(3, .5)):
                made = bake.distant(parts, {'sign.dds': None}, 5, around.by(around.SHARES, gap), 30)
            self.assertEqual({m.skin.diffuse for m in made}, pictures)

    def test_far_cells_may_be_coarser_than_near_ones(self):
        corner, other = np.array((0, 0)), np.array((8192, 8192))
        self.assertEqual(around.near_as((1, 1), corner, other), 8192)
        self.assertEqual(around.near_as((6, 0), corner, other), 4 * 4096)

    def test_cutouts_have_their_own_table_and_can_be_left_out(self):
        fence = nv.Finish('bars.dds', bake.FLAT, alpha=90)
        cells = {(1, 0): [(fence, wall(400, 400))], (0, 0): [(around.EARTH, wall(100, 100))]}
        for enabled in (True, False):
            with patch.object(distant, 'sheet', return_value={}):
                files, _, _ = distant.build('Town', cells, {'bars.dds': ('day', 'bars', 1)}, enabled)
            raw, = files.values()
            shape, = read_lod(raw)
            self.assertEqual([len(shape[0]), len(shape[4])], [2, 2 * enabled])
            props = [v for k, v in lod_blocks(raw) if k == 'NiAlphaProperty']
            self.assertEqual([struct.unpack_from('<HB', p, 12) for p in props], [(4844, 127)] if enabled else [])
            self.assertIn(b'Data\\textures\\landscape\\lod\\Town\\blocks\\Town.Buildings_n.dds', raw)

    def test_too_many_repeats_use_one_swatch(self):
        skin = nv.Finish('brick', bake.FLAT)
        slots, bins = distant.layout({(0, 0): [(skin, wall(200, 300, 9000))]}, {}, True)
        self.assertFalse(slots)
        with patch.object(bake, 'tone', return_value=np.array([1., 0., 0.])):
            row, = distant.surfaces(slots, bins[0, 0], {'brick': ()})[False, 0]
        self.assertEqual(len(row[4]), 2)
        np.testing.assert_allclose(row[2], np.tile([8 / 4096, 4088 / 4096], (4, 1)))

    def test_different_resolutions_share_one_distant_picture(self):
        cells = {(x, 0): [(nv.Finish(str(x), bake.FLAT), wall(500, 400))] for x in (0, 4)}
        slots, bins = distant.layout(cells, {'0': ('day', 'brick', 1), '4': ('day', 'brick', 3)}, True)
        self.assertEqual(len(slots), 1)
        self.assertEqual(len(bins), 2)

    def test_walking_across_four_cells_retires_only_the_owners_segment(self):
        # Each house starts just west of a border and extends well into its neighbour.
        cells = [SimpleNamespace(at=(x, y), land=[(b'VHGT', bytes(1093))], water=None) for x in range(-3, 7) for y in (0, 1)]
        inside = [c for c in cells if 0 <= c.at[0] < 4]
        fringe = [c for c in cells if c not in inside]
        refs = [SimpleNamespace(cell=c.at, place=(4096 * (c.at[0] + 1) - 100, 4096 * c.at[1] + 100, 0, 0, 0, 0), scale=1., merged=None) for c in cells]
        block = SimpleNamespace(cells=inside, refs=[r for r in refs if 0 <= r.cell[0] < 4], grounds={}, swaps={}, look=lambda r: ('house', 0, None), merged_files=lambda c: [])
        refs = [r for r in refs if r not in block.refs]
        loaded = {c.at for c in cells if -2 <= c.at[0] <= 5}
        self.enterContext(patch.object(bake, 'game', return_value=({'house'}, {})))
        house = nv.Finish(bake.WHITE, bake.FLAT)
        solid = np.empty((0, 3)), np.empty((0, 3), int)
        self.enterContext(patch.object(meld, 'loose', return_value=({house: wall(600, 500)}, solid, {}, {})))
        self.enterContext(patch.object(bake, 'lighter', side_effect=lambda rows, error: rows))
        self.enterContext(patch.object(meld, 'library'))
        self.enterContext(patch.object(around, 'watched', side_effect=lambda corners, *args: np.ones(len(corners), bool)))
        self.enterContext(patch.object(distant, 'sheet', return_value={}))
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        hands = SimpleNamespace(map=map)
        places = np.array([r.place[:3] for r in block.refs])
        made, files, _, _, numbers = around.surroundings(block, fringe, refs, hands, places, 1, folder, loaded, True)
        self.assertEqual({at for at, *_ in made}, loaded - {c.at for c in inside})
        self.enterContext(patch.object(meld, 'seen', side_effect=lambda corners, *args: np.ones(len(corners), bool)))
        for r in block.refs:
            cell = r.cell
            some = [('house', (), None, r.place, 1.)]
            _, sizes, *_ = meld.gather((cell, [], some, np.empty((0, 3, 3)), places, 1, meld.BANDS, folder))
            _, models, _ = meld.write((cell, {q: {house} for q in sizes}, {}, {}, folder))
            made.extend((cell, *model) for model in models)
        self.assertEqual(len(made), len(loaded))
        for at, _, _, middle, _ in made:
            self.assertEqual(tuple(int(p // 4096) for p in middle[:2]), at)
        for c in cells:
            x, y = c.at
            name = f'landscape\\lod\\{bake.WORLD}\\blocks\\{bake.WORLD}.Level4.X{x // 4 * 4}.Y0.nif'
            segments, = read_lod(files[name])
            faces = segments[x % 4 * 4 + y]
            self.assertEqual(len(faces), 2048 + 2)
            self.assertEqual(numbers['cell_triangles'][f'{x},{y}']['stand_in'], len(faces))
            self.assertEqual(faces[:, :, 0].max(), (x + 1) * 4096 + 500)
            for player in range(4):
                active = abs(player - x) <= 2
                local = sum(about['triangles'] for at, _, _, _, about in made if at == c.at)
                self.assertEqual((local if active else 0) + (0 if active else len(faces) - 2048), 2)


class Around(unittest.TestCase):
    def test_what_has_faded_out_is_left_out_and_the_rest_fades(self):
        alpha = np.array([(0, 0, 0), (0, 0, 1), (.05, .05, .05)])
        scum, wall_ = nv.Finish('a.dds', 'a_n.dds', 28), nv.Finish('b.dds', 'b_n.dds')
        self.assertEqual(bake.shows(scum, alpha).tolist(), [False, True, False])
        self.assertTrue(bake.shows(wall_, alpha).all())
        flat = np.float32([(0, 0, 0), (9, 0, 0), (9, 9, 0)])
        colours = np.float32([(1, 1, 1, 0), (1, 1, 1, 1), (1, 1, 1, 1)])
        for finish, fades in ((scum, 8), (wall_, 0)):
            raw, _ = nv.model('film', [nv.Mesh(finish, flat, np.float32([(0, 0, 1)] * 3), np.zeros((3, 2), 'f4'), colours, np.array([(0, 1, 2)]))])
            at = next(at for kind, at in pixel._blocks(raw) if kind == b'BSShaderPPLightingProperty')
            self.assertEqual(struct.unpack_from('<I', raw, at + 18)[0] & 8, fades)

    def test_a_corner_moves_down_the_colour_table_and_darkens_nothing(self):
        table = np.zeros((4, 2, 3), 'f4') + np.float32([40, 60, 80, 50])[:, None, None]
        corners = np.float32([(1, 1, 1, 1), (.5, 0, 0, .3), (0, 0, 0, 1)])
        with patch.object(bake, 'ramp_of', return_value=table):
            got = bake.tinted(('day', 'scum', 'table', .625, True, 1), corners)            # the middle of the line with 80
            np.testing.assert_allclose(got, [(1, 1, 1, 1), (.5, .5, .5, .3), (.5, .5, .5, 1)], atol=1e-6)
        self.assertIs(bake.tinted(('day', 'scum', '', 0., True, 1), corners), corners)
        np.testing.assert_array_equal(shapes.opaque(corners)[:, 3], 1)

    def test_the_land_keeps_all_of_its_water(self):
        said = dict(fields(bake.land_head(450., b'', (0, 0), (4096, 4096))))
        self.assertTrue(said[b'DATA'][0] & block.OVER_ITS_BED)
        self.assertEqual(struct.unpack('<2f', said[b'DNAM']), (0, 450))

    def test_no_water_line_lies_on_a_step_of_the_ground(self):
        self.assertEqual([block.afloat(z) for z in (450., 0., -1024., -100.)], [450, 1, -1023, -100])

    def test_what_is_far_off_is_coarser(self):
        low, high = np.array((0, 0)), np.array((4096, 4096))
        self.assertEqual(around.off(low, high, low, high), 0)
        self.assertEqual(around.off(low + (7096, 0), high + (7096, 0), low, high), 3000)
        self.assertEqual([around.by(around.LESS, d) for d in (0, 3000, 9000)], [0, 1, 2])

    def test_a_house_behind_a_house_is_left_out(self):
        def wall(y, wide, high):
            a, b, c, d = (-wide, y, 0), (wide, y, 0), (wide, y, high), (-wide, y, high)
            return [[a, b, c], [a, c, d]]

        corners = np.array(wall(1000, 2000, 1000) + wall(3000, 300, 300) + wall(6000, 300, 9000), float)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            meld.library(Path(folder))
            seen = around.watched(corners, np.ones(6, bool), np.array([[0., 0, 100], [40, 0, 100]]), Path(folder))
            # Somebody stands right before the last wall. Its stand-in is for the other one only, over the top of the first.
            eyes = np.array([[0., -12000, 100], [0, 5900, 100]])
            afar = around.watched(corners, np.ones(6, bool), eyes, Path(folder), np.array([(0, 0), (0, 1)]), np.array([0, 0, 0, 0, 1, 1]))
        self.assertEqual(seen.tolist(), [True, True, False, False, True, True])
        self.assertEqual(afar.tolist(), [True, True, False, False, True, True])

    def test_a_stand_in_is_seen_only_from_where_its_cell_is_not_loaded(self):
        eyes = np.array([[100., 100, 0], [4096 * 2 + 5, 0, 0], [4096 * 3 + 5, 0, 0], [0, -4096 * 3, 0]])
        allowed, first, end = around.beyond(np.array([(0, 0), (6, 0)]), eyes)
        self.assertEqual([allowed[a:b].tolist() for a, b in zip(first, end)], [[2, 3], [0, 1, 2, 3]])


class Water(unittest.TestCase):
    def test_a_cell_has_its_own_water_or_that_of_the_sea_or_none(self):
        high = lambda flags, *own: block.level({b'DATA': bytes([flags, 0]), **{b'XCLW': struct.pack('<f', v) for v in own}}, 450.)
        self.assertEqual([high(0), high(0, 20), high(2), high(2, 3.4028234663852886e38), high(2, -100)], [None, None, 450, 450, -100])

    def test_the_sea_from_afar_covers_one_cell(self):
        v, n, _, c, t = around.sea(SimpleNamespace(at=(-1, 2), water=450.))
        self.assertEqual([v.min(0).tolist(), v.max(0).tolist()], [[-4096, 8192, 450], [0, 12288, 450]])
        up = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        self.assertEqual(up[:, 2].tolist(), [4096. ** 2] * 2)

    def test_the_way_keeps_out_of_deep_water(self):
        floor = np.array([[400., 380.], [100., 500.]])
        far = 4096 // route.STEP
        wide = np.repeat(floor, far, 0)
        kept = np.isfinite(route.dry(wide, (0, 0), {(0, 0): 450.}))
        self.assertEqual([kept[0].tolist(), kept[-1].tolist()], [[True, False], [True, True]])



def standing():
    """Bones of the two games, each in the stance that is only ours: old arms hang, new arms reach out."""
    old, new = {'Root': np.eye(4)}, {}

    def put(where, name, place):
        where[name] = np.eye(4)
        where[name][3, :3] = place

    for bone, high, now, tall in (('Pelvis', 69, 'Bip01 Pelvis', 68), ('SPINE1', 73, 'Bip01 Spine', 74), ('SPINE2', 81, 'Bip01 Spine1', 81), ('Chest', 91, 'Bip01 Spine2', 90),
                                  ('Neck', 113, 'Bip01 Neck1', 107), ('HEAD', 121, 'Bip01 Head', 113)):
        put(old, bone, (0, 0, high))
        put(new, now, (0, 0, tall))
    for side, way in (('L', -1), ('R', 1)):
        rows = [('Arm_Collarbone', 2, 110, 'Clavicle', 3, 105), ('Arm_UpperArm', 12, 105, 'UpperArm', 13, 103), ('Arm_ForeArm1', 14, 90, 'Forearm', 28, 103), ('Arm_Hand', 16, 72, 'Hand', 44, 103),
                ('Leg_Thigh', 7, 69, 'Thigh', 7, 68), ('Leg_Calf', 9, 38, 'Calf', 7, 36), ('Leg_Foot', 11, 6, 'Foot', 7, 7)]
        for bone, x, z, now, x2, z2 in rows:
            put(old, side + bone, (way * x, 0, z))
            put(new, f'Bip01 {side} {now}', (way * x2, 0, z2))
        put(old, f'{side}Leg_Toe1', (way * 13, 9, 1))
        put(new, f'Bip01 {side} Toe0', (way * 8, 11, 1))
        for finger in range(1, 6):
            for joint in range(1, 4):
                put(old, f'{side}Arm_Finger{finger}{joint}', (way * 17, 6 - 2 * finger, 72 - 4 - 2 * joint))
                name = f'Thumb1{"" if joint == 1 else joint - 1}' if finger == 1 else f'Finger{finger - 1}{"" if joint == 1 else joint - 1}'
                put(new, f'Bip01 {side} {name}', (way * (48 + 2 * joint), 6 - 2 * finger, 103))
    return old, new


def worn(bones, points, old, hold=None):
    """A shape that is measured from the head, as most are."""
    points = np.array(points, float)
    seats = tuple(np.linalg.inv(old.get(b, np.eye(4))) for b in bones)
    return shapes.Shape(points, np.tile([0., 1, 0], (len(points), 1)), np.zeros((len(points), 2)), None, np.zeros((0, 3), int), '', bones=tuple(bones),
                        hold=np.eye(len(bones))[:len(points)] if hold is None else np.array(hold, float), seats=seats)


class People(unittest.TestCase):
    def setUp(self):
        self.old, self.new = standing()
        self.partners = character.Partners(self.old, self.new)

    def test_every_joint_lands_on_its_partner(self):
        pairs = {'LArm_ForeArm1': 'Bip01 L Forearm', 'RArm_Hand': 'Bip01 R Hand', 'LLeg_Calf': 'Bip01 L Calf', 'HEAD': 'Bip01 Head', 'RArm_Finger22': 'Bip01 R Finger11'}
        points, _, names, weights = self.partners.moved(worn(list(pairs), [self.old[b][3, :3] for b in pairs], self.old))
        for k, partner in enumerate(pairs.values()):
            self.assertEqual(names[weights[k].argmax()], partner)
            np.testing.assert_allclose(points[k], self.new[partner][3, :3], atol=.01)

    def test_soles_stay_level(self):
        points, *_ = self.partners.moved(worn(['LLeg_Foot'] * 3, [(-11, -3, 0), (-13, 9, 0), (-9, 5, 0)], self.old))
        np.testing.assert_allclose(points[:, 2], 0, atol=1e-6)

    def test_cloth_that_swings_follows_hips_and_legs(self):
        shape = worn(['Pelvis', 'Cloth_BN_Skirt_A_001'], [(0, 0, 69), (10, 3, 45)], self.old)
        _, _, names, weights = self.partners.moved(shape)
        self.assertEqual(names[weights[1].argmax()], 'Bip01 R Thigh')
        self.assertAlmostEqual(weights[1].sum(), 1)

    def test_the_face_speaks_with_the_movements_it_has(self):
        known = {'JawOpen': np.full((2, 3), 70.), 'LUprLidDn': np.array([[0, 0, -7.], [0, 0, 0]])}
        said = character.spoken(known, 2)
        np.testing.assert_allclose(said['BigAah'], .8)
        np.testing.assert_allclose(said['BlinkLeft'][0], (0, 0, -.1))
        self.assertFalse(said['BlinkRight'].any())

    def test_movements_follow_a_face_with_other_points(self):
        plain = worn(['HEAD'], [(0, 0, 0), (4, 0, 0), (0, 4, 0)], self.old, np.ones((3, 1)))
        plain.uv = np.array([(0, 0), (1, 0), (0, 1)], float)
        face = worn(['HEAD'], [(0, 4.5, 0), (.5, 0, 0), (4.2, 0, 0), (0, 4.5, 0)], self.old, np.ones((4, 1)))
        face.uv = np.array([(0, 1), (0, 0), (1, 0), (0, 1)], float)
        way = np.array([(1, 0, 0), (2, 0, 0), (3, 0, 0)], float)
        self.assertEqual(character.followed(face, plain, plain.v, {'JawOpen': way})['JawOpen'][:, 0].tolist(), [3, 1, 2, 3])

    def test_a_small_picture_of_colours_reaches_as_far_as_a_large_one(self):
        grey = np.ones((1, 1, 4))
        for side in (4, 512):
            ramp = np.zeros((side, side, 3))
            ramp[-1, -1] = 1, .5, .25
            self.assertEqual(character.ramped(grey, ramp, 1.)[0, 0].tolist(), [1, .5, .25, 1])

    def test_a_batch_never_has_more_bones_than_the_game_takes(self):
        faces = np.arange(90).reshape(-1, 3)
        weights = np.eye(30)[np.arange(90) // 3]
        batches = native.batched(faces, weights)
        self.assertEqual(sorted(len(b) for b in batches), [12, 18])
        self.assertEqual(sorted(np.concatenate(batches).ravel().tolist()), list(range(90)))

    def test_hair_covers_as_much_from_afar(self):
        dots = np.zeros((64, 64, 4))
        dots[::3] = 1                                                            # locks a dot wide with two dots between them
        share = (dots[..., 3] > .27).mean()
        small = texture.as_full(Image.fromarray((dots * 255).astype('u1')).resize((16, 16), Image.BOX), dots[..., 3], .27)
        self.assertGreaterEqual((np.asarray(small)[..., 3] > .27 * 255).mean(), share)

    def test_a_head_knows_the_way_back_to_its_own_place(self):
        raw = native.bound(np.zeros((1, 3)), np.ones((1, 1)), ['Bip01 Head'], (0., .4, 112.8))
        np.testing.assert_allclose(struct.unpack_from('<3f', raw, 36), (0, -.4, -112.8), rtol=1e-5)

    def test_a_face_that_speaks_names_every_mood_and_glance(self):
        where = np.array([[0, 0, 1.6], [.1, 0, 1.6], [0, 0, 1.7]])
        one = Piece(where, np.zeros((3, 2)), np.array([[0, 1, 2]]), np.arange(3), normals=np.tile([0., 1, 0], (3, 1)), weights=np.ones((3, 1)))
        counts = lambda piece: struct.unpack_from('<2I', native.movements(piece)[0], 8 + 4 * 7)
        self.assertEqual(counts(replace(one, moves={'Aah': np.full((3, 3), .01)})), (38, 8))
        self.assertIn(b'MoodNeutral\0', native.movements(replace(one, moves={'Aah': np.full((3, 3), .01)}))[0])
        self.assertEqual(counts(replace(one, moves={'LookUp': np.full((3, 3), .01)})), (0, 1))          # an eyeball says nothing

    def test_solid_hair_stays_solid_in_a_smaller_picture(self):
        dots = np.zeros((64, 64, 4))
        dots[:40] = .2, .2, .2, 1
        small = texture.as_full(Image.fromarray((dots * 255).astype('u1')).resize((16, 16), Image.BOX), dots[..., 3], .27)
        self.assertTrue((np.asarray(small)[:10, :, 3] == 255).all())

    def test_hair_gets_light_only_where_there_is_hair(self):
        hair = np.zeros((8, 8, 4))
        hair[:4] = .3, .2, .1, 1
        light = texture.highlights(hair)
        self.assertFalse(light[4:, :, 3].any())
        self.assertTrue((light[:4, :, 3] > .3).all())


if __name__ == '__main__':
    unittest.main()
