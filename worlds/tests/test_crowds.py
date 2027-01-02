"""Plants that stand in crowds: they become few and light, and stay where they were. Everything else comes out as before."""
import math
import struct
import tempfile
import time
import unittest
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

from worlds.classic import blocks, crowds, nif
from worlds.crosscountry.records import P, children, group, rec, ref, sub
from worlds.plugin_records import body, fields, records

LEAF, STRAW, PLANK = (nif.Skin(f'textures\\{name}.dds', 'textures\\flat.dds', alpha=alpha) for name, alpha in (('leaf', 100), ('straw', 100), ('plank', -1)))
CROP, HEDGE, RARE, ASKED, SHED = range(0x1002000, 0x1002005)
WORLD, SQUARES, PIECES, SCRIPT = 0x1001000, 0x1001100, 0x1010000, 0x1001001
FAR_AWAY = 12                                   # a square whose surroundings no crowd reaches


def leaves(skin, many, long, wide, high, sheets=9, both=False, seed=1, stem=.8):
    """Bent leaves that hang about a stem, or stand on the ground if there is no ``stem``."""
    chance, rows = np.random.default_rng(seed), []
    for n in range(many):
        along, turn = np.linspace(0, 1, sheets + 1), chance.uniform(0, 2 * math.pi)
        out, up = along * wide * chance.uniform(.6, 1), (n + .5) / many * high * stem + np.sin(along * 2.4) * high * (1 - stem)
        side = np.array([-math.sin(turn), math.cos(turn), 0]) * long / 2
        middle = np.c_[out * math.cos(turn), out * math.sin(turn), up]
        v = np.concatenate((middle - side, middle + side))
        t = np.array([row for k in range(sheets) for row in ((k, k + 1, k + sheets + 2), (k, k + sheets + 2, k + sheets + 1))])
        rows.append((v, t, np.c_[np.tile(along, 2), np.repeat([0, 1], sheets + 1)]))
    first = np.arange(many) * len(rows[0][0])
    v, t, uv = np.concatenate([row[0] for row in rows]), np.concatenate([row[1] + start for row, start in zip(rows, first)]), np.concatenate([row[2] for row in rows])
    n = np.tile([0., 0., 1.], (len(v), 1))
    if both:
        v, n, uv, t = np.concatenate((v, v)), np.concatenate((n, -n)), np.concatenate((uv, uv)), np.concatenate((t, t[:, ::-1] + len(v)))
    return nif.Mesh(skin, v.astype('f4'), n.astype('f4'), uv.astype('f4'), np.ones((len(v), 4), 'f4'), t.astype('i4'))


def wall(skin, size):
    v = np.array([(0, 0, 0), (size, 0, 0), (size, 0, size), (0, 0, size)], 'f4')
    return nif.Mesh(skin, v, np.tile([0, -1, 0], (4, 1)).astype('f4'), v[:, [0, 2]] / size, np.ones((4, 4), 'f4'), np.array([(0, 1, 2), (0, 2, 3)], 'i4'))


def spread(base, many, seed, sides=5):
    """Copies all over some squares, each turned and a little larger or smaller than the next."""
    chance = np.random.default_rng(seed)
    places = np.c_[chance.uniform(200, sides * 4096 - 200, (many, 2)), chance.uniform(0, 90, many)]
    return [(base, tuple(place), float(yaw), round(float(scale), 3)) for place, yaw, scale in zip(places, chance.uniform(0, 360, many), chance.uniform(.85, 1.2, many))]


class Land:
    """A land on disk, and what comes of it when it is joined as the builders do it."""

    def __init__(self, folder, models, things, asked=()):
        self.folder, self.things = Path(folder), things
        (self.folder / 'meshes').mkdir()
        for base, raw in models.items():
            (self.folder / f'meshes/{base:x}.nif').write_bytes(raw)
        loose = defaultdict(bytes)
        for number, (base, spot, yaw, scale) in enumerate(things):
            loose[int(spot[0] // 4096), int(spot[1] // 4096)] += ref(PIECES + number, base, spot, yaw, scale=scale)
        cells = b''.join(rec('CELL', SQUARES + n, sub('DATA', b'\0') + sub('XCLC', P('<iiI', *at, 0))) + children(SQUARES + n, 9, loose[at]) for n, at in enumerate(sorted(loose)))
        land = rec('WRLD', WORLD, sub('EDID', 'Here')) + group(WORLD, 1, group(P('<hh', 0, 0), 4, group(P('<hh', 0, 0), 5, cells)))
        stats = b''.join(rec('STAT', base, sub('EDID', f'Model{base:x}') + sub('MODL', f'{base:x}.nif')) for base in models)
        (self.folder / 'land.esp').write_bytes(rec('TES4', 0, sub('HEDR', P('<fII', 1.34, 2 * len(things), 0x20000)) + sub('MAST', 'FalloutNV.esm') + sub('DATA', bytes(8))) + group('STAT', 0, stats)
                                               + group('SCPT', 0, rec('SCPT', SCRIPT, b''.join(sub('SCRO', number) for number in asked))) + group('WRLD', 0, land))

    def join(self, name):
        """Joins the land into a folder of that name. No game is here, so the masters are empty."""
        into = self.folder / name
        master = SimpleNamespace(named=lambda kind: ())
        with mock.patch.object(blocks, 'home', lambda plugin: SimpleNamespace(sources=(master,), games=())), mock.patch.object(blocks, 'ProcessPoolExecutor', ThreadPoolExecutor), mock.patch('builtins.print'):
            blocks.join(self.folder, 'land.esp', ['Here'], into)
        return into

    def standing(self, into):
        """(number, model, spot, yaw, scale) of everything that stands in a plugin."""
        raw, models, found = (into / 'land.esp').read_bytes(), {}, []
        for tag, number, flags, at, size, _ in records(raw):
            said = dict(fields(body(raw, flags, at, size)))
            if tag == b'STAT':
                models[number] = said[b'MODL'].rstrip(b'\0').decode()
            elif tag == b'REFR':
                x, y, z, _, _, yaw = struct.unpack('<6f', said[b'DATA'])
                found.append((number, models[struct.unpack('<I', said[b'NAME'])[0]], (x, y, z), yaw, struct.unpack('<f', said.get(b'XSCL', P('<f', 1)))[0]))
        return found

    def raw(self, into, model):
        file = into / 'meshes' / model
        return (file if file.is_file() else self.folder / 'meshes' / model).read_bytes()

    def asks(self, into, other=()):
        """Pieces, triangles and bytes of blocks in the squares that are loaded at once, without the ``other`` models."""
        here = Counter(model for _, model, spot, _, _ in self.standing(into) if spot[0] < 5 * 4096 and model not in other)
        pieces = triangles = memory = 0
        for model, many in here.items():
            raw = self.raw(into, model)
            pieces += many * nif.drawn(raw)
            triangles += many * sum(len(mesh.t) for mesh in nif.read(raw).meshes)
            memory += blocks.weigh(raw).memory * many * ('blocks' in model)
        return pieces, triangles, memory


def files(into):
    return {str(path.relative_to(into)): path.read_bytes() for path in into.rglob('*') if path.is_file()}


def crop():
    """A rich plant as the old farm has it: one shape of 2,538 triangles."""
    return leaves(LEAF, 141, 9, 55, 142)


def corn(turn=0., apart=False):
    """Three thin stalks, each with a dozen bent leaves, a flower head of crossing cards and a few specks. All is one shape, or the
    stalks are a shape ``apart``."""
    chance, stalks, parts = np.random.default_rng(5), [], []

    def strip(middle, side):
        """A band along a line, as wide as ``side`` at each of its points."""
        n = len(middle)
        parts.append((np.concatenate((middle - side, middle + side)), np.c_[np.tile(np.linspace(0, 1, n), 2), np.repeat([0, 1], n)], np.array([row for k in range(n - 1) for row in ((k, k + 1, k + n + 1), (k, k + n + 1, k + n))])))
    for x, y, high in ((0, 0, 128), (16, 5, 122), (6, 17, 118)):
        ring = np.linspace(0, 2 * math.pi, 7)[:6]
        up = np.linspace(0, high, 9)
        stalk = lambda z: np.array([x + .04 * z, y, z])
        v = np.array([stalk(z) + (math.cos(a), math.sin(a), 0) for z in up for a in ring])
        stalks.append((v, np.array([(abs(a - math.pi) / math.pi, z / high) for z in up for a in ring]), np.array([row for k in range(8) for a in range(6) for b in [(a + 1) % 6] for row in ((6 * k + a, 6 * k + b, 6 * k + 6 + b), (6 * k + a, 6 * k + 6 + b, 6 * k + 6 + a))])))
        for n in range(12):
            way, long, along = n * 2.4 + chance.uniform(-.3, .3), chance.uniform(24, 38), np.linspace(0, 1, 5 + n % 7)[:, None]
            out, over = np.array([math.cos(way), math.sin(way), 0]), np.array([-math.sin(way), math.cos(way), 0])
            strip(stalk(20 + 7.5 * n) + out * along * long + np.array([0, 0, 1]) * np.sin(along * 2.6) * 12, over * (1 + 2 * np.sin(along * 3)))
        for n in range(90):
            way, lean = chance.uniform(0, math.pi), chance.uniform(-.5, .5, 2)
            middle = stalk(high) + np.linspace(-1, 1, 4)[:, None] * np.array([*lean * 4, 7]) + (0, 0, 4)
            strip(middle, np.array([math.cos(way), math.sin(way), 0]) * 2.5)
        for n in range(20):
            strip(stalk(chance.uniform(10, high)) + np.array([[0, 0, 0], [.8, 0, .8]]), np.array([0, .5, 0]))
    made = []
    for skin, some in ((STRAW, stalks), (LEAF, parts)) if apart else ((LEAF, stalks + parts),):
        first = np.cumsum([0] + [len(part[0]) for part in some])
        v, t = np.concatenate([part[0] for part in some]), np.concatenate([part[2] + start for part, start in zip(some, first)])
        v[:, :2] = v[:, :2] @ np.array([(math.cos(turn), math.sin(turn)), (-math.sin(turn), math.cos(turn))])
        made.append(nif.Mesh(skin, v.astype('f4'), np.tile([0., 0., 1.], (len(v), 1)).astype('f4'), np.concatenate([part[1] for part in some]).astype('f4'), np.ones((len(v), 4), 'f4'), t.astype('i4')))
    return made


def floating(still, near):
    """How many blades do not reach the ground over blades that come as near to each other as that. Points all over them tell it."""
    v = np.concatenate([mesh.v for mesh in still.meshes])
    t = np.concatenate([mesh.t + start for mesh, start in zip(still.meshes, np.cumsum([0] + [len(mesh.v) for mesh in still.meshes]))])
    spots = np.unique(np.round(v, 2), axis=0, return_inverse=True)[1].reshape(-1)[t]
    blade = np.arange(len(t))
    for _ in t:
        low = np.full(spots.max() + 1, len(t))
        np.minimum.at(low, spots, blade[:, None])
        before, blade = blade, low[spots].min(1)
        if (before == blade).all():
            break
    points = {}
    for one in np.unique(blade):
        rows = []
        for corners in v[t[blade == one]].astype('f8'):
            a, b, c = np.roll(corners, -np.linalg.norm(np.roll(corners, -1, 0) - corners, axis=1).argmin(), 0)       # from the shortest side on
            p, q = (side.ravel() for side in np.meshgrid(*(np.linspace(0, 1, math.ceil(np.linalg.norm(end - a) / (near / 2)) + 1) for end in (b, c))))
            inside = p + q <= 1 + 1e-9
            rows.append(a + np.outer(p[inside], b - a) + np.outer(q[inside], c - a))
        points[one] = np.concatenate(rows)
    beside = lambda some, other: some[((some > other.min(0) - near) & (some < other.max(0) + near)).all(1)]
    bottom = v[t][:, :, 2].min()
    new = [one for one in points if points[one][:, 2].min() < bottom + 3 * near]
    left = set(points) - set(new)
    while new and left:
        held = points[new.pop()]
        for one in list(left):
            mine, other = beside(points[one], held), beside(held, points[one])
            if any((((spot - other) ** 2).sum(1) < near ** 2).any() for spot in mine):
                left.remove(one)
                new.append(one)
    return len(left)


class Farm(unittest.TestCase):
    """Three thousand crops, and between them what may not change."""
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        rich = crop()
        models = {CROP: nif.static('crop', [rich]), HEDGE: nif.static('hedge', [rich], (wall(PLANK, 90).v, wall(PLANK, 90).t)), RARE: nif.static('rare', [leaves(STRAW, 100, 9, 55, 142)]),
                  ASKED: nif.static('asked', [rich]), SHED: nif.static('shed', [wall(PLANK, 200)])}
        things = spread(CROP, 3000, 1) + spread(HEDGE, 450, 2) + spread(RARE, 30, 3) + spread(ASKED, 450, 4)
        things += [(SHED, (FAR_AWAY * 4096 + 300. + 100 * n, 700. + 90 * (n % 7), 0.), 0., 1.) for n in range(35)]
        cls.named = PIECES + 7
        cls.land = Land(temporary.name, models, things, (ASKED, cls.named))
        cls.crop = nif.read(models[CROP])
        cls.made = cls.land.join('made')
        cls.left = {row[0]: row for row in cls.land.standing(cls.made) if 'blocks' not in row[1]}

    def only(self, *bases):
        return {PIECES + n for n, (base, *_) in enumerate(self.land.things) if base in bases}

    def test_the_crowd_becomes_few_pieces_within_the_memory(self):
        before, after = (self.land.asks(into, [f'{base:x}.nif' for base in (HEDGE, RARE, ASKED)]) for into in (self.land.folder, self.made))
        print(f'\n  crops: {before[0]} pieces are now {after[0]}, {before[1]:,} triangles are now {after[1]:,}, in {after[2] / 1e6:.0f} MB of blocks')
        self.assertLess(after[0], .1 * before[0])
        self.assertLess(after[1], 1.1 * crowds.BUDGET)
        self.assertLess(after[2], blocks.MEMORY_MOST)

    def test_the_plugin_still_says_how_many_records_it_has(self):
        before, after = ((into / 'land.esp').read_bytes() for into in (self.land.folder, self.made))
        said = lambda raw: struct.unpack_from('<I', raw, blocks.HEADER + 4)[0]
        self.assertEqual(said(after) - said(before), sum(1 for _ in records(after)) - sum(1 for _ in records(before)))

    def test_every_copy_stands_where_it_stood(self):
        light, = crowds.lighter(self.crop, crowds.BUDGET // 2999).meshes              # a script names one of them
        found = [np.array(spot) + mesh.v for _, model, spot, _, _ in self.land.standing(self.made) if 'blocks' in model and spot[0] < 5 * 4096
                 for mesh in nif.read(self.land.raw(self.made, model)).meshes]
        found = np.concatenate(found).reshape(-1, len(light.v), 3)
        gone = [n for n, thing in enumerate(self.land.things) if thing[0] == CROP and PIECES + n not in self.left]
        self.assertEqual(len(found), len(gone))
        want = np.array([blocks.Piece(n, '', spot, (0., 0., math.radians(yaw)), scale).put(light.v) for n in gone for _, spot, yaw, scale in [self.land.things[n]]])
        middles = found.mean(1)
        nearest = np.array([np.abs(middles - middle).sum(1).argmin() for middle in want.mean(1)])
        self.assertEqual(len(set(nearest)), len(gone))
        np.testing.assert_allclose(found[nearest], want, atol=.05)

    def test_what_is_solid_named_or_rare_stays_alone_as_it_was(self):
        for number in self.only(HEDGE, RARE, ASKED) | {self.named}:
            base, spot, yaw, scale = self.land.things[number - PIECES]
            _, model, *at = self.left[number]
            self.assertEqual(model, f'{base:x}.nif')
            np.testing.assert_allclose((*at[0], at[1], at[2]), (*spot, math.radians(yaw), scale), rtol=1e-5)

    def test_far_from_the_crowd_the_blocks_are_the_same(self):
        with mock.patch.object(crowds, 'CROWD', 10 ** 6):
            plain = self.land.join('plain')
        far = lambda into: [(model, spot, self.land.raw(into, model)) for _, model, spot, _, _ in self.land.standing(into) if spot[0] > FAR_AWAY * 4096]
        self.assertEqual(far(self.made), far(plain))
        self.assertIn('blocks', far(plain)[0][0])


class Tufts(unittest.TestCase):
    def test_four_kinds_of_two_shapes_share_the_room(self):
        tufts = [nif.static('tuft', [leaves(skin, 20, 5, 30, 45, 2, True, seed + n, 0) for n, skin in enumerate((LEAF, STRAW))]) for seed in (1, 3, 5, 7)]
        with tempfile.TemporaryDirectory() as folder:
            land = Land(folder, {CROP + n: raw for n, raw in enumerate(tufts)}, [thing for n in range(4) for thing in spread(CROP + n, 1040, n)])
            before, after = land.asks(land.folder), land.asks(land.join('made'))
        print(f'\n  tufts: {before[0]} pieces are now {after[0]}, {before[1]:,} triangles are now {after[1]:,}, in {after[2] / 1e6:.0f} MB of blocks')
        self.assertLess(after[0], .1 * before[0])
        self.assertLess(after[1], 1.1 * crowds.BUDGET)
        self.assertLess(after[2], blocks.MEMORY_MOST)


class NoCrowd(unittest.TestCase):
    def test_a_land_without_a_crowd_comes_out_the_same(self):
        with tempfile.TemporaryDirectory() as folder:
            land = Land(folder, {CROP: nif.static('crop', [leaves(LEAF, 20, 9, 55, 142, 3)]), SHED: nif.static('shed', [wall(PLANK, 200)])}, spread(CROP, 390, 1, 2) + spread(SHED, 200, 2, 2))
            made = files(land.join('made'))
            with mock.patch.object(blocks, 'crowded', lambda *asked: {}):
                plain = files(land.join('plain'))
        self.assertGreater(len(made), 1)
        self.assertEqual(made, plain)


class Lighter(unittest.TestCase):
    def setUp(self):
        self.still = nif.read(nif.static('crop', [crop()]))

    def test_a_plant_keeps_its_box_and_its_pictures(self):
        light = crowds.lighter(self.still, 200)
        mesh, = light.meshes
        self.assertLessEqual(len(mesh.t), 200)
        self.assertGreater(len(mesh.t), 100)
        size = np.ptp(crowds.box(self.still), axis=0).max()
        self.assertLess(np.abs(crowds.box(light) - crowds.box(self.still)).max(), .03 * size)
        self.assertLessEqual(set(map(tuple, mesh.uv)), set(map(tuple, self.still.meshes[0].uv)))
        self.assertEqual(mesh.skin, self.still.meshes[0].skin)

    def test_a_plant_still_fills_most_of_its_outline(self):
        def seen(still):
            """The small squares, three units wide, that a plant covers from the side."""
            mesh, = still.meshes
            a, b, c = (mesh.v[mesh.t[:, side]][:, [0, 2]] for side in range(3))
            u, v = np.meshgrid(np.linspace(0, 1, 15), np.linspace(0, 1, 15))
            inside = u + v <= 1
            return set(map(tuple, np.floor(np.concatenate([a + (b - a) * p + (c - a) * q for p, q in zip(u[inside], v[inside])]) / 3).astype(int)))
        before, after = seen(self.still), seen(crowds.lighter(self.still, 200))
        print(f'\n  outline: {len(before & after) / len(before):.0%} of it is still covered, {len(after - before) / len(before):.0%} is new')
        self.assertGreater(len(before & after), .6 * len(before))

    def test_nothing_of_a_corn_plant_hangs_in_the_air(self):
        for name, meshes in (('one shape', corn()), ('two shapes', corn(apart=True)), ('one shape, turned', corn(.7))):
            with self.subTest(name):
                still = nif.read(nif.static('corn', meshes))
                began = time.perf_counter()
                light = crowds.lighter(still, 200)
                took, high = time.perf_counter() - began, [np.ptp(crowds.box(one), axis=0)[2] for one in (still, light)]
                many, loose = [sum(len(mesh.t) for mesh in one.meshes) for one in (still, light)], floating(light, .01 * high[0])
                print(f'\n  corn in {name}: {many[0]:,} triangles are now {many[1]}, {high[0]:.1f} units high and now {high[1]:.1f}, {loose} blades float, {took:.2f} s')
                self.assertEqual(floating(still, .01 * high[0]), 0)
                self.assertEqual(loose, 0)
                self.assertLess(abs(high[1] - high[0]), .03 * high[0])
                self.assertLessEqual(many[1], 200)
                self.assertGreater(many[1], 150)
                self.assertLess(took, 2)

    def test_grass_loses_blades_and_keeps_the_others_as_they_are(self):
        still = nif.read(nif.static('tuft', [leaves(LEAF, 40, 5, 30, 45, 2, True, stem=0)]))
        whole, light = (mesh for one in (still, crowds.lighter(still, 90)) for mesh in one.meshes)
        self.assertLessEqual(len(light.t), 90)
        self.assertGreater(len(light.t), 80)
        self.assertLessEqual(set(map(tuple, np.rint(light.v * 100))), set(map(tuple, np.rint(whole.v * 100))))

    def test_only_many_rich_copies_are_a_crowd_and_none_goes_below_the_floor(self):
        stand = lambda many: {(0, 0): Counter(crop=many), (9, 0): Counter(crop=9)}
        self.assertEqual(crowds.shares(stand(crowds.CROWD - 1), {'crop': 10 ** 6}, blocks.BESIDE)[0], {})
        self.assertEqual(crowds.shares(stand(3000), {'crop': crowds.BUDGET // 3000}, blocks.BESIDE)[0], {})
        most, where = crowds.shares(stand(10 ** 6), {'crop': 2538}, blocks.BESIDE)
        self.assertEqual(most, {'crop': crowds.FLOOR})
        self.assertNotIn((9, 0), where['crop'])

    def test_glass_stones_and_what_has_a_body_are_no_plants(self):
        made = lambda skin, solid=None: crowds.plant(nif.read(nif.static('thing', [wall(skin, 90)], solid)))
        self.assertTrue(made(LEAF))
        self.assertFalse(made(PLANK))
        self.assertFalse(made(nif.Skin('textures\\glass.dds', alpha=100, blend=True)))
        self.assertFalse(made(LEAF, (wall(LEAF, 90).v, wall(LEAF, 90).t)))
        self.assertTrue(crowds.plant(nif.read(nif.static('blades', [leaves(PLANK, 5, 9, 55, 142, both=True)]))))


if __name__ == '__main__':
    unittest.main()
