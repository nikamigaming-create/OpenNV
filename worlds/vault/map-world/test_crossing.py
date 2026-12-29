"""Inspect the generated records, meshes and scripted poses without a game.

A local arithmetic interpreter checks the UDF inputs and transform commands.
These are offline checks, not evidence of compilation or gameplay.
"""
from collections import Counter
from functools import lru_cache
from pathlib import Path
import re
import struct
import tempfile
import unittest

import numpy as np

import crossing as c
from test_hazards import expression, first_hit, parse, turn, value

SOURCE = (Path(__file__).parent / 'begin' / 'Crossing.txt').read_text(encoding='ascii')
LINES = [line.partition(';')[0].strip() for line in SOURCE.splitlines()]
START = LINES.index('if fBeat < 0')
LOOP = LINES.index('while iPart < 21')
STOP = LINES.index('loop')
formula = lru_cache(maxsize=256)(expression)


def poses(variant, distance, lane, beat, enabled=()):
    """Evaluate arithmetic directly from the UDF and collect enabled transforms."""
    state = dict(iVariant=variant, fDistance=distance, fLane=lane, fBeat=beat, iPart=0, iMoved=0)
    visible = set(enabled)
    placed, angles = {}, {}

    def evaluate(text):
        if text == 'eval IsReference rPiece':
            return True
        if text == 'eval !(rPiece.GetDisabled)':
            return state['iPart'] in visible
        if text == 'rPiece.GetDisabled':
            return state['iPart'] not in visible
        return value(formula(text), state)

    def apply(lines):
        active, stack = True, []
        for line in lines:
            key, _, text = line.partition(' ')
            n = state['iPart']
            if key == 'if':
                take = active and evaluate(text)
                stack.append((active, take))
                active = take
            elif key in ('else', 'elseif'):
                outer, taken = stack.pop()
                active = outer and not taken and (key == 'else' or evaluate(text))
                stack.append((outer, taken or active))
            elif key == 'endif':
                active, _ = stack.pop()
            elif not active or not line or line.startswith('let rPiece :='):
                continue
            elif key == 'let':
                name, op, arg = text.split(' ', 2)
                if op == ':=':
                    state[name] = evaluate(arg)
                elif op == '+=':
                    state[name] += evaluate(arg)
                else:
                    raise ValueError(op)
            elif key == 'rPiece.Enable':
                visible.add(n)
            elif key == 'rPiece.Disable':
                visible.remove(n)
            elif key in ('rPiece.SetPosEx', 'rPiece.SetAngleEx'):
                target = placed if key == 'rPiece.SetPosEx' else angles
                args = re.findall(r'\([^()]*\)|\S+', text)
                target[n] = np.array([evaluate(x) for x in args])
            else:
                raise ValueError(line)
        assert not stack

    apply(LINES[START:LOOP])
    for index in range(len(c.PIECES)):
        assert state['iPart'] == index
        apply(LINES[LOOP + 1:STOP])
    assert visible == set(placed) and len(visible) == state['iMoved']
    return {n: (p, angles.get(n, (0., 0., c.PIECES[n][3]))) for n, p in placed.items()}


def world(pose, point):
    at, angles = pose
    return at + turn(angles) @ point


class Motion(unittest.TestCase):
    def test_reference_bindings_and_reset(self):
        bindings = re.findall(r'GetFormFromMod "OpenNV.esp" "([A-F0-9]+)"\s+player.AuxVarSetRef "\*FCCrossing" rPiece (\d+)', SOURCE)
        self.assertEqual([(int(key, 16), int(slot)) for key, slot in bindings],
                         [(0x1870 + i, i) for i in range(len(c.PIECES))])
        self.assertIn('begin function { iVariant, fDistance, fLane, fBeat }', LINES)
        state = poses(1, 640, 0, 1.28)
        self.assertEqual(set(state), set(range(11)))
        state = poses(2, 500, 0, 1.28, state)
        self.assertEqual(set(state), set(range(11, 21)))
        self.assertEqual(poses(0, 0, 0, 0, state), {})
        self.assertEqual(poses(3, 0, 0, 0, state), {})

    def test_approach_lane_and_clock_limits(self):
        for variant in (1, 2):
            for beat in (0, 1.28, 2.26, 4):
                start = poses(variant, 1900, 0, beat)
                end = poses(variant, 500, -140, beat)
                self.assertEqual(set(start), set(end))
                for n, (position, angles) in start.items():
                    np.testing.assert_allclose(end[n][0] - position, [140, -1400, 0], atol=1e-8)
                    np.testing.assert_allclose(end[n][1], angles)
                    if beat == 0:
                        np.testing.assert_allclose(position, np.add(c.PIECES[n][2], [0, 1900, 0]))
                if beat in (0, 4):
                    overflow = poses(variant, 1900, 0, -10 if beat == 0 else 20)
                    self.assertEqual(set(overflow), set(start))
                    for n in start:
                        np.testing.assert_allclose(overflow[n], start[n])

    def test_dual_hinges_and_tearaway_gate(self):
        heights = []
        spray = [[], []]
        for beat in np.linspace(0, 4, 121):
            story = poses(1, 640, 0, beat)
            east, west, gate = (story[i] for i in (2, 3, 4))
            self.assertTrue(np.array_equal(east[0], west[0]))
            np.testing.assert_allclose(west[0], [-150, 1480, 64])
            np.testing.assert_allclose(world(west, (-305, -792, 268)), gate[0], atol=1e-6)
            if 8 in story:
                lamp = world(gate, (305, -66, 26))
                np.testing.assert_allclose(story[8][0], lamp, atol=1e-6)
                self.assertGreater(lamp[2], 35)
            for side in (0, 1):
                if 5 + side in story:
                    spray[side].append(story[5 + side][0][2])
            heights.append([world(deck, [0, -837, 0])[2] for deck in (east, west)])
        heights = np.array(heights)
        self.assertTrue((np.diff(heights, axis=0) <= 0).all())
        self.assertTrue((heights[:, 0] <= heights[:, 1]).all())
        np.testing.assert_allclose(heights[0], [64, 64])
        self.assertLess(heights[21, 0], 0)
        self.assertEqual(heights[21, 1], 64)
        self.assertTrue((heights[-1] < -350).all())
        for arc in spray:
            self.assertGreater(max(arc), 33)
            self.assertLess(arc[0], -150)
            self.assertLess(arc[-1], -150)
            self.assertTrue((np.diff(arc, n=2) < 0).all())

    def test_seal_release_vent_and_heartbeat(self):
        xs, zs = zip(*c.TRACE_PATH)
        cursor = []
        travel = []
        for beat in np.linspace(0, 4, 161):
            story = poses(2, 500, 0, beat)
            self.assertEqual(story[12][0][0], -story[13][0][0])
            x = story[13][0][0]
            travel.append(x)
            self.assertAlmostEqual(story[14][0][0], x)
            if x > 0:
                self.assertEqual(story[14][1][1], 90)
            else:
                self.assertLessEqual(story[14][1][1], 90)
            if 15 in story:
                self.assertAlmostEqual(story[15][0][0], -story[16][0][0])
                self.assertGreater(story[16][0][0], 0)
            px, py, pz = story[17][0]
            cursor.append(pz)
            self.assertAlmostEqual(np.interp(px, xs, zs), pz - 127, places=6)
            np.testing.assert_allclose(story[20][0], (px, py - 2, pz))
        self.assertTrue((np.diff(travel) >= 0).all())
        self.assertEqual(travel[0], 0)
        self.assertEqual(travel[-1], 98)
        self.assertGreater(max(cursor[90:]), 155)
        self.assertLess(min(cursor[90:]), 112)


class Artwork(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.root = Path(scratch.name)
        stats, lights, refs = c.made(cls.root)
        rows = list(parse(stats + lights + refs))
        cls.forms = dict(rows)
        if len(cls.forms) != len(rows):
            raise ValueError('Repeated form number')
        cls.documents = {}
        cls.triangles = {}
        for number, (tag, _, data) in rows:
            if tag != b'STAT':
                continue
            relative = data[b'MODL'].rstrip(b'\0').decode('ascii').replace('\\', '/')
            raw = (cls.root / 'meshes' / relative).read_bytes()
            doc, rebuilt = c.nif.check(raw)
            if len(rebuilt) != len(raw):
                raise ValueError('Mesh changed length on readback')
            cls.documents[number] = doc, raw
            triangles = []
            for shape in doc.roots[0].children:
                if any(type(p).__name__ == 'NiAlphaProperty' for p in shape.properties):
                    continue
                vertices = np.array([(p.x, p.y, p.z) for p in shape.data.vertices])
                triangles.append(vertices[np.array(shape.data.get_triangles())])
            if triangles:
                cls.triangles[Path(relative).stem] = np.vstack(triangles)

    def test_reserved_forms_and_lights(self):
        self.assertEqual(Counter(t for t, _, _ in self.forms.values()),
                         {b'STAT': 13, b'LIGH': 4, b'REFR': 21})
        self.assertTrue(all(0x01001840 <= n < 0x010018A0 for n in self.forms))
        edids = {data[b'EDID'] for _, _, data in self.forms.values()}
        self.assertEqual(len(edids), len(self.forms))
        used = set()
        for i, (model, label, pos, yaw) in enumerate(c.PIECES):
            tag, flags, data = self.forms[c.REFERENCE + i]
            self.assertEqual((tag, flags), (b'REFR', 0xC00))
            base, = struct.unpack('<I', data[b'NAME'])
            used.add(base)
            self.assertEqual(self.forms[base][2][b'EDID'], ('FCCrossing' + model).encode() + b'\0')
            self.assertEqual(data[b'EDID'], ('FCCrossing' + label).encode() + b'\0')
            initial = struct.unpack('<6f', data[b'DATA'])
            np.testing.assert_allclose(initial[:3], np.add(pos, (0, 1900, 0)))
            self.assertAlmostEqual(initial[5], np.radians(yaw), places=5)
        self.assertEqual(used, set(range(c.FIRST, c.FIRST + 17)))
        for i, (_, colour, radius, level) in enumerate(c.LAMPS):
            _, _, data = self.forms[c.FIRST + 13 + i]
            values = struct.unpack('<iI4BIffIf', data[b'DATA'])
            self.assertEqual(values[1:5], (radius, *colour))
            self.assertAlmostEqual(struct.unpack('<f', data[b'FNAM'])[0], level, places=5)

    def test_native_bounds_and_materials(self):
        referenced = set()
        for number, (doc, raw) in self.documents.items():
            kinds = {type(block).__name__ for block in doc.blocks}
            self.assertFalse({'NiBillboardNode', 'bhkCollisionObject'} & kinds)
            self.assertTrue({'NiMaterialProperty', 'BSShaderPPLightingProperty'} <= kinds)
            bounds = struct.unpack('<6h', self.forms[number][2][b'OBND'])
            for shape in doc.roots[0].children:
                points = np.array([(p.x, p.y, p.z) for p in shape.data.vertices])
                self.assertTrue(np.all(points.min(0) >= np.subtract(bounds[:3], 1e-4)))
                self.assertTrue(np.all(points.max(0) <= np.add(bounds[3:], 1e-4)))
            textures = re.findall(rb'textures\\[a-zA-Z0-9_\\]+\.dds', raw)
            self.assertTrue(textures)
            referenced.update(name.decode('ascii').replace('\\', '/') for name in textures)
        written = {p.relative_to(self.root).as_posix() for p in self.root.rglob('*.dds')}
        self.assertEqual(len(written), 11)
        self.assertEqual(referenced, written)
        for name in written:
            raw = (self.root / name).read_bytes()
            self.assertEqual(raw[:4], b'DDS ')
            side, width = struct.unpack_from('<2I', raw, 12)
            levels, = struct.unpack_from('<I', raw, 28)
            self.assertEqual(side, width)
            self.assertEqual(levels, side.bit_length())
            self.assertEqual(len(raw), 128 + 4 * sum((side >> k) ** 2 for k in range(levels)))

    def test_all_faces_have_area_and_outward_normals(self):
        for title, part in c.models():
            for kind, mesh in zip(part.parts, part.meshes()):
                with self.subTest(model=title, material=kind):
                    self.assertTrue(np.all(np.isfinite(mesh.uv)))
                    self.assertTrue(np.all((mesh.c >= 0) & (mesh.c <= 1)))
                    self.assertTrue(0 <= mesh.t.min() and mesh.t.max() < len(mesh.v))
                    np.testing.assert_allclose(np.linalg.norm(mesh.n, axis=1), 1., atol=1e-6)
                    a, b, d = mesh.v[mesh.t].transpose(1, 0, 2)
                    face = np.cross(b - a, d - a)
                    self.assertGreater(np.linalg.norm(face, axis=1).min(), 1.e-7)
                    self.assertTrue(np.all((face * mesh.n[mesh.t].mean(1)).sum(1) > 0))

    def test_refuse_existing_output(self):
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / 'meshes' / c.FOLDER / 'Nib.nif'
            path.parent.mkdir(parents=True)
            path.write_bytes(b'untouched')
            with self.assertRaises(FileExistsError):
                c.made(scratch)
            self.assertEqual(path.read_bytes(), b'untouched')
            self.assertEqual([p for p in Path(scratch).rglob('*') if p.is_file()], [path])

    def sight(self, poses_now, target):
        """Nearest opaque object from cab height at 68 degrees horizontal, 16:9."""
        eye = np.array([0., 0., 161.4])
        direction = np.asarray(target) - eye
        half_width = np.tan(np.radians(34)) * direction[1]
        self.assertLess(abs(direction[0]), half_width)
        self.assertLess(abs(direction[2]), half_width * 9 / 16)
        hits = []
        for slot, (at, angles) in poses_now.items():
            name = c.PIECES[slot][0]
            if name in self.triangles:
                geometry = self.triangles[name] @ turn(angles).T + at
                # A ray exactly parallel to a face has no finite intersection.
                with np.errstate(invalid='ignore'):
                    hits.append((first_hit(eye, target, geometry), slot))
        ray, slot = min(hits)
        self.assertTrue(np.isfinite(ray))
        return slot, ray - np.linalg.norm(direction)

    def test_cab_view_bridge_becomes_water(self):
        approach = poses(1, 640, 0, 0)
        falling = poses(1, 640, 0, 1.12)
        after = poses(1, 640, 0, 4)
        for frame in (approach, falling):
            letter = world(frame[4], [267.485, -26.5, 0])
            slot, delta = self.sight(frame, letter)
            self.assertEqual(slot, 4)
            self.assertLess(abs(delta), 4.)
        target = np.array([0., 1110., 32.])
        self.assertEqual(self.sight(approach, target)[0], 2)
        self.assertEqual(self.sight(after, target)[0], 1)
        self.assertEqual(self.sight(falling, world(falling[9], (0, 47, -1)))[0], 0)

    def test_cab_view_heartbeat_revealed(self):
        closed = poses(2, 500, 0, 0)
        open_seal = poses(2, 500, 0, 2.86)
        for x, z in c.TRACE_PATH:
            target = np.array([x, 513.4, 127 + z])
            self.assertIn(self.sight(closed, target)[0], (12, 13, 14))
            slot, delta = self.sight(open_seal, target)
            self.assertIn(slot, (11, 17))
            if slot == 17:
                # The tip sits in front of the trace. Check the actual
                # stylus depth interval, correcting for the oblique ray.
                depth = target[1] + delta * target[1] / np.linalg.norm(target - [0., 0., 161.4])
                self.assertGreaterEqual(depth, open_seal[17][0][1] - 1.61)
                self.assertLessEqual(depth, open_seal[17][0][1] + 1.01)
            else:
                self.assertLess(abs(delta), 1.7)
        self.assertEqual(self.sight(closed, np.array([0., 467., 96.]))[0], 14)


if __name__ == '__main__':
    unittest.main()
