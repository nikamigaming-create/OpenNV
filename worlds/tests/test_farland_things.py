"""What stands far off is what one finds on arrival, in its own pictures. Needs no game: python -m unittest worlds.tests.test_farland_things"""
import io
import struct
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np
from PIL import Image

from worlds import nif_shapes
from worlds.crosscountry.records import group, rec, sub
from worlds.farland import make, models, survey, things


class Shelf:
    """A shelf with one red and green picture on it."""
    def read(self, name):
        if name != 'wall.dds':
            return None
        picture = np.zeros((64, 64, 4), 'u1')
        picture[:32], picture[32:] = (200, 0, 0, 255), (0, 200, 0, 255)
        raw = io.BytesIO()
        Image.fromarray(picture).save(raw, format='DDS')
        return raw.getvalue()


def wall(wide, high, repeats=1, cut=False):
    """A wall that looks south."""
    points = np.array([(0, 0, 0), (wide, 0, 0), (wide, 0, high), (0, 0, high)], 'f4')
    uv = np.array([(0, 1), (1, 1), (1, 0), (0, 0)], 'f4') * repeats
    return models.Part(points, np.tile(np.array((0, -1, 0), 'f4'), (4, 1)), uv, np.ones((4, 4), 'f4'), np.array([(0, 1, 2), (0, 2, 3)]), 'wall.dds', cut)


def land(rows):
    flat = np.zeros((129, 129), 'f4')
    return survey.Survey('Here', 0, 0, flat, {}, np.zeros((129, 129, 3), 'u1'), {}, rows)


LOOKS = {1: ('STAT', 'house'), 2: ('STAT', 'mug'), 3: ('STAT', 'post')}
MODELS = {'house': models.Model((wall(800, 400, 3),)), 'mug': models.Model((wall(10, 10),)), 'post': models.Model((wall(100, 200),))}


class Dressed(unittest.TestCase):
    def test_a_billboard_has_its_own_poster_from_afar(self):
        swap = struct.pack('<II', 1, 5) + b'BB:13' + struct.pack('<Ii', 9, 1)
        plugin = rec('TES4', 0, b'') + group('TXST', 0, rec('TXST', 9, sub('TX00', b'Boards\\Cafe.dds\0'))) + group(
            'STAT', 0, rec('STAT', 1, sub('MODL', b'board.nif\0')) + rec('STAT', 2, sub('MODL', b'board.nif\0') + sub('MODS', swap)))
        worn = survey.dressed(survey.bases(plugin, ()), plugin, ())
        self.assertEqual(worn[1], ('STAT', 'board.nif'))
        kind, name = worn[2]
        model, other = name.split('|')
        self.assertEqual((kind, model), ('STAT', 'board.nif'))
        shape, picture, relief = other.split('=')
        self.assertEqual((shape, picture.lower(), relief), ('BB:13', 'boards\\cafe.dds', ''))


class Switched(unittest.TestCase):
    def test_a_detour_board_stands_from_afar_without_giving_either_direction(self):
        from worlds.crosscountry.records import ESP, SELF

        first, second, blank = (SELF + n for n in (0x110a, 0x110c, 0x1110))
        looks = {base: ('STAT', f'board.nif|front={paint}=') for base, paint in
                 ((first, 'left.dds'), (second, 'right.dds'), (blank, 'blank.dds'))}
        here = land([])
        at = (100., 200., 10., (0., 0., 1.), 1.)
        here.switched = [(7, 0, (first, *at)), (7, 1, (second, *at))]
        self.assertEqual(make.shared_things(ESP, here, looks), [(blank, *at)])
        for other in ((8, 1, (second, *at)), (7, 0, (second, *at)),
                      (7, 1, (second, 102., *at[1:])), (7, 1, (second, *at[:-1], 2.))):
            with self.subTest(other=other):
                here.switched[1] = other
                self.assertEqual(make.shared_things(ESP, here, looks), [])

    def test_every_authored_detour_board_has_one_far_board_at_its_post(self):
        from worlds.crosscountry import signs, switches
        from worlds.crosscountry.atlas import REGIONS
        from worlds.crosscountry.records import ESP, SELF

        blank = SELF + signs.BLANK_DETOUR
        looks = {SELF + n: ('STAT', f'board.nif|front={n}.dds=') for n in (*signs.DETOUR, signs.BLANK_DETOUR)}
        for region in REGIONS:
            here = land([])

            def sign(base, x, y, yaw, extra):
                if base in signs.DETOUR:
                    parent, way = struct.unpack_from('<II', extra, 6)
                    here.switched.append((parent, way, (SELF + base, x, y, -4., (0., 0., yaw), 1.)))

            terrain = SimpleNamespace(r=region, route=lambda y, low, alt=False: (1000. * alt, 0.),
                                      ground=lambda x, y: 0.)
            scene = SimpleNamespace(r=region, terrain=terrain, fixed=bytearray(), sign=sign, stat=lambda *a, **kw: None)
            for half in (0, 1):
                for alt in (False, True):
                    switches.closure(scene, half, alt)

            self.assertEqual(len(here.switched), 8)
            here.things = make.shared_things(ESP, here, looks)
            visible = things.standing(here, looks, {looks[blank][1]: models.Model((wall(320, 246),))})
            self.assertCountEqual([row[1:] for row in here.things],
                                  {thing[1:] for _, _, thing in here.switched})
            self.assertEqual(len(visible), 4)
            self.assertEqual({name for name, *_ in visible}, {looks[blank][1]})

    def test_only_what_stands_there_either_way_shows_from_far(self):
        looks = {1: ('STAT', 'sign'), 2: ('STAT', 'sign'), 3: ('STAT', 'wreck')}
        at, upright = (100., 200., 10.), (0., 0., 1.)
        post = lambda base, x=0.: (base, at[0] + x, *at[1:], upright, 1.)
        self.assertEqual(survey.either_way([(7, 0, post(1)), (7, 1, post(2))], looks), [post(2)])
        self.assertEqual(survey.either_way([(7, 0, post(1)), (8, 1, post(2))], looks), [], 'two switches may both be off')
        self.assertEqual(survey.either_way([(7, 0, post(1)), (7, 1, post(2, 400.))], looks), [], 'not the same spot')
        self.assertEqual(survey.either_way([(7, 0, post(1)), (7, 1, post(3))], looks), [], 'not the same thing')


class Files(unittest.TestCase):
    def written(self, rows):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        here = land(rows)
        things.write(here, things.standing(here, LOOKS, MODELS), MODELS, Shelf(), folder)
        blocks = folder / 'meshes/landscape/lod/Here/blocks'
        return folder, {path.name: nif_shapes.read_stream(io.BytesIO(path.read_bytes())) for path in blocks.glob('*.nif')}

    def test_a_far_thing_stands_as_the_near_one_does(self):
        turn = .3, .1, 1.2
        _, files = self.written([(1, 5000., 6000., 70., turn, 1.5)])
        shape, = files['Here.Level4.X0.Y0.nif']
        x, y, z = -np.array(turn)
        around = [np.array(rows) for rows in (((1, 0, 0), (0, np.cos(x), -np.sin(x)), (0, np.sin(x), np.cos(x))),
                                             ((np.cos(y), 0, np.sin(y)), (0, 1, 0), (-np.sin(y), 0, np.cos(y))),
                                             ((np.cos(z), -np.sin(z), 0), (np.sin(z), np.cos(z), 0), (0, 0, 1)))]
        expected = MODELS['house'].parts[0].points @ (around[0] @ around[1] @ around[2]).T * 1.5 + (5000, 6000, 70)
        found = np.unique(np.round(shape['v'], 1), axis=0)
        np.testing.assert_allclose(found, np.unique(np.round(expected, 1), axis=0), atol=.11)

    def test_landmarks_reach_further_than_other_things_and_small_ones_are_left_out(self):
        _, files = self.written([(1, 100., 100., 0., (0, 0, 0), 1.), (3, 9000., 100., 0., (0, 0, 0), 1.), (2, 50., 50., 0., (0, 0, 0), 1.)])
        self.assertEqual(set(files), {'Here.Level4.X0.Y0.nif', 'Here.Level4.High.X0.Y0.nif'})
        self.assertEqual(len(files['Here.Level4.X0.Y0.nif'][0]['t']), 4)
        self.assertEqual(len(files['Here.Level4.High.X0.Y0.nif'][0]['t']), 2)

    def test_what_hangs_high_shows_as_far_as_a_landmark(self):
        """The deck of a bridge is made of short pieces, and without them its towers would stand alone."""
        on_the_ground, overhead = ((3, 100, 100, high, (0, 0, 0), 1) for high in (0, 600))
        self.assertEqual(len(self.written([on_the_ground])[1]), 1)
        self.assertEqual(len(self.written([overhead])[1]), 2)

    def test_a_small_thing_shows_once_it_is_scaled_up(self):
        _, files = self.written([(2, 50., 50., 0., (0, 0, 0), 9.)])
        self.assertEqual(len(files['Here.Level4.X0.Y0.nif'][0]['t']), 2)

    def test_a_file_that_is_too_full_still_shows_everything(self):
        with mock.patch.object(things, 'MOST', 500):
            bumpy = models.Model(tuple(wall(100 + n, 200) for n in range(20)))
            with mock.patch.dict(MODELS, post=bumpy):
                _, files = self.written([(3, 1000. * n, 100., 0., (0, 0, 0), 1.) for n in range(15)])
        shape, = files['Here.Level4.X0.Y0.nif']
        self.assertLessEqual(len(shape['v']), 500)
        self.assertEqual({int(x // 1000) for x in shape['v'][:, 0]}, set(range(15)))

    def test_a_repeated_picture_looks_as_it_does_near_by(self):
        folder, files = self.written([(1, 0., 0., 0., (0, 0, 0), 1.)])
        sheet = np.asarray(Image.open(folder / 'textures/landscape/lod/Here/blocks/Here.Buildings.dds').convert('RGBA'), int)
        shape, = files['Here.Level4.X0.Y0.nif']
        corners, uv = shape['v'][shape['t']], shape['uv'][shape['t']]
        for share in ((.6, .2, .2), (.1, .5, .4), (.3, .1, .6), (.2, .7, .1)):
            for spot, place in zip(np.tensordot(share, corners, (0, 1)), np.tensordot(share, uv, (0, 1))):
                down = (1 - spot[2] / 400) * 3 % 1
                if min(abs(down - edge) for edge in (0, .5, 1)) < .08:
                    continue
                u, v = (place * len(sheet)).astype(int)
                self.assertEqual(sheet[v, u, :2].argmax(), int(down > .5))


class Sheet(unittest.TestCase):
    def test_pictures_lie_side_by_side(self):
        many = {str(n): models.Model((wall(40 * (n + 1), 30 * (n + 1), 1 + n % 5, cut=n % 2 > 0),)) for n in range(40)}
        sheet = things.Sheet(many, dict.fromkeys(many, 1.), Shelf())
        taken = np.zeros((sheet.size, sheet.size), int)
        for x, y, side in sheet.places.values():
            self.assertEqual((x % side, y % side), (0, 0))
            taken[y:y + side, x:x + side] += 1
        self.assertEqual(taken.max(), 1)

    def test_it_never_outgrows_the_largest_sheet(self):
        many = {str(n): models.Model((models.Part(*wall(9000, 9000).rows(), f'wall{n}.dds', False),)) for n in range(300)}
        sheet = things.Sheet(many, dict.fromkeys(many, 1.), Shelf())
        self.assertLessEqual(sheet.size, things.SHEET)

    def test_a_few_pictures_too_many_do_not_take_four_times_the_memory(self):
        """A sheet twice as wide is for a land that needs it, and not for one that would be a little coarser without it."""
        for count, size in ((60, 4096), (70, 4096), (900, 8192)):
            many = {str(n): models.Model((models.Part(*wall(2000, 2000).rows(), f'wall{n}.dds', False),)) for n in range(count)}
            self.assertEqual(things.Sheet(many, dict.fromkeys(many, 1.), Shelf()).size, size)


class Far(unittest.TestCase):
    def test_thinning_keeps_the_largest_faces(self):
        corners = np.array([(0, 0, 0), (1, 0, 0), (0, 1, 0), (9, 0, 0), (0, 9, 0)], dtype=float)
        faces = np.array([(0, 1, 2), (0, 3, 4)])
        np.testing.assert_array_equal(models.largest(corners, faces, 1), [1])
        np.testing.assert_array_equal(models.largest(corners, faces, 2), [0, 1])

    def test_a_bush_becomes_two_crossed_pictures_of_itself(self):
        rng = np.random.default_rng(2)
        leaves = []
        for _ in range(200):
            leaf = wall(30, 30, cut=True)
            leaves.append(models.Part(leaf.points + rng.uniform((-60, -60, 0), (30, 60, 90)).astype('f4'), *leaf.rows()[1:], 'wall.dds', True))
        red = Image.new('RGBA', (8, 8), (180, 20, 20, 255))
        red.paste((0, 0, 0, 0), (0, 0, 4, 8))   # half of each leaf is a hole
        far = models.far_model('bush.nif', leaves, lambda name: red)
        self.assertEqual(len(far.parts[0].triangles), 8)
        self.assertEqual(far.drawn.shape, (models.PLANT, 2 * models.PLANT, 4))
        self.assertGreater((far.drawn[:, :models.PLANT, 3] > 128).mean(), .3)
        self.assertGreater(far.drawn[..., 0].max(), 170)

    def test_a_truck_that_wears_a_picture_with_holes_stays_a_truck(self):
        """Its picture may have holes, but hardly has any, and two crossed pictures would be no truck."""
        boxes = [models.Part(wall(400, 200).points + np.array((0, side * 10, 0), 'f4'), *wall(400, 200).rows()[1:], 'wall.dds', True) for side in range(60)]
        paint = Image.new('RGBA', (16, 16), (90, 80, 70, 255))
        paint.paste((0, 0, 0, 0), (0, 0, 16, 2))
        self.assertIsNone(models.far_model('truck.nif', boxes, lambda name: paint).drawn)

    def test_a_far_model_of_the_game_gets_the_colour_of_the_real_one(self):
        """The plaster of the game's far houses is three times as bright as the houses are."""
        dark, bright = (57, 44, 31), (168, 153, 109)
        paint = {'wall.dds': Image.new('RGBA', (8, 8), (*dark, 255)), 'far.dds': Image.new('RGBA', (8, 8), (*bright, 255))}
        stand_in = models.Part(*wall(800, 400).rows(), 'far.dds', False)
        tinted, = models._tinted([stand_in], [wall(800, 400)], paint.get)
        np.testing.assert_allclose(tinted.colours[:, :3] * bright, [dark] * 4, atol=.5)
        np.testing.assert_array_equal(tinted.colours[:, 3], 1)

    def test_a_wall_with_dark_corners_is_as_bright_from_afar(self):
        points = np.array([(0, 0, 0), (100, 0, 0), (100, 0, 100), (0, 0, 100), (50, 0, 50)], 'f4')
        paint = np.ones((5, 4), 'f4')
        paint[:4, :3] = .3
        row = lambda p, c, t: models.Part(p, np.tile((0., -1, 0), (len(p), 1)).astype('f4'), p[:, ::2] / 100, c, np.array(t, 'i4'), 'wall.dds', False)
        real = row(points, paint, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)])
        few = row(points[:4], paint[:4], [(0, 1, 2), (0, 2, 3)])
        np.testing.assert_allclose(models._painted(models._as_bright(few, real)), models._painted(real), rtol=.01)

    def test_a_far_model_of_the_game_steps_in_only_where_it_saves_a_lot(self):
        row = [models.Part(wall(400, 200).points + np.array((0, side * 60, 0), 'f4'), *wall(400, 200).rows()[1:], 'wall.dds', False) for side in range(2000)]
        game = [models.Part(*part.rows(), 'far.dds', False) for part in row]
        paint = {'wall.dds': Image.new('RGBA', (8, 8), (90, 80, 70, 255)), 'far.dds': Image.new('RGBA', (8, 8), (90, 80, 70, 255))}.get
        for stand_in, used in ((game[:200], 'far.dds'), (game[:1800], 'wall.dds')):
            self.assertEqual({part.picture for part in models.far_model('row.nif', row, paint, stand_in).parts}, {used})

    def test_a_tree_of_single_leaves_keeps_its_crown(self):
        rng = np.random.default_rng(4)
        leaves = [models.Part(wall(12, 12).points + rng.uniform((-90, -90, 0), (90, 90, 300)).astype('f4'), *wall(12, 12).rows()[1:], 'wall.dds', False) for _ in range(150)]
        far = models.far_model('tree.nif', leaves, lambda name: Image.new('RGBA', (8, 8), (30, 90, 20, 255)))
        self.assertEqual(len(far.parts[0].triangles), 8)
        self.assertGreater(far.size, 190)

    def test_a_road_with_worn_edges_stays_a_road(self):
        side = 30                               # far more squares than a far model may have
        y, x = np.mgrid[:side + 1, :side + 1].reshape(2, -1).astype('f4')
        points = np.c_[x * 34, y * 20, np.zeros_like(x)]
        corner = np.arange(side * (side + 1)).reshape(side, -1)[:, :-1].reshape(-1)
        triangles = np.r_[np.c_[corner, corner + 1, corner + side + 2], np.c_[corner, corner + side + 2, corner + side + 1]]
        part = models.Part(points, np.tile(np.array((0, 0, 1), 'f4'), (len(x), 1)), np.c_[x, y] / side, np.ones((len(x), 4), 'f4'), triangles, 'wall.dds', True)
        far = models.far_model('road.nif', [part], None)
        self.assertIsNone(far.drawn)
        self.assertGreater(far.area(), .95 * models.area(part).sum())

    def test_a_dense_model_keeps_its_size_in_few_triangles(self):
        side = np.linspace(0, 1, 60)
        u, v = np.meshgrid(side, side)
        points = np.stack((600 * u, 0 * u, 300 * v), 2).reshape(-1, 3)
        at = np.arange(3600).reshape(60, 60)
        faces = np.concatenate([np.stack(rows, 2).reshape(-1, 3) for rows in ((at[:-1, :-1], at[:-1, 1:], at[1:, 1:]), (at[:-1, :-1], at[1:, 1:], at[1:, :-1]))])
        part = models.Part(points.astype('f4'), np.tile((0., -1, 0), (3600, 1)), np.stack((u, 1 - v), 2).reshape(-1, 2), np.ones((3600, 4)), faces, 'wall.dds', False)
        far = models.far_model('wall.nif', [part], None)
        self.assertLessEqual(sum(len(part.triangles) for part in far.parts), 2.5 * models.wanted(600))
        self.assertAlmostEqual(far.size, 600, delta=1)


if __name__ == '__main__':
    unittest.main()
