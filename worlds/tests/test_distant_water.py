"""Round-trip the generated terrain through a second read of its native shapes."""
import io
import math
import struct
from types import SimpleNamespace
import unittest

import numpy as np

from worlds.crosscountry import distant_water as water, highway, highway_lod, horizon, seaway
from worlds.crosscountry.atlas import CELL


class Water(unittest.TestCase):
    def terrain(self, level, x, y, sample):
        n = level * 32 + 3
        return SimpleNamespace(r=highway_lod.Road(), x0=x*CELL, y0=y*CELL,
                               heights=np.full((n, n), -110, dtype='i2'), water_at=sample)

    def read(self, t, level, x, y):
        raw = horizon.layer(t, level, x, y)
        data = water.N.Data()
        data.read(io.BytesIO(raw))
        root = data.roots[0]
        self.assertEqual(root.translation.as_list(), [x * CELL, y * CELL, 0])
        self.assertEqual(root.children[0].num_properties, 1)
        return root, raw

    def test_dry_tiles_retain_land(self):
        t = self.terrain(4, 0, 0, lambda x, y: None)
        root, raw = self.read(t, 4, 0, 0)
        self.assertEqual(len(root.children), 1)
        del t.water_at
        self.assertEqual(raw, horizon.layer(t, 4, 0, 0))

    def test_switch_individual_cells(self):
        t = self.terrain(4, -8, 12, lambda x, y: 0 if y == 13 else -260 if x == -7 else None)
        root, raw = self.read(t, 4, -8, 12)
        self.assertEqual(len(root.children), 2)
        sea = root.children[1]
        self.assertIsInstance(sea, water.N.BSSegmentedTriShape)
        self.assertEqual(sea.translation.as_list(), root.translation.as_list())
        self.assertEqual(sea.num_segments, 16)
        self.assertEqual(sea.num_properties, 0)
        self.assertEqual(sea.data.num_uv_sets, 0)
        self.assertEqual(sea.data.num_triangles, 14)
        # Inspect the actual 9-byte x86 fields. Parsing the generator's own
        # in-memory ranges cannot catch a wrong index unit or packed stride.
        parts = struct.pack('<I', 16)
        first = 0
        for i in range(16):
            wet = (i % 4 == 1 or i // 4 == 1)
            parts += struct.pack('<BII', 0, first if wet else 0, 2 if wet else 0)
            if wet:
                first += 6
        self.assertEqual(raw.count(parts), 1)
        self.assertNotIn(struct.pack('<3f', *water.ORIGIN), raw)
        z = root.multi_bound.data
        self.assertGreaterEqual(z.position.z + z.extent.z, 0)

    def test_offshore_area_winding_and_bounds(self):
        for level in (4, 8, 16):
            x, y = level, -32 * level
            t = self.terrain(level, x, y, lambda a, b: -260)
            root, _ = self.read(t, level, x, y)
            self.assertEqual(len(root.children), 2)
            child = root.children[1]
            self.assertEqual(type(child), water.N.BSSegmentedTriShape if level == 4 else water.N.NiTriShape)
            self.assertEqual(child.translation.as_list(), root.translation.as_list())
            pts = np.array([v.as_list() for v in child.data.vertices])
            self.assertTrue((pts[:, 2] == -260).all())
            self.assertTrue((pts.min(axis=0)[:2] == 0).all())
            self.assertTrue((pts.max(axis=0)[:2] == level * CELL).all())
            faces = pts[np.array(child.data.get_triangles())]
            cross = np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])
            self.assertTrue((cross[:, 2] > 0).all())
            self.assertEqual(float(cross[:, 2].sum()/2), (level * CELL)**2)
            for point in pts:
                self.assertLessEqual(math.dist(child.data.center.as_list(), point), child.data.radius + .01)

    def test_separate_heights_do_not_form_sloping_water(self):
        t = self.terrain(8, 0, 0, lambda x, y: 0 if y < 4 else 156)
        root, _ = self.read(t, 8, 0, 0)
        self.assertEqual(len(root.children), 3)
        for i, level in enumerate((0, 156)):
            shape = root.children[i+1]
            self.assertEqual(shape.data.num_triangles, 64)
            self.assertEqual({v.z for v in shape.data.vertices}, {level})

    def test_same_rows_as_survey_and_ocean_to_outermost_block(self):
        spans = list(highway.layout())
        at = highway_lod.water_source(spans)
        wet = []
        for span in spans:
            for y in range(span.east//CELL, span.west//CELL):
                row = y - span.middle//CELL
                z = highway.river_level(span.region, row)
                if z is not None:
                    wet.append(y)
                for x in range(-highway.WIDTH, highway.WIDTH):
                    self.assertEqual(at(x, y), z)
                self.assertIsNone(at(highway.WIDTH, y))
        self.assertEqual(sorted(wet), [-64, -63, 124, 125])
        for y in range(spans[-1].east//CELL - seaway.ROWS - 32, spans[-1].east//CELL):
            for x in range(-32, 32):
                self.assertEqual(at(x, y), seaway.SEA)

    def test_reject_ambiguous_or_invalid_inputs(self):
        with self.assertRaises(ValueError):
            water.table(SimpleNamespace(water_at=lambda x, y: 0), 4, 1, 0)
        with self.assertRaises(ValueError):
            water.sheets(((math.nan,) * 4,) * 4)
        with self.assertRaises(ValueError):
            water.sheets(((0,) * 4,) * 3)
