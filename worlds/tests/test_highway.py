"""Road generation contracts, independent of the private game and its saves."""
from pathlib import Path
from tempfile import TemporaryDirectory
import math
import unittest

from worlds.crosscountry import highway as road
from worlds.crosscountry import timetable
from worlds.crosscountry import seaway
from worlds.crosscountry import coastworks


class Highway(unittest.TestCase):
    def test_schedule_matches_throttle_and_both_endpoints(self):
        spans = list(road.layout())
        info = dict(west=spans[0].west - 2048, east=spans[-1].east + 2048,
                    sections=[dict(name=s.region.name, west=s.west) for s in spans])
        route = next(timetable.services(info))
        card = route.card()
        self.assertEqual(len(card['stations']), 9)
        self.assertAlmostEqual(route.seconds(route.end), 0, places=8)
        self.assertEqual(card['stations'][0]['metres'], 0)
        self.assertEqual(card['stations'][-1]['metres'], 21594.47)
        self.assertAlmostEqual(route.seconds(route.origin, route.speed),
                               (route.origin - route.end) / route.speed)
        for fps in (30, 60, 90):
            v, y, frame = 0., route.origin, 0
            gain = 1 - math.exp(-route.response / fps)
            for stop in card['stations']:
                while y > stop['y']:
                    v += (route.speed - v) * gain
                    y -= v / fps
                    frame += 1
                self.assertAlmostEqual(frame / fps, stop['seconds'], delta=.006 + 1 / fps)
        with self.assertRaises(ValueError):
            route.seconds(route.end - 1)
        with self.assertRaises(ValueError):
            timetable.Service(1, 'LAND', 'bad', 500, .3, 90, 0,
                              (('A', 90), ('B', 70), ('C', 71), ('D', 0)))

    def test_streamed_vehicle_has_no_bay_gaps(self):
        spans = list(road.layout())
        first, last = spans[0].west, spans[-1].east
        stock = list(road.rolling_stock(first, last))
        self.assertEqual(len(stock), 5 * (first - last) // road.BAY)
        for y in range(first - 1, last, -128):
            home = first - (first - y) // road.BAY * road.BAY - 2048
            self.assertLessEqual(abs(home // road.CELL - y // road.CELL), 1)

    def test_air_and_water_run_to_their_landings(self):
        spans = list(road.layout())
        info = dict(west=spans[0].west - 2048, east=spans[-1].east + 2048,
                    coast=spans[-1].east,
                    sections=[dict(name=s.region.name, id=s.region.number, west=s.west) for s in spans])
        road_service, plane, boat = timetable.services(info)
        self.assertEqual(plane.stations, road_service.stations)
        self.assertEqual(boat.origin, info['coast'] - seaway.PIER)
        self.assertEqual(boat.end, info['coast'] - seaway.LENGTH + seaway.PIER)
        for service in (plane, boat):
            for fps in (30, 60, 90):
                speed, frame, y = 0, 0, service.origin
                gain = 1 - math.exp(-service.response / fps)
                while y > service.end:
                    speed += (service.speed - speed) * gain
                    speed = min(speed, math.sqrt(2 * service.brake * (y - service.end)))
                    y -= speed / fps
                    frame += 1
                    if frame > 1200 * fps:
                        self.fail('No arrival')
                self.assertAlmostEqual(service.seconds(service.origin), frame / fps, delta=.27)
        with TemporaryDirectory() as d:
            folder = Path(d)
            road.controls(folder, info)
            for script in (folder / road.SCRIPT).glob('*.txt'):
                self.assertNotIn('@', script.read_text(encoding='cp1252'))
            for name in ('Pilot', 'Drive'):
                text = (folder / road.SCRIPT / (name + '.txt')).read_text().lower()
                self.assertIn('player.setposex', text)
                for cheat in ('tgm', 'player.moveto', 'player.additem', 'player.removeitem', 'setghost',
                              'togglecollision', 'setglobalvalue', 'forceav', 'set gamehour'):
                    self.assertNotIn(cheat, text)

    def test_channel_depth_and_static_clearance(self):
        coast = seaway.Atlantic(list(road.layout())[-1].east, road.WIDTH)
        coast.verify()
        things = road.route_shop.ids(road.SELF)
        radius = {'Pier': 350, 'Light': 280, 'GreenCan': 52, 'RedNun': 52}
        radius.update({key: make().radius * 70 * 1.202 for key, make in coastworks.RECIPES.items()})
        radius.update({key: tree.radius * 70 * 1.202 for key, tree in road.route_shop.tidewoods.TREES.items()})
        for form, x, y, z, yaw, scale in coast.places(things):
            name = next(key for key, value in things.items() if value == form)
            if name == 'Gangway':
                self.assertLess(x + 140 + seaway.BEAM, seaway.channel(seaway.PIER) - seaway.CHANNEL)
                self.assertLessEqual(seaway.GANGWAY_END, seaway.PIER)
                continue
            dx = abs(x - seaway.channel(coast.north - y))
            reach = radius.get(name, 129) * scale
            if y < coast.y0 + seaway.PIER:
                self.assertGreater(coast.y0 + seaway.PIER - y - reach, seaway.END_CLEARANCE, name)
            else:
                self.assertGreater(dx - reach, seaway.CHANNEL + seaway.BEAM, name)

    def test_woods_take_root_on_land_and_keep_the_southern_banks_distinct(self):
        woods = road.route_shop.tidewoods
        coast = seaway.Atlantic(list(road.layout())[-1].east, road.WIDTH)
        things = road.route_shop.ids(road.SELF)
        rows = list(woods.stands(coast, things))
        self.assertEqual(rows, list(woods.stands(coast, things)))
        names = {things[name]: name for name in woods.TREES}
        self.assertEqual({base for base, *_ in rows}, set(names))
        for base, x, y, z, yaw, scale in rows:
            self.assertGreater(z, seaway.SEA)
            self.assertAlmostEqual(coast.ground(x, y) - z, 6)
            self.assertLess(abs(x) + woods.TREES[names[base]].radius * 70 * scale, coast.width * road.CELL)
            if names[base].endswith('Palm'):
                self.assertGreater((coast.north - y) / road.CELL, 100)
            if names[base].endswith('Fir'):
                self.assertLess((coast.north - y) / road.CELL, 50)

    def test_landmarks_share_their_distant_silhouette_and_keep_the_channel_open(self):
        coast = seaway.Atlantic(list(road.layout())[-1].east, road.WIDTH)
        objects = road.route_shop.ids(road.SELF)
        shapes = {objects[key]: make() for key, make in coastworks.RECIPES.items()}
        places = list(coast.waterfront(objects))
        self.assertEqual({p[0] for p in places}, set(shapes))
        for base, x, y, z, yaw, scale in places:
            self.assertEqual(z, seaway.SEA)
            b = shapes[base]
            self.assertTrue(any(p.solid for p in b.blocks + b.columns))
            self.assertTrue(b.columns or any(p.distant for p in b.blocks))
            # Independently evaluate the actual rotated footprints against
            # the curve, including the extreme bow and rudder offsets.
            angle = math.radians(yaw)
            for part in b.blocks:
                for i in (-.5, .5):
                    for j in (-.5, .5):
                        u = (part.x + i * part.width) * scale * 70
                        v = (part.y + j * part.depth) * scale * 70
                        px = x + u * math.cos(angle) + v * math.sin(angle)
                        py = y + v * math.cos(angle) - u * math.sin(angle)
                        if y < coast.y0 + seaway.PIER:
                            self.assertGreater(coast.y0 + seaway.PIER - py, seaway.END_CLEARANCE)
                        else:
                            self.assertGreater(abs(px - seaway.channel(coast.north - py)), seaway.CHANNEL + seaway.BEAM)

    def test_horizon_has_all_four_children_at_each_split(self):
        from worlds.crosscountry.highway_lod import tiles
        coverage = set(tiles(337, 185))
        for level, x, y in coverage:
            if level > 4:
                half = level // 2
                for dx in (0, half):
                    for dy in (0, half):
                        self.assertIn((half, x + dx, y + dy), coverage)

    def test_one_owner_for_every_cell_and_shared_joint(self):
        spans = list(road.layout())
        self.assertEqual([s.region.number for s in spans], list(range(1, 9)))
        self.assertEqual(spans[0].west, -spans[-1].east)
        cells = []
        for s in spans:
            self.assertEqual(s.west % road.CELL, 0)
            self.assertEqual(s.east % road.CELL, 0)
            cells.extend(range(s.east // road.CELL, s.west // road.CELL))
        self.assertEqual(sorted(cells), list(range(spans[-1].east // road.CELL, spans[0].west // road.CELL)))
        from worlds.crosscountry.atlas import trunk
        from types import SimpleNamespace
        def survey(r):
            return SimpleNamespace(r=r, parts=list(trunk(r)))

        for a, b in zip(spans, spans[1:]):
            self.assertEqual(a.east, b.west)
            first = list(road.hardtop(survey(a.region), False))
            second = list(road.hardtop(survey(b.region), True))
            for base, _, _, _, turn, _ in first + second:
                if base == road.WHOLE:
                    self.assertEqual(turn, 90)
            def centres(rows, s):
                return [(x, z) for base, x, y, z, _, _ in rows if y + s.middle == a.east]
            self.assertEqual(centres(first, a), [])
            self.assertEqual(centres(second, b), [(0, 0)])

    def test_grade_windows_have_a_shared_sample(self):
        import numpy as np
        samples = np.array([(i * 2, 7) for i in range(258)])
        with TemporaryDirectory() as d:
            folder = Path(d)
            road.path_functions(folder, samples, list(road.layout()))
            a = (folder / 'Grade0.txt').read_text()
            b = (folder / 'Grade1.txt').read_text()
            self.assertIn('fAt <= 32768', a)
            self.assertIn('(0.015625000) * (fAt - 0)', a)
            self.assertIn('fAt <= 128', b)
            self.assertIn('((512) +', b)
            self.assertIn('((7))', a)
            self.assertIn('((7))', b)

    def test_cab_loop_has_no_player_transfer_or_gear_edit(self):
        code = (Path(road.__file__).with_name('highway') / 'Drive.txt').read_text().casefold()
        self.assertNotIn('player.moveto', code)
        self.assertEqual([line.split('.')[0].strip() for line in code.splitlines() if '.movetocell' in line],
                         ['rdeck', 'rcab', 'rwheel'])
        self.assertNotIn('additem', code)
        self.assertNotIn('removeitem', code)
        self.assertIn('player.setposex', code)
        self.assertIn('rdeck.movetocell fchighway', code)


if __name__ == '__main__':
    unittest.main()
