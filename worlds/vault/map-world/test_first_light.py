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
