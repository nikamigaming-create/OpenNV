"""Offline tests of the original mesh files and the motion equations.

These exercise no launcher or game. The arithmetic checks are independent
of the game interpreter. They cannot prove script compilation or play.
"""
import ast
from collections import Counter
from math import cos, floor, radians, sin
import operator
from pathlib import Path
import re
import struct
import tempfile
import unittest

import numpy as np

import hazards as h
from wastes.plugin_records import body, fields, records

UDF = Path(__file__).parent / 'begin/Hazard.txt'
SOURCE = UDF.read_text(encoding='ascii')
LINES = [line.partition(';')[0].strip() for line in SOURCE.splitlines()]


def parse(blob):
    for tag, number, flags, start, length, _ in records(blob):
        yield number, (tag, flags, dict(fields(body(blob, flags, start, length))))


def turn(degrees):
    x, y, z = -np.radians(degrees)
    pitch = np.array([[1, 0, 0], [0, cos(x), -sin(x)], [0, sin(x), cos(x)]])
    roll = np.array([[cos(y), 0, sin(y)], [0, 1, 0], [-sin(y), 0, cos(y)]])
    yaw = np.array([[cos(z), -sin(z), 0], [sin(z), cos(z), 0], [0, 0, 1]])
    return yaw @ roll @ pitch


def first_hit(origin, target, triangles):
    """Nearest positive ray distance to either side of the actual triangles."""
    a, b, c = triangles.transpose(1, 0, 2)
    direction = h.unit(target - origin)
    p = np.cross(direction, c - a)
    det = ((b - a) * p).sum(1)
    q = np.cross(origin - a, b - a)
    with np.errstate(divide='ignore', invalid='ignore'):
        u = ((origin - a) * p).sum(1) / det
        v = (q * direction).sum(1) / det
        t = (q * (c - a)).sum(1) / det
    hit = (abs(det) > 1e-8) & (u >= -1e-7) & (v >= -1e-7) & (u + v < 1.0000001) & (t > 0)
    return np.min(t[hit], initial=np.inf)


class Artwork(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.out = Path(scratch.name)
        stats, lights, refs = h.made(cls.out)
        cls.rows = list(parse(stats + lights + refs))
        cls.by_id = dict(cls.rows)
        cls.meshes = {}
        for number, (tag, flags, data) in cls.rows:
            if tag != b'STAT':
                continue
            relative = data[b'MODL'].rstrip(b'\0').decode('ascii').replace('\\', '/')
            raw = (cls.out / 'meshes' / relative).read_bytes()
            doc, rebuilt = h.nif.check(raw)
            if len(rebuilt) != len(raw):
                raise ValueError(f'NIF readback changed the length of {relative}')
            cls.meshes[number] = (doc, raw)

    def test_new_road_forms_and_references(self):
        self.assertEqual(len(self.by_id), len(self.rows))
        self.assertEqual(Counter(t for _, (t, _, _) in self.rows), {b'STAT': 12, b'LIGH': 2, b'REFR': 16})
        self.assertTrue(all(0x01001800 <= n < 0x01001840 for n in self.by_id))
        used = []
        for n, (tag, flags, data) in self.rows:
            if tag == b'REFR':
                self.assertEqual(flags, 0xC00)
                self.assertEqual(len(data[b'DATA']), 24)
                base, = struct.unpack('<I', data[b'NAME'])
                self.assertIn(self.by_id[base][0], (b'STAT', b'LIGH'))
                used.append(base)
        self.assertEqual(set(used), set(range(h.FIRST, h.FIRST + 14)))
        self.assertEqual(used, [h.FIRST + n for n in (0, 1, 12, 2, 3, 3, 13, 13, *range(4, 12))])
        for lamp, radius, flicker in ((12, 388, True), (13, 264, False)):
            fields = self.by_id[h.FIRST + lamp][2]
            values = struct.unpack('<iI4BIffIf', fields[b'DATA'])
            self.assertEqual(values[1], radius)
            self.assertTrue(values[2] > values[3] > values[4] > 0)
            self.assertEqual(bool(values[6] & 0x40), flicker)
            self.assertGreater(struct.unpack('<f', fields[b'FNAM'])[0], 1.)

    def test_own_materials_and_mesh_bounds(self):
        self.assertEqual(len(self.meshes), 12)
        referenced = set()
        for n, (doc, raw) in self.meshes.items():
            types = {type(block).__name__ for block in doc.blocks}
            self.assertFalse({'NiBillboardNode', 'bhkCollisionObject'} & types)
            self.assertIn('BSShaderPPLightingProperty', types)
            self.assertIn('NiMaterialProperty', types)
            if n >= h.FIRST + 4:
                self.assertIn('NiAlphaProperty', types)
            lows, highs = [], []
            for shape in doc.roots[0].children:
                points = np.array([(p.x, p.y, p.z) for p in shape.data.vertices])
                self.assertTrue(np.all(np.isfinite(points)))
                lows.append(points.min(0))
                highs.append(points.max(0))
            low, high = np.reshape(struct.unpack('<6h', self.by_id[n][2][b'OBND']), (2, 3))
            self.assertTrue(np.all(np.min(lows, 0) >= low - 1.e-4))
            self.assertTrue(np.all(np.max(highs, 0) <= high + 1.e-4))
            patterns = re.findall(rb'textures\\[a-zA-Z0-9_\\]+\.dds', raw)
            self.assertTrue(patterns)
            referenced.update(s.decode('ascii').replace('\\', '/') for s in patterns)
        written = {p.relative_to(self.out).as_posix() for p in self.out.rglob('*.dds')}
        self.assertEqual(len(written), 9)
        self.assertEqual(referenced, written)
        for name in written:
            raw = (self.out / name).read_bytes()
            self.assertEqual(raw[:4], b'DDS ')
            side, width = struct.unpack_from('<2I', raw, 12)
            levels, = struct.unpack_from('<I', raw, 28)
            self.assertEqual(side, width)
            self.assertEqual(levels, side.bit_length())
            self.assertEqual(len(raw), 128 + 4 * sum((side >> k) ** 2 for k in range(levels)))
            if name.endswith('/Veil.dds'):
                mask = np.frombuffer(raw, 'u1', count=side * side * 4, offset=128)[3::4]
                self.assertLess(mask.min(), 70)
                self.assertGreater(mask.max(), 240)

    def test_triangle_winding_and_normals(self):
        for name, part in h.models():
            for m in part.meshes():
                with self.subTest(model=name, material=m.skin.diffuse):
                    self.assertTrue(np.all(np.isfinite(m.uv)))
                    self.assertTrue(np.all((0 <= m.c) & (m.c <= 1)))
                    self.assertTrue(0 <= m.t.min() and m.t.max() < len(m.v))
                    np.testing.assert_allclose(np.linalg.norm(m.n, axis=1), 1., atol=1.e-6)
                    a, b, c = m.v[m.t].transpose(1, 0, 2)
                    face = np.cross(b - a, c - a)
                    self.assertGreater(np.linalg.norm(face, axis=1).min(), 1.e-7)
                    self.assertTrue(np.all((face * m.n[m.t].mean(1)).sum(1) > 0))

    def test_refuse_existing_output(self):
        with tempfile.TemporaryDirectory() as directory:
            fresh = Path(directory)
            path = fresh / 'textures' / h.GARAGE / 'Veil.dds'
            path.parent.mkdir(parents=True)
            path.write_bytes(b'keep')
            with self.assertRaises(FileExistsError):
                h.made(fresh)
            self.assertEqual(path.read_bytes(), b'keep')
            self.assertFalse((fresh / 'meshes').exists())

    def test_front_views_reach_lenses_and_loose_terminal(self):
        origin = np.array((0., 0., 161.4))
        for n, targets in ((0, [(-32, 47, 68)]), (2, [(x, 6.2, 50) for x in h.LENSES])):
            shapes = self.meshes[h.FIRST + n][0].roots[0].children
            triangles = []
            for shape in shapes:
                verts = np.array([(p.x, p.y, p.z) for p in shape.data.vertices])
                triangles.extend(verts[np.asarray(shape.data.get_triangles())])
            position, angles = poses(1 if n == 0 else 2, 535, 0, .39)[0 if n == 0 else 3]
            matrix = turn(angles)
            scene = np.array(triangles) @ matrix.T + position
            for local in targets:
                target = position + matrix @ local
                first = first_hit(origin, target, scene)
                self.assertAlmostEqual(first, np.linalg.norm(target - origin), delta=3.)

# Evaluate only the arithmetic used by the script. This keeps the seam,
# distance and light checks tied to the equations we actually ship.
MATH = {'sin': lambda a: sin(radians(a)), 'cos': lambda a: cos(radians(a)), 'Floor': floor}
BINARY = {ast.LShift: lambda a, b: int(a) << int(b), ast.BitAnd: lambda a, b: int(a) & int(b), ast.Add: operator.add, ast.Mult: operator.mul, ast.Sub: operator.sub, ast.Div: operator.truediv,
          ast.Eq: operator.eq, ast.Lt: operator.lt, ast.Gt: operator.gt, ast.GtE: operator.ge}


def expression(text):
    text = text.replace('&&', ' and ').replace('||', ' or ')
    text = re.sub(r'\b(sin|cos) (\w+)', r'\1(\2)', text)
    return ast.parse(text, mode='eval').body


def value(node, state):
    if isinstance(node, ast.Name):
        return state[node.id]
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Call):
        return MATH[node.func.id](value(node.args[0], state))
    if isinstance(node, ast.Compare):
        return BINARY[type(node.ops[0])](value(node.left, state), value(node.comparators[0], state))
    if isinstance(node, ast.BinOp):
        return BINARY[type(node.op)](value(node.left, state), value(node.right, state))
    if isinstance(node, ast.BoolOp):
        reduce = all if isinstance(node.op, ast.And) else any
        return reduce(value(term, state) for term in node.values)
    raise ValueError(ast.dump(node))


def poses(variant, distance, lane, beat, enabled=()):
    """Read the authored motion lines, with a private set of visible slots."""
    state = dict(iVariant=variant, fDistance=distance, fLane=lane, fBeat=beat, iPart=0, iMoved=0)
    visible = set(enabled)
    placed = {}
    angles = {}
    start = LINES.index('if iVariant == 1')
    loop = LINES.index('while iPart < 16')
    pieces = LINES[loop + 1:LINES.index('loop')]

    def condition(text, n):
        if text == 'eval IsReference rPiece':
            return True
        if text == 'eval !(rPiece.GetDisabled)':
            return n in visible
        if text == 'rPiece.GetDisabled':
            return n not in visible
        return value(expression(text), state)

    def apply(lines, n):
        stack = []
        active = True
        for line in lines:
            key, _, text = line.partition(' ')
            if key == 'if':
                branch = active and condition(text, n)
                stack.append((active, branch))
                active = branch
            elif key in ('else', 'elseif'):
                parent, taken = stack.pop()
                active = parent and not taken and (key == 'else' or condition(text, n))
                stack.append((parent, taken or active))
            elif key == 'endif':
                active, _ = stack.pop()
            elif not active or not key or line.startswith('let rPiece :='):
                continue
            elif key == 'let':
                name, op, formula = text.split(' ', 2)
                number = value(expression(formula), state)
                if op == ':=':
                    state[name] = number
                else:
                    state[name] = {'+=': operator.add, '-=': operator.sub}[op](state[name], number)
            elif key in ('rPiece.SetPosEx', 'rPiece.SetAngleEx'):
                args = re.findall(r'\([^()]*\)|\S+', text)
                coords = [value(expression(x), state) for x in args]
                target = placed if key == 'rPiece.SetPosEx' else angles
                target[n] = np.asarray(coords, float)
            elif key == 'rPiece.Enable':
                visible.add(n)
            elif key == 'rPiece.Disable':
                visible.remove(n)
            else:
                raise ValueError(line)
        assert not stack

    apply(LINES[start:loop], None)
    for n in range(16):
        assert state['iPart'] == n
        apply(pieces, n)
    assert visible == set(placed) and len(visible) == state['iMoved']
    return {n: (point, angles.get(n, (0, 0, 8 if n == 0 else 0))) for n, point in placed.items()}


class Motion(unittest.TestCase):
    def test_slots_and_changes_of_scene(self):
        bindings = re.findall(r'GetFormFromMod "OpenNV.esp" "([A-F0-9]+)"\s+player.AuxVarSetRef "\*FCHazard" rPiece (\d+)', SOURCE)
        self.assertEqual([(int(key, 16), int(slot)) for key, slot in bindings],
                         [(0x1810 + n, n) for n in range(16)])
        self.assertIn('begin function { iVariant, fDistance, fLane, fBeat }', LINES)
        a = poses(1, 1900, -200, 0)
        self.assertEqual(set(a), {0, 1, 2})
        b = poses(2, 1900, -200, 0, a)
        self.assertEqual(set(b), set(range(3, 16)))
        self.assertEqual(poses(0, 0, 0, 0, b), {})
        self.assertEqual(poses(0, 0, 0, 0, a), {})

    def test_grip_is_stationary_but_flame_moves(self):
        flames = []
        for t in np.arange(0, 4, .04):
            poses_now = poses(1, 601, 17, t)
            car, lamp, flame = (poses_now[n] for n in (0, 1, 2))
            np.testing.assert_allclose(car[0], (161, 601, 0))
            np.testing.assert_allclose(lamp[0], (73.4, 581.4, 88))
            centre = lamp[0] + turn(lamp[1]) @ [0, 0, -18]
            self.assertLess(np.linalg.norm(centre - flame[0]), 1.e-6)
            flames.append(flame[0])
        self.assertGreater(np.ptp(np.array(flames)[:, 0]), 8.)

    def test_axles_turn_independently_of_the_suspension(self):
        start = poses(2, 811, -35, 0)
        next_frame = poses(2, 811, -35, 1 / 60)
        self.assertNotEqual(start[3][0][2], next_frame[3][0][2])
        for n in (4, 5):
            np.testing.assert_allclose(start[n][0], next_frame[n][0])
            np.testing.assert_allclose(start[n][1][1:], next_frame[n][1][1:])
            advance = radians(start[n][1][0] - next_frame[n][1][0]) * h.RADIUS
            self.assertAlmostEqual(advance, 9 * 70 / 60, delta=.01)

    def test_drift_lane_and_pass(self):
        distances = np.linspace(3000, -520, 104)
        centres = []
        for distance in distances:
            at = poses(2, distance, 0, .4)
            shifted = poses(2, distance, -224, .4)
            centres.append(at[3][0][0])
            self.assertEqual(at[3][0][1], distance)
            for n in at:
                np.testing.assert_allclose(shifted[n][0] - at[n][0], (224, 0, 0))
            for slot, y in ((4, 71), (5, 288)):
                axle = at[slot][0]
                self.assertEqual(axle[2], h.RADIUS)
                self.assertAlmostEqual(np.linalg.norm(axle[:2] - at[3][0][:2]), y)
            for slot, x in ((6, -53), (7, 53)):
                np.testing.assert_allclose(at[slot][0], at[3][0] + turn(at[3][1]) @ [x, 4, 50])
        self.assertEqual((centres[0], centres[-1]), (-300, -15))
        self.assertTrue(np.all(np.diff(centres) >= 0))
        self.assertTrue(all(p[0][1] < 0 for p in at.values()))

    def test_veil_root_and_moving_joints(self):
        tips = []
        for t in np.arange(0., 4., 1. / 30):
            parts = poses(2, 1530., 52, t)
            origin = parts[3][0] + turn(parts[3][1]) @ h.KNOT
            for n in range(h.PANELS):
                point, angle = parts[8 + n]
                np.testing.assert_allclose(point, origin, atol=1.e-6)
                origin = point + turn(angle) @ [h.OUTWARD, h.ADVANCE, 0]
                self.assertGreater(origin[2], 52.)
            tips.append(origin)
        self.assertGreater(np.ptp(np.array(tips)[:, 2]), 19.)


if __name__ == '__main__':
    unittest.main()
