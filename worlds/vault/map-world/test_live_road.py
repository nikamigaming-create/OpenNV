"""Drives the live road offline: the real scripts, line by line, on a road without a game. No enemy thinks here and nothing is drawn;
whether they fight, how it looks and what the engine makes of a pinned person needs the game."""
import operator
from math import cos, floor, hypot, radians, sin
from pathlib import Path
import re
import struct
import tempfile
import unittest

import live_road as live

BEGIN = Path(__file__).with_name('begin')
WORDS = re.compile(r'"[^"]*"|[A-Za-z_][\w.]*|\d+\.?\d*|:=|\+=|-=|==|!=|<=|>=|&&|\|\||[-+*/<>()!]')
LEVELS = [{'||': lambda a, b: bool(a) or bool(b)}, {'&&': lambda a, b: bool(a) and bool(b)},
          {'==': operator.eq, '!=': operator.ne, '<': operator.lt, '>': operator.gt, '<=': operator.le, '>=': operator.ge},
          {'+': operator.add, '-': operator.sub}, {'*': operator.mul, '/': operator.truediv}]
# How many arguments the commands take that stand inside of formulas.
TAKES = {'AuxVarGetFlt': (1, 2), 'AuxVarGetRef': (1, 2), 'AuxVarSize': (1, 1), 'BuildRef': (2, 2), 'GetModIndex': (1, 1), 'IsReference': (1, 1),
         'GetFormFromMod': (2, 2), 'CompileScript': (1, 1), 'PlaceAtMe': (4, 4), 'GetItemCount': (1, 1), 'GetPos': (1, 1), 'GetAngle': (1, 1),
         'IsControlPressed': (1, 1), 'GetDistance': (1, 1), 'GetHeadingAngle': (1, 1), 'GetEquippedObject': (1, 1), 'IsFormValid': (1, 1), 'sin': (1, 1), 'cos': (1, 1), 'abs': (1, 1), 'Floor': (1, 1)}


class Thing:
    def __init__(self, number):
        self.number, self.at, self.disabled, self.dead, self.health, self.fights, self.held, self.turn = number, [0, 0, 0], False, 0, 1., 0, 0, 0
        self.goods, self.aux = {}, {}
        self.target = None
        self.persistent = False
        self.disabled_at = None


class Road:
    """A program, a place, and one driver."""
    def __init__(self, dice=0, caps=500):
        self.texts, self.things, self.aux, self.dice = {}, {}, {}, dice
        self.player = Thing('player')
        self.player.goods[0xF] = caps
        self.hour, self.step, self.keys, self.look, self.moved, self.said, self.later, self.placed, self.shots = 8., 1 / 60, set(), 0, [], [], [], 0, 0
        self.push = self.steer = 0
        self.saves = 0
        self.frame = 0
        self.actors = []
        self.deleting = set()
        self.addons = {}
        self.there = self.thing(0x109040, 0)

    def thing(self, number, package=1):
        key = package << 24 | number
        return self.things.setdefault(key, Thing(key))

    def script(self, name):
        if name == 'LiveRows':
            return live.table().splitlines()
        return (BEGIN / f'{name}.txt').read_text('ascii').splitlines()

    def call(self, name, *given):
        if name in self.addons:
            return self.addons[name](*given)
        if name == 'Road':
            return self.road(*given)
        if name == 'ClockTo':
            self.hour = given[0]
            return 0
        if name not in self.texts:
            self.texts[name] = [row for line in self.script(name) if (row := line.partition(';')[0].strip())]
        rows = self.texts[name]
        start = next(k for k, row in enumerate(rows) if row.startswith('begin function'))
        state = {row.split()[1]: 0 for row in rows[:start]}
        names = re.findall(r'\w+', rows[start].partition('{')[2])
        assert len(names) == len(given), (name, names, given)
        state.update(zip(names, given))
        return Frame(self, state, rows, start + 1).run()

    def road(self, push, steer):
        """Road.txt itself moves the game's pieces; these are its formulas for the truck."""
        aux, step = self.aux, self.step
        speed = aux.get('*FCRoadSpeed', 0)
        speed += push * 700 * step if push < 0 else (push * 1700 - speed) * (1 - 2.718 ** (-.25 * step))
        aux['*FCRoadSpeed'] = speed = max(speed, 0)
        wheel = aux.get('*FCRoadWheel', 0)
        aux['*FCRoadWheel'] = wheel = wheel + (steer - wheel) * (1 - 2.718 ** (-2.5 * step))
        aux['*FCRoadSide'] = min(90, max(-390, aux.get('*FCRoadSide', 0) + wheel * speed * .16 * step))
        aux['*FCRoadGone'] = aux.get('*FCRoadGone', 0) + speed * step

    def frames(self, seconds, until=None):
        for _ in range(round(seconds / self.step)):
            self.frame += 1
            self.call('LiveRoad', self.push, self.steer)
            if until and until():
                return True
        return until is None

    def begin(self, *kinds):
        """A drive with just these encounters."""
        assert self.call('LiveStart', self.there) == 1
        self.aux['_FCLiveKind'], self.aux['_FCLiveCount'], self.aux['_FCLiveNext'] = list(kinds), len(kinds), 400
        self.frames(.1)
        return self

    def people(self):
        return self.aux.get('_FCLiveWho', [])

    def shown(self):
        return {k for k in range(12) if not self.thing(0x1DA0 + k).disabled}


class Frame:
    def __init__(self, road, state, rows, at):
        self.road, self.state, self.rows, self.at, self.answer = road, state, rows, at, 0

    def run(self):
        live_, done, loops = [True], [], []
        for _ in range(100000):
            line = self.rows[self.at]
            self.at += 1
            word, _, rest = line.partition(' ')
            if word == 'if':
                live_.append(live_[-1] and bool(self.value(rest)))
                done.append(live_[-1])
            elif word in ('elseif', 'else'):
                live_[-1] = live_[-2] and not done[-1] and (word == 'else' or bool(self.value(rest)))
                done[-1] = done[-1] or live_[-1]
            elif word == 'endif':
                live_.pop()
                done.pop()
            elif not live_[-1]:
                continue
            elif word == 'while':
                if self.value(rest):
                    loops.append((self.at - 1, len(live_)))
                else:
                    deep = 1
                    while deep:
                        deep += {'while': 1, 'loop': -1}.get(self.rows[self.at].split()[0], 0)
                        self.at += 1
            elif word == 'loop':
                self.at = loops.pop()[0]
            elif word in ('return', 'end'):
                assert word == 'return' or len(live_) == 1
                return self.answer
            else:
                self.order(word, rest)
        raise AssertionError('never ends')

    def value(self, text):
        self.words = WORDS.findall(text.removeprefix('eval '))
        assert ''.join(self.words).replace(' ', '') == text.removeprefix('eval ').replace(' ', ''), text
        self.k = 0
        found = self.level(0)
        assert self.k == len(self.words), (text, self.words[self.k:])
        return found

    def values(self, text):
        self.words, self.k, found = WORDS.findall(text), 0, []
        while self.k < len(self.words):
            found.append(self.atom())
        return found

    def level(self, n):
        if n == len(LEVELS):
            return self.atom()
        left = self.level(n + 1)
        while self.k < len(self.words) and self.words[self.k] in LEVELS[n]:
            fn = LEVELS[n][self.words[self.k]]
            self.k += 1
            left = fn(left, self.level(n + 1))
        return left

    def atom(self):
        word = self.words[self.k]
        self.k += 1
        if word == '(':
            found = self.level(0)
            assert self.words[self.k] == ')'
            self.k += 1
            return found
        if word == '!':
            return not self.atom()
        if word[0] == '"':
            return word[1:-1]
        if word[0].isdigit():
            return float(word) if '.' in word else int(word)
        if word in self.state:
            return self.state[word]
        if word == 'Call':
            name, given = self.atom(), []
            while self.k < len(self.words) and self.words[self.k] not in ')' and self.words[self.k] not in ('&&', '||', '==', '>', '<'):
                given.append(self.atom())
            return self.road.call(name, *given)
        owner, _, command = word.rpartition('.')
        given = []
        low, high = TAKES.get(command, (0, 0))
        while len(given) < high and self.k < len(self.words) and (len(given) < low or self.words[self.k] == '(' or self.words[self.k][0].isalnum()):
            given.append(self.atom())
        return self.ask(self.state.get(owner) if owner != 'player' else self.road.player, command, given)

    def ask(self, who, command, given):
        road = self.road
        fn = {'sin': lambda a: sin(radians(a)), 'cos': lambda a: cos(radians(a)), 'abs': abs, 'Floor': floor}.get(command)
        if fn:
            return fn(*given)
        if command.startswith('AuxVar'):
            held = (road.aux if who is road.player else who.aux).get(given[0], [] if command != 'AuxVarGetFlt' else 0)
            if command == 'AuxVarSize':
                return len(held) if isinstance(held, list) else 1
            if isinstance(held, list):
                k = int(given[1]) if len(given) > 1 else 0
                return held[k] if k < len(held) else 0
            return held
        simple = {'GetSecondsPassed': road.step, 'GameHour': road.hour, 'GetRandomPercent': road.dice, 'GetCrosshairRef': road.look, 'AttackRight': 'AttackRight',
                  'X': 'X', 'Y': 'Y', 'Z': 'Z', 'Health': 'Health', 'Player': road.player, 'player': road.player}
        if command in simple:
            return simple[command]
        if command == 'IsControlPressed':
            return int(given[0] in road.keys)
        if command == 'GetModIndex':
            return 1 if given[0] == 'OpenNV.esp' else 0
        if command == 'BuildRef':
            return road.thing(int(given[1]), given[0])
        if command == 'GetFormFromMod':
            return road.thing(int(given[1], 16), int(given[0] == 'OpenNV.esp'))
        if command == 'CompileScript':
            ours = re.fullmatch(r'FCVault/(\w+)\.txt', given[0])
            if ours:
                return ours[1]
            assert given[0] in ('FCSquad/Rest.txt', 'KingTide/Away.txt'), given[0]
            return given[0] if given[0] in road.addons else 0
        if command == 'IsFormValid':
            return isinstance(given[0], Thing) or given[0] in road.addons
        if command == 'IsReference':
            return isinstance(given[0], Thing)
        if command == 'PlaceAtMe':
            road.placed += 1
            actor = Thing(('placed', given[0].number))
            road.actors.append(actor)
            return actor
        return {'GetDisabled': lambda: int(who.disabled), 'GetDead': lambda: who.dead, 'GetHealthPercentage': lambda: who.health, 'IsInCombat': lambda: who.fights,
                'IsWeaponOut': lambda: 1, 'GetHeadingAngle': lambda: 0, 'GetEquippedObject': lambda: road.thing(0xE3778, 0),
                'GetDistance': lambda: hypot(*(a - b for a, b in zip(who.at, (0, 0, 45)))), 'GetItemCount': lambda: who.goods.get(given[0].number & 0xffffff, 0),
                'GetPos': lambda: who.at['XYZ'.index(given[0])], 'GetAngle': lambda: who.turn}[command]()

    def order(self, word, rest):
        road = self.road
        if word == 'let':
            name, how, formula = rest.split(' ', 2)
            found = self.value(formula)
            if how != ':=':
                found = {'+=': operator.add, '-=': operator.sub}[how](self.state[name], found)
            assert name in self.state, name
            self.state[name] = int(found) if name[0] == 'i' and not isinstance(found, (str, Thing)) else found
            return
        if word == 'set':
            assert rest.startswith('GameHour to ')
            road.hour = self.value(rest[12:])
            return
        if word == 'SetFunctionValue':
            self.answer = self.value(rest)
            return
        if word == 'Call':
            self.words, self.k = WORDS.findall('Call ' + rest), 0
            self.atom()
            assert self.k == len(self.words), rest
            return
        given = self.values(rest)
        owner, _, command = word.rpartition('.')
        who = road.player if owner == 'player' else self.state.get(owner)
        if command in ('AuxVarSetFlt', 'AuxVarSetRef'):
            aux = road.aux if who is road.player else who.aux
            if len(given) == 2:
                aux[given[0]] = given[1]
            else:
                held = road.aux.setdefault(given[0], [])
                assert given[2] <= len(held)
                held[given[2]:given[2] + 1] = [given[1]]
        elif command == 'AuxVarErase':
            (road.aux if who is road.player else who.aux).pop(given[0], None)
        elif command == 'SetPosEx':
            who.at = given
        elif command == 'SetAngle':
            who.turn = given[1]
        elif command in ('Enable', 'Disable'):
            if who in road.actors:
                assert not who.fights and not who.target, 'combat still active'
                who.disabled_at = road.frame if command == 'Disable' else None
            who.disabled = command == 'Disable'
        elif command == 'SetPersistent':
            who.persistent = bool(given[0])
        elif command == 'MarkForDelete':
            assert who.disabled and who.disabled_at < road.frame, 'deleted in the frame of Disable'
            for key, value in road.aux.items():
                assert who not in (value if isinstance(value, list) else [value]), key
            assert not any(actor.target is who for actor in road.actors + [road.player])
            road.deleting.add(who)
        elif command == 'Resurrect':
            assert who.dead
            who.dead, who.health = 0, 1.
            who.goods.clear()
        elif command == 'ResetHealth':
            who.health = 1.
        elif command == 'ResetInventory':
            who.goods.clear()
        elif command == 'SetRestrained':
            who.held = given[0]
        elif command == 'StartCombat':
            assert not who.held and not who.dead and not who.disabled
            who.fights = 1
            who.target = given[0]
        elif command == 'StopCombat':
            who.fights, who.target = 0, None
        elif command == 'MoveTo':
            road.moved.append(given[0])
        elif command == 'AddItem':
            who.goods[given[0].number & 0xffffff] = who.goods.get(given[0].number & 0xffffff, 0) + given[1]
        elif command == 'RemoveItem':
            assert who.goods[given[0].number & 0xffffff] >= given[1]
            who.goods[given[0].number & 0xffffff] -= given[1]
        elif command == 'DamageAV':
            who.health -= given[1] / (200 if who is road.player else 100)      # about what each of them has
            who.dead = int(who.health <= 0)
        elif command == 'FireWeapon':
            assert not who.dead
            self.road.shots += 1
        elif command == 'MessageEx':
            road.said.append(given[0])
        elif command == 'CallAfterSeconds':
            assert given == [4, 'Arrived']
            road.later.append(given[1])
        elif command == 'AutoSave':
            assert not road.deleting, 'save during deletion'
            assert not road.people()
            assert all(a.disabled and a.persistent and not a.target for a in road.actors)
            road.saves += 1
        else:
            assert command in ('SetAngleEx', 'PlayGroup', 'EquipItem', 'RestoreAV', 'ToggleFirstPerson', 'EnablePlayerControls', 'DisablePlayerControls'), word


HIJACK, BLOCK, SCHOOL = 1, 2, 3


class Arrival(unittest.TestCase):
    def test_last_encounter_clears_and_saves_on_the_same_drive(self):
        road = Road().begin(SCHOOL)
        road.aux.update(_FCLiveStep=4, _FCLiveDist=-2700, _FCLiveLeft=1)
        road.frames(road.step)
        self.assertEqual(road.placed, 1)
        self.assertEqual(road.aux['_FCLiveResult'], 1)
        self.assertNotIn('_FCLiveWho', road.aux)
        road.frames(4)
        road.call(road.later.pop())
        self.assertEqual(road.saves, 1)

    def test_fighting_on_the_last_frame_and_driving_again(self):
        road = Road()
        cast = {}
        for kind, bases in [(BLOCK, [1440051, 1440053, 1440055]), (SCHOOL, [1219977]),
                            (HIJACK, [1440051, 1477024])] * 2:
            road.begin(kind)
            road.aux['_FCLiveStep'] = 1
            road.frames(road.step)
            people = road.people()
            self.assertEqual([a.number[1] for a in people], bases)
            for base, actor in zip(bases, people):
                self.assertIs(actor, cast.setdefault(base, actor))
                self.assertFalse(actor.disabled or actor.dead or actor.fights)
                self.assertEqual(actor.health, 1.)
                self.assertFalse(actor.aux.get('*FCLiveBlow') or actor.aux.get('*FCLiveNext'))
            people[0].health = .4
            people[0].aux.update({'*FCLiveNext': 2, '*FCLiveBlow': 1})
            road.aux.update(_FCLiveMad=1, _FCLiveHurt=3)
            road.frames(road.step)
            self.assertEqual(road.aux['_FCLiveResult'], 2)
            self.assertTrue(all(a.disabled and not a.held and not a.fights for a in people))
            self.assertNotIn('_FCLiveWho', road.aux)
            road.frames(4)
            road.call(road.later.pop())
        self.assertEqual((road.placed, road.saves), (5, 6))

    def test_dead_until_the_next_encounter(self):
        road = Road().begin(BLOCK)
        road.aux['_FCLiveStep'] = 1
        road.frames(road.step)
        actor = road.people()[0]
        actor.dead, actor.health = 1, 0
        road.frames(road.step)
        self.assertTrue(actor.dead)
        road.call('LiveClear')
        road.frames(road.step)
        self.assertIs(road.people()[0], actor)
        self.assertFalse(actor.dead or actor.disabled)
        self.assertEqual(actor.health, 1.)

    def test_resume_an_older_drive_and_reuse_a_missing_cast_slot(self):
        road = Road()
        actor = Thing(('placed', 1219977))
        actor.health = .6
        road.actors.append(actor)
        road.aux['_FCLiveWho'] = [actor]
        self.assertIs(road.call('LiveWho', 0, 1219977), actor)
        self.assertEqual(actor.health, .6)
        road.call('LiveClear')
        self.assertTrue(actor.persistent and actor.disabled)
        self.assertEqual(road.aux['_FCLiveCast'], [actor])
        road.aux['_FCLiveCast'][0] = 0
        other = road.call('LiveWho', 0, 1219977)
        self.assertIsNot(actor, other)
        self.assertEqual(road.aux['_FCLiveCast'], [other])

    def test_clean_build_includes_callbacks(self):
        import hall
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            hall.ship_scripts(root)
            for source in BEGIN.glob('*.txt'):
                subdir = 'plugins/scripts' if source.name.startswith(('gr_', 'ln_')) else 'user_defined_functions/FCVault'
                self.assertEqual((root / 'nvse' / subdir / source.name).read_bytes(), source.read_bytes())
            radio = BEGIN.with_name('ttw') / 'FCVaultRadio.txt'
            self.assertEqual((root / 'nvse/plugins/scripts' / radio.name).read_bytes(), radio.read_bytes())
            self.assertFalse((root / 'nvse/user_defined_functions/FCVault' / radio.name).exists())

    def test_squad_and_seat_release_before_moving(self):
        road = Road()
        events = []
        road.addons = {
            'FCSquad/Rest.txt': lambda on: events.append(('rest', on, len(road.moved))),
            'KingTide/Away.txt': lambda: events.append(('away', len(road.moved))),
        }
        self.assertEqual(road.call('LiveStart', road.there), 1)
        self.assertEqual(events, [('rest', 1, 0), ('away', 0)])
        self.assertEqual(len(road.moved), 1)

    def test_delayed_save_rechecks_player_and_travel(self):
        road = Road()
        road.player.dead = 1
        road.call('Arrived')
        road.player.dead = 0
        for key in ('_FCTripPhase', '_FCLiveOn'):
            road.aux[key] = 1
            road.call('Arrived')
            road.aux[key] = 0
        self.assertEqual(road.saves, 0)
        road.call('Arrived')
        self.assertEqual(road.saves, 1)


class Drawing(unittest.TestCase):
    def test_two_or_three_and_never_the_same_twice(self):
        for dice in range(100):
            for last in range(4):
                road = Road(dice)
                road.aux['_FCLiveLast'] = last
                self.assertEqual(road.call('LiveStart', road.there), 1)
                kinds = road.aux['_FCLiveKind']
                self.assertEqual(len(kinds), 2 + (dice >= 50))
                self.assertEqual(len(set(kinds)), len(kinds))
                self.assertTrue(set(kinds) <= set(range(1, len(live.ROWS) + 1)))
                self.assertNotEqual(kinds[0], last)

    def test_a_drive_does_not_begin_twice(self):
        road = Road().begin(SCHOOL)
        self.assertEqual(road.call('LiveStart', road.there), 0)

    def test_an_empty_road_ends_at_the_other_end(self):
        road = Road().begin()
        road.push = 1
        self.assertTrue(road.frames(120, lambda: road.aux['_FCLiveOn'] == 0))
        self.assertEqual((road.aux['_FCLiveResult'], road.moved[-1], road.hour), (1, road.there, 11))
        self.assertEqual(road.later, ['Arrived'])                       # and the game saves there


class Hijack(unittest.TestCase):
    def step(self, road, wanted, seconds=30):
        self.assertTrue(road.frames(seconds, lambda: road.aux['_FCLiveStep'] == wanted), road.aux)

    def test_he_who_does_nothing_loses_the_truck(self):
        road = Road().begin(HIJACK)
        for wanted in (1, 2, 3, 4, 5):
            self.step(road, wanted)
        self.assertTrue(road.frames(15, lambda: road.aux['_FCLiveOn'] == 0))
        self.assertIn(road.aux['_FCLiveResult'], (2, 3))                # robbed, or beaten first and robbed then
        self.assertEqual((road.aux['_FCLiveTruckLost'], road.aux['_FCLiveCaps'], road.player.goods[0xF]), (1, 500, 0))
        self.assertEqual(road.later, ['Arrived'])
        self.assertEqual(road.shown(), set())

    def test_they_shoot_and_strike_until_they_are_dead(self):
        road = Road().begin(HIJACK)
        self.step(road, 4)
        shots, health = road.shots, road.player.health
        self.assertGreater(shots, 1)                                    # the gunner, on the way up
        road.frames(6)
        self.assertEqual(road.shots, shots)                             # and not into the back of his friend on the step
        self.assertTrue(.6 < road.player.health < health, road.player.health)
        health = road.player.health
        for person in road.people():
            person.dead = 1
        road.frames(3)
        self.assertEqual((road.shots, road.player.health), (shots, health))

    def test_swerving_at_speed_throws_him_off(self):
        road = Road().begin(HIJACK)
        road.push = 1
        self.step(road, 4)
        for k in range(12):
            road.steer = (1, -1)[k % 2]
            if road.frames(1, lambda: road.aux['_FCLiveStep'] == 6):
                break
        self.assertEqual(road.aux['_FCLiveStep'], 6)
        self.assertLess(k, 9)

    def test_braking_throws_him_off_and_against_the_dashboard(self):
        road = Road().begin(HIJACK)
        road.push = 1
        self.step(road, 4)
        road.push = -1
        self.step(road, 6, 5)
        road = Road().begin(HIJACK)
        self.step(road, 5)
        road.aux['*FCRoadSpeed'], road.push = 1500, -1
        self.step(road, 6, 5)
        self.assertEqual(road.people()[1].dead, 1)

    def test_a_shot_man_falls_and_the_rest_give_up(self):
        road = Road().begin(HIJACK)
        self.step(road, 4)
        road.people()[1].dead = 1
        self.step(road, 6, 1)
        road.push = 1
        self.assertTrue(road.frames(30, lambda: road.aux['_FCLiveRow'] == 1))
        self.assertEqual(road.shown(), set())
        self.assertNotIn('_FCLiveWho', road.aux)

    def test_their_car_can_be_pushed_off_the_road_before_the_jump(self):
        road = Road().begin(HIJACK)
        road.push = 1
        self.step(road, 1)
        road.frames(5.0, lambda: road.aux['_FCLiveDist'] > -100)
        road.steer = -1
        self.step(road, 6, 6)
        self.assertGreaterEqual(road.aux['_FCLiveCar'], 1)

    def test_the_jumper_lands_on_the_step_and_hangs_outside_the_door(self):
        road = Road().begin(HIJACK)
        self.step(road, 4)
        road.frames(1)
        x, y, z = road.people()[1].at
        self.assertTrue(-110 < x < -80 and 0 < y < 40 and 10 < z < 30, (x, y, z))


class Block(unittest.TestCase):
    def stop(self, road):
        road.push = 1
        while road.aux['_FCLiveStep'] != 2:
            speed, left = road.aux['*FCRoadSpeed'], road.aux['_FCLiveDist'] - 420
            road.push = -1 if road.aux['_FCLiveStep'] and left < speed * speed / 1400 else .6
            road.frames(1 / 60)
            self.assertLess(road.aux['_FCLiveStep'], 3)
        road.push = 0

    def use(self, road):
        road.call('LiveUsed', road.thing(0x1DA3), road.player)

    def test_leaning_on_the_pole_is_free_and_running_into_it_is_not(self):
        road = Road().begin(BLOCK)
        self.stop(road)
        road.aux['_FCLiveDist'] = 240
        road.push = .3
        road.frames(4)
        self.assertEqual((road.aux['_FCLiveHurt'], road.aux['_FCLiveStep'], road.aux['_FCLiveMad']), (0, 2, 0))

    def test_paying_opens_it(self):
        road = Road().begin(BLOCK)
        self.stop(road)
        road.frames(3)
        self.assertFalse(any(p.fights for p in road.people()))
        self.use(road)
        road.frames(.05)
        self.assertEqual((road.aux['_FCLiveStep'], road.player.goods[0xF]), (4, 350))
        road.push = 1
        self.assertTrue(road.frames(20, lambda: road.aux['_FCLiveRow'] == 1))
        self.assertEqual(road.aux['_FCLiveHurt'], 0)

    def test_no_money_is_an_answer(self):
        road = Road(caps=20).begin(BLOCK)
        self.stop(road)
        road.frames(3)
        self.use(road)
        road.frames(.05)
        self.assertTrue(all(p.fights for p in road.people()))

    def test_shooting_it_out_opens_it_too(self):
        road = Road().begin(BLOCK)
        self.stop(road)
        road.keys = {4}
        road.frames(.05)
        road.keys = set()
        self.assertTrue(all(p.fights for p in road.people()))
        for person in road.people():
            person.dead = 1
        road.frames(.05)
        self.assertEqual(road.aux['_FCLiveStep'], 4)

    def test_ramming_costs_less_at_full_speed(self):
        hurts = []
        for push in (.45, 1):
            road = Road().begin(BLOCK)
            road.push, road.aux['*FCRoadSpeed'] = push, 1700 * push
            self.assertTrue(road.frames(20, lambda: road.aux['_FCLiveStep'] == 3))
            self.assertTrue(all(p.fights for p in road.people()))
            hurts.append(road.aux['_FCLiveHurt'])
        self.assertGreater(hurts[0], hurts[1])
        self.assertLess(sum(hurts), 3)

    def test_creeping_into_it_stops_the_truck(self):
        road = Road().begin(BLOCK)
        road.aux['*FCRoadSpeed'] = 500
        self.assertTrue(road.frames(40, lambda: road.aux['_FCLiveStep'] == 2))
        self.assertGreaterEqual(road.aux['_FCLiveDist'], 230)


class School(unittest.TestCase):
    def test_patience_is_paid_with_a_toy_car(self):
        road = Road().begin(SCHOOL)
        Block.stop(self, road)
        self.assertTrue(road.frames(10, lambda: road.aux['_FCLiveStep'] == 4))
        self.assertEqual(road.player.goods[0x22110], 1)
        self.assertFalse(road.people()[0].fights)
        self.assertIn(live.PASS, road.shown())
        road.push = 1
        self.assertTrue(road.frames(20, lambda: road.aux['_FCLiveRow'] == 1))

    def test_driving_through_is_hit_and_run(self):
        road = Road().begin(SCHOOL)
        road.push = 1
        self.assertTrue(road.frames(30, lambda: road.aux['_FCLiveStep'] == 3))
        road.frames(.05)
        self.assertTrue(road.people()[0].fights)
        self.assertNotIn(live.CLASS, road.shown())
        self.assertNotIn(0x22110, road.player.goods)


class Fate(unittest.TestCase):
    def test_a_broken_driver_and_a_broken_truck_end_the_drive(self):
        road = Road().begin(BLOCK)
        road.player.health = .1
        road.frames(.05)
        self.assertEqual((road.aux['_FCLiveResult'], road.moved[-1]), (3, road.there))
        road = Road().begin(BLOCK)
        road.aux['_FCLiveHurt'] = 3
        road.frames(.05)
        self.assertEqual(road.aux['_FCLiveResult'], 2)


class Artwork(unittest.TestCase):
    def test_models_records_and_numbers(self):
        with tempfile.TemporaryDirectory() as folder:
            stats, acts, lights, refs = live.made(folder, 0x010009B0)
            files = sorted(Path(folder).rglob('*.nif'))
            self.assertEqual(len(files), len(live.THINGS))
            self.assertLess(sum(p.stat().st_size for p in files), 6_000_000)
            rows = stats + acts + lights + refs
            numbers, at = [], 0
            while at < len(rows):
                size, _, number = struct.unpack_from('<III', rows, at + 4)
                numbers.append(number)
                at += 24 + size
            self.assertEqual(len(set(numbers)), 24)
            self.assertTrue(all(0x1001D80 <= n < 0x1001E00 for n in numbers))
            self.assertEqual((Path(folder) / 'nvse/user_defined_functions/FCVault/LiveRows.txt').read_text(), live.table())

    def test_the_car_drives_north_and_every_row_has_its_script(self):
        points = [m.v for m in live.raider_car()]
        low, high = min(p[:, 1].min() for p in points), max(p[:, 1].max() for p in points)
        self.assertTrue(-400 < low < -340 and 0 < high < 60, (low, high))
        for name in live.ROWS:
            self.assertTrue((BEGIN / f'{name}.txt').is_file())


if __name__ == '__main__':
    unittest.main()
