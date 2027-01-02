"""Build the shop and casino with no game files."""
import re
import struct
import unittest
from unittest.mock import patch
from collections import Counter
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np

from worlds.classic import by_number, happening, houses, junktown, people, rooms, telling
from worlds.classic.source import place
from worlds.crosscountry.records import fields, records, text, ui
from worlds.tests.test_houses import Map, builder, rectangle, tile


class Entrances(unittest.TestCase):
    def test_new_pane_links_to_the_house(self):
        x = Map()
        x.name = 'junkent-0'
        x.building(door=False)
        made, land = builder(x)
        made.put(land, 4096, houses.find(x))
        room, = made.rooms
        outside = land.panes[0][0]
        self.assertEqual(outside, room.first + 3)
        self.assertEqual(made.leads[outside][0], room.first + 2)


def street():
    x = Map()
    x.name = 'junkkill-0'
    x.building()
    x.building(32)
    x.objects[-1]['values'] = [0]
    x.walkable.update(rectangle(21, 17, 16, 3))
    for i in range(4):
        x.add(1, tile(26 + i, 18))
    x.add(0, tile(22, 22))
    x.add(2, tile(23, 22))
    x.add(2, tile(26, 19))
    x.lights.append(dict(at=place(tile(22, 22)), range=4, colour=(1, 1, 1), energy=3))
    for obj in x.objects:
        obj.update(pid=1, at=place(obj['tile']), rotation=0, script=obj['serial'] if obj['type'] == 1 else -1)
    return x


def settle(made, land, town):
    """Use real placement, merchant and desk code with made-up records."""
    folk = made.folk
    folk.key = 'Test'
    folk.own = 0
    folk.own_records = dict(FURN=b'', PACK=b'', LIGH=b'')
    folk.voice = (45, 0, 'any')
    folk.items = {}
    folk.cast = []
    folk.loose = []
    folk.count = Counter()
    folk.person = lambda obj, *_: (100 + obj['serial'], 'ACHR')
    names = {1: 'killian', 2: 'jtgengrd', 5: 'gizmo', 6: 'izo', 7: 'gizguard',
             9: 'lars', 10: 'jtgengrd', 11: 'jtgengrd', 12: 'jtgengrd'}
    star = SimpleNamespace(name='Gizmo')
    mesh = SimpleNamespace(v=np.eye(3))
    pack = SimpleNamespace(named=lambda _: [(1, [(b'EDID', b'PrimmNashStool')])])
    with patch.object(people.owned, 'scripts', return_value=names), \
            patch.object(people.owned, 'kinds', return_value={}), \
            patch.object(people.owned, 'called', return_value=None), \
            patch.object(people.cast, 'described', side_effect=lambda _, s, *_args: star if s == 'gizmo' else None), \
            patch.object(people.brought, 'ready', return_value=[]), \
            patch.object(people, 'output', return_value=MagicMock()), \
            patch.object(people.desk, 'model', return_value=(b'', [mesh])), \
            patch.object(people.desk, 'paint'), \
            patch('worlds.classic.target.sources', return_value=iter([pack])):
        people.Folk.settle(folk, land.x, land.origin, land.middle, town, homes=land.homes)


class Junktown(unittest.TestCase):
    def setUp(self):
        nobody = patch('worlds.classic.rooms.owned.scripts', return_value={})
        nobody.start()
        self.addCleanup(nobody.stop)
        x = street()
        self.made, land = builder(x)
        self.land = land
        speech = MagicMock(key='Test', campaign='fallout-1')
        speech.bark.side_effect = lambda script, file, n: f'TestLine{n}'
        self.town = town = junktown.Junktown(speech, self.made.folk, 0)
        town.map = 'junkkill'
        land.owner = town.sides['Town']
        self.made.put(land, 4096, houses.find(x))
        self.made.join(lambda _: None, {})
        self.shop, self.casino = self.made.rooms
        settle(self.made, land, town)
        held = {}
        with patch.object(people.cast, 'everybody', return_value={('fallout-1', 'kenji'): [None]}):
            town.prepare(self.made, held)
        self.outside = held.pop(None)
        ids = {name: i for i, name in enumerate(self.made.stand.jobs, 40)}

        def base(name, use, number):
            return use[1] if use else ids[name]

        self.cells, _, _ = self.made.cells(ids, base, held)
        self.stage = happening.stage('Town.esp', 'Test', self.made.floors, self.made.rooms, self.made.folk, {})
        self.scripts = {}
        self.story = town.story(self.scripts.__setitem__)
        events = happening.Happening(speech, self.stage)
        events.speaker('jtgengrd', self.scripts.__setitem__)
        for name, script in events.helpers(self.scripts.__setitem__).items():
            self.scripts['Test' + name] = script.replace('KEY', 'Test')

    def test_persistent_references(self):
        seen = {}
        for floor, raw in [(None, self.outside), *self.cells.items()]:
            for tag, number, flags, start, size, parents in records(raw):
                if tag not in (b'ACHR', b'REFR'):
                    continue
                data = dict(fields(raw[start:start + size]))
                if b'XOWN' in data:
                    self.assertEqual(ui(data[b'XOWN']), self.town.sides['Town'])
                if b'EDID' not in data:
                    continue
                name = text(data[b'EDID'])
                self.assertNotIn(name, seen)
                self.assertTrue(flags & 0x400)
                if floor:
                    self.assertEqual(parents[-1][0], 8)
                seen[name] = floor
                if name == 'TestWho_killian':
                    self.assertEqual(ui(data[b'XMRC']), 0x380060)
                if name == 'TestKillianChest':
                    self.assertEqual((number, ui(data[b'NAME'])), (0x380060, 0x380061))
                if name == 'TestWho_kenji':
                    self.assertTrue(flags & 0x800)
                    np.testing.assert_allclose(struct.unpack_from('<3f', data[b'DATA']),
                                               self.made.leads[self.land.exits[0].door][1], atol=.001)
        for name in ('Who_killian', 'Who_kenji', 'Who_jtgengrd', 'KillianChest'):
            self.assertEqual(seen['Test' + name], self.shop.first)
        for name in ('Who_gizmo', 'Who_gizguard', 'Who_izo', 'GizmoDesk1', 'GizmoLamp1'):
            self.assertEqual(seen['Test' + name], self.casino.first)
        for name in ('Who_lars', 'Who_jtgengrd2', 'Who_jtgengrd3', 'Who_jtgengrd4'):
            self.assertIsNone(seen['Test' + name])
        self.assertIn(b'XOWN', self.cells[self.shop.first])
        self.assertEqual(self.stage.one('killian'), 0x380800)
        self.assertEqual(self.stage.one('gizmo'), 0x380802)
        self.assertEqual(self.town.where['TestWho_kenji'].number, 0x380809)
        self.assertIn(b'KillianStock', self.story['CONT'])

    def test_shop_item(self):
        numbers = {n for _, n, *_ in records(self.cells[self.shop.first])}
        self.assertIn(self.land.first + rooms.ITEMS.start, numbers)

    def test_raid_uses_the_casino_door(self):
        street = self.made.leads[self.casino.exits[0].door][1]
        points = []
        for _, number, _, start, size, _ in records(self.outside):
            data = dict(fields(self.outside[start:start + size]))
            if data[b'EDID'].startswith(b'TestRaid'):
                self.assertEqual(number, 0x38080a + len(points))
                points.append(struct.unpack_from('<3f', data[b'DATA']))
        self.assertEqual(len(set(points)), 4)
        np.testing.assert_allclose(points[0], street, atol=.001)
        for at in points:
            self.assertLess(np.linalg.norm(at - np.array(street)), 100)
        script = self.scripts['TestRaid']
        self.assertEqual(script.count('.MoveTo TestRaid'), 4)
        self.assertLess(script.index('Distance.txt'), script.index('AddScriptPackage'))
        self.assertLess(script.index('AddScriptPackage'), script.index('TestRaid == 2'))
        self.assertLess(script.index('SameSpace.txt") player TestWho_gizmo'), script.index('.SayTo'))
        self.assertLess(script.index('SameSpace.txt") TestWho_lars TestWho_gizmo'), script.index('.StartCombat'))

    def test_script_names_resolve(self):
        raw = self.outside + b''.join(self.cells.values())
        names = by_number.names([('Town.esp', raw)])
        for title, script in self.scripts.items():
            with self.subTest(script=title):
                for name in re.findall(r'\bTest(?:Who_\w+|Raid\d+|KillianChest)\b', script):
                    self.assertIn(name.lower(), names)
                for name in re.findall(r'FCWorlds/(\w+)\.txt', script):
                    self.assertIn(name, self.scripts)
                for number in re.findall(r'GetFormFromMod "Town.esp" "(\w+)"', script):
                    self.assertIn(int(number, 16), {n for _, n, *_ in records(raw)})
                self.assertLessEqual(max(map(len, script.splitlines())), 440)
                self.assertLessEqual(len(script), 24000)
        proof = self.scripts['TestProof']
        for part in ('GetItemCount TestBug', 'TestG41 || TestG42', 'AddItem TestDogTags', 'TestX_payment'):
            self.assertIn(part, proof)

    def test_meeting_and_quest_targets(self):
        script = self.scripts['TestJunk']
        self.assertIn('let fcHere := (Call (CompileScript "FCWorlds/TestSameSpace.txt") player TestWho_killian)', script)
        self.assertIn('if eval fcHere && !(player.IsInInterior)', script)
        self.assertIn('TestSeen == 0 && fcHere', script)
        self.assertIn('TestKenjiStage == 0 && fcHere', script)
        self.assertLess(script.index('TestWho_kenji.Enable'), script.index('TestWho_kenji.SayTo'))
        quest = self.story['QUST']
        targets = [ui(raw[:4]) for tag, raw in fields(quest[24:]) if tag == b'QSTA']
        self.assertEqual(targets, [self.town.where['TestWho_' + who].number for _, _, who in junktown.GOALS])

    def test_spatial_checks(self):
        same = self.scripts['TestSameSpace']
        self.assertIn('(rOne.GetParentCell) == (rOther.GetParentCell)', same)
        self.assertIn('(rOne.GetInWorldspace Test) && (rOther.GetInWorldspace Test)', same)
        for title, script in self.scripts.items():
            stack = []
            for line in map(str.strip, script.splitlines()):
                if line.startswith(('else', 'endif')):
                    stack.pop()
                if line.startswith(('if ', 'elseif ', 'else')):
                    stack.append(line)
                if re.search(r'\.(GetDistance|GetLOS|GetDetected|StartCombat)\b', line):
                    with self.subTest(script=title, line=line):
                        self.assertTrue(any('SameSpace.txt' in guard for guard in stack))
            self.assertFalse(stack, title)
        speech = SimpleNamespace(map='junkkill', key='Test', campaign='fallout-1', script='local')
        writer = telling.Writer(telling.Telling(speech, None, self.stage), {}, 0)
        writer.t.keeps['local'] = {}
        self.assertIn('BetweenRefs.txt', writer.live_obj_distance(telling.SELF, telling.DUDE))
        self.assertIn('Sight.txt', writer.live_can_see(telling.SELF, telling.DUDE))
        self.assertIn('SameSpace.txt', writer.do_attack(telling.DUDE)[0])
        self.assertIn('Distance.txt', self.scripts['TestNear_jtgengrd'])
