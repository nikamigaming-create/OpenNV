"""Synthetic checks of the emitted records and event paths. No game is needed."""
from collections import Counter
from itertools import product
from pathlib import Path
import re
import struct
import tempfile
import unittest

import driver_quests as q
from wastes.plugin_records import body, fields, records

UDF = Path(__file__).with_name('begin') / 'DriverQuests.txt'
WHO, TRUCK, KEY = 0x1900, 0x1901, 0x1902
BAG, CARD = 0xB19, 0xA50
RIG, HOME = 0x2001, 0x2002  # Synthetic persistent references supplied by the caller.


def text(payload):
    return payload[:-1].decode('cp1252')


class Records(unittest.TestCase):
    def test_payload(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            data = q.made(out)
            self.assertEqual((out / q.FUNCTION).read_bytes(), UDF.read_bytes())
            seen = {}
            order = []
            for kind, form, flags, start, size, parents in records(data):
                self.assertEqual(parents, ((0, kind),))
                self.assertEqual(flags, 0)
                self.assertEqual(form >> 24, 1)
                if not order or order[-1] != kind:
                    order.append(kind)
                low = form & 0xffffff
                self.assertNotIn(low, seen)
                seen[low] = list(fields(body(data, flags, start, size)))
            self.assertEqual(order, [b'KEYM', b'NOTE', b'QUST'])
            self.assertEqual(set(seen), {WHO, TRUCK, KEY, *range(0x1904, 0x1918)})
            self.assertEqual(len({dict(row)[b'EDID'] for row in seen.values()}), len(seen))
            key = dict(seen[KEY])
            self.assertEqual(text(key[b'FULL']), 'Fleet 77 Ignition Key')
            self.assertEqual(key[b'DATA'], bytes(8))
            mesh = out / 'meshes' / text(key[b'MODL']).replace('\\', '/')
            self.assertEqual(q.b.nif.check(mesh.read_bytes())[0].roots[0].name, b'FCFleet77Key')
            for tag, side in ((b'ICON', 128), (b'MICO', 32)):
                dds = (out / 'textures' / text(key[tag]).replace('\\', '/')).read_bytes()
                self.assertEqual(struct.unpack_from('<2I', dds, 12), (side, side))
                self.assertIn(255, dds[131:128 + side * side * 4:4])
            with self.assertRaises(FileExistsError):
                q.made(out)

    def test_native_stages(self):
        data = q.questions()
        expected = {
            WHO: ('Who Am I?', [10, 20, 30], [10, 20, 21]),
            TRUCK: ('Where’s My Truck?', [10, 20, 30, 40, 45, 50], [10, 20, 30, 40]),
        }
        for kind, form, flags, start, size, _ in records(data):
            title, stages, goals = expected.pop(form & 0xffffff)
            row = list(fields(body(data, flags, start, size)))
            self.assertEqual(text(dict(row)[b'FULL']), title)
            self.assertEqual(dict(row)[b'DATA'][0], 0)
            self.assertEqual([int.from_bytes(v, 'little') for k, v in row if k == b'INDX'], stages)
            self.assertEqual([v[0] for k, v in row if k == b'QSDT'], [0] * (len(stages) - 1) + [1])
            self.assertEqual([int.from_bytes(v, 'little') for k, v in row if k == b'QOBJ'], goals)
            targets = []
            for k, v in row:
                if k == b'QOBJ':
                    goal = int.from_bytes(v, 'little')
                if k == b'QSTA':
                    self.assertEqual(struct.unpack('<II', v), (q.b.OWN | BAG, 0))
                    targets.append(goal)
            self.assertEqual(targets, [n for n in goals if n != 21])
        self.assertFalse(expected)


class Events:
    """Execute the UDF branches against small stand-ins for inventory and quest commands.

    This checks event order and repeated calls, not the engine's script compiler.
    """
    lines = [line.partition(';')[0].strip() for line in UDF.read_text('ascii').splitlines()]

    def __init__(self, to=1, draw=1, family=0, choice=1):
        self.saved = dict(_FCLIssued=1, _FCTripTo=to, _FCTripDraw=draw, _FCTripFamily=family, _FCTripChoice=choice)
        self.pocket, self.bag = Counter({CARD: 1}), Counter()
        self.stage = Counter()
        self.displayed, self.completed, self.started, self.read = set(), set(), set(), set()
        self.targets = {}

    def load(self):
        self.targets.clear()
        self.saved.pop('*FCLMode', None)
        self.call(0)

    def take(self, item):
        self.pocket[item] += self.bag.pop(item)

    def call(self, action, target=0):
        var = {'iAction': action, 'rTarget': target}

        def value(expr):
            expr = expr.removeprefix('eval ')
            expr = re.sub(r'player.AuxVarGet(?:Flt|Ref) "([^"]+)"', lambda m: str(self.saved.get(m[1], 0)), expr)
            expr = re.sub(r'GetFormFromMod "OpenNV.esp" "(\w+)"', lambda m: str(int(m[1], 16)), expr)
            expr = expr.replace('BuildRef (GetModIndex "OpenNV.esp") ', '')
            for command, lookup in {
                'IsFormValid': bool, 'IsReference': (BAG, RIG, HOME).__contains__,
                'player.GetItemCount': self.pocket.get, 'player.GetHasNote': self.pocket.get,
                'rBag.GetItemCount': self.bag.get, 'GetStage': self.stage.get,
                'GetNoteRead': self.read.__contains__,
                'GetQuestCompleted': lambda n: self.stage[n] == {WHO: 30, TRUCK: 50}[n],
            }.items():
                expr = re.sub(re.escape(command) + r' (\w+)', lambda m: str(int(lookup(var[m[1]]) or 0)), expr)
            expr = re.sub(r'GetObjectiveCompleted (\w+) (\d+)',
                          lambda m: str(int((var[m[1]], int(m[2])) in self.completed)), expr)
            expr = re.sub(r'\b[ir]\w+', lambda m: str(var[m[0]]), expr)
            # Only the numeric comparisons and arithmetic remain.
            if not re.fullmatch(r'[0-9 ()!=<>+*&|-]+', expr):
                raise AssertionError(expr)
            expr = re.sub(r'!(?!=)', ' not ', expr).replace('&&', ' and ').replace('||', ' or ')
            return int(eval(expr, {'__builtins__': {}}))

        active, taken = [True], []
        for line in self.lines:
            if not line or line.startswith(('int ', 'ref ', 'begin ')):
                continue
            op, _, rest = line.partition(' ')
            if op == 'if':
                active.append(active[-1] and value(rest))
                taken.append(active[-1])
            elif op in ('elseif', 'else'):
                active[-1] = active[-2] and not taken[-1] and (op == 'else' or value(rest))
                taken[-1] |= active[-1]
            elif op == 'endif':
                active.pop()
                taken.pop()
            elif not active[-1]:
                continue
            elif op in ('return', 'end'):
                return result
            elif op == 'let':
                name, method, expression = rest.split(' ', 2)
                var[name] = (var[name] if method == '+=' else 0) + value(expression)
            elif op == 'SetFunctionValue':
                result = value(rest)
            elif op.startswith('player.AuxVarSet'):
                name, expression = rest.split()
                self.saved[name.strip('"')] = value(expression)
            elif op == 'rBag.AddItem':
                item, count, silent = rest.split()
                self.bag[var[item]] += int(count)
            elif op == 'StartQuest':
                quest = value(rest)
                if quest in self.started:
                    raise AssertionError('Duplicate StartQuest')
                self.started.add(quest)
            else:
                quest, index, *args = map(value, rest.split())
                assert quest in self.started
                if op == 'SetStage':
                    assert self.stage[quest] < index
                    self.stage[quest] = index
                elif op == 'SetObjectiveNthTarget':
                    assert args[0] == 0
                    self.targets[quest, index] = args[1]
                elif op in ('SetObjectiveDisplayed', 'SetObjectiveCompleted'):
                    pool = self.completed if op == 'SetObjectiveCompleted' else self.displayed
                    assert (quest, index) not in pool and args == [1]
                    pool.add((quest, index))
                else:
                    raise AssertionError(line)


class Routes(unittest.TestCase):
    def test_every_report(self):
        data = b''.join(q.reports())
        notes = {}
        for kind, form, flags, start, size, _ in records(data):
            row = dict(fields(body(data, flags, start, size)))
            self.assertEqual(kind, b'NOTE')
            self.assertEqual(row[b'DATA'], b'\1')
            notes[form & 0xffffff] = text(row[b'TNAM'])
        reached = set()
        for to, draw, family, choice in product((1, 2), (1, 2), range(4), (1, 2)):
            run = Events(to, draw, family, choice)
            self.assertEqual(run.call(10, BAG), 1)
            note = run.saved['_FCDReport']
            reached.add(note)
            self.assertEqual(run.bag, {KEY: 1, note: 1})
            expected = (('got out', 'cable', 'slate came loose', 'bride'), ('from the inside', 'River opened', 'seal', 'power'))
            personal = (('carbon', 'tire'), ('rifle', 'traded'), ('serial', 'battery'))
            clue = personal[family - 1][choice - 1] if family else expected[to - 1][2 * draw + choice - 3]
            if to == 1:
                self.assertIn('Courier Six', notes[note])
                self.assertIn('checkered coat', notes[note])
                self.assertNotIn('ditch', notes[note].lower())
                self.assertNotIn('Benny', notes[note])
            else:
                self.assertNotIn('Courier Six', notes[note])
            # The secret is felt, not told: rule 4 of worlds/docs/first-hour.md.
            for told in ('hundred', 'centur', '2077'):
                self.assertNotIn(told, notes[note].lower())
            for word in ('PLATE 77', ('Goodsprings', 'Capital')[to - 1], clue):
                self.assertIn(word, notes[note])
        self.assertEqual(reached, set(notes))
        self.assertEqual(len(set(notes.values())), 20)

    def test_actual_bedside_read_only_credits_the_returned_card(self):
        for answer, ask, origin, done, step, card in product((0, 1, 2), (0, 1, 2), (1, 2), (0, 1), (8, 9), (0, 1)):
            run = Events(to=origin)
            run.call(10, BAG)
            run.saved.update(_FCTripOrigin=origin, _FCClinicAnswer=answer, _FCClinicAsk=ask,
                             _FCReaderDone=done, _FCClinicStep=step)
            run.pocket[CARD] = card
            credited = bool(origin == 1 and answer and ask and step == 9 and done and card)
            self.assertEqual(run.call(1, BAG), 20 if credited else 10)
            self.assertEqual(run.displayed, {(WHO, 20 if credited else 10)})
            self.assertEqual(run.call(1, BAG), 0)
            self.assertEqual(run.stage[TRUCK], 0)

    def test_take_all_and_read_the_right_report(self):
        run = Events()
        self.assertEqual(run.call(1, BAG), 0)
        run.call(10, BAG)
        note = run.saved['_FCDReport']
        self.assertEqual(run.call(1, BAG), 10)
        self.assertEqual(run.call(2, BAG), 0)
        for item in list(run.bag):
            run.take(item)
        run.load()
        run.saved['_FCTripTo'] = 2
        run.call(10, BAG)
        self.assertEqual(run.saved['_FCDReport'], note)
        self.assertFalse(run.bag)
        self.assertEqual(run.pocket[KEY], 1)
        self.assertEqual(run.call(5, RIG), 20)
        run.saved['*FCLMode'] = 4
        self.assertEqual(run.call(2, BAG), 20)
        run.read.add(note + 1)
        self.assertEqual(run.call(3), 0)
        self.assertEqual(run.displayed - run.completed, {(WHO, 21), (TRUCK, 20)})
        run.load()
        self.assertEqual(run.targets[TRUCK, 20], RIG)
        run.read.add(note)
        self.assertEqual(run.call(3), 30)
        self.assertEqual(run.call(3), 0)
        self.assertEqual(run.displayed - run.completed, {(TRUCK, 20)})

    def test_report_can_be_read_before_the_license(self):
        run = Events(2, 2, 3, 2)
        run.call(10, BAG)
        run.saved['_FCLTray'] = 2
        self.assertEqual(run.call(1, BAG), 0)
        run.saved['_FCLTray'] = 0
        self.assertEqual(run.call(1, BAG), 10)
        note = run.saved['_FCDReport']
        run.take(note)
        run.read.add(note)
        self.assertEqual(run.call(3), 0)
        run.load()
        self.assertEqual(run.targets[WHO, 10], BAG)
        run.saved['*FCLMode'] = 4
        run.pocket.pop(CARD)
        self.assertEqual(run.call(2, BAG), 0)
        run.pocket[CARD] = 1
        self.assertEqual(run.call(2, BAG), 20)
        self.assertEqual(run.call(3), 30)
        self.assertEqual(run.stage[TRUCK], 0)
        self.assertFalse(run.displayed - run.completed)

    def test_repair_or_handoff_once(self):
        for route, stage in ((7, 40), (8, 45)):
            run = Events()
            run.call(10, BAG)
            self.assertEqual(run.call(4, BAG), 10)
            self.assertEqual(run.call(5, RIG), 0)
            run.take(KEY)
            self.assertEqual(run.call(5, BAG), 0)
            self.assertEqual(run.call(5, RIG), 20)
            self.assertEqual(run.call(6, HOME), 0)
            self.assertEqual(run.call(6, RIG), 30)
            self.assertEqual(run.call(9, HOME), 0)
            self.assertEqual(run.call(route, HOME), stage)
            self.assertEqual(run.call(15 - route, HOME), 0)
            run.load()
            self.assertEqual(run.targets[TRUCK, 40], HOME)
            self.assertEqual(run.call(9, RIG), 0)
            self.assertEqual(run.call(9, HOME), 50)
            self.assertFalse(run.displayed - run.completed)
            for action in range(4, 10):
                self.assertEqual(run.call(action, HOME), 0)

    def test_duffel_retarget_preserves_progress_and_restores_the_destination(self):
        for stage in (20, 30, 40, 45):
            with self.subTest(stage=stage):
                run = Events()
                run.call(10, BAG)
                run.call(1, BAG)
                run.call(4, BAG)
                self.assertEqual(run.call(11, BAG), 0)
                self.assertEqual(run.targets[TRUCK, 10], BAG)
                run.take(KEY)
                run.call(5, RIG)
                if stage >= 30:
                    run.call(6, RIG)
                if stage >= 40:
                    run.call(7 if stage == 40 else 8, HOME)
                objective = TRUCK, min(stage, 40)
                destination = RIG if stage < 40 else HOME
                before = run.displayed.copy(), run.completed.copy(), run.saved.copy()
                run.bag[KEY] = run.pocket.pop(KEY)
                self.assertEqual(run.call(11, RIG), 0)
                self.assertEqual(run.targets[objective], destination)
                self.assertEqual(run.call(11, BAG), 1)
                self.assertEqual(run.targets[objective], BAG)
                run.load()
                self.assertEqual(run.targets[objective], BAG)
                self.assertEqual(run.stage[TRUCK], stage)
                self.assertEqual(run.pocket[CARD], 1)
                self.assertEqual(run.pocket[KEY], 0)
                self.assertEqual(run.bag[KEY], 1)
                run.take(KEY)
                self.assertEqual(run.call(11, BAG), 1)
                self.assertEqual(run.targets[objective], destination)
                self.assertEqual(run.targets[WHO, 10], BAG)
                self.assertEqual((run.displayed, run.completed, run.saved), before)
                self.assertEqual(run.pocket[KEY], 1)
                self.assertFalse(run.bag[KEY])

    def test_unverified_key_location_and_completed_case_never_retarget(self):
        run = Events()
        run.call(10, BAG)
        run.take(KEY)
        run.call(5, RIG)
        for held, stored in ((0, 0), (1, 1), (0, 2), (2, 0)):
            run.pocket[KEY], run.bag[KEY] = held, stored
            self.assertEqual(run.call(11, BAG), 0)
            self.assertEqual(run.targets[TRUCK, 20], RIG)
            self.assertEqual((run.pocket[KEY], run.bag[KEY]), (held, stored))
        run.pocket[KEY], run.bag[KEY] = 1, 0
        for bad in (0, BAG):
            run.saved['_FCDGoal'] = bad
            self.assertEqual(run.call(11, BAG), 0)
            self.assertEqual(run.targets[TRUCK, 20], RIG)
        run.saved['_FCDGoal'] = RIG
        run.saved['_FCDPacked'] = 2
        self.assertEqual(run.call(11, BAG), 0)
        run.saved['_FCDPacked'] = 1
        run.call(6, RIG)
        run.call(7, HOME)
        run.call(9, HOME)
        run.bag[KEY] = run.pocket.pop(KEY)
        self.assertEqual(run.call(11, BAG), 0)
        self.assertEqual(run.targets[TRUCK, 40], HOME)

    def test_unready_or_interrupted_assembly(self):
        for name in ('_FCTripTo', '_FCTripChoice', '_FCTripDraw', '_FCTripFamily', '_FCLIssued'):
            run = Events()
            run.saved[name] = 4 if name == '_FCTripFamily' else 0
            self.assertEqual(run.call(10, BAG), 0)
            self.assertFalse(run.bag)
        run = Events()
        self.assertEqual(run.call(10, RIG), 0)
        run.bag[KEY] = 1
        run.call(10, BAG)
        self.assertEqual(run.bag[KEY], 1)
        run.take(KEY)
        run.pocket.pop(KEY)
        run.load()
        run.call(10, BAG)
        self.assertFalse(run.bag[KEY])


if __name__ == '__main__':
    unittest.main()
