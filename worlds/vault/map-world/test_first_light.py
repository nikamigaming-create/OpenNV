"""Standalone synthetic record, mesh and driver sightline tests. No game files."""
from math import radians
from pathlib import Path
import struct
import tempfile
import unittest

import numpy as np

import first_light as fx
from wastes.plugin_records import body, fields, records


ROOT = Path(__file__).resolve().parent


def read(blob):
    for tag, number, flags, start, length, _ in records(blob):
        yield number, tag, flags, dict(fields(body(blob, flags, start, length)))


def diffuse(raw):
    side = struct.unpack_from('<I', raw, 12)[0]
    pixels = np.frombuffer(raw, 'u1', side * side * 4, offset=128)
    return pixels.reshape(side, side, 4)[:, :, [2, 1, 0, 3]]


class FirstLight(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = tempfile.TemporaryDirectory(dir=ROOT)
        cls.addClassCleanup(scratch.cleanup)
        cls.out = Path(scratch.name)
        cls.stats, cls.refs = fx.made(cls.out, at=(-521, 6000, 14), yaw=-5)
        cls.scenes = {}
        cls.bounds = {}
        for number, tag, _, data in read(cls.stats):
            if tag != b'STAT':
                raise ValueError('Unexpected top-level record')
            model = data[b'MODL'].rstrip(b'\0').decode('ascii').replace('\\', '/')
            raw = (cls.out / 'meshes' / model).read_bytes()
            doc, rebuilt = fx.nif.check(raw)
            if rebuilt != raw:
                raise ValueError('The model did not survive round-trip validation')
            cls.scenes[number] = doc.roots[0]
            cls.bounds[number] = np.reshape(struct.unpack('<6h', data[b'OBND']), (2, 3))

    def test_slots_are_persistent_initially_disabled_and_share_an_origin(self):
        bases = list(read(self.stats))
        refs = list(read(self.refs))
        self.assertEqual([row[0] for row in bases], list(range(0x1001B00, 0x1001B04)))
        self.assertEqual([row[0] for row in refs], list(range(0x1001B10, 0x1001B14)))
        self.assertEqual(len({row[3][b'EDID'] for row in bases + refs}), 8)
        for i, name in enumerate(('Flash', 'Column', 'Crown', 'Dust')):
            _, tag, flags, data = refs[i]
            self.assertEqual((tag, flags), (b'REFR', 0xC00))
            self.assertEqual(data[b'EDID'], f'FCFirstLight{name}Ref\0'.encode())
            self.assertEqual(int.from_bytes(data[b'NAME'], 'little'), bases[i][0])
            np.testing.assert_allclose(struct.unpack('<6f', data[b'DATA']), (-521, 6000, 14, 0, 0, radians(-5)))

    def test_flash_and_road_have_real_independently_switchable_lights(self):
        light, refs = fx.illumination()
        lights, fixed = list(read(light)), list(read(refs))
        self.assertEqual([n for n, *_ in lights], [0x1001B04, 0x1001B05])
        self.assertEqual([n for n, *_ in fixed], [0x1001B14, 0x1001B15])
        for i, ((number, tag, _, data), (_, kind, flags, place)) in enumerate(zip(lights, fixed)):
            self.assertEqual((tag, kind, flags), (b'LIGH', b'REFR', 0xC00))
            self.assertEqual(int.from_bytes(place[b'NAME'], 'little'), number)
            self.assertNotIn(b'MODL', data)
            self.assertNotIn(b'XSCL', place)
            parts = struct.unpack('<iI4BIffIf', data[b'DATA'])
            self.assertEqual((parts[0], parts[2], parts[5], parts[6]), (-1, 255, 0, 0))
            self.assertGreater(parts[3], parts[4])
            self.assertGreater(struct.unpack('<f', data[b'FNAM'])[0], 2.)
            point = np.array(struct.unpack('<6f', place[b'DATA'])[:3])
            if i == 0:
                # cab.py puts the instrument faces 0.632 m ahead of the eye
                # facing south. The cab roof is 0.4 m above it.
                self.assertTrue(161.4 < point[2] < 161.4 + .4*70)
                self.assertTrue(0 < point[1] < .5*70)
                targets = [(0, 35, 126.4), (-13, 44.24, 126.4), (13, 44.24, 126.4),
                           (0, 44.24, 128.15), (90, 47, 130), (-31, 41, 144)]
            else:
                self.assertTrue(900 < point[1] < 1700)
                self.assertGreater(point[2], 170)
                # Two lanes, the first roadside poles, and the near pressure front.
                targets = [(-300, 900, 0), (0, 1426, 0), (0, 2150, 0), (560, 1340, 130)]
            distances = np.linalg.norm(np.asarray(targets) - point, axis=1)
            self.assertLess(distances.max(), .75 * parts[1])

    def test_crown_and_dust_expand_inside_the_drivers_pane(self):
        def projection(number, scale):
            cloud = self.scenes[fx.BASE + number]
            shape, = [s for s in cloud.children if any(getattr(p, 'file_name', b'').endswith(b'Smoke.dds')
                                                       for p in s.properties)]
            x, y, z = scale * np.array([(p.x, p.y, p.z) for p in shape.data.vertices]).T
            z -= 161.4
            # The windshield in cab.windows leans 0.42 units for every unit up.
            u, v = np.array([x, z]) * 57.19 / (4450 + y + .42*z)
            self.assertLess(v.max(), 13.)
            self.assertGreater(u.min(), -28.)
            self.assertLess(u.max(), 36.)
            return np.ptp(u) / 64, v.max()

        stages = [projection(2, s) for s in (.2, .4, .7, 1.)]
        self.assertTrue((np.diff(stages, axis=0) > 0).all())
        self.assertGreater(stages[-1][0], .5)
        self.assertGreater(stages[-1][1], 10.)
        self.assertGreater(projection(3, 1.35)[0], .75)
        # The flash's second pulse can reach 2.86 times its native size.
        # Even then the nearest vertex must be beyond the bonnet.
        nearest = min(v.y for shape in self.scenes[fx.BASE].children for v in shape.data.vertices)
        self.assertGreater(4450 + 2.86*nearest, 171.5)

    def test_pressure_front_advances_through_the_lane_with_transparent_hems(self):
        # Both sides of each ring sample a thin vertical slice of the glare
        # texture. The near and far rims must be at different world depths.
        rings = [row for row in fx.dust().glow if np.ptp(row[2][:, 0]) < .1]
        self.assertEqual(len(rings), 4)
        front = min(rings, key=lambda row: row[0])
        near = np.min(front[1][:, 1])
        self.assertGreater(max(row[1][:, 1].max() for row in rings) - near, 4000)
        self.assertAlmostEqual(4450 + 1.35*near, 1426)
        for _, v, uv, rgba, _ in rings:
            self.assertGreater(np.ptp(v[:, 0]), 3000)
            self.assertTrue(np.all((uv[:, 1] < .02) | (uv[:, 1] > .98)))
            self.assertTrue(np.all((0 <= rgba) & (rgba <= 1)))
            self.assertLess(rgba[0, 3], rgba[len(v)//4, 3])
            # An abrupt edge at the apparent turn of a band reads as a box.
            u = v[:, 0] / (4450 + 1.35*v[:, 1])
            self.assertLess(rgba[np.argmax(u), 3], .1)
            self.assertLess(rgba[np.argmin(u), 3], .1)

    def test_original_materials_and_render_budget(self):
        paths = set()
        count = draws = 0
        for number, scene in self.scenes.items():
            self.assertIsNone(scene.collision_object)
            self.assertIsNone(scene.controller)
            for shape in scene.children:
                draws += 1
                count += len(shape.data.get_triangles())
                props = {type(prop).__name__: prop for prop in shape.properties}
                self.assertEqual(set(props), {'BSShaderNoLightingProperty', 'NiAlphaProperty'})
                path = props['BSShaderNoLightingProperty'].file_name.decode().replace('\\', '/')
                paths.add(path)
                flags = int(props['NiAlphaProperty'].flags)
                self.assertEqual(flags, 0x100D if path.endswith('/Glare.dds') else 0x10ED)
                if number == fx.BASE:
                    self.assertEqual(flags, 0x100D)
                uv = np.array([(p.u, p.v) for p in shape.data.uv_sets[0]])
                self.assertTrue(np.all((0 <= uv) & (uv <= 1)))
        self.assertEqual(paths, {'textures/OpenNV/FirstLight/Smoke.dds', 'textures/OpenNV/FirstLight/Glare.dds'})
        files = [p for p in self.out.rglob('*') if p.is_file()]
        self.assertEqual(len(files), 6)
        self.assertLess(sum(p.stat().st_size for p in files), 750 * 1024)
        self.assertLess(count, 4500)
        self.assertLessEqual(draws, 7)

    def test_driver_sees_front_faces_and_smoke_fits_below_the_cab_roof(self):
        smoke = {}
        for number, scene in self.scenes.items():
            low, high = self.bounds[number]
            for shape in scene.children:
                v = np.array([(p.x, p.y, p.z) for p in shape.data.vertices])
                self.assertTrue(np.all((low <= v) & (v <= high)))
                a, b, c = v[np.array(shape.data.get_triangles())].transpose(1, 0, 2)
                self.assertTrue(np.all(np.cross(b - a, c - a)[:, 1] < 0))
                if any(getattr(p, 'file_name', b'').endswith(b'Smoke.dds') for p in shape.properties):
                    smoke[number] = v
                    # Same pane as the highway ambush, at the nominal driver's eye.
                    depth = 6000 + v[:, 1]
                    self.assertTrue(np.all((v[:, 2] - 161.4) / depth < .251))
                    self.assertTrue(np.all(np.abs(v[:, 0] / depth) < .48))
        stem, cap = smoke[fx.BASE + 1], smoke[fx.BASE + 2]
        self.assertLess(stem[:, 2].min(), 0)
        self.assertGreater(stem[:, 2].max() - cap[:, 2].min(), 120)
        self.assertGreater(np.ptp(cap[:, 0]), 2 * np.ptp(stem[:, 0]))
        self.assertGreater(np.ptp(cap[:, 1]), 400)

    def test_mips_soft_edges_and_warm_core(self):
        for name, raw in fx.textures():
            self.assertEqual((self.out / 'textures' / fx.FOLDER / (name + '.dds')).read_bytes(), raw)
            self.assertEqual(raw[:4], b'DDS ')
            pixels = diffuse(raw)
            side = len(pixels)
            self.assertEqual(struct.unpack_from('<I', raw, 28)[0], side.bit_length())
            self.assertEqual(len(raw), 128 + sum(4 * (side >> i) ** 2 for i in range(side.bit_length())))
            for row in range(0, side, fx.SIDE):
                for col in range(0, side, fx.SIDE):
                    tile = pixels[row:row + fx.SIDE, col:col + fx.SIDE]
                    self.assertFalse(tile[[0, -1], :, 3].any() or tile[:, [0, -1], 3].any())
                    self.assertGreater(tile[:, :, 3].max(), 233)
            if name == 'Smoke':
                core = pixels[fx.SIDE:, :fx.SIDE]
                soot = pixels[:fx.SIDE, :fx.SIDE]
                self.assertGreater(core[core[:, :, 3] > 180, 0].mean(),
                                   soot[soot[:, :, 3] > 180, 0].mean() + 75)
                self.assertGreater(core[core[:, :, 3] > 180, 1].mean(), 175)
            else:
                self.assertGreater((pixels[:, :, 3] < 12).mean(), .35)
                self.assertLess((pixels[:, :, 3] > 220).mean(), .06)

    def test_no_overwrite_even_when_the_last_output_is_occupied(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            out = Path(folder)
            original = out / 'meshes' / fx.FOLDER / 'Dust.nif'
            original.parent.mkdir(parents=True)
            original.write_bytes(b'untouched')
            with self.assertRaises(FileExistsError):
                fx.made(out)
            self.assertEqual(original.read_bytes(), b'untouched')
            self.assertEqual([p for p in out.rglob('*') if p.is_file()], [original])
            with self.assertRaises(ValueError):
                fx.made(out, at=(0, float('nan'), 0))


if __name__ == '__main__':
    unittest.main()
