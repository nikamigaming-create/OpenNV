"""Small street maps, built without the games or any exported files."""
import struct
import unittest
from collections import Counter, defaultdict
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from worlds.classic import house_walls, happening, house_names, houses, rooms, telling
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
                            pixels=lambda *_: np.ones((100, 100, 3)), sheet=lambda *_: np.full((100, 100, 3), 255, 'u1'), _put=lambda *_: 'tiles')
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


def wall_model(made):
    room, = made.rooms
    name, = [row[0] for row in room.refs if row[0].endswith('_cell_walls')]
    meshes, (vertices, faces), bounds = made.stand.jobs[name]
    return meshes, vertices.reshape(-1, 4, 3)


def placed(made, room):
    """Horizontal spans of the actual models in the cell, at eye level."""
    # The whole wall behind everything would hide the slits that are looked for here.
    rows = [row for row in room.refs if not row[0].endswith('_cell_shell')]
    rows.extend((name, at, yaw, 1, None) for _, name, at, yaw in room.panes)
    for name, at, yaw, scale, use in rows:
        angle = np.radians(yaw)
        c, s = np.cos(angle), np.sin(angle)
        for mesh in made.stand.jobs[name][0]:
            points = mesh.v * scale
            low = points[:, 2].min()
            if low + at[2] < 1.6 * rooms.M < points[:, 2].max() + at[2]:
                ends = np.unique(points[points[:, 2] == low, :2], axis=0)
                a, b = ends @ [[c, -s], [s, c]] + at[:2]
                normal = mesh.n[0, :2] if name.endswith('_cell_walls') else None
                yield a, b, normal


class HouseWalls(unittest.TestCase):
    def assert_clear(self, panels, a, b):
        """Nothing at eye level projects across the width of the opening."""
        width = np.linalg.norm(b - a)
        along = (b - a) / width
        inward = [-along[1], along[0]]
        for face in panels[panels[:, 0, 2] == 0]:
            ends = face[:2, :2] - a
            if np.max(abs(ends @ inward)) <= 1.1 * rooms.M:
                distances = ends @ along
                self.assertTrue(max(distances) < .001 or min(distances) > width - .001, face)

    def assert_closed(self, made, land):
        """The angular intervals of the walls must cover the whole circle without a slit."""
        room, = made.rooms
        spans = list(placed(made, room))
        points = [room.spot(place(t))[:2] for t in room.inside & land.x.walkable]
        points.extend(room.spot(place(o['tile']))[:2] for o in land.x.objects if o['serial'] in room.residents)
        points.extend(made.leads[exit.door][1][:2] for exit in land.exits)
        for point in points:
            angles = []
            for a, b, normal in spans:
                if normal is not None and (point - a) @ normal <= 0:
                    continue
                left, right = np.arctan2(*(a - point)[::-1]), np.arctan2(*(b - point)[::-1])
                low, high = sorted((left, right))
                if high - low > np.pi:
                    angles.extend([(-np.pi, low), (high, np.pi)])
                else:
                    angles.append((low, high))
            reached = -np.pi
            for low, high in sorted(angles):
                self.assertLessEqual(low, reached + 1e-6, (point, reached, low))
                reached = max(reached, high)
            self.assertAlmostEqual(reached, np.pi, delta=1e-6)

    def test_old_walls_on_either_side(self):
        tiles = rectangle(20, 20, 8, 6)
        outside = {n for t in tiles for n in houses.neighbours(t)} - tiles
        inside = {t for t in tiles if any(n in outside for n in houses.neighbours(t))}
        for ring in (inside, outside):
            self.assertEqual(list(houses.open_sides(tiles, ring)), [])
        x = Map()
        x.walkable.update(tiles)
        for t in outside:
            x.add(3, t)
        made, land = builder(x)
        made.put(land, 4096, [houses.House(tiles, [])])
        self.assertFalse(any(name.endswith('_cell_walls') for name in made.stand.jobs))

    def test_a_whole_wall_stands_behind_the_others(self):
        x = Map()
        x.building()
        made, land = build(x)
        room, = made.rooms
        name, = [row[0] for row in room.refs if row[0].endswith('_cell_shell')]
        panels = made.stand.jobs[name][1][0].reshape(-1, 4, 3)
        np.testing.assert_allclose(panels[:, 1], np.roll(panels[:, 0], -1, axis=0), atol=1e-4)
        low, high = panels.reshape(-1, 3).min(0), panels.reshape(-1, 3).max(0)
        for t in room.inside:
            self.assertTrue((low[:2] < room.spot(place(t))[:2]).all() and (room.spot(place(t))[:2] < high[:2]).all())

    def test_an_invisible_block_is_no_wall(self):
        x = Map()
        x.building()
        for i in (1, 3, 4):
            x.add(3, tile(20 + i, 20))
            x.things.pop()                      # the old maps bar the way there and show nothing
        made, land = build(x)
        self.assert_closed(made, land)

    def test_straight_front(self):
        tiles = rectangle(20, 20, 10, 6)
        ring = {n for t in tiles for n in houses.neighbours(t)} - tiles
        walls = ring - rectangle(21, 19, 9, 1)
        front, = houses.open_sides(tiles, walls)
        self.assertAlmostEqual(front.start[2], front.end[2])
        self.assertGreater(np.linalg.norm(front.end - front.start), 7)
        self.assertLess(front.start[2], min(place(t)[2] for t in tiles))

    def test_door_and_lintel(self):
        x = Map()
        x.building()
        made, land = build(x)
        self.assert_closed(made, land)
        meshes, panels = wall_model(made)
        lintel, = panels[panels[:, 0, 2] > 0]
        np.testing.assert_allclose(lintel[:, 2], np.array([3, 3, rooms.HEAD, rooms.HEAD]) * rooms.M)
        door, = [row for row in made.rooms[0].refs if row[4]]
        hinge = np.array(door[1][:2])
        along = (rooms.TURN @ [1, 0, 0])[:2]
        np.testing.assert_allclose(lintel[:2, :2], [hinge, hinge + rooms.M * along], atol=1e-4)
        self.assert_clear(panels, hinge, hinge + rooms.M * along)

    def test_pane_and_partial_wall(self):
        x = Map()
        x.building(door=False)
        x.walkable.add(tile(23, 20))
        made, land = build(x)
        self.assert_closed(made, land)
        pane, = made.rooms[0].panes
        _, panels = wall_model(made)
        half = np.ptp(made.stand.jobs[pane[1]][0][0].v[:, 0]) / 2
        offset = half * (rooms.TURN @ [1, 0, 0])[:2]
        self.assert_clear(panels, pane[2][:2] - offset, pane[2][:2] + offset)
        x.add(3, tile(20, 22))
        made, land = build(x)
        self.assert_closed(made, land)

    def test_staggered_leaves(self):
        x = Map()
        x.building()
        x.add(2, tile(23, 20), True)
        made, land = build(x)
        self.assertEqual(len(made.rooms[0].exits), 2)
        self.assert_closed(made, land)

    def test_floor_extends_past_contents(self):
        x = Map()
        x.building()
        x.add(2, tile(20, 22))
        made, land = builder(x)
        with patch.object(made.stand, 'floors', wraps=made.stand.floors) as floors:
            made.put(land, 4096, houses.find(x))
        selected = floors.call_args.args[-1]
        self.assertIn(houses.square(tile(18, 22)), selected)
        self.assertNotIn(houses.square(tile(90, 90)), selected)

    def test_every_town_has_walls_of_its_own(self):
        self.assertNotEqual(house_walls.wall('Vault City'), house_walls.wall('New Reno'))
        self.assertEqual(house_walls.wall('Hub'), house_walls.CRAFTSMAN)

    def test_corners_collision_lighting_and_paint(self):
        x = Map()
        tiles = rectangle(20, 20, 42, 9) - rectangle(25, 24, 37, 5)
        x.walkable.update(tiles)
        made, land = builder(x)
        made.put(land, 4096, [houses.House(tiles, [])])
        self.assert_closed(made, land)
        meshes, panels = wall_model(made)
        self.assertEqual(len(meshes), len(panels))
        np.testing.assert_allclose(panels[:, 1], np.roll(panels[:, 0], -1, axis=0), atol=1e-4)
        for mesh, panel in zip(meshes, panels):
            self.assertEqual(mesh.skin, house_walls.wall(land.town))
            self.assertEqual(len(mesh.t), 2)
            width = np.linalg.norm(panel[1] - panel[0])
            self.assertLessEqual(width, rooms.CHUNK)
            self.assertAlmostEqual(np.ptp(mesh.uv[:, 0]) * 2.5 * rooms.M, width, delta=.001)
            np.testing.assert_allclose(mesh.uv[:, 1] * 2.5 * rooms.M, -mesh.v[:, 2], atol=.001)
            for a, b, c in mesh.v[mesh.t]:
                self.assertGreater(np.cross(b - a, c - a) @ mesh.n[0], 0)
            mid = panel[:2].mean(0)
            nearest = min((made.rooms[0].spot(place(t)) for t in tiles),
                          key=lambda p: np.linalg.norm(p - mid))
            self.assertGreater((nearest - mid) @ mesh.n[0], 0)


class Houses(unittest.TestCase):
    def setUp(self):
        nobody = patch.object(rooms.owned, 'scripts', return_value={})
        nobody.start()
        self.addCleanup(nobody.stop)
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
        for room in (a, b):
            self.assertIn(rooms.LAMP, [form for form, _ in room.lamps])
            room.lamps.clear()                  # so that the next loose number belongs to the floor
        self.assertFalse(a.inside & b.inside)
        self.assertEqual(b.first - a.first, rooms.HOUSE_SIZE)
        self.assertEqual(a.first, land.first + rooms.LOOSE)
        ids = {name: n for n, name in enumerate(made.stand.jobs, 40)}
        cells, sheets, gates = made.cells(ids, lambda name, *_: ids[name], {})
        self.assertEqual(len(sheets), 2)
        self.assertEqual(len(gates), 2)
        for i, room in enumerate((a, b)):
            self.assertIn(b'Town Home', cells[room.first])
            form = land.first + rooms.HOUSE_LOOSE + 3 * i
            for offset, part in enumerate(('ceiling0_0', 'walls', 'shell')):
                name, = [row[0] for row in room.refs if row[0].endswith('_cell_' + part)]
                record = ref(form + offset, ids[name], (0, 0, 0))
                self.assertIn(record, cells[room.first])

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
        self.assertEqual(len(room.refs), 8)
        self.assertEqual(sum(row[0].endswith('_cell_walls') for row in room.refs), 1)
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
        ceiling, = [row for row in room.refs if '_ceiling' in row[0]]
        self.assertEqual(made.stand.jobs[ceiling[0]][2][5], 210)

    def test_a_house_is_called_after_who_lives_there(self):
        self.assertEqual(house_names.name('fallout-2', 'The Den', ['dccustmr', 'DCTubby', None]), "Tubby's")
        self.assertEqual(house_names.name('fallout-2', 'The Den', [None]), 'The Den Home')

    def test_a_tent_stays_open(self):
        self.x.building()
        walls = [self.x.add(3, tile(21 + i, 20)) for i in (0, 2, 3)]
        self.assertEqual(len(houses.find(self.x)), 1)
        for serial in walls:
            self.x.objects[serial - 1]['art'] = 'art\\walls\\YLF100.FRM'
        self.assertEqual(houses.find(self.x), [])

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
            self.assertEqual(writer.do_lock(('extern', 'gate')), ['r400100.Lock 50'])
            for step, order in ((writer.do_open, 'SetOpenState 1'), (writer.do_unlock, 'Unlock')):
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
