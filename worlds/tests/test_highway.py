"""Road generation contracts, independent of the private game and its saves."""
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import math
import unittest

from worlds.crosscountry import highway as road
from worlds.crosscountry import timetable
from worlds.crosscountry import seaway
from worlds.crosscountry import coastworks
from worlds.crosscountry import roadfleet
from worlds.crosscountry import rail
from worlds.crosscountry import industry


class Highway(unittest.TestCase):
    def test_supports_clear_the_river_and_lower_freeway(self):
        from worlds.crosscountry import atlas
        self.assertNotEqual(atlas.PIER, 0x395b)  # Broken pillar intrudes into the road
        for region in road.REGIONS:
            placed = list(atlas.bridge_supports(region))
            if region.bridge is None:
                self.assertEqual(placed, [])
                continue
            self.assertEqual(len(placed), 2 if region.number == 8 else 3)
            self.assertEqual(sum(p[2] - region.bridge for p in placed), 0)
            for form, x, y, z, yaw in placed:
                self.assertEqual((form, x, yaw), (atlas.PIER, 0, 90))
                self.assertLess(z + 1856.3, region.ridge + atlas.DECK_Z - 45)
                self.assertLess(z + 1912.3, region.ridge + atlas.DECK_Z)
                if region.number == 8:
                    self.assertGreater(abs(y-region.bridge) - 320, 1024)

    def test_deck_probe_uses_the_highest_facet_and_fails_in_the_void(self):
        import numpy as np
        from worlds.tests.road_clearance import deck_height
        tri = np.array([[0., 0., 1.], [2., 0., 2.], [0., 2., 3.]])
        faces = np.stack([tri, tri[::-1] - (0, 0, 4)])
        self.assertAlmostEqual(deck_height(faces, (.5, .5)), 1.75)
        with self.assertRaisesRegex(ValueError, 'Missing bridge'):
            deck_height(faces, (2., 2.))

    def test_airfield_joins_the_road_and_clears_the_entire_paved_span(self):
        import numpy as np
        field = road.airfield
        western = next(road.layout())
        terrain = road.Surface(western.region, through=True)
        road.join(terrain)
        strip = field.Airfield(western.west, road.WIDTH)
        start = (strip.x0 - terrain.x0) // road.SPACING
        row = (western.region.bound - terrain.y0) // road.SPACING + 1
        np.testing.assert_array_equal(strip.heights[1], terrain.heights[row, start:start + strip.heights.shape[1]])
        self.assertEqual(strip.north % road.CELL, 0)
        self.assertEqual(strip.threshold[1], strip.north - field.MARGIN - field.TILE // 2)
        tiles = [p for p in strip.places() if p[0] == field.FLAT]
        self.assertEqual(len(tiles), field.TILES)
        for i, (_, x, y, z, yaw, scale) in enumerate(tiles):
            self.assertEqual((x, y, z, yaw, scale),
                             (0, strip.south + field.MARGIN + (i + .5) * field.TILE, 0, 90, 1))
            dx = np.arange(-field.TILE // 2, field.TILE // 2 + 1, road.SPACING)
            ys = (y + dx - strip.y0) // road.SPACING + 1
            xs = (x + dx - strip.x0) // road.SPACING + 1
            self.assertTrue(np.all(strip.heights[np.ix_(ys, xs)] * 8 == -24))
        self.assertGreater(abs(field.SERVICE_X) - field.HANGAR_HALF, field.TILE // 2)

    def test_foundations_clear_both_routes_and_keep_the_rail_and_road_profile(self):
        import numpy as np
        seen = set()
        for section in road.layout():
            t = road.Surface(section.region, through=True)
            road.join(t)
            xs = t.x0 - 128 + np.arange(t.heights.shape[1]) * 128
            for x in range(-road.WIDTH, road.WIDTH):
                for y in range(-t.r.bound // road.CELL, t.r.bound // road.CELL):
                    t.cell(x, y)
            for site in t.industry:
                seen.add(site.name)
                rows = np.abs(t.axis - site.y) <= site.radius + 128
                self.assertGreater(np.min(np.abs(t.main[rows] - site.x)), site.radius + 470)
                self.assertGreater(np.min(np.abs(t.rail_x[rows] - site.x)), site.radius + 235)
                self.assertLess(abs(site.x) + site.radius, road.WIDTH * road.CELL)
                pad = np.hypot(xs[None, :] - site.x, t.axis[:, None] - site.y) <= site.radius + 182
                self.assertTrue((t.heights[pad] * 8 == site.z).all(), (section.region.name, site))
                body = industry.RECIPES[site.name]()
                self.assertTrue(any(p.solid for p in body.blocks + body.columns))
            for _, x, y, *_ in road.verge(t):
                self.assertFalse(industry.reserved(t.industry, x, y, 480))
        self.assertEqual(seen, set(industry.RECIPES))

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
        vehicles = 5 + 2 * len(roadfleet.FLEET) + 2
        self.assertEqual(len(stock), vehicles * (first - last) // road.BAY)
        for y in range(first - 1, last, -128):
            home = first - (first - y) // road.BAY * road.BAY - 2048
            self.assertLessEqual(abs(home // road.CELL - y // road.CELL), 1)

    def test_air_and_water_run_to_their_landings(self):
        spans = list(road.layout())
        info = dict(west=spans[0].west - 2048, east=spans[-1].east + 2048,
                    coast=spans[-1].east,
                    sections=[dict(name=s.region.name, id=s.region.number, west=s.west) for s in spans])
        road_service, plane, boat, *road_routes = timetable.services(info)
        mail = road_routes.pop()
        self.assertEqual((mail.number, mail.vehicle, mail.mode), (rail.ROUTE, rail.NAME, 'RAIL'))
        self.assertEqual(mail.stations, road_service.stations)
        self.assertEqual([s.vehicle for s in road_routes], [v.name for v in roadfleet.FLEET])
        for s in road_routes:
            self.assertEqual(s.stations, road_service.stations)
            self.assertAlmostEqual(s.seconds(s.origin), (s.origin - s.end) / s.speed + 1 / s.response)
        self.assertEqual(plane.stations, road_service.stations)
        self.assertEqual(boat.origin, info['coast'] - seaway.PIER)
        self.assertEqual(boat.end, info['coast'] - seaway.LENGTH + seaway.PIER)
        for service in (plane, boat, mail):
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
            drive = (folder / road.SCRIPT / 'Drive.txt').read_text()
            menu = (folder / road.SCRIPT / 'Departures.txt').read_text()
            self.assertIn(mail.vehicle, menu)
            self.assertIn('FCHighway/RailPath.txt', drive)
            self.assertIn(f'let fBrake := {mail.brake}', drive)
            self.assertIn(f'let fCruise := {mail.speed}', drive)
            self.assertIn(f'let fResponse := {mail.response}', drive)
            for v in roadfleet.FLEET:
                self.assertIn(v.name, menu)
                settings = drive.split('elseif iRoute == ' + str(v.route) + '\n', 1)[1].split('    else', 1)[0]
                for variable, value in (('iOffset', v.slot), ('fCruise', v.speed),
                                        ('fResponse', v.response), ('fFloor', v.floor)):
                    self.assertIn(f'let {variable} := {value}', settings)
            with self.assertRaises(ValueError):
                timetable.departures([plane, road_service, boat])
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
            return SimpleNamespace(r=r, parts=list(trunk(r, through=True)))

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

    def test_distant_crowns_stay_over_their_own_roots(self):
        from worlds.crosscountry import distance, tidewoods
        for name, tree in tidewoods.TREES.items():
            for yaw, scale in ((0, .72), (133, 1.38), (295, 1.)):
                origin = 5700, -1300000, -127
                terrain = SimpleNamespace(structures={1: tree}, footing=lambda x, y: origin[2])
                sketch = distance.Drawing(terrain)
                sketch.sketch(1, *origin, yaw, scale)
                self.assertTrue(sketch.t)
                for x, y, z in sketch.v:
                    self.assertLessEqual(math.dist((x, y), origin[:2]), tree.radius * 70 * scale, name)
                    self.assertLessEqual(z, origin[2] + (tree.high * 70 + 135) * scale, name)
                self.assertGreater(max(z for _, _, z in sketch.v), origin[2] + .96 * tree.high * 70 * scale)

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

    def test_track_joints_match_driving_line_at_near_and_far_distance(self):
        import numpy as np
        from worlds.crosscountry import distance
        spans = list(road.layout())
        horizon = rail.Horizon()
        station = None
        for s in spans:
            ys, track = rail.survey(s.region)
            points = np.stack((track[:, 0], ys + s.middle, track[:, 1]), axis=1)
            if station is not None:
                np.testing.assert_array_equal(station, points[0])
            station = points[-1]
            for i, span in enumerate(rail.spans(s.region)):
                yaw, pitch = math.radians(span.yaw), math.radians(span.pitch)
                direction = np.array([math.sin(yaw) * math.cos(pitch), math.cos(yaw) * math.cos(pitch),
                                      -math.sin(pitch)])
                middle = np.array([span.x, span.y + s.middle, span.z])
                delta = direction * (rail.SPAN / 2) * span.scale
                np.testing.assert_allclose([middle + delta, middle - delta], points[i:i+2], atol=.001)
                drawing = distance.Drawing(SimpleNamespace(structures={1: horizon}))
                drawing.sketch(*horizon.place(1, span, s.middle))
                for end in (0, 1):
                    self.assertTrue(any(abs(v[2] - points[i+end, 2]) < .001 for v in drawing.v))
                self.assertLessEqual(abs(math.floor(span.x / road.CELL) - 1), 1)
        self.assertEqual(len(horizon.rises) * rail.SPAN, spans[0].west - spans[-1].east)

    def test_cab_loop_has_no_player_transfer_or_gear_edit(self):
        code = (Path(road.__file__).with_name('highway') / 'Drive.txt').read_text().casefold()
        self.assertNotIn('player.moveto', code)
        self.assertNotIn('.movetocell', code)
        self.assertNotIn('additem', code)
        self.assertNotIn('removeitem', code)
        self.assertIn('player.setposex', code)
        for part in ('rdeck', 'rcab', 'rwheel'):
            self.assertIn(part + '.setposex', code)


if __name__ == '__main__':
    unittest.main()
