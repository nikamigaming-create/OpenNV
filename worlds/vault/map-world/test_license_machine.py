"""Synthetic kiosk and hall-layout checks. These do not launch or read a game."""
from collections import Counter
from pathlib import Path
import struct
import tempfile
import unittest

import numpy as np

import license_machine as m
import license_card
from wastes.plugin_records import body, fields, records


def parse(blob):
    for tag, number, flags, start, length, _ in records(blob):
        yield number, (tag, flags, dict(fields(body(blob, flags, start, length))))


def hit(start, target, triangles):
    """Distance along the sightline to the first forward triangle intersection."""
    a, b, c = triangles.transpose(1, 0, 2)
    d = m.unit(target - start)
    p = np.cross(d, c - a)
    det = ((b - a) * p).sum(1)
    q = np.cross(start - a, b - a)
    with np.errstate(divide='ignore', invalid='ignore'):
        u = ((start - a) * p).sum(1) / det
        v = (q * d).sum(1) / det
        t = (q * (c - a)).sum(1) / det
        choose = (abs(det) > 1e-8) & (u >= -1e-7) & (v >= -1e-7) & (u + v <= 1.0000001) & (t > 0)
    return np.min(t[choose], initial=np.inf)


class Kiosk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = 0x01000A5F
        files, activators, fixed = m.assets(cls.script)
        cls.files = files
        cls.rows = dict(parse(activators + fixed + m.lights()))
        cls.models = {path.split('/')[-1]: m.b.nif.check(data)[0].roots[0]
                      for path, data in files.items() if path.endswith('.nif')}

    def test_forms_and_lamps(self):
        self.assertEqual(set(self.rows), set(range(m.MACHINE, m.RESET_HERE + 1)))
        self.assertEqual(Counter(r[0] for r in self.rows.values()),
                         {b'ACTI': 6, b'REFR': 16, b'LIGH': 2})
        for number, (kind, flags, row) in self.rows.items():
            if kind == b'ACTI':
                self.assertEqual(row[b'SCRI'], struct.pack('<I', self.script))
            if kind == b'REFR':
                self.assertTrue(flags & 0x400)
                self.assertEqual(bool(flags & 0x800), number == m.FLASH_HERE)
                base = struct.unpack('<I', row[b'NAME'])[0]
                self.assertTrue(base in self.rows or base == 0x34)
            if b'MODL' in row:
                key = row[b'MODL'][:-1].decode().split('\\')[-1]
                self.assertIn(key, self.models)
                self.assertEqual(bool(self.models[key].collision_object), kind == b'ACTI')
        self.assertEqual(self.rows[m.MARKER][2][b'EDID'], b'FCLicenseStand\0')
        self.assertEqual(struct.unpack('<6f', self.rows[m.MARKER][2][b'DATA']), (*m.STAND, 0, 0, 0))

    def test_reset_has_a_distinct_printed_key_and_activation(self):
        button = self.rows[m.RESET][2]
        self.assertEqual(button[b'FULL'], b'RESET - all scores to 5\0')
        self.assertEqual(button[b'MODL'], b'OpenNV\\LicenseReset.nif\0')
        self.assertEqual(self.rows[m.RESET_HERE][2][b'NAME'], struct.pack('<I', m.RESET))
        np.testing.assert_allclose(struct.unpack('<6f', self.rows[m.RESET_HERE][2][b'DATA']),
                                   (*m.world(m.RESET_PIVOT), 0, 0, 0), atol=.001)
        lit, = [s for s in self.models['LicenseReset.nif'].children
                if type(s.properties[0]).__name__ == 'BSShaderNoLightingProperty']
        label = np.array([(v.x, v.y, v.z) for v in lit.data.vertices])
        self.assertGreater(np.ptp(label[:, 0]), 7.5)
        self.assertGreater(np.ptp(label[:, 2]), 2.3)
        register = (Path(m.__file__).parent / 'begin/gr_FCVault.txt').read_text()
        events = register.split('CompileScript "FCVault/LicenseMachine.txt"', 1)[1].split('CompileScript', 1)[0]
        self.assertIn('let rPlace := GetFormFromMod "OpenNV.esp" "000A76"\nif IsFormValid rPlace\n'
                      '    SetEventHandler "OnActivate" rChoose "first"::rPlace\nendif', events)

    def test_console_prompts_are_real_meshes(self):
        cabinet = self.models[m.FILE]
        glass = {shape.name.decode(): shape for shape in cabinet.children
                 if shape.name.startswith(b'FCCardCRT')}
        self.assertEqual(len(glass), 1 + len(m.SLIDES))
        self.assertIn('AT 10 OR EMPTY', m.SLIDES[2])
        for slide in (3, 4, 9):
            self.assertIn('1 + REFUND', m.SLIDES[slide - 1])
        instructions = (Path(m.__file__).parent / 'begin/LicenseScreen.txt').read_text()
        for i in range(1 + len(m.SLIDES)):
            suffix = str(i) if i else ''
            shape = glass[m.CRT + suffix]
            self.assertEqual(bool(shape.flags & 1), bool(i))
            self.assertIn(f'SetNifBlockFlag "{m.CRT}{suffix}" 0 (iSlide != {i})', instructions)
            self.assertIn(shape.properties[0].file_name.decode().replace('\\', '/'), self.files)

    def test_paper_and_printed_license(self):
        with tempfile.TemporaryDirectory() as temporary:
            out = Path(temporary)
            (out / 'meshes/OpenNV').mkdir(parents=True)
            license_card.make_art(out)
            text = (out / 'menus/prefabs/FCVault/license.xml').read_text()
            for name, width, height in [('license', 1536, 1024), ('license_photo', 128, 160)]:
                self.assertIn(rf'<filename>FCVault\{name}.dds</filename>', text)
                data = (out / f'textures/FCVault/{name}.dds').read_bytes()
                self.assertEqual(struct.unpack_from('<2I', data, 12), (height, width))
                self.assertEqual(len(data), 128 + width * height * 4)
            self.assertEqual(text.count('name="Score'), 7)
            item, fixed = license_card.physical(out, self.script)
            rows = dict(parse(license_card.inventory() + item + fixed))
            self.assertEqual(len(rows), 3)
            self.assertTrue(rows[0x01000A50][1] & 0x400)
            self.assertEqual(rows[0x01000A52][1] & 0xC00, 0xC00)
            self.assertEqual(rows[0x01000A52][2][b'NAME'], struct.pack('<I', 0x01000A51))
            meshes = (out / 'meshes/OpenNV/AcrossAmerica.nif').read_bytes()
            body = m.b.nif.check(meshes)[0].roots[0]
            self.assertTrue(body.collision_object)
            self.assertEqual({shape.name for shape in body.children}, {b'FCIDEdges', b'FCIDPrint', b'FCIDPhoto'})
            paper = out / 'textures/FCVault'
            self.assertTrue((paper / 'IDPrint.dds').samefile(paper / 'license.dds'))

    def test_screen_and_idle_texture(self):
        root = self.models[m.FILE]
        face, = [child for child in root.children if child.name == b'FCCardCRT']
        self.assertEqual(len(face.properties), 1)
        self.assertEqual(face.properties[0].file_name, b'textures\\OpenNV\\LicenseCRT.dds')
        uv = np.array([(p.u, p.v) for p in face.data.uv_sets[0]])
        x, y, z = np.array([(p.x, p.y, p.z) for p in face.data.vertices]).T
        np.testing.assert_allclose(uv, np.c_[.5+x/38.5, .5-(z-78.5)/16.96], atol=1.e-6)
        self.assertAlmostEqual(np.ptp(x) / np.ptp(z), 2.27, places=2)
        self.assertGreater(np.ptp(y), .75)
        dds = self.files['textures/OpenNV/LicenseCRT.dds']
        self.assertEqual(dds[:4], b'DDS ')
        h, w = struct.unpack_from('<II', dds, 12)
        pixels = np.frombuffer(dds, 'u1', count=h*w*4, offset=128).reshape(h, w, 4)
        self.assertTrue((pixels[:, :, 2] > pixels[:, :, 1]).all())
        self.assertGreater(np.count_nonzero(pixels[:, :, 1] > 210), 1000)

    def test_closed_collision_and_winding(self):
        shapes = [(m.cabinet(), m.hull())] + [(parts, solid) for _, _, _, parts, solid in m.controls()]
        for pieces, solid in shapes:
            v, t = m.b.nif.weld(*solid)
            edges = Counter((a, b) for row in t for a, b in zip(row, np.roll(row, -1)))
            self.assertTrue(edges and all(edges[b, a] == count == 1 for (a, b), count in edges.items()))
            for piece in pieces:
                for mesh in piece.meshes:
                    a, b, c = mesh.v[mesh.t].transpose(1, 0, 2)
                    normals = np.cross(b-a, c-a)
                    self.assertTrue(((normals * mesh.n[mesh.t].mean(1)).sum(1) > 0).all())

    def test_controls_are_first_hit_from_marker(self):
        solids = {number: solid for _, _, number, _, solid in m.controls()}
        solids[m.MACHINE] = m.hull()
        objects, targets = {}, {}
        for number, (kind, _, row) in self.rows.items():
            if kind != b'REFR':
                continue
            base, = struct.unpack('<I', row[b'NAME'])
            if base not in solids:
                continue
            at = np.array(struct.unpack('<3f', row[b'DATA'][:12])) - m.AT
            v, t = m.b.nif.weld(*solids[base])
            objects[number] = v[t] + at
            targets[number] = at + (v.min(0) + v.max(0)) / 2
        targets[m.HERE] = np.array((0, -24.25, 78.5))
        self.assertEqual(len(targets), 12)
        for height in (96, 110, 126):
            eye = np.array((0., -120., height))
            for wanted, target in targets.items():
                closest, number = min((hit(eye, target, faces), n) for n, faces in objects.items())
                self.assertLess(closest, 121)
                self.assertEqual(number, wanted, (height, hex(wanted), hex(number)))
            # Aiming off-centre at the lettering must still pick the correct key.
            for dx in (-3.9, 0., 3.9):
                for dz in (-1.3, 1.3):
                    target = np.add(m.RESET_PIVOT, (dx, -1.52 + .15 * dz, dz - 2.8))
                    _, number = min((hit(eye, target, faces), n) for n, faces in objects.items())
                    self.assertEqual(number, m.RESET_HERE, (height, dx, dz, hex(number)))
            # A deliberate aim through the body must not reach the space behind it.
            self.assertLess(hit(eye, np.array((0, 35, 75)), objects[m.HERE]), 130)

    def test_hall_clearances(self):
        # Authored table and step bounds in FCVault. The full south strip is navigable.
        bounds = []
        for kind, _, row in self.rows.values():
            if kind != b'REFR':
                continue
            base, = struct.unpack('<I', row[b'NAME'])
            if base == 0x34 or self.rows[base][0] != b'ACTI':
                continue
            box = np.array(struct.unpack('<6h', self.rows[base][2][b'OBND'])).reshape(2, 3)
            bounds.extend(box + struct.unpack_from('<3f', row[b'DATA']))
        low, high = np.min(bounds, axis=0), np.max(bounds, axis=0)
        self.assertGreater(low[0], -384)
        self.assertGreater(low[1], -1680)
        self.assertLess(high[0], -279.37)
        self.assertEqual(low[2], 0)
        self.assertLess(high[2], 279)
        for x, y in [m.STAND[:2], (-192, -1786), (0, -1786)]:
            self.assertTrue(-528 + 16 <= x <= 480 - 16 and -1824 + 16 <= y <= -1680 - 16)
            self.assertTrue(x + 16 < -123.2 or y + 16 < -1758.2)


if __name__ == '__main__':
    unittest.main()
