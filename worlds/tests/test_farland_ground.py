"""The far ground keeps to the real one, has no holes, and looks up. Needs no game: python -m unittest worlds.tests.test_farland_ground"""
import struct
import unittest

import numpy as np

from worlds.farland import ground, survey


def hills(side, seed=3):
    """A rough square of ground with a cliff in it."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[:side + 1, :side + 1] / 16
    return 300 * np.sin(x / 2) * np.cos(y / 3) + 40 * np.sin(x * 3 + y) + rng.normal(0, 6, x.shape) + 500 * (x > 4.1)


def land(water=None, squares=(-6, -4, 6, 4)):
    west, south, east, north = squares
    shape = (north - south) * survey.SIDE + 1, (east - west) * survey.SIDE + 1
    y, x = np.indices(shape) / 32
    heights = (400 * np.sin(x) * np.cos(y / 2)).astype('f4')
    return survey.Survey('Here', west, south, heights, {0x357ba: np.full(shape, 255, 'u1')}, np.full((*shape, 3), 255, 'u1'), water or {})


def drawn_heights(points, triangles, side):
    """The height of a mesh at every point of its lattice, and how many triangles lie over each half step in between."""
    at, over = np.full((side + 1, side + 1), np.nan), np.zeros((side, side), int)
    for a, b, c in points[triangles]:
        low, high = np.minimum(np.minimum(a, b), c)[:2].astype(int), np.maximum(np.maximum(a, b), c)[:2].astype(int)
        y, x = np.mgrid[low[1]:high[1] + 1, low[0]:high[0] + 1]
        whole = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(whole) < 1e-9:
            continue
        for shift, target in ((0, at), (.3, over)):
            px, py = x + shift, y + shift / 3
            v = ((px - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (py - a[1])) / whole
            w = ((b[0] - a[0]) * (py - a[1]) - (px - a[0]) * (b[1] - a[1])) / whole
            inside = (v >= -1e-9) & (w >= -1e-9) & (v + w <= 1 + 1e-9)
            if target is at:
                at[y[inside], x[inside]] = (a[2] + v * (b[2] - a[2]) + w * (c[2] - a[2]))[inside]
            else:
                inside &= (x < side) & (y < side)
                over[y[inside], x[inside]] += 1
    return at, over


class Mesh(unittest.TestCase):
    def test_keeps_to_the_ground_without_holes(self):
        for allowed, widest in ((0, 128), (10, 8), (40, 128), (1e9, 16)):
            heights = hills(64)
            points, triangles = ground.mesh(heights, allowed, widest)
            solid = np.c_[points, heights[points[:, 1], points[:, 0]]].astype(float)
            at, over = drawn_heights(solid, triangles, 64)
            self.assertLessEqual(np.abs(at - heights).max(), 2 * allowed + 1e-6)
            self.assertTrue((over == 1).all())

    def test_every_triangle_looks_up_and_none_is_empty(self):
        points, triangles = ground.mesh(hills(64), 5, 32)
        a, b, c = (points[triangles[:, i]].astype(float) for i in range(3))
        across = (b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]
        self.assertGreater(across.min(), 0)
        self.assertEqual(across.sum(), 2 * 64 * 64)

    def test_no_triangle_is_wider_than_it_may_be(self):
        points, triangles = ground.mesh(np.zeros((65, 65)), 10, 8)
        corners = points[triangles]
        self.assertLessEqual(np.ptp(corners, axis=1).max(), 8)


class Tiles(unittest.TestCase):
    def test_come_in_whole_families_and_leave_none_out(self):
        country = ground.Country(land())
        edge = country.edge
        for size in ground.SIZES:
            places = {(column, row) for kind, column, row in country.tiles() if kind is size}
            self.assertTrue({(x // size.squares * size.squares, y // size.squares * size.squares) for x in range(-6, 6) for y in range(-4, 4)} <= places)
            if size is not ground.SIZES[-1]:
                wide = 2 * size.squares
                self.assertLessEqual({(x // wide * wide, y // wide * wide) for x, y in places}, {(x, y) for kind, x, y in country.tiles() if kind.squares == wide})
                families = {(x // wide * wide, y // wide * wide) for x, y in places}
                self.assertEqual(places, {(x + i, y + j) for x, y in families for i in (0, size.squares) for j in (0, size.squares)})
            self.assertTrue(all(-edge <= x < edge and -edge <= y < edge for x, y in places))

    def test_the_settings_reach_every_corner(self):
        """The game lays the tiles out from the south-west corner, as far as the third number says. Short of that the land ends in the sky."""
        for squares in ((-6, -4, 6, 4), (-8, -8, 8, 8), (-22, -9, 22, 9)):
            country = ground.Country(land(squares=squares))
            smallest, largest, reach, west, south, east, north, _ = struct.unpack('<3I4hI', country.settings())
            self.assertEqual((smallest, largest), (4, 16))
            self.assertEqual((west + reach - 1, south + reach - 1), (east, north))
            self.assertTrue(all(west <= x and x + size.squares - 1 <= east and south <= y and y + size.squares - 1 <= north for size, x, y in country.tiles()))

    def test_real_ground_is_kept_inside_the_land(self):
        here = land()
        country = ground.Country(here)
        x, y = (country.edge + here.west) * survey.SIDE, (country.edge + here.south) * survey.SIDE
        high, wide = here.heights.shape
        np.testing.assert_allclose(country.heights[y:y + high, x:x + wide], here.heights, atol=1e-3)

    def test_far_ground_is_the_real_ground_within_the_error_of_its_size(self):
        country = ground.Country(land())
        for size in ground.SIZES:
            side = size.squares * survey.SIDE
            points, triangles, first = ground.drawn(country, size, 0 if size.squares < 16 else -16, 0)
            inner = triangles[(triangles < first).all(1)]
            at, over = drawn_heights(points.astype(float) / (survey.STEP, survey.STEP, 1), inner, side)
            real = country.heights[country.at(0 if size.squares < 16 else -16, 0, size.squares)]
            if size is ground.SIZES[0]:
                self.assertLessEqual((at - real).max(), .01 - ground.SUNK)
                self.assertLessEqual((real - at).max(), 4 * size.error + ground.SUNK)
            else:
                self.assertLessEqual(np.abs(at - real).max(), 2 * size.error + .01)
            self.assertTrue((over == 1).all())

    def test_cliffs_stand_on_the_mountains_beyond_and_never_in_the_land(self):
        country = ground.Country(land())
        found = list(country.crags({7: ('STAT', min(ground.CLIFFS)), 8: ('STAT', 'a mug')}))
        self.assertGreater(len(found), 10)
        for base, x, y, z, _, _ in found:
            self.assertEqual(base, 7)
            self.assertTrue(abs(x) > 6 * survey.CELL or abs(y) > 4 * survey.CELL)
            at = country.edge * survey.SIDE
            self.assertAlmostEqual(z, country.heights[round(y / survey.STEP) + at, round(x / survey.STEP) + at] - ground.CLIFF_SUNK, delta=.01)

    def test_file_reads_back(self):
        import io
        from worlds import nif_shapes
        for water in (None, {(x, y): -50. for x in range(-6, 6) for y in range(-4, 4)}):
            country = ground.Country(land(water))
            size = ground.SIZES[0]
            points, triangles, _ = ground.drawn(country, size, 0, 0)
            shapes = nif_shapes.read_stream(io.BytesIO(ground.encode(country, size, 0, 0, (b'textures\\a.dds', b'textures\\b.dds'))))
            self.assertEqual(len(shapes), 2 if water else 1)
            np.testing.assert_allclose(shapes[0]['raw'][0], points, atol=1e-3)
            self.assertEqual(len(shapes[0]['t']), len(triangles))
            self.assertEqual(shapes[0]['mat']['tex'][:2], ['Data\\textures\\a.dds', 'Data\\textures\\b.dds'])

    def test_pictures_are_as_fine_as_those_of_the_modded_mojave(self):
        self.assertEqual([size.picture >= fine for size, fine in zip(ground.SIZES, (512, 256, 256))], [True] * 3)


if __name__ == '__main__':
    unittest.main()
