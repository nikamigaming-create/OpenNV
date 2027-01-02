"""Houses of Fallout Tactics missions as rooms behind doors, on made-up missions. No game and no exported file is needed."""
import math
import re
import tempfile
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from worlds.classic import shape
from worlds.classic.nif import Skin
from worlds.classic.rooms import LAMP, LAMPS_APART
from worlds.classic.source import FRAME, M
from worlds.crosscountry.records import P, group, text, ui
from worlds.plugin_records import body, fields, records
from worlds.tests.small_mission import SmallMission, without_kits

without_kits()
from worlds.tactics import build, floors, people, play, rooms, tales, things
from worlds.tactics.houses import Houses, rectangles

BASE = build.OWN | build.BLOCK
PERSON = [(b'EDID', b'Pattern\0'), (b'ACBS', bytes(24)), (b'AIDT', bytes(20)), (b'VTCK', P('<I', 7))]
VOICE = [(b'EDID', b'MaleAdult01\0')]


class PlainStuff:
    """A material without its picture."""
    said, metres, usual, full = {'Guided': .5}, np.ones(2), np.full(3, .2), 1.

    def __init__(self, name): self.skin = Skin(f'textures\\{name}.dds', f'textures\\{name}_n.dds')

    def write(self, data): pass

    def painted(self, light): return np.clip(light, 0, 1)


def lookalikes():
    """One person of New Vegas whom everybody looks like."""
    return {look: {'male': [('NPC_', PERSON)], 'female': []} for look, _ in people.LOOKS}


def tale(*goals, **more):
    """What there is to do, with as little besides as a script can do with."""
    said = dict(briefing=('Go.',), goals=goals, names={}, speakers=(), shouts=(), gifts=(), arrive=(tales.Bark(0, 'Here we are.'),), done=(), out=(-600, 600), end='Done.',
                ways=(tales.Way('Stay', None),), follows={}, runs={}, truck=None, aside=None, parts=())
    return tales.Tale(**said | more)


class Built:
    """A mission that went through the builder, and its records by number. What would come from the two games is replaced, and so is the
    library that leaves out triangles nobody misses: it has to be compiled first."""

    def __init__(self, mission, told=None, homes=Houses):
        game = SimpleNamespace(named=lambda tag: [(7, VOICE)] if tag == b'VTYP' else [])
        swaps = [(build, 'Mission', lambda name: mission), (build, 'Houses', homes), (build, 'grown', lambda *_: ()), (build, 'models', self._models), (build, 'sources', lambda: [game]),
                 (build.chart, 'draw', lambda *_: None), (build, 'soil', lambda names, data: ([0x900 + n for n in range(len(names))], {}, {})),
                 (things, 'Stuff', PlainStuff), (things, 'thin', lambda rows, *_, **how: rows), (shape, 'thin', lambda rows, *_, **how: rows[0][4]), (people, 'lookalikes', lookalikes), (people, 'cast', lambda: SimpleNamespace(apply=lambda person, row, used: row))]
        with tempfile.TemporaryDirectory() as folder, ExitStack() as stack:
            for where, name, other in swaps: stack.enter_context(patch.object(where, name, other))
            stack.enter_context(patch.dict(tales.TALES, {mission.name: told} if told else {}, clear=True))
            stack.enter_context(patch('builtins.print'))
            self.made, self.serial, self.report, self.game = build.build(mission.name, Path(folder) / 'Data', Path(folder) / 'work')
            if self.game: self.scripts = self.game.scripts()
        whole = b''.join(group(kind, 0, self.made[kind]) for kind in ('FACT', 'STAT', 'DOOR', 'LIGH', 'NPC_', 'CREA', 'WRLD'))
        if self.made['CELL']: whole += build.group_rooms(self.made['CELL'])
        self.rows = {}
        for tag, form, flags, at, size, where in records(whole):
            if form in self.rows: raise AssertionError(f'{form:08x} is used twice')
            self.rows[form] = tag, dict(fields(body(whole, flags, at, size))), where

    def _models(self, standing, folder, workers):
        self.standing = standing
        return [], dict.fromkeys(standing.models | standing.more | standing.doors, 1)

    def name(self, form): return text(self.rows[form][1].get(b'EDID', b''))

    def named(self, name): return next(form for form in self.rows if self.name(form) == name)

    def room(self, form):
        """The cell of the house in which something is, or nothing."""
        return next((ui(label) for kind, label in self.rows[form][2] if kind in (8, 9) and ui(label) in self.made['CELL']), None)

    def standing_as(self, name):
        """Every reference to a thing whose name begins like this."""
        return [form for form, (_, row, _) in self.rows.items() if (base := ui(row.get(b'NAME', b''))) in self.rows and self.name(base).startswith(name)]

    @property
    def doors(self): return {form: row for form, (_, row, _) in self.rows.items() if b'XTEL' in row}

    def spot(self, form): return np.frombuffer(self.rows[form][1][b'DATA'], '<f4')[:3]

    def triangles(self, home, solid=False, only=''):
        """All that was built in a house, as it is drawn or as it stops people. ``only``: how the names of the models begin."""
        found = [np.zeros((0, 3, 3))]
        for owner, name, spot, *_ in self.standing.added:
            if owner != home.number or not name.startswith(only): continue
            meshes, body, _ = self.standing.more[name]
            found += [body[0][body[1]] + spot] if solid else [mesh.v[mesh.t] + spot for mesh in meshes]
        return np.concatenate(found)


def reached(triangles):
    """How many triangles hang together with the first, and how many edges two of them have on the same side."""
    near, twice = {}, 0
    edge = lambda triangle, one, other: (tuple(triangle[one % 3]), tuple(triangle[other % 3]))
    for n, triangle in enumerate(triangles):
        for side in range(3):
            twice += edge(triangle, side, side + 1) in near
            near[edge(triangle, side, side + 1)] = n
    todo = [0]
    for n in todo: todo += {near[back] for side in range(3) if (back := edge(triangles[n], side + 1, side)) in near} - set(todo)
    return len(todo), twice


def struck(at, ways, triangles):
    """How far it is from a place along each way to the first triangle, or infinity."""
    first, one, other = triangles[:, 0], triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    turned, found = np.cross(at - first, one), []
    for way in np.asarray(ways, 'f8'):
        side = np.cross(way, other)
        size = (one * side).sum(1)
        beside = np.abs(size) < 1e-6
        size = np.where(beside, 1, size)
        u, v, far = ((at - first) * side).sum(1) / size, turned @ way / size, (other * turned).sum(1) / size
        hit = ~beside & (u > -1e-6) & (v > -1e-6) & (u + v < 1 + 1e-6) & (far > 1e-3)
        found.append(far[hit].min() if hit.any() else np.inf)
    return np.array(found)


def leaves(home):
    """The doors of a house as triangles."""
    found = []
    for way in home.doorways:
        side, up = np.array((-way.inward[1], way.inward[0], 0)) * way.width / 2, np.array((0, 0, way.height))
        corners = np.array((way.at - side, way.at + side, way.at + side + up, way.at - side + up)) * M
        found.append(corners[[(0, 1, 2), (0, 2, 3)]])
    return np.concatenate(found)


def shack():
    """A room of boards on uneven ground."""
    mission = SmallMission()
    mission.rough = .1
    mission.shack()
    mission.somebody(17, 16)
    return mission


def hut(*inhabitants):
    """One room, the door to the south, and people at these places."""
    mission = SmallMission()
    mission.hut()
    for place in inhabitants: mission.somebody(*place)
    return mission


def two_storeys(*inhabitants):
    mission = SmallMission()
    mission.two_storeys()
    for place in inhabitants: mission.somebody(*place)
    return mission


class Finding(unittest.TestCase):
    def test_a_hut_with_a_door(self):
        mission = hut((17, 16, .25), (17, 22))
        homes = Houses(mission)
        self.assertEqual([1], [home.people for home in homes])
        way, = homes.list[0].openings
        np.testing.assert_allclose(way.at[:2], mission.spot([16.5, 32, 19])[:2] / M, atol=.6)
        np.testing.assert_allclose(way.inward, (0, 1, 0), atol=1e-6)
        self.assertEqual((1., 2.25), (way.width, way.height))
        self.assertEqual(0, homes.at(mission.spot([17, 32.25, 16])))
        self.assertIsNone(homes.at(mission.spot([17, 32, 22])))
        self.assertIsNone(homes.at(mission.spot([17, 35.5, 16])), 'on the roof one is outdoors')

    def test_a_door_of_the_original_is_found_in_its_doorway(self):
        mission = hut((17, 16, .25))
        mission.door(16.5, 18.75, .25)
        home, = Houses(mission)
        self.assertEqual([True], [way.door for way in home.openings])

    def test_whoever_stands_before_the_door_makes_no_house(self):
        self.assertEqual(0, len(Houses(hut((16.5, 19.3)))))

    def test_an_empty_house_stays_as_it_is(self):
        self.assertEqual(0, len(Houses(hut())))

    def test_two_storeys_are_one_house_with_one_door(self):
        for place in ((17, 15, .25), (17, 15, 3.5)):
            with self.subTest(height=place[2]):
                home, = Houses(two_storeys(place))
                self.assertEqual(1, len(home.doorways), 'the stairs are no doorway')
                self.assertAlmostEqual(1.5, home.doorways[0].width)

    def test_people_on_both_storeys_share_the_house(self):
        self.assertEqual([2], [home.people for home in Houses(two_storeys((17, 15, .25), (17, 15, 3.5)))])

    def test_open_sheds_are_no_houses(self):
        canopy, shed, ruin, half = (SmallMission() for _ in range(4))
        canopy.block((14, 3, 14), (20, 3.25, 20))
        for x in (14, 19.75):
            for z in (14, 19.75): canopy.block((x, 0, z), (x + .25, 3, z + .25))
        shed.walls(14, 14, 6, 4, 3, doors=[('south', 14, 20, 3)])
        shed.block((14, 3, 14), (20, 3.25, 18))
        ruin.walls(14, 14, 6, 5, 1, doors=[('south', 16, 17, 1)])
        ruin.block((14, 3.25, 14), (20, 3.5, 19))
        half.walls(14, 14, 6, 5, 3, doors=[('south', 16, 17, 2.25)])
        half.block((14, 3, 14), (17, 3.25, 19))
        for name, mission in dict(canopy=canopy, shed=shed, ruin=ruin, half=half).items():
            with self.subTest(name):
                mission.somebody(15.5, 15.5)
                homes = Houses(mission)
                self.assertEqual((1, 0), (len(homes.residents), len(homes)))

    def test_guards_on_the_porch_stay_outside(self):
        mission = hut((17, 16, .25), (17, 20.6))
        mission.block((13, 3.25, 19), (21, 3.5, 21.5))
        homes = Houses(mission)
        self.assertEqual([1], [home.people for home in homes])
        self.assertIsNone(homes.at(mission.spot([17, 32, 20.6])))

    def test_two_houses_under_one_roof_stay_two(self):
        mission = hut((17, 16, .25), (27, 16, .25))
        mission.hut(24, door=('south', 26, 27, 2.25))
        mission.block((14, 3.25, 19), (30, 3.5, 21))
        self.assertEqual([1, 1], [home.people for home in Houses(mission)])

    def test_a_window_is_closed_and_no_way_in(self):
        mission = SmallMission()
        mission.block((14, 0, 14), (20, .25, 19))
        mission.walls(14, 14, 6, 5, 3.25, .25, [('south', 16, 17, 2.25), ('east', 15.5, 16.5, 2.25)])
        mission.block((19.5, .25, 15.5), (20, 1.25, 16.5))
        mission.block((14, 3.25, 14), (20, 3.5, 19))
        mission.somebody(17, 16, .25)
        homes = Houses(mission)
        home, = homes
        self.assertEqual(1, len(home.doorways))
        hole, = homes.holes(home)
        self.assertTrue(hole.day)
        np.testing.assert_allclose(np.ptp(hole.corners, 0) / M, (0, 1, 1.25), atol=1e-6)

    def test_walls_are_drawn_on_the_side_from_which_they_are_seen(self):
        mission = hut((17, 16, .25))
        homes = Houses(mission)
        points, normals, order, *_ = next(mission.meshes('masonry'))
        outside, inside = homes.split(mission.spot(points), normals @ FRAME.T, order)
        middle, way = mission.spot(points)[order].mean(1) / M, (normals @ FRAME.T)[order[:, 0]]
        roof, ceiling = (np.abs(middle[:, 2] - high) < .01 for high in (3.5, 3.25))
        ceiling &= way[:, 2] < 0
        self.assertTrue((outside | inside[0]).all(), 'no face is lost')
        self.assertTrue(outside[roof].all() and not inside[0][roof].any())
        self.assertTrue(inside[0][ceiling].any())

    def test_a_large_mission_takes_seconds(self):
        mission = SmallMission(200)
        for x in range(5, 190, 14):
            for z in range(5, 190, 14):
                mission.hut(x, z, door=('south', x + 2, x + 3, 2.25))
                mission.somebody(x + 3, z + 2, .25)
        start = time.time()
        self.assertEqual(14 ** 2, len(Houses(mission)))
        self.assertLess(time.time() - start, 60)


class Walking(unittest.TestCase):
    def test_paths_lead_up_the_stairs(self):
        homes = Houses(two_storeys((17, 15, 3.5)))
        home, = homes
        made = floors.paths(homes.spots, home, set(), [home.doorways[0].inside])
        self.assertEqual((len(made), 0), reached(made))
        corners = np.array(made)
        self.assertLess(corners[:, :, 2].min(), .4 * M)
        self.assertGreater(corners[:, :, 2].max(), 3.5 * M)
        self.assertTrue((np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])[:, 2] > 0).all())

    def test_paths_go_round_a_table(self):
        mission = hut((15.5, 15.5, .25))
        mission.thing('table', 18, 16, .25, (1.5, 1, 1.5))
        built = Built(mission)
        homes = built.standing.homes
        taken = floors.furnished(homes.spots, built.standing.models, [place for place, home in zip(built.standing.places, built.standing.owners) if home == 0])
        made = np.array(floors.paths(homes.spots, homes.list[0], taken, [homes.list[0].doorways[0].inside]))[:, :, :2]
        for spot, free in (((18, 32, 16), False), ((15.5, 32, 16), True)):
            away = mission.spot(spot)[:2] - made
            along = np.roll(made, -1, axis=1) - made
            left = along[..., 0] * away[..., 1] - along[..., 1] * away[..., 0]
            self.assertEqual(free, bool((left >= 0).all(1).any()))

    def test_rectangles_cover_every_square_once(self):
        squares = {(x, y) for x in range(5) for y in range(4)} - {(2, 2)}
        covered = [(x, y) for left, low, right, high in rectangles(squares) for x in range(left, right) for y in range(low, high)]
        self.assertEqual(sorted(squares), sorted(covered))


class Building(unittest.TestCase):
    def town(self):
        """A hut, a house of two storeys, and something and somebody in each and between them."""
        mission = SmallMission()
        mission.hut(8, door=('south', 10, 11, 2.25))
        mission.two_storeys(24, 12, door=('south', 27, 28.5, 2.25))
        self.below, self.upstairs, self.outdoors = mission.somebody(11, 16, .25), mission.somebody(29, 15, 3.5), mission.somebody(17, 26)
        mission.thing('table', 9.5, 15.5, .25)
        mission.thing('barrel', 20, 26)
        mission.lamp(11, 16, 2.5)
        mission.lamp(10, 26, 2.5)
        return mission

    def test_doors_lead_to_each_other(self):
        built = Built(self.town())
        self.assertEqual((2, 4), (len(built.made['CELL']), len(built.doors)))
        for form, row in built.doors.items():
            other, (x, y, _, _, _, looks) = ui(row[b'XTEL'][:4]), np.frombuffer(row[b'XTEL'][4:28], '<f4')
            self.assertEqual(form, ui(built.doors[other][b'XTEL'][:4]))
            self.assertNotEqual(built.room(form) is None, built.room(other) is None, 'one hangs in the land and one in the room')
            away = np.array((x, y)) - built.spot(other)[:2]
            self.assertLess(np.hypot(*away), 2.5 * M)
            self.assertGreater(away @ (math.sin(looks), math.cos(looks)), 0, 'one arrives with the door behind one')

    def test_paths_lead_through_both_doors(self):
        built = Built(self.town())
        self.assertEqual([], built.report['doors without a path'])
        listed, gates = built.made['NAVI']
        self.assertEqual(set(built.doors), {door for doors in gates.values() for door in doors})
        self.assertLessEqual(set(gates), {row[0] for row in listed})
        for form, row in built.doors.items():
            sheet = ui(row[b'XNDP'][:4])
            self.assertIn(form, gates[sheet])
            self.assertIn(P('<I', form), built.rows[sheet][1][b'NVDP'])

    def test_everything_is_where_it_belongs(self):
        mission = self.town()
        built = Built(mission)
        below, upstairs, outdoors = (built.room(built.named(f'FCT01Person{who}Ref')) for who in (self.below, self.upstairs, self.outdoors))
        self.assertTrue(below and upstairs and below != upstairs)
        self.assertIsNone(outdoors)
        table, = built.standing_as('FCT01_table')
        barrel, = built.standing_as('FCT01_barrel')
        self.assertEqual((below, None), (built.room(table), built.room(barrel)))
        np.testing.assert_allclose(built.spot(table), mission.spot([9.5, 32.25, 15.5]), atol=.01)
        self.assertEqual({below, upstairs, None}, {built.room(form) for form in built.standing_as('FCLamp')}, 'the house without a lamp got one')
        self.assertEqual({None}, {built.room(form) for form in built.standing_as('FCT01_house')})
        self.assertEqual({below, upstairs}, {built.room(form) for form in built.standing_as('FCT01_room')})

    def test_form_numbers_stay(self):
        """The same mission with its houses, and without looking for them: what both have keeps its number."""
        class Nothing(Houses):
            def _find(self): pass
        before, after = Built(self.town(), homes=Nothing), Built(self.town())
        self.assertEqual({}, before.made['CELL'])
        self.assertEqual(before.serial, after.serial, 'the joined pieces of the land are numbered from here')
        for form, (tag, row, _) in before.rows.items():
            self.assertEqual((tag, row.get(b'EDID'), row.get(b'NAME')), (after.rows[form][0], *(after.rows[form][1].get(key) for key in (b'EDID', b'NAME'))))
        new = {form - BASE for form in set(after.rows) - set(before.rows)}
        self.assertTrue(new)
        self.assertTrue(all(rooms.CELLS <= form < rooms.END or rooms.HUNG <= form < rooms.HUNG_END for form in new))

    def test_more_rooms_than_numbers_are_an_error(self):
        number = rooms.Numbers('doors', 5, 7)
        self.assertEqual([5, 6], [number(), number()])
        with self.assertRaisesRegex(ValueError, 'more doors than'): number()

    def test_a_floor_of_earth_comes_along(self):
        mission = SmallMission()
        mission.walls(14, 14, 6, 5, 3, doors=[('south', 16, 17, 2.25)])
        mission.block((14, 3, 14), (20, 3.25, 19))
        mission.somebody(17, 16)
        built = Built(mission)
        self.assertTrue(built.standing_as('FCT01_laid_floor'))
        self.assertTrue(all(built.room(form) for form in built.standing_as('FCT01_laid_floor')))


class Closed(unittest.TestCase):
    """A cell for a room has neither land nor sky: what the original left open there shows the void."""
    DOWN = (0, 0, -1),
    ASIDE = (.5, .7, 30)                   # units from a spot, so that no ray runs along the edge between two squares

    @classmethod
    def setUpClass(cls):
        half, level = SmallMission(), SmallMission()       # boards in one half, and bare ground in the other: below them, and at their height
        half.rough = .1
        half.block((14, 0, 14), (17, .25, 19))
        level.block((14, -.25, 14), (17, 0, 19))
        level.block((18, -.25, 15), (19, 0, 16), solid=False)          # a rug
        for mission in (half, level):
            mission.shack()
            mission.somebody(18, 16)
        missions = dict(shack=shack(), half=half, level=level, hut=hut((17, 16, .25)), storeys=two_storeys((17, 15, 3.5)))
        cls.built = {name: Built(mission) for name, mission in missions.items()}

    def each(self):
        """Every mission with its only house and the places of all spots in it."""
        for built in self.built.values():
            home, = built.standing.homes
            yield built, home, built.standing.homes.spots.places[home.spots] * M

    def test_a_floor_is_under_every_spot(self):
        for built, home, spots in self.each():
            for solid in (False, True):
                ground = built.triangles(home, solid)
                # A body on an edge may have its floor on one side only.
                falls = [min(abs(struck(spot + (x, y, 30), self.DOWN, ground)[0] - 30) for x, y in ((.5, .7), (-.7, .5), (-.5, -.7), (.7, -.5))) for spot in spots]
                self.assertLess(max(falls), .2 * M)

    def test_nothing_lies_hidden_below_a_laid_floor(self):
        built = self.built['shack']
        home, = built.standing.homes
        ground = built.triangles(home, True)
        for spot in built.standing.homes.spots.places[home.spots] * M:
            far = struck(spot + self.ASIDE, self.DOWN, ground)[0]
            self.assertEqual(np.inf, struck(spot + self.ASIDE - (0, 0, far + .1), self.DOWN, ground)[0])

    def test_no_two_floors_in_one_plane(self):
        for name, built in self.built.items():
            home, = built.standing.homes
            old, laid = (built.triangles(home, only=kind) for kind in ('room', 'laid_floor'))
            self.assertTrue(len(laid))
            # All over each piece, for a large one can reach under the boards with one corner only.
            for shares in ((1 / 3, 1 / 3, 1 / 3), (.8, .1, .1), (.1, .8, .1), (.1, .1, .8)):
                for place in np.einsum('i,nij->nj', shares, laid): self.assertGreater(abs(struck(place + (0, 0, 20), self.DOWN, old)[0] - 20), 1, (name, place / M))

    def test_a_floor_goes_on_behind_the_walls_and_through_the_door(self):
        built = self.built['shack']
        home, = built.standing.homes
        floor, wall = (built.triangles(home, only=name)[:, :, :2] for name in ('laid_floor', 'shell'))
        self.assertTrue((floor.min((0, 1)) < wall.min((0, 1))).all() and (floor.max((0, 1)) > wall.max((0, 1))).all())
        way, = home.doorways
        place = (way.at - way.inward * .3) * M + self.ASIDE
        self.assertLess(struck(place, self.DOWN, built.triangles(home, only='laid_floor'))[0], 60)

    def test_nobody_looks_out_of_a_room(self):
        turns = np.arange(24) * np.pi / 12 + .05
        ways = np.column_stack((np.cos(turns), np.sin(turns), np.zeros(len(turns))))
        for built, home, spots in self.each():
            around = np.concatenate((built.triangles(home), leaves(home)))
            way, = home.doorways
            for spot in spots[~way.is_before(spots / M)]: self.assertLess(struck(spot + (0, 0, 1.6 * M), ways, around).max(), np.inf, spot / M)

    def test_nothing_new_stands_in_the_way(self):
        ways = [(0, 0, 1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)]
        for built, home, spots in self.each():
            new = np.concatenate([built.triangles(home, True, only=name) for name in ('laid_floor', 'shell')])
            for spot in spots:
                up, *beside = struck(spot + (.5, .7, .3 * M), ways, new)
                self.assertGreater(up, 1.4 * M, spot / M)
                self.assertGreater(min(beside), .5 * M, spot / M)

    def test_only_the_whole_wall_closes_a_slit(self):
        built = self.built['shack']
        home, = built.standing.homes
        before, north = built.standing.mission.spot([17.05, 33.6, 16]), [(0, 1, 0)]
        old = np.concatenate([built.triangles(home, only=name) for name in ('room', 'panes')])
        self.assertEqual(np.inf, struck(before, north, old)[0])
        self.assertLess(struck(before, north, built.triangles(home, only='shell'))[0], 3 * M)

    def test_the_whole_wall_leaves_out_what_is_behind_a_door(self):
        for built, home, _ in self.each():
            wall = built.triangles(home, only='shell')
            for way in home.doorways:
                self.assertEqual(np.inf, struck((way.at + (0, 0, way.height / 2)) * M, [-way.inward], wall)[0])
                self.assertLess(struck((way.at + (0, 0, way.height + .1)) * M, [-way.inward], wall)[0], 2 * M, 'above the door it goes on')

    def test_the_whole_wall_looks_into_the_room(self):
        built = self.built['hut']
        home, = built.standing.homes
        wall = built.triangles(home, only='shell')
        ways = np.cross(wall[:, 1] - wall[:, 0], wall[:, 2] - wall[:, 0])
        self.assertTrue((((built.standing.mission.spot([17, 33, 16.5]) - wall.mean(1)) * ways).sum(1) > 0).all())

    def test_a_lamp_is_near_every_spot(self):
        for built, home, spots in self.each():
            lights = np.array([built.spot(form) for form in built.standing_as('FCLamp') if built.room(form)])
            self.assertEqual(len(lights), sum(ui(row.get(b'NAME', bytes(4))) == LAMP for _, row, _ in built.rows.values()), 'each light hangs in a lamp')
            for spot in spots:
                near = (np.hypot(*(lights[:, :2] - spot[:2]).T) < LAMPS_APART * M) & (lights[:, 2] > spot[2]) & (lights[:, 2] < spot[2] + 3.5 * M)
                self.assertTrue(near.any(), spot / M)

    def test_a_lamp_of_the_original_is_enough(self):
        mission = hut((17, 16, .25))
        mission.lamp(17, 16.5, 2.5)
        built = Built(mission)
        self.assertEqual(1, len([form for form in built.standing_as('FCLamp') if built.room(form)]))

    def test_grass_grows_only_in_the_open(self):
        mission = shack()
        for x, z in ((16, 16), (18, 17), (10, 10)): mission.thing('grass', x, z, size=(.5, .5, .5), plant=True)
        mission.thing('tree', 15, 15, plant=True)
        built = Built(mission)
        self.assertEqual([None], [built.room(form) for form in built.standing_as('FCT01_grass')])
        self.assertTrue(all(built.room(form) for form in built.standing_as('FCT01_tree')))


class Playing(unittest.TestCase):
    def setUp(self):
        mission = hut((17, 16, .25), (15.5, 16, .25))
        self.boss, self.guest = (int(person['Is']['Id'].rsplit('/', 1)[-1]) for person in mission.people)
        goals = tales.Goal(10, 'End it', tales.Kill((self.boss,)), 100), tales.Goal(20, 'Bring them', tales.Bring(self.guest), 100, marks='Safe')
        shout = tales.Shout(self.boss, 1400, 'Who is there?', 'A man.')
        self.built = Built(mission, tale(*goals, follows={self.guest: 'Follow'}, shouts=(shout,)))

    def test_a_goal_about_somebody_indoors(self):
        boss = self.built.named(f'FCT01Person{self.boss}Ref')
        self.assertTrue(self.built.room(boss))
        self.assertEqual([boss], self.built.game.aim(self.built.game.tale.goals[0]))
        said = self.built.scripts['FCT01']
        self.assertIn(play.form(boss), said)
        for row in (f'rOne player {play.NEAR}', 'rOne rOut 900', 'rOne player 1400'): self.assertIn(f'let iNear := Call rNear {row}', said)
        self.assertNotIn('GetDistance', said, 'units between a room and the land mean nothing')

    def test_the_mission_goes_on_indoors(self):
        cell, = self.built.made['CELL']
        here = self.built.scripts['FCT01Here']
        self.assertIn(play.form(cell), here)
        self.assertIn('GetParentCell', here)

    def test_whoever_follows_is_fetched_through_the_door(self):
        self.assertRegex(self.built.scripts['FCT01'], r'== 2 && iNear == 0[\s\S]+rOne\.MoveTo player')

    def test_the_squad_is_only_fetched_from_elsewhere(self):
        come = play.gather()['Come']
        self.assertIn('let iThere := Call rHere rOne', come)
        self.assertNotIn('GetParentWorldspace', come)

    def test_scripts_are_whole(self):
        for name, said in {**self.built.scripts, **play.gather(), 'Aside': play.aside(BASE)}.items():
            with self.subTest(name):
                words = re.findall(r'(?m)^\s*(if|endif|while|loop|begin|end)\b', said)
                for opens, closes in (('if', 'endif'), ('while', 'loop'), ('begin', 'end')): self.assertEqual(words.count(opens), words.count(closes))
                known = set(re.findall(r'(?m)^(?:ref|int|float)\s+(\w+)', said))
                self.assertLessEqual(set(re.findall(r'(?m)^\s*let (\w+)', said)), known)
                self.assertLessEqual(max(map(len, said.splitlines())), play.LONGEST)


class Streets(unittest.TestCase):
    def test_a_step_too_high_cuts_off_an_open_square(self):
        from worlds.tactics.walk import Walk
        walk = Walk.__new__(Walk)
        walk.half = 6
        walk.open = np.ones((12, 12), bool)
        walk.land = np.zeros_like(walk.open, float)
        walk.land[:, 6:] = M
        walk.street = walk._street((-96, 0, 0))
        self.assertTrue(walk.reaches((-96, 0, 0)))
        self.assertFalse(walk.reaches((96, 0, M)))
        walk.land[:2, 6] = M / 2
        walk.street = walk._street((-96, 0, 0))
        self.assertTrue(walk.reaches((96, 0, M)))
        walk.street[6, 9] = False
        self.assertFalse(walk.reaches((96, 0, M)), 'the whole body must fit')

    def test_no_landing_in_a_table(self):
        mission = hut((17, 16, .25))
        mission.thing('table', 16.5, 18, .25, (2, 1.5, 1.5))
        self.assertFalse(Built(mission).made['CELL'])

    def yard(self, front=True, deep=2.5):
        """A back door to a walled pit and, usually, a front door to the street."""
        mission = SmallMission()
        doors = [('south', 16, 17, 2.25)]
        if front: doors.append(('north', 16, 17, 2.25))
        mission.block((14, 0, 14), (20, .25, 19))
        mission.walls(14, 14, 6, 5, 3.25, .25, doors)
        mission.block((14, 3.25, 14), (20, 3.5, 19))
        mission.walls(14, 19, 6, deep, 2.5, doors=[('north', 14, 20, 2.5)])
        mission.somebody(17, 16, .25)
        return mission

    def test_an_enclosed_pit_belongs_to_the_house(self):
        mission = self.yard()
        built = Built(mission)
        self.assertEqual(2, len(built.doors))
        self.assertEqual(0, built.standing.homes.at(mission.spot([16.5, 32, 20])))
        self.assertEqual([], built.report['doors without a path'])

    def test_an_upper_gallery_is_not_the_street_below(self):
        mission = SmallMission()
        mission.two_storeys(gallery=True)
        mission.somebody(17, 15, 3.5)
        built = Built(mission)
        self.assertEqual(2, len(built.doors))
        self.assertEqual(0, built.standing.homes.at(mission.spot([15.5, 35.5, 11])))
        self.assertIsNone(built.standing.homes.at(mission.spot([15.5, 32, 11])))

    def test_no_way_out_leaves_the_house_in_the_land(self):
        mission = self.yard(front=False)
        self.assertEqual(1, len(Houses(mission)))
        built = Built(mission)
        self.assertFalse(built.made['CELL'])
        self.assertFalse(built.doors)
        self.assertIsNone(built.room(built.named('FCT01Person100Ref')))

    def test_only_the_good_door_leads_out(self):
        built = Built(self.yard(deep=18))
        self.assertEqual(2, len(built.doors))
        self.assertEqual([], built.report['doors without a path'])
        panes = built.standing_as('FCT01_shut_')
        self.assertEqual(2, len(panes))
        self.assertEqual({None, *built.made['CELL']}, {built.room(form) for form in panes})
        self.assertTrue(all(form not in built.doors for form in panes))


if __name__ == '__main__': unittest.main()
