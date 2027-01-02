"""The lands along the Long Haul: each one tells itself from the next at a glance, and is made of what the games have.

The last test reads the road that was built last. FC_ROAD_BUILD names another one than the usual.
"""
import io
import struct
import sys
import unittest
from collections import Counter
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from worlds.crosscountry import countries
from worlds.crosscountry.atlas import CELL, REGIONS, Surface
from worlds.crosscountry.walkable import models
from worlds.crosscountry.records import DATA, ESP, body, fields, records, sources
from worlds.inspector_files import read

# The most things that stood in any 5 x 5 cells of each stretch before it had lands. The game drew those at 51 pictures a second.
BEFORE = 1982, 2026, 1857, 2116, 2131, 2170, 1994, 2116        # the same as verges.MOST, which the planter keeps to
APART = 26                                      # how far the colours of two neighbours are apart at least, of 255
SEAM = .06                                      # and how much of the soil may change from one quarter cell to the next on their border
PLANTED = b'STAT', b'MSTT', b'TREE'


@lru_cache(None)
def found(kind):
    return {number: dict(said) for source in sources() for number, said in source.named(kind)}


@lru_cache(None)
def colour(texture):
    """The mean colour of a ground texture, as its picture has it."""
    for source in sources():
        for number, said in source.named(b'LTEX'):
            if number == texture:
                picture = source.form(dict(said)[b'TNAM'])
    name = found(b'TXST')[int.from_bytes(picture, 'little') if isinstance(picture, bytes) else picture][b'TX00'].split(b'\0')[0].decode('cp1252')
    return np.asarray(Image.open(io.BytesIO(read('textures\\' + name))).convert('RGB')).reshape(-1, 3).mean(0)


@lru_cache(None)
def surface(number):
    return Surface(REGIONS[number - 1])


def looks(number):
    """The mean colour of the open ground of every land of a stretch."""
    t = surface(number)
    texture = {twin: old for old, twin in countries.TWIN.items()} | {meadow: old for (old, _), meadow in countries.MEADOW.items()}
    ground = sum(share[..., None] * colour(texture[twin]) for twin, share in t.country.shares.items()) * t.color / 255
    return [ground[(weight > .95) & (t.onroad > 700)].mean(0) for weight in t.country.weights]


class Lands(unittest.TestCase):
    def test_every_stretch_has_five_to_eight_in_order_and_of_no_regular_length(self):
        for r, lands in zip(REGIONS, countries.LANDS, strict=True):
            self.assertTrue(5 <= len(lands) <= 8, r.name)
            self.assertEqual(lands[0].tile, r.half, r.name)
            ends = [*(land.tile for land in lands), -r.half]
            long = [a - b for a, b in zip(ends, ends[1:])]
            self.assertGreater(min(long), 12, r.name)
            self.assertGreater(max(long) - min(long), 5, r.name)
        names = [land.name for lands in countries.LANDS for land in lands]
        self.assertEqual(len(names), len(set(names)))

    def test_everything_in_them_is_in_the_games(self):
        models = set().union(*(found(kind) for kind in PLANTED))
        for lands in countries.LANDS:
            for land in lands:
                self.assertLessEqual({land.soil, land.second[0], land.cover[0]}, set(found(b'LTEX')), land.name)
                self.assertLessEqual(set(land.grass), set(found(b'GRAS')), land.name)
                self.assertLessEqual({model for growth in land.plants for model in growth.models}, models, land.name)
                self.assertTrue(land.scrub, f'{land.name}: nothing for its yards')

    def test_neighbours_differ_at_a_glance(self):
        for r in REGIONS:
            seen = looks(r.number)
            for one, other, a, b in zip(countries.LANDS[r.number - 1], countries.LANDS[r.number - 1][1:], seen, seen[1:]):
                with self.subTest(stretch=r.name, lands=(one.name, other.name)):
                    self.assertGreater(np.linalg.norm(a - b), APART, f'{a.round()} and {b.round()}')

    def test_a_quarter_cell_has_no_more_layers_than_the_games_own(self):
        for r in REGIONS:
            t = surface(r.number)
            (west, east), (south, north) = r.bounds
            for x in range(west, east, 3):
                for y in range(south, north):
                    layers = Counter()
                    for tag, data in fields(t.cell(x, y)):
                        if tag == b'ATXT':
                            layers[data[4]] += 1
                    self.assertLessEqual(max(layers.values(), default=0), countries.MOST, (r.name, x, y))

    def test_soils_run_on_from_one_quarter_cell_into_the_next(self):
        """A quarter cell that leaves out a soil which its neighbour lays ends in a straight line."""
        for r in REGIONS:
            t = surface(r.number)
            soils = sorted(t.country.shares)
            rows, columns = ((size - 3) // 16 for size in t.heights.shape)

            def seen(row, column):
                """How much of each spot of a quarter cell each soil has in the end."""
                window = np.s_[1 + 16 * row:18 + 16 * row, 1 + 16 * column:18 + 16 * column]
                share = np.zeros((len(soils), 17, 17))
                for layer, (soil, cover) in enumerate(t.country.quarter(window, len(t.roads(window)))):
                    cover = cover if layer else np.ones((17, 17))
                    share *= 1 - cover
                    share[soils.index(soil)] += cover
                return share

            before = None
            for row in range(rows):
                line = np.stack([seen(row, column) for column in range(columns)])
                self.assertLess(abs(line[:-1, :, :, -1] - line[1:, :, :, 0]).sum(1).max() / 2, SEAM, (r.name, row))
                if before is not None:
                    self.assertLess(abs(before[:, :, -1] - line[:, :, 0]).sum(1).max() / 2, SEAM, (r.name, row))
                before = line

    def test_the_lands_share_every_point_between_them(self):
        for r in REGIONS:
            country = surface(r.number).country
            np.testing.assert_allclose(sum(country.weights), 1, atol=1e-4)
            np.testing.assert_allclose(sum(country.shares.values()), 1, atol=1e-4)

    def test_roads_keep_their_paint(self):
        for r in REGIONS:
            t = surface(r.number)
            road = t.color[(t.asphalt > .97) & (t.color.sum(2) > 330)].astype(float)      # in the soot of a hit a rounded colour says nothing
            self.assertGreater(len(road), 1000, r.name)
            tint = np.array(countries.ROAD[r.number - 1], float)
            self.assertLess(np.abs(road / road.sum(1, keepdims=True) - tint / tint.sum()).max(), .025, r.name)

    def test_a_flood_keeps_off_the_roads_and_lets_one_out_again(self):
        for r in REGIONS:
            if not any(land.flood for land in countries.LANDS[r.number - 1]):
                continue
            t = surface(r.number)
            for land, weight in zip(t.country.lands, t.country.weights):
                if land.flood:
                    self.assertGreater((t.heights[weight > .9] * 8 < r.water).mean(), .08, land.name)
            bed = np.full(t.heights.shape, 60.)
            countries.flood(t, bed)
            under = bed < r.water
            self.assertGreater(t.onroad[under].min(), 700, r.name)
            self.assertGreater(min(t.parcel[under].min(), t.lots[under].min()), 200, r.name)
            self.assertGreater(bed.min(), r.water - 100, r.name)
            self.assertLess(np.hypot(*np.gradient(bed, 128)).max(), 1.1, r.name)          # where two banks meet, far from a road

    def test_every_rock_has_a_known_size(self):
        for land in (land for lands in countries.LANDS for land in lands):
            for growth in land.plants:
                for model in growth.models if growth.rock else ():
                    self.assertTrue(np.isfinite(models()[model].tall), f'{land.name}: {model:x}')

    def test_nothing_tall_stands_before_a_scene(self):
        for r in REGIONS:
            t = surface(r.number)
            shut = countries.views(t)
            for spot, x, y, _ in t.stages:
                road = t.route(y, spot.low)[0]
                for part in (.1, .5, .9) if spot.off else ():
                    self.assertTrue(t.at(shut, road + part * (x - road), y), (r.name, spot.name))


class Built(unittest.TestCase):
    def test_the_game_measures_every_land_with_water_from_zero(self):
        """Otherwise it cuts the rivers off in straight lines, as six shores showed on 1 January 2027."""
        raw = (DATA / ESP).read_bytes()
        flags_of, wet, level = {}, set(), []
        for tag, form, flags, at, size, parents in records(raw):
            if tag == b'WRLD':
                flags_of[form] = dict(fields(body(raw, flags, at, size)))[b'DATA'][0]
            elif tag == b'CELL' and any(kind == 1 for kind, _ in parents):
                part = dict(fields(body(raw, flags, at, size)))
                if part.get(b'DATA', b'\0')[0] & 2:
                    wet.add(next(int.from_bytes(label, 'little') for kind, label in parents if kind == 1))
                    level.append(struct.unpack('<f', part[b'XCLW'])[0])
        self.assertTrue(wet)
        self.assertEqual([hex(world) for world in wet if not flags_of[world] & 0x80], [])
        self.assertEqual([height for height in level if abs(height) < 1e30 and height % 8 == 0], [], 'ground can lie exactly on this water')

    def test_the_links_to_other_lands_carry_the_road_as_it_is_now(self):
        """A link repeats the record of the first stretch and is loaded last. An old one would bring back the old borders."""
        def lands(raw):
            return {form: bytes(body(raw, flags, at, size)) for tag, form, flags, at, size, _ in records(raw, tops=(b'WRLD',)) if tag == b'WRLD'}
        road = lands((DATA / ESP).read_bytes())
        for link in (DATA.parents[1]).glob('* to The Long Haul/*.esp'):
            for form, said in lands(link.read_bytes()).items():
                self.assertEqual(said, road[form], f'{link.name} is older than the road: run worlds.classic.waste_link again')

    def test_no_door_leads_to_the_same_place_of_another_outdoor_world(self):
        """The engine would still show the first world's grass there."""
        raw = (DATA / ESP).read_bytes()
        worlds, doors, where = {}, {}, {}
        for tag, form, flags, at, size, parents in records(raw):
            if tag in (b'REFR', b'ACHR', b'ACRE'):
                world = next((int.from_bytes(label, 'little') for kind, label in parents if kind == 1), None)          # the group of a world's children
                part = dict(fields(body(raw, flags, at, size)))
                worlds[form] = world
                where[form] = struct.unpack_from('<2f', part[b'DATA'])
                if b'XTEL' in part:
                    doors[form] = struct.unpack_from('<I2f', part[b'XTEL'])
        near = []
        for form, (other, x, y) in doors.items():
            here, there = worlds[form], worlds.get(other, 'another plugin')
            if here and there and here != there and max(abs(x - where[form][0]), abs(y - where[form][1])) < 20000:
                near.append(f'{form:x} in {here:x} at {where[form]} leads to {other:x} in {there} at {x:.0f}, {y:.0f}')
        self.assertTrue(any(worlds[form] for form in doors))
        self.assertEqual(near, [])

    def test_no_place_holds_more_than_before(self):
        standing = {r.number: Counter() for r in REGIONS}
        raw = (DATA / ESP).read_bytes()
        here = None
        for tag, form, flags, at, size, _ in records(raw):
            if tag == b'CELL':
                grid = dict(fields(body(raw, flags, at, size))).get(b'XCLC')
                here = struct.unpack_from('<2i', grid) if grid else None
            elif tag in (b'REFR', b'ACHR', b'ACRE') and here:
                number = next((r.number for r in REGIONS if 0 <= form - r.world < 0x10000), None)
                if number:
                    standing[number][here] += 1
        for r, most in zip(REGIONS, BEFORE):
            if cells := standing[r.number]:
                fullest = max(sum(cells[x + i, y + j] for i in range(-2, 3) for j in range(-2, 3)) for x, y in list(cells))
                self.assertLessEqual(fullest, most, r.name)


if __name__ == '__main__':
    unittest.main()
