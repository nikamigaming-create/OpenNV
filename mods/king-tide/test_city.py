"""The drowned city without the game: how large it is, that it has no edge, that its walls hold the boat and its streets let it through.

python test_city.py [a built mod folder]        with a folder it also asks the scripts and the plugin in it
"""
import re
import struct
import sys
import unittest
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE / 'things'), str(HERE / 'animals'), str(HERE.parent / 'squad')]
import check
import city
import company
import deco
import land
import outskirts
import shoals
import talk
import valet

BUILT = Path(sys.argv.pop()) if len(sys.argv) > 1 and Path(sys.argv[-1]).is_dir() else None


def obeyed(script):
    """A script of shoals.py as a function: only what such a script can say is understood."""
    lines, depth = ['def hit(x, y):', '    found = 0'], 1
    for line in script.split('SetFunctionValue 0\n')[1].splitlines():
        line = line.strip().replace('fX', 'x').replace('fY', 'y').replace('&&', 'and')
        word = line.split(' ')[0]
        if word in ('elseif', 'else', 'endif'): depth -= 1
        if word in ('if', 'elseif'): lines.append('    ' * depth + word.replace('elseif', 'elif') + line[len(word):] + ':')
        elif word == 'else': lines.append('    ' * depth + 'else:')
        elif word == 'SetFunctionValue': lines.append('    ' * depth + 'found = 1')
        if word in ('if', 'elseif', 'else'):
            depth += 1
            lines.append('    ' * depth + 'pass')
        if word == 'end': break
    space = {}
    exec('\n'.join((*lines, '    return found')), space)
    return space['hit']


class Plugin(unittest.TestCase):
    def test_a_short_write_leaves_the_existing_plugin_whole(self):
        with TemporaryDirectory(dir=HERE) as folder:
            out = Path(folder)
            dest = out / land.PLUGIN
            dest.write_bytes(b'last good plugin')
            @contextmanager
            def disk_full(**kwargs):
                with NamedTemporaryFile(**kwargs) as stream:
                    append = stream.write

                    def write(raw):
                        append(raw[:4])
                        raise OSError('disk full')

                    with patch.object(stream, 'write', write):
                        yield stream

            with patch.object(land, 'NamedTemporaryFile', disk_full), self.assertRaisesRegex(OSError, 'disk full'):
                land.write_plugin(out, b'')
            self.assertEqual(dest.read_bytes(), b'last good plugin')
            self.assertEqual(list(out.iterdir()), [dest])

    def test_the_header_uses_a_local_object_number(self):
        with TemporaryDirectory(dir=HERE) as folder:
            out = Path(folder)
            land.write_plugin(out, b'')
            _, _, header = next(check.read((out / land.PLUGIN).read_bytes()))
            self.assertEqual(struct.unpack_from('<I', header['HEDR'], 8)[0], 0x6000)

    def test_the_checker_rejects_indexed_and_occupied_counters(self):
        with TemporaryDirectory(dir=HERE) as folder:
            out = Path(folder)
            data = land.record('STAT', land.OWN | 0x5fff, b'')
            for counter, expected in ((land.OWN | 0x6000, '24-bit'),
                                      (0x5fff, 'lies past the next free one'),
                                      (0x6000, None)):
                with self.subTest(counter=counter):
                    (out / land.PLUGIN).write_bytes(land.plugin(data, counter, 'test'))
                    messages = list(check.faults(out))
                    faults = [message for message in messages if 'next free' in message or '24-bit' in message]
                    self.assertEqual(len(faults), int(expected is not None))
                    if expected:
                        self.assertIn(expected, faults[0])


class City(unittest.TestCase):
    def setUp(self):
        self.near, self.far = city.near(), city.beyond()

    def test_it_is_built_in_layers(self):
        houses = [s for s in self.near if city.size(s.name)[0][:2].min() > 7 and city.PIECES[s.name].shape == 'solid' and s.name != 'Slab']
        within = [s for s in houses if city.WEST < s.at[0] < city.EAST and city.SOUTH < s.at[1] < city.NORTH]
        self.assertGreater(len(within), 200)
        self.assertGreater(len(houses) - len(within), 100)
        self.assertGreater(len(self.far), 180)
        self.assertGreater(max(np.hypot(*s.at[:2]) for s in self.far), 1300)

    def test_it_never_ends_along_a_line(self):
        for side in (0, 1):
            ends = [max((abs(s.at[side]) for s in self.far if lane <= s.at[1 - side] < lane + 130 and s.at[side] * (1 if side else -1) > 0), default=0) for lane in range(-200, 800, 130)]
            self.assertGreater(np.std(ends), 15, side)

    def test_no_two_neighbours_are_the_same(self):
        rows = [s for s in self.near if s.name.startswith(('Deco', 'Row', 'Shop'))]
        for a, b in zip(rows, rows[1:]):
            if np.hypot(a.at[0] - b.at[0], a.at[1] - b.at[1]) < 16: self.assertNotEqual(a.name, b.name)

    def test_the_town_of_the_story_is_left_alone(self):
        town = [at[:2] for _, at, _ in deco.standing()]
        for s in self.near:
            if city.PIECES[s.name].shape == 'solid' and s.name != 'Slab': self.assertGreater(min(np.hypot(s.at[0] - x, s.at[1] - y) for x, y in town), 8, s)
        self.assertTrue((city.ground(*np.meshgrid(np.linspace(-175, 175, 50), np.linspace(-175, 175, 50))) == city.SEA_FLOOR).all())

    def test_the_lampkeeper_counts_right(self):
        said = ' '.join(line.answer for speaker in talk.SPEAKERS if speaker.name == 'Varga' for line in speaker.lines)
        self.assertEqual((len(city.piles()), sum(kind == 'Pile' for _, kind in city.lamps())), (35, 12))
        self.assertIn('Thirty five piles, twelve of them lit.', said)

    def test_the_boat_people_give_nothing_away(self):
        words = ' '.join(f'{line.asked} {line.answer}' for speaker in talk.SPEAKERS if speaker.form in range(company.BOAT_PEOPLE, company.BOAT_PEOPLE + 5) for line in speaker.lines).lower()
        for word in ('king tide', 'garage', 'valet', 'ticket', 'supercar', 'room 11', 'hobbs'): self.assertNotIn(word, words)

    def test_people_stand_on_something(self):
        for _, at, _ in city.people(): self.assertGreater(at[2], 2)

    def test_the_forms_of_before_have_not_moved(self):
        self.assertEqual(land.known_forms((-3, -3)), (land.CELLS, land.GROUNDS))
        self.assertEqual(land.known_forms((2, 2)), (land.CELLS + 35, land.GROUNDS + 35))
        self.assertEqual(land.known_forms((-6, -6)), (land.OPEN_SEA, land.OPEN_SEA + 144))
        self.assertGreaterEqual(outskirts.SQUARES & 0xffffff, valet.NEXT)
        self.assertLess(len(self.near), outskirts.SHINES - outskirts.STANDS)
        self.assertLess(len(city.PIECES), outskirts.GLOWS - outskirts.PIECES)

    def test_a_wall_script_says_what_the_map_says(self):
        chance = np.random.default_rng(3)
        blocked = shoals.grown(chance.random((58, 58)) < .02, 1)
        found = [(70 * a, 70 * b, 70 * c, 70 * d) for a, b, c, d in shoals.boxes(blocked)]
        hit = obeyed(shoals.square(found))
        for x, y in chance.integers(1, 69, (400, 2)) + 70 * chance.integers(0, 58, (400, 2)): self.assertEqual(hit(x, y), blocked[x // 70, y // 70], (x, y))


@unittest.skipUnless(BUILT, 'no mod folder was named')
class Built(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = BUILT / 'nvse/user_defined_functions/KingTide'
        found = re.findall(r'if fX < (-?\d+)((?:\s+(?:else)?if fY .*\s+let rSquare.*)+)', (folder / 'Walls.txt').read_text())
        cls.parts = {(int(east) // 4096 - 1, int(south) // 4096): obeyed((folder / 'Walls' / name).read_text()) for east, row in found for south, name in re.findall(r'fY >= (-?\d+).*\s+let rSquare := CompileScript "KingTide/Walls/(.*?)"', row)}
        cls.rows = list(check.read((BUILT / 'KingTide.esp').read_bytes()))

    def hit(self, x, y):
        x, y = x * 70, y * 70
        part = self.parts.get((int(x // 4096), int(y // 4096)))
        return bool(part and part(x, y))

    def reach(self):
        """Where the boat comes to from its first place, in steps of two metres. Past the last piles the tide turns it back (Edge.txt)."""
        begin = (3, -100)
        seen, edge = {begin}, [begin]
        while edge:
            x, y = edge.pop()
            if abs(x) > 440 or abs(y) > 440: continue                # it is out: the test says where
            for spot in ((x + 2, y), (x - 2, y), (x, y + 2), (x, y - 2)):
                if spot in seen or spot[0] > city.EAST + 6 or spot[1] < city.SOUTH - 6 or self.hit(*spot): continue
                seen.add(spot), edge.append(spot)
        return seen

    def test_the_boat_gets_through_the_city_and_not_out_of_it(self):
        seen = self.reach()
        near = lambda x, y: any(abs(a - x) < 8 and abs(b - y) < 8 for a, b in seen)
        for name, x, y in (('the landing', -4, 23), ('the boulevard in the west', -340, 216), ('the boulevard in the east', 180, 216), ('the avenue', -215, -200), ('a side canal', -300, 60), ('the traders', -180, -190), ('behind the boulevard', 42, 300), ('the lighthouse', 330, -310), ('the sea', 380, 100)):
            self.assertTrue(near(x, y), name)
        self.assertEqual(sum(y > city.NORTH + 14 for _, y in seen), 0, 'through the fallen road in the north')
        self.assertEqual(sum(x < city.WEST - 14 for x, _ in seen), 0, 'through the fallen road in the west')

    def test_everything_lies_in_its_square(self):
        astray = Counter(world for world, *_ in check.outside((BUILT / 'KingTide.esp').read_bytes()))
        self.assertEqual(astray['KTMiami'], 0)

    def test_the_far_tiles_are_whole(self):
        tiles = BUILT / 'meshes/landscape/lod/KTMiami'
        self.assertEqual(len(list(tiles.glob('*.nif'))), 128 + 64 + 16)
        self.assertGreater(len(list((tiles / 'blocks').glob('*.nif'))), 30)
        for path in (tiles / 'blocks').glob('*.nif'): self.assertLess(path.stat().st_size, 5 << 20)

    def test_nothing_in_the_city_speaks_of_the_car(self):
        names = [kept['EDID'] for kind, form, kept in self.rows if kind == 'STAT' and 0x3400 <= form & 0xffffff < 0x3600]
        self.assertFalse([name for name in names if b'KingTideCar' in name or b'Garage' in name or b'Valet' in name])


if __name__ == '__main__': unittest.main()
