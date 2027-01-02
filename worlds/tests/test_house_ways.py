"""Who and what is in a house: scripts, doors, stairs, lifts and counters. Built without the games."""
import pickle
import struct
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from worlds.classic import happening, houses, litter, rooms, telling
from worlds.classic.lifts import SPOT, Lifts
from worlds.classic.source import place
from worlds.classic.ways import Spot, Way
from worlds.plugin_records import records
from worlds.tests.test_houses import CELLAR, TOWN, Map, build, rectangle, tile

WITH = 'if eval (Call (CompileScript "FCWorlds/TestSameSpace.txt") rSelf player)'


def cellar():
    x = Map()
    x.name = 'under-0'
    x.outdoors = False
    x.walkable.update(rectangle(20, 20, 6, 6))
    x.add(3, tile(22, 19))
    return x


def written(made, held=None):
    """The finished cells of all rooms, by their form numbers."""
    ids = {name: i for i, name in enumerate(made.stand.jobs, 40)}
    return made.cells(ids, lambda name, *_: ids[name], held or {})[0]


def set_stage(made, scripts=None):
    with patch.object(happening.owned, 'scripts', return_value=scripts or {}):
        return happening.stage('test.esp', 'TestLand', made.floors, made.rooms, made.folk, {})


def speaking():
    return SimpleNamespace(map='test', key='Test', var=lambda _: 1, campaign='test', script='local',
                           words=lambda e: [(0, e[1])], measure=lambda e: e if isinstance(e, int) else None)


def writing(stage):
    writer = telling.Writer(telling.Telling(speaking(), None, stage), {}, 0)
    writer.t.keeps['local'] = {}
    return writer


class Reach(unittest.TestCase):
    """Scripts reach whoever is indoors from everywhere, but nobody acts through a wall."""
    def setUp(self):
        self.x = Map()
        self.door = self.x.building()

    def test_people_indoors_are_always_there(self):
        made, land = build(self.x, below=cellar())
        room, under = made.rooms
        known = rooms.numbers(self.x, land.first)
        made.folk.away = lambda form: rooms.AWAY if form == 124 else 0
        room.people.extend([(123, (0, 0, 6), 0, 'ACHR', '', 1), (124, (9, 0, 6), 0, 'ACHR', '', 90000)])
        under.people.append((125, (0, 0, 6), 0, 'ACRE', ''))
        cells = written(made)
        people = {form: (flags, path[-1][0]) for cell in (room, under)
                  for tag, form, flags, _, _, path in records(cells[cell.first]) if tag in (b'ACHR', b'ACRE')}
        self.assertEqual(made.folk.refs[123], known[1])
        self.assertEqual(people, {known[1]: (0x400, 8), made.folk.refs[124]: (0x400 | rooms.AWAY, 8),
                                  made.folk.refs[125]: (0x400, 8)})

    def test_street_people_of_a_map_with_houses_are_always_there(self):
        made, _ = build(self.x, below=cellar())
        made.folk.whose.update({5: ('guard', 1, TOWN), 6: ('rat', 1, CELLAR)})
        self.assertTrue(made.kept(5))
        self.assertFalse(made.kept(6))

    def turns(self, title, events):
        made, _ = build(self.x)
        stage = set_stage(made)
        stage.people = [happening.Somebody('guard', 1, TOWN, 0x5400400)]
        stage.doors = [happening.Somebody('front', 0, TOWN, 0x5400100)]
        loops = happening.Happening(speaking(), stage)
        loops.run = {(script, 'test', event): 'TestOn_' + script for script in ('guard', 'front')
                     for event in events[:1]}
        scripts = {}
        loops.of_people(title, events, scripts.__setitem__)
        return scripts[f'Test{title}1_0']

    def test_turns_are_for_people_with_the_player(self):
        text = self.turns('Turn', (happening.STAY, happening.TURN_))
        guard, door = text.split('let rSelf := ')[1:]
        self.assertIn('TestSameSpace.txt', guard)
        self.assertNotIn('TestSameSpace.txt', door)

    def test_arrival_is_for_everybody(self):
        self.assertNotIn('TestSameSpace.txt', self.turns('Come', (happening.ENTER,)))

    def test_who_is_with_the_player(self):
        made, _ = build(self.x)
        text = happening.Happening(speaking(), set_stage(made)).helpers(lambda *_: None)['SameSpace']
        self.assertIn('(rOne.GetParentCell) == (rOther.GetParentCell)', text)
        self.assertIn('(rOne.GetInWorldspace TestLand) && (rOther.GetInWorldspace TestLand)', text)

    def test_nobody_acts_on_the_player_through_a_wall(self):
        made, _ = build(self.x)
        writer = writing(set_stage(made))
        beside_player = ('tile_in_direction', ('tile_num', telling.DUDE), 1, 2)
        for step in (('attack', telling.DUDE), ('attack_setup', telling.SELF, telling.DUDE),
                     ('dialogue_system_enter',), ('float_msg', telling.SELF, ('str', 'Halt!')),
                     ('reg_walk_to_obj', telling.SELF, telling.DUDE), ('walk_to_tile', telling.SELF, beside_player)):
            with self.subTest(step=step[0]):
                lines = writer.tell_do(*step)
                self.assertEqual(lines[0], WITH)
                self.assertEqual(lines[-1], 'endif')
                self.assertTrue(all(line.startswith('\t') for line in lines[1:-1]))
        for step in (('walk_to_tile', telling.SELF, tile(22, 23)), ('set_visibility', telling.SELF, 0)):
            self.assertNotIn(WITH, writer.tell_do(*step))

    def test_land_without_houses_keeps_its_scripts(self):
        writer = writing(happening.Stage('test.esp', 'TestLand', {TOWN: happening.Ground((0, 0, 0), (0, 0, 0))}))
        self.assertEqual(writer.do_attack(telling.DUDE), ['rSelf.StartCombat player'])

    def test_speaker_is_sought_where_the_player_is(self):
        made, _ = build(self.x)
        stage = set_stage(made)
        stage.people = [happening.Somebody('guard', 1, TOWN, form) for form in (0x5400400, 0x5400401)]
        scripts = {}
        happening.Happening(speaking(), stage).speaker('guard', scripts.__setitem__)
        self.assertEqual(scripts['TestNear_guard'].count('TestDistance.txt'), 2)

    def test_kill_only_who_is_there(self):
        made, _ = build(self.x)
        stage = set_stage(made)
        stage.people = [happening.Somebody('guard', 9, TOWN, 0x5400400)]
        self.assertEqual(writing(stage).do_kill_critter_type(9), [
            f'let rFallen := {stage.ref(0x5400400)}', 'if eval IsReference rFallen', '\trFallen.Kill', 'endif'])

    def locked(self):
        """The stage of a house whose door has a script, and the two numbers of that door."""
        self.x.objects[self.door - 1]['script'] = 11
        made, land = build(self.x)
        return set_stage(made, {11: 'front'}), land.exits[0].door, made.rooms[0].exits[0].door

    def test_lock_on_both_sides(self):
        stage, outside, inside = self.locked()
        self.assertEqual(stage.pairs, {outside: inside})
        writer = writing(stage)
        with patch.object(telling, 'pointers', return_value={'gate': 'front'}):
            for who, name in ((telling.SELF, 'rSelf'), (('extern', 'gate'), 'r400100')):
                for step, order in (('lock', 'Lock 50'), ('unlock', 'Unlock'),
                                    ('open', 'SetOpenState 1'), ('close', 'SetOpenState 0')):
                    self.assertEqual(writer.tell_do(step, who), [
                        f'{name}.{order}', f'let rOther := Call (CompileScript "FCWorlds/TestOther.txt") {name}',
                        'if eval IsReference rOther', f'\trOther.{order}', 'endif'])
        scripts = {}
        happening.Happening(speaking(), stage).other_sides(scripts.__setitem__)
        for one, other in ((outside, inside), (inside, outside)):
            self.assertIn(f'\tif eval rDoor == ({stage.ref(one)})\n\t\tlet rOther := {stage.ref(other)}\n',
                          scripts['TestOther0'])
        self.assertIn('TestOther0.txt', scripts['TestOther'])

    def test_lock_that_the_player_opens(self):
        """A lockpick or a key turns one lock only. The house must not stay locked behind the player."""
        stage, outside, inside = self.locked()
        loops = happening.Happening(speaking(), stage)
        scripts = {}
        loops.locks(scripts.__setitem__)
        text = scripts['TestLocks1_0']
        self.assertIn(f'let rStreet := {stage.ref(outside)}', text)
        self.assertIn(f'let rInside := {stage.ref(inside)}', text)
        self.assertIn('if eval (rStreet.GetLocked) != (rInside.GetLocked)\n\t\trStreet.Unlock\n\t\trInside.Unlock', text)
        self.assertIn('TestLocks1_0.txt', scripts['TestLocks'])
        self.assertIn('TestLocks.txt', loops.now())


class Below(unittest.TestCase):
    """Ways down begin in the house that they are in."""
    def setUp(self):
        self.x = Map()
        self.x.building()

    def test_passage_in_a_house(self):
        here, there = Spot(TOWN, tile(23, 23)), Spot(CELLAR, tile(22, 22))
        made, land = build(self.x, [Way('edge', 0, here, there), Way('edge', 0, there, here)], cellar())
        room, under = made.rooms
        self.assertFalse(land.panes)
        (form, *_), = room.panes
        self.assertIn(form, range(room.first, room.first + rooms.HOUSE_SIZE))
        (back, *_), = under.panes
        self.assertEqual(made.leads[form][0], back)
        self.assertEqual(made.leads[back][0], form)
        np.testing.assert_allclose(made.leads[back][1], room.spot(place(here.tile)) + [0, 0, rooms.EYE])
        self.assertFalse(land.hidden + room.hidden)

    def test_passage_in_the_street_stays_there(self):
        here, there = Spot(TOWN, tile(23, 17)), Spot(CELLAR, tile(22, 22))
        made, land = build(self.x, [Way('edge', 0, here, there)], cellar())
        self.assertEqual(land.panes[0][0], land.first + rooms.PANES)
        self.assertFalse(made.rooms[0].panes)

    def test_lift_in_a_house(self):
        self.x.walkable.discard(tile(22, 22))
        stops = [(TOWN, tile(22, 22), tile(22, 23)), (CELLAR, tile(22, 22), tile(22, 23))]
        made, land = build(self.x, below=cellar(), lines={3: stops})
        room, _ = made.rooms
        *_, held = Lifts('Test', 0x1400, made.ways, made).records()
        self.assertEqual(set(held), {room.name, CELLAR})
        raw = held[room.name]
        standing = {form: struct.unpack_from('<3f', raw, raw.index(b'DATA', at) + 6)
                    for _, form, _, at, _, _ in records(raw)}
        self.assertEqual(set(standing), {land.first + SPOT, land.first + SPOT + 1})
        np.testing.assert_allclose(standing[land.first + SPOT + 1],
                                   room.spot(place(tile(22, 23))) + [0, 0, rooms.EYE], atol=1e-3)
        self.assertIn(raw, written(made, held)[room.first])


class Blocked(unittest.TestCase):
    """A tile under furniture belongs to the house as well."""
    def setUp(self):
        self.x = Map()
        self.x.building()
        self.x.walkable.discard(tile(22, 22))

    def test_scripts_move_people_onto_furniture(self):
        made, _ = build(self.x)
        room, = made.rooms
        stage = set_stage(made)
        move = writing(stage).do_move_to(telling.SELF, tile(22, 22))
        self.assertEqual(move[0], 'let rRoom := ' + stage.ref(room.first))
        scripts = {}
        happening.Happening(speaking(), stage).helpers(scripts.__setitem__)
        tests = [text for name, text in scripts.items() if name.startswith(f'TestHouse1_{room.first}_')]
        ranges = [line.split() for text in tests for line in text.splitlines() if 'iTile >=' in line]
        self.assertTrue(any(int(row[3]) <= tile(22, 22) <= int(row[7]) for row in ranges))

    def test_stairs_on_a_blocked_tile(self):
        stairs = self.x.add(2, tile(22, 22))
        self.x.objects[-1]['subtype'] = 1
        here, there = Spot(TOWN, tile(22, 22)), Spot(CELLAR, tile(22, 22))
        made, land = build(self.x, [Way('climb', stairs, here, there), Way('edge', 0, there, here)], cellar())
        room, under = made.rooms
        form = rooms.numbers(self.x, land.first)[stairs]
        self.assertIn(form, [way.door for way in room.exits])
        self.assertNotIn(form, [way.door for way in land.exits])
        self.assertEqual(made.leads[under.panes[0][0]][0], form)
        self.assertFalse(land.hidden + room.hidden)
        cell = written(made)[room.first]
        said = next(cell[at:at + size] for _, number, _, at, size, _ in records(cell) if number == form)
        self.assertIn(b'XTEL', said)
        self.assertIn(b'XNDP', said)


class Openings(unittest.TestCase):
    """Nothing is left open between a house and its shell."""
    def setUp(self):
        self.x = Map()

    def double(self):
        first = self.x.building()
        second = self.x.add(2, tile(23, 20), True)
        for serial in (first, second):
            self.x.objects[serial - 1]['values'] = [0]
        return first, second

    def test_double_door(self):
        doors = self.double()
        made, land = build(self.x)
        room, = made.rooms
        known = rooms.numbers(self.x, land.first)
        outside = [known[serial] for serial in doors]
        self.assertEqual(sorted(row[4][1] for row in made.stand.refs if row[4]), outside)
        inside = [row[4][1] for row in room.refs if row[4] and row[4][0] == 'door']
        self.assertEqual(sorted(made.leads[form][0] for form in outside), sorted(inside))
        self.assertEqual(sorted(made.leads[form][0] for form in inside), outside)
        for side in (outside, inside):
            self.assertEqual(len({made.leads[form][1:] for form in side}), 1)
        self.assertEqual(sorted(made.street_doors), outside)
        self.assertFalse(land.panes + room.panes)

    def test_rest_of_a_wide_doorway_is_closed(self):
        door = self.x.building()
        self.x.walkable.add(tile(23, 20))
        house, = houses.find(self.x)
        way, = house.openings
        self.assertEqual(way.door, door)
        made, land = build(self.x)
        room, = made.rooms
        (outside, *_), = land.panes
        (inside, *_), = room.panes
        self.assertEqual((made.leads[outside][0], made.leads[inside][0]), (inside, outside))
        (centre, width), = way.gaps(way.doors)
        side = np.cross(way.inward, [0, 1, 0])
        self.assertGreater(width, .8)
        self.assertLess(abs((centre - place(tile(23, 20))) @ side), width / 2)
        # The pane does not hang before the door.
        self.assertLessEqual(width / 2, abs((centre - place(tile(22, 20))) @ side) - .5 + 1e-6)

    def test_single_door_needs_no_pane(self):
        self.x.building()
        made, land = build(self.x)
        self.assertFalse(land.panes + made.rooms[0].panes)

    def test_broken_side_with_a_door_is_no_way_in(self):
        self.x.building()
        for t in rectangle(20, 20, 10, 6):
            self.x.roofs[houses.square(t)] = 1
        self.x.walkable.update(rectangle(21, 21, 9, 4) | rectangle(21, 17, 9, 3))
        for column in range(24, 30):
            self.x.add(1, tile(column, 23))
        self.assertTrue(houses.find(self.x))
        self.x.walkable.update(rectangle(21, 20, 9, 1))
        self.assertFalse(houses.find(self.x))

    def tilt(self, serial):
        """A door that leans cannot turn on its hinge."""
        thing = next(t for t in self.x.things if t.get('source_serial') == serial)
        lean = np.array([[1, 0, 0], [0, .8, .6], [0, -.6, .8]])
        thing['at'] = [*lean.ravel(), *thing['at'][9:]]

    def test_tilted_door_becomes_a_pane(self):
        door = self.x.building()
        self.x.objects[door - 1]['script'] = 11
        self.tilt(door)
        made, land = build(self.x)
        room, = made.rooms
        self.assertEqual(made.stand.skipped['odd doors'], 1)
        self.assertEqual((len(land.panes), len(room.panes)), (1, 1))
        self.assertEqual(made.leads[land.panes[0][0]][0], room.panes[0][0])
        self.assertFalse(land.scripts)

    def test_tilted_leaf_becomes_a_pane(self):
        first, second = self.double()
        self.tilt(second)
        made, land = build(self.x)
        known = rooms.numbers(self.x, land.first)
        self.assertIn(known[first], made.leads)
        self.assertNotIn(known[second], made.leads)
        self.assertEqual(len(land.panes), 1)

    def test_panes_of_houses_take_no_numbers_of_the_land(self):
        self.x.building(door=False)
        made, land = build(self.x, [Way('edge', 0, Spot(TOWN, tile(23, 17)), Spot(CELLAR, tile(22, 22)))], cellar())
        own = [form for form, *_ in land.panes if form < land.first + rooms.LOOSE]
        self.assertEqual(len(land.panes), 2)
        self.assertEqual(own, [land.first + rooms.PANES])

    def test_house_door_with_another_goal_is_reported(self):
        door = self.x.building()
        goal = Spot(CELLAR, tile(22, 22))
        made, land = build(self.x, [Way('climb', door, Spot(TOWN, tile(22, 20)), goal)], cellar())
        room, _ = made.rooms
        form = rooms.numbers(self.x, land.first)[door]
        self.assertEqual(made.leads[form][0], room.exits[0].door)
        self.assertEqual(made.shut_off, [(TOWN, door, goal)])


class Counters(unittest.TestCase):
    """Who stands behind a counter is in the same house as who stands before it."""
    def setUp(self):
        self.x = Map()
        self.x.building()
        self.x.walkable.difference_update(rectangle(20, 22, 6, 1))
        self.x.add(1, tile(22, 21))

    def test_keeper_behind_a_counter(self):
        self.x.add(2, tile(22, 22))
        house, = houses.find(self.x)
        people = {o['tile'] for o in self.x.objects if o['type'] == 1}
        self.assertLessEqual(people, house.tiles)
        self.assertEqual(len(house.openings), 1)
        made, _ = build(self.x)
        self.assertEqual(len(made.rooms[0].residents), 4)

    def test_wall_keeps_a_pocket_apart(self):
        for kinds in ((), (3,), (2, 3)):
            with self.subTest(kinds=kinds):
                self.setUp()
                for kind in kinds:
                    self.x.add(kind, tile(22, 22))
                house, = houses.find(self.x)
                self.assertNotIn(tile(22, 23), house.tiles)


class Litter(unittest.TestCase):
    def scattered(self, *arrivals):
        """What lies on an open square beside one long wall."""
        open_ = np.ones((100, 100), bool)
        open_[:4] = False
        paths = SimpleNamespace(yards=[('Necropolis', np.array([0, 0]), open_, ~open_, 0.)], free={})
        models = [model for kind in litter.KINDS for model in kind[0]]
        with patch.object(litter, 'forms', return_value={m + '.nif': (1, 'STAT') for m in models}), \
                patch.object(litter, 'boxes', return_value={m: (0,) * 6 for m in models}):
            return litter.scatter(paths, [], *arrivals)

    def test_nothing_lies_where_a_house_is_left(self):
        spots = np.array([(x, 4 * 32 + 1.5 * 70, 0.) for x in range(0, 3200, 210)])

        def close(rows):
            return [row for row in rows if (np.hypot(*(spots[:, :2] - row[1:3]).T) < 3.2 * 70).any()]
        self.assertTrue(close(self.scattered()))
        self.assertFalse(close(self.scattered(spots)))


class OlderBuilds(unittest.TestCase):
    """Scripts cannot be refreshed on a land that was built before its houses had rooms."""
    def test_stage_from_before_the_houses(self):
        ground = happening.Ground((0, 0, 0), (0, 0, 0))
        stage = happening.Stage('test.esp', 'TestLand', {TOWN: ground})
        self.assertEqual(pickle.loads(pickle.dumps(stage)), stage)
        for owner, name in ((ground, 'houses'), (stage, 'doors'), (stage, 'pairs')):
            with self.subTest(missing=name):
                kept = owner.__dict__.pop(name)
                old = pickle.dumps(stage)
                setattr(owner, name, kept)
                with self.assertRaisesRegex(ValueError, 'Rebuild the land'):
                    pickle.loads(old)


if __name__ == '__main__':
    unittest.main()
