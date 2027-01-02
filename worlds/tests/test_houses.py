"""Small street maps, built without the games or any exported files."""
import struct
import unittest
from collections import Counter, defaultdict
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from worlds.classic import happening, houses, rooms, telling
from worlds.classic.lamps import Lamps
from worlds.classic.nif import Skin
from worlds.classic.paint import Look
from worlds.classic.paths import Level, Paths
from worlds.classic.people import Folk
from worlds.classic.source import place
from worlds.classic.town import Stand
from worlds.crosscountry.records import ref

TOWN, CELLAR = ('test', 0), ('under', 0)


def tile(x, y):
    return y * 200 + x


def rectangle(x, y, width, height):
    return {tile(i, j) for i in range(x, x + width) for j in range(y, y + height)}


def transform(at):
    return [*np.eye(3).ravel(), *at]


class Map:
    name = 'test-0'
    outdoors = True
    entering = (tile(22, 18), 0)
    materials = []
    shapes = [[dict(piece=0, material=-1, at=transform((0, 0, 0)), many=None)]]

    def __init__(self):
        self.objects = []
        self.walkable = set()
        self.roofs = [0] * 10000
        self.things = []
        self.lights = []

    def piece(self, index):
        points = np.array([[0, 0, 0], [1, 0, 0], [1, 3, 0], [0, 3, 0]], float)
        if index == 1:
            uv = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float)
            return np.column_stack((uv[:, 0], np.zeros(4), uv[:, 1])), [], uv, [], np.array([0, 1, 2, 2, 3, 0])
        return points, [], [], [], np.array([0, 1, 2, 2, 3, 0])

    def floor(self):
        """Two exported floor squares, one in the house and one far away."""
        self.materials = [dict(values=dict(source_tiles=0))]
        self.floors = [1] * 10000
        self.grounds = {}
        self.shapes = self.shapes + [[dict(piece=1, material=0, at=None, many=dict(count=2, rows=[0], tones=[96]))]]
        self.things.append(dict(name='Floor_1', shape=1, at=transform((0, 0, 0))))
        rows = transform(place(tile(22, 22))) + transform(place(tile(90, 90)))
        self.raw = np.array([*rows, .11, .11, 0, 0, .45, .45, 0, 0], '<f4').view('u1')

    def bounds(self, shape):
        return np.zeros(3), np.array([1., 3., 0.])

    def add(self, kind, t, door=False):
        serial = len(self.objects) + 1
        self.objects.append(dict(serial=serial, type=kind, tile=t, door=door, subtype=0,
                                 values=[1], script=-1, art='model'))
        if kind != 1:
            self.things.append(dict(source_serial=serial, shape=0, at=transform(place(t))))
        return serial

    def building(self, x=20, door=True):
        for t in rectangle(x, 20, 6, 6):
            self.roofs[houses.square(t)] = 1
        self.walkable.update(rectangle(x + 1, 21, 4, 4))
        self.walkable.update(rectangle(x + 1, 17, 4, 3))
        for i in range(1, 4):
            self.add(1, tile(x + i, 23))
        if door:
            return self.add(2, tile(x + 2, 20), True)
        self.walkable.add(tile(x + 2, 20))


def builder(x, leaving=(), lines=None):
    """``leaving``: the ways out of any floor. ``lines``: the stops of each lift."""
    stem, level = x.name.rsplit('-', 1)
    town = stem, int(level)
    ways = SimpleNamespace(numbers={town: 0x400000, CELLAR: 0x402000}, names={town: 'Town', CELLAR: 'Cellar'},
                           leaving=defaultdict(list), lines=lines or {})
    for way in leaving:
        ways.leaving[way.here.floor].append(way)
    paint = SimpleNamespace(flatcolour=lambda c: 'colour', flat=lambda: 'flat',
                            look=lambda x, i, w: Look(Skin('colour', 'flat'), skip=i == 0), grit=lambda: 'grit',
                            pixels=lambda *_: np.ones((100, 100, 3)), _put=lambda *_: 'tiles')
    stand = Stand('Test', paint, None)
    folk = SimpleNamespace(refs={}, whose={}, brought={}, campaign='test', away=lambda _: 0,
                           cupboards=lambda x: {o['serial']: ('thing', 15) for o in x.objects if o['type'] == 0})
    handling = SimpleNamespace(things=lambda *_: {})
    made = rooms.Rooms('test', 'Test', ways, stand, folk, Lamps(100), handling)
    land = made.outdoors(x, (5000, 6000, 40), place(tile(24, 24)))
    return made, land


def build(x, leaving=(), below=None, lines=None):
    """A whole town, with its doors joined. ``below``: the map of a cellar."""
    made, land = builder(x, leaving, lines)
    made.put(land, 4096, houses.find(x))
    if below:
        floor = made.outdoors(below, (0, 0, 0), place(tile(22, 22)))
        floor.inside = set(below.walkable)
        made.rooms.append(floor)
    made.join(lambda _: None, {})
    return made, land


class Houses(unittest.TestCase):
    def setUp(self):
        self.x = Map()

    def test_door_and_arrivals(self):
        serial = self.x.building()
        house, = houses.find(self.x)
        way, = house.openings
        self.assertEqual(way.door, serial)
        self.assertIn(way.inside, house.tiles & self.x.walkable)
        self.assertIn(way.outside, self.x.walkable - house.tiles)
        for t, sign in ((way.inside, 1), (way.outside, -1)):
            self.assertAlmostEqual((place(t) - way.at) @ way.inward * sign, 1.5, delta=.6)

    def test_open_doorway(self):
        self.x.building(door=False)
        self.x.walkable.add(tile(23, 20))
        made, land = build(self.x)
        room, = made.rooms
        pane, = land.panes
        self.assertIn('dark', pane[1])
        self.assertEqual(room.panes[0][1], pane[1])
        self.assertEqual(made.leads[pane[0]][0], room.panes[0][0])
        self.assertEqual(made.leads[room.panes[0][0]][0], pane[0])

    def test_joined_by_internal_door(self):
        self.x.building()
        self.x.walkable.difference_update(rectangle(20, 22, 6, 1))
        self.assertFalse(houses.find(self.x))
        self.x.add(2, tile(22, 22), True)
        house, = houses.find(self.x)
        self.assertIn(tile(22, 22), house.tiles)
        self.assertEqual(len(house.openings), 1)

    def test_market(self):
        self.x.building(door=False)
        self.x.walkable.update(rectangle(19, 19, 8, 8))
        self.assertFalse(houses.find(self.x))

    def test_sealed_resident_does_not_count(self):
        self.x.building()
        self.x.objects[0]['tile'] = tile(25, 25)
        self.x.walkable.discard(tile(24, 24))
        house, = houses.find(self.x)
        self.assertNotIn(tile(25, 25), house.tiles)

    def test_eaves_are_no_way_in(self):
        """A roof that reaches two tiles past the walls leaves the door as the only way in."""
        self.x.building()
        self.x.walkable.update(rectangle(18, 8, 10, 12))
        before, = houses.find(self.x)
        sky = self.x.roofs[0]
        for y in range(16, 30, 2):
            for x in range(16, 30, 2):
                if self.x.roofs[houses.square(tile(x, y))] == sky:
                    self.x.roofs[houses.square(tile(x, y))] = sky + 1
        after, = houses.find(self.x)
        self.assertEqual(before.tiles, after.tiles)
        self.assertEqual([way.door for way in before.openings], [way.door for way in after.openings])

    def test_neighbours_and_shared_numbers(self):
        self.x.building()
        self.x.building(26)
        made, land = build(self.x)
        a, b = made.rooms
        self.assertFalse(a.inside & b.inside)
        self.assertEqual(b.first - a.first, rooms.HOUSE_SIZE)
        self.assertEqual(a.first, land.first + rooms.LOOSE)
        ids = {name: n for n, name in enumerate(made.stand.jobs, 40)}
        cells, sheets, gates = made.cells(ids, lambda name, *_: ids[name], {})
        self.assertEqual(len(sheets), 2)
        self.assertEqual(len(gates), 2)
        for i, room in enumerate((a, b)):
            self.assertIn(f'Town - House {i + 1}'.encode(), cells[room.first])
            form = land.first + rooms.HOUSE_LOOSE + i
            self.assertIn(struct.pack('<I', form), cells[room.first])

    def test_references_and_both_teleports(self):
        door = self.x.building()
        item = self.x.add(0, tile(22, 22))
        self.x.add(3, tile(21, 20))
        self.x.add(2, tile(23, 22))
        for name in ('Chair', 'Roof'):
            self.x.things.append(dict(name=name, model=name, shape=0, at=transform(place(tile(22, 23)))))
        self.x.lights.append(dict(at=place(tile(23, 22)), range=4, colour=(1, 1, 1), energy=3))
        made, land = build(self.x)
        room, = made.rooms
        known = rooms.numbers(self.x, land.first)
        self.assertEqual(len(land.lamps), 0)
        self.assertEqual(len(room.lamps), 1)
        self.assertEqual(len(made.stand.refs), 3)
        self.assertEqual(len(room.refs), 6)
        self.assertEqual(room.residents[1], known[1])
        room.people.append((123, (0, 0, 6), 0, 'ACHR', '', 1))
        ids = {name: i for i, name in enumerate(made.stand.jobs, 40)}
        cells, _, _ = made.cells(ids, lambda name, *_: ids[name], {})
        cell = cells[room.first]
        self.assertEqual(made.folk.refs[123], known[1])
        self.assertIn(struct.pack('<I', known[item]), cell)
        name, at, yaw, scale, use = made.stand.refs[0]
        self.assertEqual(use, ('door', known[door]))
        exterior = ref(use[1], ids[name], at, yaw, persist=True, extra=made.lead(use[1]))
        for data, target in ((exterior, room.exits[0].door), (cell, known[door])):
            self.assertEqual(struct.unpack_from('<I', data, data.index(b'XTEL') + 6)[0], target)
        self.assertIn(b'XNDP', cell)
        self.assertIn(b'NAVM', cell)

    def test_settle_once_for_the_whole_map(self):
        self.x.building()
        street = self.x.add(1, tile(22, 18))
        made, land = build(self.x)
        room, = made.rooms
        for obj in self.x.objects:
            obj.update(pid=1, at=place(obj['tile']), rotation=0)
        folk = made.folk
        folk.key = 'Test'
        folk.cast = []
        folk.count = Counter()
        folk.loose = []
        folk.person = lambda obj, *_: (100 + obj['serial'], 'ACHR')
        with patch('worlds.classic.people.owned.scripts', return_value={}), \
                patch('worlds.classic.people.owned.kinds', return_value={}), \
                patch('worlds.classic.people.brought.ready', return_value=[]):
            Folk.settle(folk, self.x, land.origin, land.middle, homes=land.homes)
        self.assertEqual([row[0] for row in folk.loose], [100 + street])
        self.assertEqual([row[-1] for row in room.people], [1, 2, 3])
        for _, at, _, _, _, serial in room.people:
            expected = room.spot(self.x.objects[serial - 1]['at']) + [0, 0, 6]
            np.testing.assert_allclose(at, expected)

    def test_two_distinct_openings(self):
        self.x.building()
        self.x.walkable.update(rectangle(21, 26, 4, 3))
        self.x.walkable.add(tile(22, 25))
        made, land = build(self.x)
        room, = made.rooms
        self.assertEqual(len(room.exits), 2)
        for outside, inside in zip(land.exits, room.exits):
            target, at, yaw = made.leads[outside.door]
            back, street, reverse = made.leads[inside.door]
            self.assertEqual((target, back), (inside.door, outside.door))
            np.testing.assert_allclose(at, room.spot(place(outside.to.tile)) + [0, 0, rooms.EYE])
            np.testing.assert_allclose(street, land.spot(place(inside.to.tile)) + [0, 0, rooms.EYE])
            self.assertAlmostEqual((yaw - reverse) % 360, 180)

    def test_floor_and_ceiling(self):
        self.x.building()
        self.x.floor()
        self.x.add(3, tile(21, 20))
        made, land = build(self.x)
        room, = made.rooms
        floor, = [row for row in room.refs if '_floor_' in row[0]]
        np.testing.assert_allclose(floor[1], room.spot(place(tile(22, 22))), atol=1e-4)
        ceiling, = [row for row in room.refs if row[0].endswith('ceiling')]
        self.assertEqual(made.stand.jobs[ceiling[0]][2][5], 210)

    def test_move_from_street_and_back(self):
        self.x.building()
        self.x.objects[-1]['script'] = 11
        made, land = build(self.x)
        room, = made.rooms
        with patch.object(happening.owned, 'scripts', return_value={11: 'front'}):
            stage = happening.stage('test.esp', 'TestLand', made.floors, made.rooms, made.folk, {})
        speech = SimpleNamespace(map='test', key='Test', var=lambda _: 1, campaign='test', script='local')
        writer = telling.Writer(telling.Telling(speech, None, stage), {}, 0)
        writer.t.keeps['local'] = {}
        for t, floor, target in ((tile(22, 23), room, stage.ref(room.first)),
                                 (tile(22, 18), land, stage.world)):
            move = writer.do_move_to(telling.SELF, t)
            self.assertEqual(move[0], 'let rRoom := ' + target)
            coords = ' '.join(writer.t.number(round(float(v))) for v in floor.spot(place(t)))
            self.assertEqual(move[1], 'rSelf.MoveToCell rRoom ' + coords)
        events = happening.Happening(speech, stage)
        self.assertIn(stage.ref(room.first), events.where())
        self.assertEqual(len(events.numbers), 1)
        scripts = {}
        helpers = events.helpers(scripts.__setitem__)
        self.assertIn(stage.ref(room.first), scripts['TestPut1'])
        self.assertIn('TestTile1.txt', helpers['Tile'])
        self.assertIn(stage.ref(room.first), scripts['TestTile1'])
        self.assertIn('MoveToCell', scripts['TestPut1'])
        self.assertIn('Between', writer.live_obj_distance(telling.SELF, telling.DUDE))
        speech.program = None
        with patch.object(telling, 'map_name', return_value='test'), \
                patch.object(telling, 'arrival', return_value=(0, tile(22, 23), 0)):
            self.assertEqual(writer.do_load_map(0, 0)[0], 'let rRoom := ' + stage.ref(room.first))
        with patch.object(telling, 'pointers', return_value={'gate': 'front'}):
            other = ['let rOther := Call (CompileScript "FCWorlds/TestOther.txt") r400100', 'if eval IsReference rOther']
            for step, order in ((writer.do_lock, 'Lock 50'), (writer.do_open, 'SetOpenState 1'), (writer.do_unlock, 'Unlock')):
                self.assertEqual(step(('extern', 'gate')), [f'r400100.{order}', *other, f'	rOther.{order}', 'endif'])

    def test_street_paths(self):
        self.x.building()
        made, land = build(self.x)
        paths = Paths(1, 2, Level(4), 3)
        paths.town(self.x, land.origin, land.middle, exclude=land.homes)
        self.assertTrue(paths.free)
        paths.bake(made.street_doors.items())
        made.street_gates = paths.door_triangles
        self.assertIn(b'XNDP', made.lead(land.exits[0].door))
        for t in made.rooms[0].inside:
            x, y = (land.spot(place(t))[:2] // 32).astype(int)
            board = paths.free.get((x // 128, y // 128))
            if board is not None:
                self.assertFalse(board[y % 128, x % 128])

    def test_limits(self):
        self.x.building()
        made, land = build(self.x)
        with self.assertRaises(ValueError):
            made.put(land, 4096, houses.find(self.x) * 25)
        room, = made.rooms
        room.next_door = rooms.HOUSE_SIZE
        with self.assertRaises(ValueError):
            room.reserve()
        room.lamps = [(123, (0, 0, 0))] * (rooms.ROOM - rooms.HOUSE_LOOSE)
        ids = {name: i for i, name in enumerate(made.stand.jobs, 40)}
        with self.assertRaisesRegex(ValueError, 'too much stands'):
            made.cells(ids, lambda name, *_: ids[name], {})
