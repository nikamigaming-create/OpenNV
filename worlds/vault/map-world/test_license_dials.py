"""Offline readback and sight-line tests for the in-world counters.

The arithmetic checks exercise the authored UDF with synthetic draft values.
They do not prove script compilation, input or the result in a running game.
"""
from collections import Counter
from pathlib import Path
import re
import struct
import tempfile
import unittest

import numpy as np

import license_dials as d
import license_machine as m
from test_license_machine import hit, parse

SOURCE = (Path(d.__file__).parent / 'begin' / 'DialPaint.txt').read_text(encoding='ascii')
LINES = [s for row in SOURCE.splitlines() if (s := row.partition(';')[0].strip())]


def geometry(shape):
    points = np.array([(v.x, v.y, v.z) for v in shape.data.vertices])
    return points[np.array(shape.data.get_triangles())]


def triangles(parts, at=(0., 0., 0.)):
    return np.vstack([mesh.v[mesh.t] + at for part in parts for mesh in part.meshes])


class Cabinet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.folder = Path(scratch.name) / 'meshes' / m.b.FOLDER
        stats, fixed = d.made(cls.folder)
        cls.forms = dict(parse(stats + fixed))
        cls.roots = {}
        cls.materials = set()
        cls.static = []
        for number, (tag, _, data) in cls.forms.items():
            if tag == b'STAT':
                filename = data[b'MODL'].rstrip(b'\0').decode().split('\\')[-1]
                raw = (cls.folder / filename).read_bytes()
                cls.materials.update(re.findall(rb'textures/[a-zA-Z0-9_/]+[.]dds', raw.replace(b'\\', b'/')))
                doc, rebuilt = m.b.nif.check(raw)
                if len(rebuilt) != len(raw):
                    raise ValueError('Readback lost data')
                cls.roots[number] = doc.roots[0]
            else:
                base, = struct.unpack('<I', data[b'NAME'])
                at = np.subtract(struct.unpack_from('<3f', data[b'DATA']), m.AT)
                cls.static.extend(geometry(s) + at for s in cls.roots[base].children if not s.flags & 1)
        cls.addition = np.vstack(cls.static)
        # Full original cabinet and controls in the same local frame.
        existing = [triangles(m.cabinet()[:-len(m.SLIDES)])]
        existing.extend(triangles(m.separate(draw, at), at) for draw, at in
                        ((m.lens, m.PHOTO_PIVOT), (m.plate, m.PLATE_PIVOT), (m.lever, m.LEVER_PIVOT),
                         (m.reset_button, m.RESET_PIVOT)))
        existing.extend(triangles(m.separate(m.rocker, m.KEY_PIVOT), (x, *m.KEY_PIVOT[1:]))
                        for x in m.ROCKERS)
        cls.assembly = np.vstack(existing + cls.static)

    def test_separate_persistent_static_parts(self):
        self.assertEqual(Counter(t for t, _, _ in self.forms.values()), {b'STAT': 3, b'REFR': 10})
        self.assertEqual(set(self.forms), {d.RAIL, d.SCORE, d.POINTS, *range(d.HERE, d.FIRST + 9)})
        self.assertTrue(all(0x01000A90 <= n <= 0x01000AAF for n in self.forms))
        self.assertTrue(set(self.forms).isdisjoint(dict(parse(m.references() + m.lights()))))
        anchors = [(d.RAIL, (0, 0, 0)), *d.windows()]
        self.assertEqual([at[0] for _, at in anchors[1:8]], list(m.ROCKERS))
        for i, (base, at) in enumerate(anchors):
            kind, flags, fields = self.forms[d.HERE + i]
            self.assertEqual((kind, flags), (b'REFR', 0x400))
            self.assertEqual(fields[b'NAME'], struct.pack('<I', base))
            np.testing.assert_allclose(struct.unpack('<6f', fields[b'DATA']), (*m.world(at), 0, 0, 0))
        for base, root in self.roots.items():
            self.assertFalse(root.collision_object)
            self.assertNotIn(b'SCRI', self.forms[base][2])
            low, high = np.reshape(struct.unpack('<6h', self.forms[base][2][b'OBND']), (2, 3))
            for shape in root.children:
                vertices = geometry(shape)
                self.assertTrue(np.all(vertices >= low - 1e-5))
                self.assertTrue(np.all(vertices <= high + 1e-5))

    def test_separate_luminous_numerals(self):
        self.assertEqual(self.materials, {b'textures/OpenNV/white.dds', b'textures/OpenNV/flat_n.dds'})
        self.assertEqual(d.LABELS, 'SPECIAL')
        self.assertEqual(len(list(self.folder.glob('*.nif'))), 3)
        for base in (d.SCORE, d.POINTS):
            root = self.roots[base]
            hidden = {s.name.decode(): s for s in root.children if s.flags & 1}
            self.assertEqual(set(hidden), {f'FCLDial{i}' for i in range(11)})
            self.assertTrue(any(not s.flags & 1 for s in root.children))
            signatures = set()
            for i, count in enumerate([6, 2, 5, 5, 4, 5, 6, 3, 7, 6, 8]):
                shape = hidden[f'FCLDial{i}']
                material, = shape.properties
                self.assertEqual(type(material).__name__, 'BSShaderNoLightingProperty')
                self.assertEqual(material.file_name, b'textures\\OpenNV\\white.dds')
                self.assertEqual(len(shape.data.vertices), 18 * count)
                points = np.array([(v.x, v.y, v.z) for v in shape.data.vertices])
                self.assertGreater(np.ptp(points[:, 2]), 5.1 if base == d.POINTS else 2.42)
                self.assertLess(np.max(np.abs(points[:, 0])), 2.05)
                signatures.add(points.tobytes())
            self.assertEqual(len(signatures), 11)

    def test_mesh_winding_colours_and_unit_normals(self):
        for part in d.track() + d.meter() + d.display(False) + d.display(True):
            for mesh in part.meshes:
                self.assertTrue(np.all((mesh.c >= 0) & (mesh.c <= 1)))
                np.testing.assert_allclose(np.linalg.norm(mesh.n, axis=1), 1., atol=1e-6)
                self.assertTrue(np.all(np.isfinite(mesh.uv)))
                a, b, c = mesh.v[mesh.t].transpose(1, 0, 2)
                normals = np.cross(b - a, c - a)
                self.assertTrue(np.all((normals * mesh.n[mesh.t].mean(1)).sum(1) > 0))

    def test_controls_and_original_crt_stay_in_view(self):
        targets = [[0., -24.25, 78.5], [0., -23.76, 70.09], [15.45, -36., 49.],
                   [-3.5, -22.53, 34.5], [0., -21.39, 98.93], [0., -30., 113.]]
        for x in m.ROCKERS:
            targets.extend((x + dx, -25.35 + .31 * dz, m.KEY_PIVOT[2] + dz)
                           for dx in (-1.45, 0., 1.45) for dz in (-2.6, 0., 2.6))
        targets.extend(m.screen().meshes[0].v[:23])
        targets.extend(np.add(m.RESET_PIVOT, (dx, -1.52 + .15 * dz, dz - 2.8))
                       for dx in (-3.9, 0., 3.9) for dz in (-1.3, 1.3))
        for height in (96., 110., 117.4, 126.):
            eye = np.array([0., -120., height])
            for target in np.array(targets):
                self.assertGreater(hit(eye, target, self.addition), np.linalg.norm(target - eye),
                                   (height, target))

    def test_moving_switches_and_lever_clear_the_hardware(self):
        rocker = triangles(m.separate(m.rocker, m.KEY_PIVOT))
        lever = triangles(m.separate(m.lever, m.LEVER_PIVOT), m.LEVER_PIVOT)
        rail = triangles(d.track())
        meter = triangles(d.meter())
        reset = triangles(m.separate(m.reset_button, m.RESET_PIVOT))
        self.assertLess(reset[:, :, 0].max() + m.RESET_PIVOT[0], rocker[:, :, 0].min() + min(m.ROCKERS))
        for theta in np.radians(np.linspace(-12., 12., 25)):
            z = reset[:, :, 1] * np.sin(theta) + reset[:, :, 2] * np.cos(theta)
            self.assertLess(z.max() + m.RESET_PIVOT[2], rail[:, :, 2].min())
            self.assertGreater(z.min() + m.RESET_PIVOT[2], meter[:, :, 2].max())
        self.assertLess(rail[:, :, 2].max(), m.screen().meshes[0].v[:, 2].min())
        self.assertLess(meter[:, :, 0].max(), lever[:, :, 0].min())
        for theta in np.radians(np.linspace(-34., 34., 69)):
            z = rocker[:, :, 1] * np.sin(theta) + rocker[:, :, 2] * np.cos(theta)
            self.assertLess(z.max() + m.KEY_PIVOT[2], rail[:, :, 2].min())

    def test_readouts_clear_the_whole_cabinet(self):
        # Every segment of an eight plus the narrow ten, and each face label.
        targets = []
        for base, at in d.windows():
            for shape in self.roots[base].children:
                if shape.name in (b'FCLDial8', b'FCLDial10'):
                    v = np.array([(p.x, p.y, p.z) for p in shape.data.vertices])
                    targets.extend(np.array(at) + v.reshape(-1, 18, 3)[:, -6:].mean(1))
        for shape in self.roots[d.RAIL].children:
            if type(shape.properties[0]).__name__ == 'BSShaderNoLightingProperty':
                targets.extend(geometry(shape).mean(1)[::3])
        for eye in (np.array([0., -120., 96.]), np.array([0., -120., 126.])):
            for target in targets:
                self.assertGreaterEqual(hit(eye, target, self.assembly) + .004,
                                        np.linalg.norm(target - eye), (eye, target))

    def test_existing_files_are_not_replaced(self):
        with tempfile.TemporaryDirectory() as scratch:
            with self.assertRaises(ValueError):
                d.made(Path(scratch))
            destination = Path(scratch) / 'meshes' / 'OpenNV'
            destination.mkdir(parents=True)
            name = destination / 'LicenseDialPoints.nif'
            name.write_bytes(b'keep')
            with self.assertRaises(FileExistsError):
                d.made(destination)
            self.assertEqual(list(destination.iterdir()), [name])
            self.assertEqual(name.read_bytes(), b'keep')


def pattern(visible, scores, balance, enabled, loaded=None, broken=None, mod=1):
    """Drive the simple UDF against in-memory windows and player variables.

    Read branch conditions and flag selectors from DialPaint. This covers
    zero vs blank, ten vs one, ref addressing and repeat draws.
    """
    import ast
    import operator
    ops = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
           ast.Div: operator.truediv, ast.NotEq: operator.ne, ast.Lt: operator.lt,
           ast.Gt: operator.gt, ast.GtE: operator.ge, ast.Eq: operator.eq}
    state = {'iEnabled': enabled}
    draft = {'*FCLDraft': scores, '*FCLPoints': balance}
    if loaded is None:
        loaded = set(range(d.HERE, d.FIRST + 9))

    def numeric(node):
        if isinstance(node, ast.Name):
            return state[node.id]
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.BoolOp):
            reduce = all if isinstance(node.op, ast.And) else any
            return reduce(numeric(term) for term in node.values)
        if isinstance(node, ast.BinOp):
            return ops[type(node.op)](numeric(node.left), numeric(node.right))
        if isinstance(node, ast.Compare):
            return ops[type(node.ops[0])](numeric(node.left), numeric(node.comparators[0]))
        raise ValueError(ast.dump(node))

    def evaluate(arg):
        if arg == 'GetModIndex "OpenNV.esp"':
            return mod
        if arg.startswith('BuildRef iPkg '):
            return state['iPkg'] << 24 | evaluate(arg[14:])
        if arg.startswith('Floor '):
            return np.floor(evaluate(arg[6:]))
        if arg == 'IsFormValid rWindow == 0':
            return state['rWindow'] not in visible and state['rWindow'] != d.HERE
        if arg == 'eval !(rWindow.HasLoaded3D)':
            return state['rWindow'] not in loaded
        match = re.fullmatch(r'player.AuxVarGetFlt "([^"]+)"( iIndex)?', arg)
        if match:
            return draft[match[1]][state['iIndex'] if match[2] else 0]
        arg = re.sub(r'player.AuxVarSize "([^"]+)"', lambda m: str(len(draft[m[1]])), arg)
        match = re.fullmatch(r'eval \(rWindow.GetNifBlockFlag "(FCLDial\d+)" 0\) (.*)', arg)
        if match:
            arg = str(int(match[1] not in visible[state['rWindow']])) + ' ' + match[2]
        arg = arg.replace('&&', ' and ').replace('||', ' or ')
        return numeric(ast.parse(arg, mode='eval').body)

    pc = LINES.index('begin function {iEnabled}') + 1
    active = True
    stack = []
    result = 0
    for _ in range(2000):
        line = LINES[pc]
        pc += 1
        op, _, arg = line.partition(' ')
        if op in ('if', 'while'):
            take = active and evaluate(arg)
            stack.append((active, take, pc - 1))
            active = take
        elif op in ('else', 'elseif'):
            parent, seen, start = stack.pop()
            active = parent and not seen and (op == 'else' or evaluate(arg))
            stack.append((parent, seen or active, start))
        elif op in ('endif', 'loop'):
            parent, _, start = stack.pop()
            if op == 'loop' and active:
                pc = start
            active = parent
        elif active:
            if op == 'SetFunctionValue':
                result = int(arg)
            elif op in ('end', 'return'):
                return result
            elif op == 'let':
                name, verb, expr = arg.split(' ', 2)
                value = evaluate(expr)
                if verb == '+=':
                    value += state[name]
                state[name] = int(value) if name.startswith('i') else value
            elif op == 'rWindow.SetNifBlockFlag':
                label, flag, expr = arg.split(' ', 2)
                assert flag == '0'
                at, label = state['rWindow'], label.strip('"')
                if (at, label) != broken:
                    action = visible[at].discard if evaluate(expr) else visible[at].add
                    action(label)
            else:
                raise ValueError(line)
    raise ValueError('Unbounded UDF loop')


class Paint(unittest.TestCase):
    def setUp(self):
        self.row = {d.FIRST + i: set() for i in range(9)}

    def test_updates_then_darkens_all_windows(self):
        for points in (0, 1, 5, 10, 19, 33, 99):
            scores = [1 + (points + n) % 10 for n in range(7)]
            self.assertEqual(pattern(self.row, scores, [points], 1), 1)
            expected = [*scores, *divmod(points, 10)]
            self.assertEqual(list(self.row.values()), [{f'FCLDial{i}'} for i in expected])
        self.assertEqual(pattern(self.row, [], [], 0), 1)
        self.assertTrue(all(not values for values in self.row.values()))

    def test_preflight_and_failed_readback(self):
        scores = [5] * 7
        for values, balance in (([], [5]), (scores, []), (scores, [100]),
                                (scores, [-1]), (scores, [2.5]), (scores[:-1] + [0], [5]),
                                (scores[:-1] + [11], [0]), (scores[:-1] + [5.1], [0])):
            self.assertEqual(pattern(self.row, values, balance, 1), 0)
        partial = set(range(d.HERE, d.FIRST + 8))
        self.assertEqual(pattern(self.row, scores, [5], 1, mod=255), 0)
        self.assertEqual(pattern(self.row, scores, [5], 1, loaded=partial), 0)
        self.assertFalse(any(self.row.values()))
        self.assertEqual(pattern(self.row, scores, [5], 1, broken=(d.FIRST, 'FCLDial5')), 0)


if __name__ == '__main__':
    unittest.main()
