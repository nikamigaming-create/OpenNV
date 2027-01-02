"""Everybody along the Long Haul: each stretch its own people and animals, on ground that they can walk, and never too many at once.

Reads the road that was built last. FC_ROAD_BUILD names another one than the usual.
"""
import itertools
import math
import struct
import sys
import unittest
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worlds.crosscountry import life, life_cast, life_scenes as scenes
from worlds.crosscountry.atlas import CELL, REGIONS, Surface
from worlds.crosscountry.records import DATA, ESP, body, fields, records, sources, ui

ACTORS = b'ACHR', b'ACRE'
BEINGS = {b'ACHR': b'NPC_', b'ACRE': b'CREA'}              # what each kind of placement has to be a placement of
DEAD = {getattr(scenes, name) for name in dir(scenes) if name.startswith('DEAD_')}
LANE = 150                                      # what the lorries need beside the middle of the road, from where clearance counts
OFF = 0x800                                     # not there until a script says so
WET = {scenes.LAKELURK, scenes.MIRELURK, scenes.LURK_KING}
# The Mojave's own stay in the west, and what lives in the capital stays in the east.
WEST = {scenes.COYOTE, scenes.DEN_MOTHER, scenes.GECKO, scenes.GOLDEN_GECKO, scenes.FIRE_GECKO, scenes.BIGHORNER, scenes.CALF,
        scenes.CAZADOR, scenes.BARK_SCORPION, scenes.LAKELURK, scenes.NIGHT_STALKER}
EAST = {scenes.YAO_GUAI, scenes.CUB, scenes.MIRELURK, scenes.LURK_KING, scenes.TROG, scenes.BIG_TROG, scenes.EAST_GHOUL,
        scenes.BEHEMOTH, scenes.MUTANT, scenes.MUTANT_BRUTE}


class Built:
    """What the test needs of the plugin: everybody who is placed, and the ground that they walk on."""

    def __init__(self):
        raw = (DATA / ESP).read_bytes()
        self.actors, self.marks = defaultdict(list), {}
        self.meshes, self.known, self.listed, self.doors = {}, set(), set(), []
        self.cast = {}                          # form of everybody the plugin itself describes: NPC_ or CREA
        for kind, form, flags, at, size, _ in records(raw):
            self.known.add(form)
            if kind in BEINGS.values():
                self.cast[form] = kind
            if kind in ACTORS + (b'REFR',):
                found = list(fields(body(raw, flags, at, size)))
                part = dict(found)
                x, y, z = struct.unpack_from('<3f', part[b'DATA'])
                link = ui(part[b'XLKR'][:4]) if b'XLKR' in part else 0
                if b'XNDP' in part:
                    self.doors.append((form, *struct.unpack_from('<IH', part[b'XNDP'])))
                if kind in ACTORS:
                    self.actors[self.stretch(form)].append((form, ui(part[b'NAME']), x, y, z, link, flags, kind))
                self.marks[form] = x, y, z, link
            elif kind == b'NAVM':
                self.meshes[form] = dict(fields(body(raw, flags, at, size)))
            elif kind == b'NAVI':
                self.listed |= {ui(data[4:8]) for tag, data in fields(body(raw, flags, at, size)) if tag == b'NVMI'}

    @staticmethod
    def stretch(form):
        return next((r.number for r in REGIONS if 0 <= form - r.world < 0x10000), 0)

    def living(self, r):
        """The people and animals of ``life``, without the town's and without the dead."""
        return [one for one in self.actors[r.number] if one[0] - r.world in life.NUMBERS and one[1] not in DEAD]


class Ground:
    """The baked ground of one stretch."""

    def __init__(self, built, r):
        self.faces, self.parent, self.squares = {}, {}, defaultdict(list)
        self.edges = {}
        for form, data in built.meshes.items():
            if not 0x800 <= form - r.world < 0x1000:
                continue
            corners = list(struct.iter_unpack('<3f', data[b'NVVX']))
            out = list(struct.iter_unpack('<IIH', data.get(b'NVEX', b'')))
            for n, (a, b, c, *near, flags) in enumerate(struct.iter_unpack('<6hI', data[b'NVTR'])):
                self.faces[form, n] = face = corners[a], corners[b], corners[c]
                self.parent[form, n] = form, n
                self.squares[math.floor(sum(p[0] for p in face) / 3 / CELL), math.floor(sum(p[1] for p in face) / 3 / CELL)].append((form, n))
                self.edges[form, n] = [out[to][1:] if flags >> e & 1 else (form, to) if to >= 0 else None for e, to in enumerate(near)]
        for face, near in self.edges.items():
            for other in filter(None, near):
                self.parent[self.root(face)] = self.root(other)

    def root(self, face):
        while self.parent[face] != face:
            self.parent[face] = self.parent[self.parent[face]]
            face = self.parent[face]
        return face

    def under(self, x, y):
        """The triangle below a spot, and how high it lies there."""
        for i, j in itertools.product((-1, 0, 1), repeat=2):
            for face in self.squares.get((math.floor(x / CELL) + i, math.floor(y / CELL) + j), ()):
                (ax, ay, az), (bx, by, bz), (cx, cy, cz) = self.faces[face]
                whole = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
                s = ((x - ax) * (cy - ay) - (cx - ax) * (y - ay)) / whole
                t = ((bx - ax) * (y - ay) - (x - ax) * (by - ay)) / whole
                if s >= -1e-4 and t >= -1e-4 and s + t <= 1.0002:
                    return face, az + s * (bz - az) + t * (cz - az)
        return None, 0


@lru_cache(None)
def built():
    return Built()


@lru_cache(None)
def ground(number):
    return Ground(built(), REGIONS[number - 1])


@unittest.skipUnless((DATA / ESP).is_file(), 'needs a built road')
class Life(unittest.TestCase):
    def test_every_stretch_is_alive_along_its_whole_length(self):
        for r in REGIONS:
            with self.subTest(r.name):
                living = built().living(r)
                self.assertGreaterEqual(len(living), 33)
                self.assertGreaterEqual(sum(one[-1] == b'ACRE' for one in living), 10)
                self.assertGreaterEqual(sum(one[-1] == b'ACHR' for one in living), 10)
                rows = sorted({-r.mouths, r.mouths, r.town_y, *(one[3] for one in living)})
                self.assertLess(max(b - a for a, b in zip(rows, rows[1:])), 22000)
                self.assertGreater(max(b - a for a, b in zip(rows, rows[1:])), 5000, 'somewhere the road has to be empty')

    def test_no_two_stretches_have_the_same_cast(self):
        casts = {r.number: Counter(one[1] for one in built().living(r)) for r in REGIONS}
        for a, b in itertools.combinations(casts, 2):
            shared = sum((casts[a] & casts[b]).values()) / min(casts[a].total(), casts[b].total())
            self.assertLess(shared, .2, (a, b))
        told = [stop.scene.__name__ for r in REGIONS for stop in scenes.STRETCHES[r.number] if not stop.scene.__name__.startswith('few_')]
        twice = [name for name, count in Counter(told).items() if count > 1]
        self.assertLessEqual(len(twice), 1, twice)

    def test_never_too_many_at_once(self):
        for r in REGIONS:
            with self.subTest(r.name):
                there = [one[2:4] for one in built().actors[r.number] if not one[6] & OFF and one[1] not in DEAD]
                self.assertLessEqual(life.crowd(there), life.BUDGET)

    def test_everybody_stands_on_ground_that_they_can_walk(self):
        for r in REGIONS:
            with self.subTest(r.name):
                land = Surface(r)
                for form, base, x, y, z, link, _, _ in built().living(r):
                    face, height = ground(r.number).under(x, y)
                    self.assertIsNotNone(face, (hex(form), hex(base), x, y))
                    self.assertLess(abs(height - z), 45, (hex(form), hex(base), x, y))
                    self.assertLess(abs(land.ground(x, y) - z), 30, (hex(form), hex(base), x, y))
                    self.assertGreater(land.clearance(x, y), LANE, (hex(form), hex(base), x, y))

    def test_everybody_gets_to_where_they_want_to_go(self):
        marks = built().marks
        for r in REGIONS:
            with self.subTest(r.name):
                land = ground(r.number)
                for form, base, x, y, _, link, _, _ in built().living(r):
                    home, seen = land.root(land.under(x, y)[0]), set()
                    while link and link not in seen:
                        seen.add(link)
                        self.assertIn(link, marks, hex(form))
                        a, b, _, after = marks[link]
                        face, _ = land.under(a, b)
                        self.assertIsNotNone(face, (hex(form), hex(link), a, b))
                        self.assertEqual(land.root(face), home, (hex(form), hex(base), 'no way to', a, b))
                        link = after

    def test_the_ground_hangs_together(self):
        for r in REGIONS:
            with self.subTest(r.name):
                edges = ground(r.number).edges
                for face, near in edges.items():
                    for other in filter(None, near):
                        self.assertIn(face, edges[other], (face, other))
        self.assertEqual(set(built().meshes) - built().listed, set())
        for door, mesh, triangle in built().doors:
            if mesh in built().meshes:
                self.assertLess(triangle, len(built().meshes[mesh][b'NVTR']) // 16, hex(door))

    def test_they_belong_there(self):
        for r in REGIONS:
            with self.subTest(r.name):
                bases = {one[1] for one in built().living(r)}
                self.assertFalse(bases & (EAST if r.number <= 4 else WEST))
                if r.water <= -4096:
                    self.assertFalse(bases & WET)

    def test_the_games_have_everything_that_is_used(self):
        kinds = tuple(k.encode() for k in 'NPC_ LVLN CREA LVLC STAT MSTT ACTI FURN IDLM LIGH CONT SCOL TREE MISC PACK'.split())
        there = {form for source in sources() for kind, form, *_ in source.scan(kinds)}
        used = {value for name, value in vars(scenes).items() if name.isupper() and isinstance(value, int)} | set(scenes.VIPERS)
        used |= {life.FIRE, life.FLAMES, life.GLOW, life.LOG, life.BED, life.SIT, life.WARM, life.MARK, life.HEADING}
        used |= {folk.like for folk in life_cast.FOLK.values()} | {habit for folk in life_cast.FOLK.values() for habit in folk.habits}
        self.assertEqual({hex(form) for form in used - there}, set())

    def test_nobody_is_placed_from_a_list(self):
        """The game looks for the habits of whoever is placed. In a list of people it finds none, and it ends in the middle of the road."""
        cast = built().cast | {form: kind for source in sources() for kind, form, *_ in source.scan(tuple(BEINGS.values())) if kind in BEINGS.values()}
        wrong = {(hex(one[0]), hex(one[1])) for actors in built().actors.values() for one in actors if cast.get(one[1]) != BEINGS[one[7]]}
        self.assertEqual(wrong, set())


if __name__ == '__main__':
    unittest.main()
