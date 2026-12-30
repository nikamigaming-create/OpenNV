"""Offline checks for the parked tractor, its native collision and activators.

The arithmetic checks use the placement UDF's own statements. They cannot
prove script compilation, cross-cell transfer, activation or walking in play.
"""
import ast
from collections import Counter
from pathlib import Path
import re
import struct
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

import fleet_truck as truck
from test_hazards import expression, parse, turn, value
from test_license_machine import hit as first_hit
from wastes.plugin_records import records


ROOT = Path(__file__).resolve().parent
SCRIPT = ROOT / 'begin/TruckBody.txt'
LINES = [s.partition(';')[0].strip() for s in SCRIPT.read_text(encoding='ascii').splitlines()]
START = LINES.index('if eval iRight & (1 << iPart)')
BLOCK = LINES[START:LINES.index('let iPart += 1', START)]
ANCHOR = np.array([285.3, -484.2, 129.7])


STANDS = {-1: set(), 0: {4, 9}, 1: {5, 10}, 2: {6, 9}, 3: {4, 7, 9}, 4: {4, 8, 9}}    # besides the cab and its three controls


def placements(variant, yaw, visible=(), stood=True):
    """The truck after enough ticks. `visible` is what stood there before, and `stood` says whether it stood in the right place."""
    placed = dict(visible) if stood else {}
    wanted = {0, 1, 2, 3} | STANDS[variant] if variant >= 0 else set()
    near = set(placed) & wanted
    for _ in range(4):
        right = {i for i in range(len(truck.PARTS)) if (i in placed if i in wanted else i not in visible)}
        shown, brought, visible = placements_of_one_tick(variant, yaw, visible, right, near, wanted)
        placed = {i: at for i, at in {**placed, **shown}.items() if i in visible}
        near |= brought
    assert set(visible) == set(placed)
    return placed


def placements_of_one_tick(variant, yaw, visible, right, near, wanted):
    """Evaluate the slot selection and transforms, starting with a previous state. Gives what was shown, what was brought here unseen, and all that is to be seen."""
    bits = lambda pieces: sum(1 << i for i in pieces)
    state = dict(iVariant=variant, fYaw=yaw, fX=ANCHOR[0], fY=ANCHOR[1], fZ=ANCHOR[2], iRight=bits(right), iNear=bits(near), iAll=bits(wanted))
    active_slots = set(visible)
    slots = {}
    brought = set()

    def number(text):
        text = text.removeprefix('eval ')
        if 'rThing.GetDisabled' in text:
            text = text.replace('rThing.GetDisabled', str(int(index not in active_slots)))
        node = expression(text)
        if isinstance(node, ast.Compare) and isinstance(node.ops[0], ast.NotEq):
            return value(node.left, state) != value(node.comparators[0], state)
        return value(node, state)

    def position(text):
        return np.array([number(v) for v in re.findall(r'\([^()]*\)|\S+', text)])

    for function in ('fAxS', 'fAxC'):
        prefix = f'let {function} := '
        line, = [s for s in LINES if s.startswith(prefix)]
        state[function] = number(line[len(prefix):])
    for index in range(len(truck.PARTS)):
        state['iPart'] = index
        stack = []
        active = True
        moved = angles = final = None
        for line in BLOCK:
            key, _, text = line.partition(' ')
            if key == 'if':
                selected = active and number(text)
                stack.append((active, selected))
                active = selected
            elif key in ('else', 'elseif'):
                prior, taken = stack.pop()
                active = prior and not taken and (key == 'else' or number(text))
                stack.append((prior, taken or active))
            elif key == 'endif':
                active, _ = stack.pop()
            elif not active or not key:
                continue
            elif key == 'let':
                name, op, formula = text.split(' ', 2)
                if op == ':=':
                    state[name] = number(formula)
                elif op == '+=':
                    state[name] += number(formula)
                else:
                    raise ValueError(line)
            elif key == 'rThing.MoveTo':
                moved = ANCHOR + position(text.removeprefix('rAnchor '))
                assert index not in active_slots, 'moved in the open'
                np.testing.assert_allclose(moved, ANCHOR + turn((0, 0, yaw)) @ truck.CONTROLS.get(index, ('', truck.ORIGIN))[1])
                brought.add(index)
            elif key == 'rThing.SetAngleEx':
                angles = position(text)
            elif key == 'rThing.SetPosEx':
                final = position(text)
            elif key == 'player.AuxVarSetFlt':
                assert text == '"*FCTruckRetry" 0', line
            elif key == 'rThing.Disable':
                active_slots.remove(index)
            elif key == 'rThing.Enable':
                assert moved is None and index in near, 'shown on the tick it was moved'
                slots[index] = final, angles
                active_slots.add(index)
            else:
                raise ValueError(line)
        assert not stack
    assert not (set(slots) | brought) & right and right & set(visible) <= active_slots
    return slots, brought, active_slots


class Placement(unittest.TestCase):
    def test_bindings_and_missing_anchor(self):
        self.assertIn('begin function { rAnchor, iVariant, fYaw }', LINES)
        self.assertIn('if iVariant < (0 - 1) || iVariant > 4', LINES)
        self.assertLess(LINES.index('if iVariant >= 0'), LINES.index('if eval !(IsReference rAnchor)'))
        self.assertEqual(LINES.count(f'while iPart < {len(truck.PARTS)}'), 2)
        self.assertEqual(LINES.count(f'let rThing := BuildRef iPkg ({truck.HERE & 0xffffff} + iPart)'), 2)
        self.assertLess(LINES.index('if eval !(IsReference rThing)'), LINES.index('rThing.Disable 0'))
        self.assertIn('SetFunctionValue iCount', LINES)

    def test_all_five_states_repair_remove_and_rotate(self):
        for yaw in (0, 90, -20, 181, 312.7):
            rotation = turn((0, 0, yaw))
            before = {}
            for mode, extra in ((0, {4, 9}), (1, {5, 10}), (2, {6, 9}), (3, {4, 7, 9}),
                                (4, {4, 8, 9}), (0, {4, 9})):
                before = placements(mode, yaw, before)
                self.assertEqual(set(before), {0, 1, 2, 3} | extra)
                for index, (point, angles) in before.items():
                    pivot = truck.CONTROLS.get(index, ('', truck.ORIGIN))[1]
                    np.testing.assert_allclose(angles, [0, 0, yaw])
                    np.testing.assert_allclose(point, ANCHOR + rotation @ pivot)
                self.assertEqual(placements(-1, yaw, before), {})
                self.assertEqual(set(placements(mode, yaw, before, stood=False)), set(before))


def points(vertices):
    return np.array([(p.x, p.y, p.z) for p in vertices])


class Physical(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = 0x01000897
        cls.files, acts, refs = truck.assets(cls.script)
        cls.rows = dict(parse(acts + refs))
        cls.groups = list(records(acts))
        cls.contacts = {}
        cls.visual = {}
        cls.maps = set()
        for slot, _ in enumerate(truck.PARTS):
            fields = cls.rows[truck.BASE + slot][2]
            path = Path('meshes') / fields[b'MODL'].rstrip(b'\0').decode('ascii').replace('\\', '/')
            raw = cls.files[path]
            doc, rebuilt = truck.b.nif.check(raw)
            if len(raw) != len(rebuilt):
                raise ValueError(path)
            root = doc.roots[0]
            for block in doc.blocks:
                if type(block).__name__ == 'BSShaderTextureSet':
                    cls.maps.update(Path(bytes(t).decode('ascii').replace('\\', '/'))
                                    for t in block.textures if bytes(t))
            vertices = []
            for child in root.children:
                data = child.data
                xyz = points(data.vertices)
                ids = np.array(data.get_triangles(), int)
                normals = points(data.normals)
                np.testing.assert_allclose(np.linalg.norm(normals, axis=1), 1., atol=1.e-5)
                a, b, c = xyz[ids].transpose(1, 0, 2)
                directions = np.cross(b - a, c - a)
                if not ((directions * normals[ids].mean(1)).sum(1) > 0).all():
                    raise ValueError(f'Inverted or collapsed triangles on {path}')
                vertices.extend(xyz)
            cls.visual[slot] = np.asarray(vertices)
            if root.collision_object:
                data = root.collision_object.body.shape.shape.data
                indices = np.array([(t.triangle.v_1, t.triangle.v_2, t.triangle.v_3)
                                    for t in data.triangles], int)
                cls.contacts[slot] = points(data.vertices)[indices] / truck.b.nif.HAVOK

    def test_unique_original_files_and_stable_activation_targets(self):
        self.assertEqual(len(self.rows), 22)
        self.assertEqual(len(self.files), 17)
        self.assertLess(sum(map(len, self.files.values())), 7 * 1024 ** 2)
        self.assertEqual(self.maps, {path for path in self.files if path.suffix == '.dds'})
        for number, (kind, flags, fields) in self.rows.items():
            self.assertTrue(0x01001940 <= number <= 0x010019af)
            if kind == b'REFR':
                self.assertEqual(flags, 0xc00)
                self.assertEqual(int.from_bytes(fields[b'NAME'], 'little'), truck.BASE + number - truck.HERE)
                self.assertEqual(struct.unpack('<6f', fields[b'DATA'])[2], -900)
                continue
            self.assertEqual(kind, b'ACTI')
            slot = number - truck.BASE
            if slot in truck.CONTROLS:
                self.assertEqual(fields[b'SCRI'], struct.pack('<I', self.script))
                self.assertEqual(fields[b'FULL'][:-1].decode(), truck.CONTROLS[slot][0])
            else:
                self.assertNotIn(b'SCRI', fields)
                self.assertNotIn(b'FULL', fields)
        self.assertEqual(len(self.groups), 11)
        self.assertTrue(all(record[-1] == ((0, b'ACTI'),) for record in self.groups))
        with self.assertRaises(ValueError):
            truck.assets(None)

    def test_closed_contacts_and_parking_envelope(self):
        # Silt and reeds are paint and scraps, every substantial part is solid.
        self.assertEqual(set(self.contacts), set(range(11)) - {7})
        for index, drawn in self.visual.items():
            vertices = drawn
            if index in self.contacts:
                triangles = self.contacts[index]
                vertices = np.vstack((vertices, triangles.reshape(-1, 3)))
                edges = Counter((tuple(a), tuple(b)) for triangle in triangles
                                for a, b in zip(triangle, np.roll(triangle, -1, axis=0)))
                self.assertTrue(all(edges[b, a] == count == 1 for (a, b), count in edges.items()), index)
            fields = self.rows[truck.BASE + index][2]
            low, high = np.array(struct.unpack('<6h', fields[b'OBND'])).reshape(2, 3)
            self.assertTrue((vertices >= low - .001).all() and (vertices <= high + .001).all())
            actual = vertices + truck.CONTROLS.get(index, ('', truck.ORIGIN))[1]
            self.assertTrue((actual.min(0) >= [-110, -295, -.001]).all())
            self.assertTrue((actual.max(0) <= [110, 200, 236]).all())
        self.assertAlmostEqual(self.visual[0][:, 2].min(), 0., places=4)

    def test_activation_rays_against_the_reopened_havok_bodies(self):
        stands = {1: (-149, 14), 2: (0, 252), 3: (0, -354)}
        for mode in range(5):
            for yaw in (0, 90, 228.7):
                rotation = turn((0, 0, yaw))
                layout = placements(mode, yaw)
                contacts = {n: self.contacts[n] @ rotation.T + where
                            for n, (where, _) in layout.items() if n in self.contacts}
                for panel, stand in stands.items():
                    for height in (96, 117.4, 126):
                        origin = ANCHOR + rotation @ [*stand, height]
                        target = layout[panel][0]
                        distance, found = min((first_hit(origin, target, faces), n)
                                              for n, faces in contacts.items())
                        self.assertEqual(found, panel, (mode, yaw, stand))
                        self.assertTrue(45 < distance < 100)
                # Neither an interaction marker nor a ray through empty space
                # suffices. A side-on route through the cab must hit steel.
                origin = ANCHOR + rotation @ [160, 15, 114]
                target = ANCHOR + rotation @ [-160, 15, 114]
                self.assertLess(first_hit(origin, target, contacts[0]), 100)

    def test_truck_only_has_clear_sides_for_approach(self):
        # In a flat empty yard a 24-unit radius can reach every service point
        # from either direction along these four exterior lines. This says
        # nothing about the pumps, roadside objects or the ground in game.
        radius = 24
        for mode in range(5):
            parts = placements(mode, 0)
            for index, (pivot, _) in parts.items():
                if index not in self.contacts:
                    continue
                points = self.contacts[index].reshape(-1, 3) + (pivot - ANCHOR)
                x, y = points[:, 0], points[:, 1]
                self.assertLess(x.max() + radius, 149)
                self.assertGreater(x.min() - radius, -149)
                self.assertLess(y.max() + radius, 252)
                self.assertGreater(y.min() - radius, -354)

    def test_badge_and_wear_survive_the_file(self):
        path = Path('textures') / truck.FOLDER / 'Fleet.dds'
        badge = self.files[path]
        self.assertEqual(badge[:4], b'DDS ')
        self.assertEqual(struct.unpack_from('<II', badge, 12), (256, 256))
        pixels = np.frombuffer(badge, np.uint8, 256 * 256 * 4, offset=128).reshape(256, 256, 4)
        blue, green, red, alpha = pixels.transpose(2, 0, 1)
        self.assertTrue((alpha == 255).all())
        self.assertGreater((red > green * 1.8).sum(), 27000)
        for x in (40, 131):
            region = green[104:214, x:x + 84]
            self.assertGreater((region > 120).sum(), 2500)
            self.assertGreater(region.std(), 40)
        self.assertGreater(blue.std(), 24)

    def test_existing_outputs_are_never_replaced(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            out = Path(temporary)
            path = out / list(self.files)[-1]
            path.parent.mkdir(parents=True)
            path.write_bytes(b'keep')
            with patch.object(truck, 'assets', return_value=(self.files, b'', b'')):
                with self.assertRaises(FileExistsError):
                    truck.made(out, self.script)
            self.assertEqual(path.read_bytes(), b'keep')
            self.assertFalse((out / 'textures').exists())


if __name__ == '__main__':
    unittest.main()
