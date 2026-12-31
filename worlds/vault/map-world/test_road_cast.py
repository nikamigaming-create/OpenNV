"""Offline record, movement and cue checks. No game process or disk export.

Run python -B test_road_cast.py under the project's secondary build lane.
The actor tests require the project-local flat-capture test input.
"""
import ast
from collections import Counter
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

import road_cast as cast
import test_hazards as road
from wastes.plugin_records import records

# The game draws its children at four fifths of a grown body.
CHILD = .8
SCRIPT = Path(__file__).parent / 'begin/Cast.txt'
LINES = [line.partition(';')[0].strip() for line in SCRIPT.read_text(encoding='ascii').splitlines()]
SHOTS = LINES[LINES.index('let iCue := 6336 + (iVariant - 1) * 2'):LINES.index('if rLead.GetDisabled')]


def point(variant, distance, lane, beat):
    """Evaluate the actual scene equations against the independent car script."""
    state = dict(iVariant=variant, fDistance=distance, fLane=lane, fBeat=beat)

    def evaluate(text):
        node = road.expression(text)
        if isinstance(node, ast.Compare) and isinstance(node.ops[0], ast.LtE):
            return road.value(node.left, state) <= road.value(node.comparators[0], state)
        return road.value(node, state)

    stack = []
    active = True
    for line in SHOTS:
        key, _, tail = line.partition(' ')
        if key == 'if':
            selected = active and evaluate(tail)
            stack.append((active, selected))
            active = selected
        elif key in ('elseif', 'else'):
            parent, taken = stack.pop()
            active = parent and not taken and (key == 'else' or evaluate(tail))
            stack.append((parent, taken or active))
        elif key == 'endif':
            active, _ = stack.pop()
        elif active and key == 'let':
            name, op, formula = tail.split(' ', 2)
            value = evaluate(formula)
            if op == ':=':
                state[name] = value
            elif op == '+=':
                state[name] += value
            else:
                raise ValueError(op)
        elif active and key:
            raise ValueError(line)
    if stack:
        raise ValueError('Open conditional in Cast.txt')
    return state


def xyz(at):
    return np.array([at['fX'], at['fY'], at['fZ']])


class Cues(unittest.TestCase):
    def test_bindings_and_clear(self):
        self.assertIn('begin function { iVariant, fDistance, fLane, fBeat }', LINES)
        self.assertIn(f'let rPerson := BuildRef iPkg ({(cast.HERE & 0xffffff) - 1} + iPerson)', LINES)
        self.assertIn(f'let rLace := GetFormFromMod "OpenNV.esp" "{cast.LACE_HERE & 0xffffff:06X}"', LINES)
        self.assertIn('while iPerson <= 4', LINES)
        self.assertIn('rPerson.SetRestrained 0', LINES)
        self.assertIn('rPerson.SetGhost 0', LINES)
        self.assertIn('rPerson.Disable 0', LINES)
        self.assertIn('rLace.Disable 0', LINES)
        self.assertIn('player.AuxVarErase "*FCRoadCastIdle"', LINES)
        self.assertLess(LINES.index('if iBefore != iCue'), LINES.index('rLead.PlayIdleEx rMotion'))
        self.assertLess(LINES.index('if fRoot <= 0'), LINES.index('rLead.PlayIdleEx rMotion'))
        self.assertIn('rLead.SetPosEx fX fY fZ', LINES)
        self.assertIn('rLace.SetPosEx fNose fDistance fZ', LINES)

    def test_triggers(self):
        cases = ((486, 0, 485, 0), (831, 0, 830, 0), (640, .17, 640, .18), (500, .73, 500, .74))
        for n, (d, beat, next_d, next_beat) in enumerate(cases):
            cue = cast.IDLE + 2 * n
            self.assertEqual(point(n + 1, d, 0, beat)['iCue'], cue & 0xffffff)
            self.assertEqual(point(n + 1, next_d, 0, next_beat)['iCue'], (cue + 1) & 0xffffff)

    def test_actor_positions_follow_the_moving_hazards(self):
        for d, lane, t in zip(np.linspace(3400, -130, 42), np.linspace(-390, 90, 42),
                              np.linspace(0, 6, 42)):
            lamp = point(1, d, lane, t)
            hand = xyz(lamp) + road.turn((0, 0, lamp['fTurn'])) @ (np.array(CHILD) * [-18, 22, 110])
            np.testing.assert_allclose(hand, road.poses(1, d, lane, t)[1][0], atol=1.e-6)
            bride = point(2, d, lane, t)
            front, angles = road.poses(2, d, lane, t)[3]
            self.assertAlmostEqual(bride['fTurn'], angles[2] + 180)
            np.testing.assert_allclose(xyz(bride), front + road.turn(angles) @ [27, 185, 0])
            np.testing.assert_allclose([bride['fNose'], d, bride['fZ']], front)
            bank = xyz(point(3, d, lane, t))
            np.testing.assert_allclose(bank, (90 - lane, d - 80, 48))
            self.assertAlmostEqual(bank[2], 64 + .2 * (bank[1] - d))
            np.testing.assert_allclose(xyz(point(4, d, lane, t)), (-254 - lane, d, 0))

    def test_output_collision_aborts_before_creating_anything(self):
        files = {Path('first'): b'one', Path('second'): b'two'}
        with tempfile.TemporaryDirectory(dir=SCRIPT.parents[1]) as tmp:
            root = Path(tmp)
            (root / 'second').write_bytes(b'keep')
            with patch.object(cast, 'material', return_value=(b'a', b'b', files)):
                with self.assertRaises(FileExistsError):
                    cast.made(root)
            self.assertFalse((root / 'first').exists())
            self.assertEqual((root / 'second').read_bytes(), b'keep')


def test_input():
    relative = 'local/cast-runtime/local/flat-capture/game/Data'
    for directory in SCRIPT.resolve().parents:
        data = directory / relative
        if (data / 'FalloutNV.esm').is_file():
            return data
    raise FileNotFoundError('Project-local capture input required')


class Cast(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = test_input()
        previous = cast.shapes.DATA
        cls.addClassCleanup(setattr, cast.shapes, 'DATA', previous)
        cast.shapes.DATA = data
        cls.faces, cls.folk = cast.sources(data)
        groups, refs, cls.files = cast.material(data)
        cls.rows = dict(road.parse(groups + refs))
        cls.groups = groups
        cls.refs = refs
        cls.poses = cast.Poses()

    def test_groups_and_persistent_records(self):
        combined = list(records(self.groups + self.refs))
        self.assertEqual(len(self.rows), len(combined))
        self.assertEqual(Counter(entry[0] for entry in combined),
                         {b'STAT': 1, b'NPC_': 4, b'PACK': 4, b'VTYP': 4,
                          b'IDLE': 8, b'ACHR': 4, b'REFR': 1})
        for tag, number, flags, _, _, parents in combined:
            self.assertTrue(0x010018A0 <= number <= 0x010018DF)
            if tag in (b'ACHR', b'REFR'):
                self.assertEqual(flags, 0xC00)
                self.assertEqual(parents, ())
                base = int.from_bytes(self.rows[number][2][b'NAME'], 'little')
                expected = cast.LACE if tag == b'REFR' else number - cast.HERE + cast.PERSON
                self.assertEqual(base, expected)
            else:
                self.assertEqual(parents, ((0, tag),))

    def test_a_boy_and_three_clothed_adults(self):
        import wear
        faces = self.faces
        skins = set()
        for n, person in enumerate(cast.actors(faces, self.folk)):
            tags = self.rows[cast.PERSON + n][2]
            self.assertEqual(tags[b'ACBS'][0] & 1, int(n > 0))
            self.assertIn(int.from_bytes(tags[b'RNAM'], 'little'),
                          (0x42C4,) if n == 0 else (faces.CAUCASIAN, faces.HISPANIC, faces.AFRICAN, faces.ASIAN))
            self.assertEqual(struct.unpack('<f', tags[b'NAM6']), (1.,))
            self.assertNotIn(b'TPLT', tags)
            self.assertNotIn(b'SCRI', tags)
            self.assertNotIn(b'SNAM', tags)
            self.assertEqual(struct.unpack('<Ii', tags[b'CNTO']), (wear.NUMBER.get(person.wears[0], person.wears[0]), 1))
            self.assertEqual(int.from_bytes(tags[b'PKID'], 'little'), cast.PACKAGE + n)
            self.assertEqual(int.from_bytes(tags[b'VTCK'], 'little'), cast.VOICE + n)
            for tag, kind in ((b'HNAM', 'HAIR'), (b'ENAM', 'EYES')):
                self.assertIn((kind, int.from_bytes(tags[tag], 'little')), faces.book())
            self.assertEqual([len(tags[key]) for key in (b'FGGS', b'FGGA', b'FGTS')], [200, 120, 200])
            skins.add(tags[b'FGGS'])
        self.assertEqual(len(skins), 4)
        textures = [blob for file, blob in self.files.items() if file.suffix == '.dds']
        # A child wears the game's own skin, so only the three grown people bring their own.
        self.assertEqual(len(textures), 6)
        self.assertTrue(all(blob.startswith(b'DDS ') for blob in textures))

    def test_reopened_keyframes(self):
        for n, name in enumerate(cast.ACTIONS):
            record = self.rows[cast.IDLE + n][2]
            relative = record[b'MODL'].rstrip(b'\0').decode('ascii').replace('\\', '/')
            raw = self.files[Path('meshes') / relative]
            idle = self.poses.motion.opened(raw).roots[0]
            self.assertEqual(idle.name, ('SpecialIdle_FCRingRoad' + name).encode())
            self.assertEqual(record[b'DATA'][:3], b'\x47\xff\xff')
            marks = [row.value for row in idle.text_keys.text_keys]
            self.assertEqual(marks, [b'start', b'Startloop', b'Endloop', b'end'])
            samples = np.linspace(0., idle.stop_time, 17)
            turns = []
            for at in samples:
                pose = self.poses.motion.pose(idle, at)
                bones = self.poses.body.world(pose)
                head = bones[b'Bip01 Head'][1]
                turns.append(bones[b'Bip01 Head'][0])
                if n in (0, 1):
                    rotation, wrist = bones[b'Bip01 L Hand']
                    palm = wrist + rotation @ cast.HAND
                    np.testing.assert_allclose(palm, (-18, 22, 110), atol=.01)
                if n in (2, 3):
                    self.assertTrue(85 < head[2] < 90)
                    self.assertTrue(175 < 185 - head[1] < 186)
                    for side in (b'L', b'R'):
                        rotation, wrist = bones[b'Bip01 ' + side + b' Hand']
                        x, y, z = wrist + rotation @ cast.HAND
                        self.assertAlmostEqual((x / 11) ** 2 + ((z - 81) / 10) ** 2, 1, delta=.004)
                        self.assertAlmostEqual(y, 16 - .2 * (z - 81), delta=.01)
                        foot = bones[b'Bip01 ' + side + b' Foot'][1]
                        np.testing.assert_allclose(foot[1:], (45, 30), atol=.02)
            np.testing.assert_allclose(turns[0], turns[-1], atol=.0001)
            self.assertGreater(np.ptp(np.array(turns), axis=0).max(), .03)

    def test_knot_and_crown_join(self):
        points = np.vstack([mesh.v for mesh in cast.veil()])
        for desired in (road.h.KNOT, (27, 182, 102)):
            self.assertLess(np.linalg.norm(points - desired, axis=1).min(), .01)
        self.assertLess(points[:, 2].max(), 105)
        model = self.rows[cast.LACE][2][b'MODL'].rstrip(b'\0').decode('ascii').replace('\\', '/')
        blob = self.files[Path('meshes') / model]
        _, check = cast.build.nif.check(blob)
        self.assertEqual(len(blob), len(check))


if __name__ == '__main__':
    unittest.main()
