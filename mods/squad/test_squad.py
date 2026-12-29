"""Synthetic contract checks. No game files, launcher or profile required."""
from collections import Counter
from dataclasses import replace
from pathlib import Path
import math
import random
import re
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

import squad
from kit import people
from kit.records import field, group, plugin, record

sys.path.insert(0, str(squad.HERE.parent / 'high-water/trials'))
import company
import miami_wire
import squad_wire

sys.path.insert(0, str(squad.HERE.parents[1] / 'worlds/inspector'))
import lands


def number(raw):
    return struct.unpack('<I', raw)[0]


class SquadTests(unittest.TestCase):
    def test_high_water_scripts_for_each_private_scene(self):
        helm = 'nvse/user_defined_functions/HighWater/Helm.txt'
        story = 'nvse/plugins/scripts/gr_HighWater.txt'
        for trial, start in ((True, True), (False, True), (False, False)):
            with self.subTest(trial=trial, start=start), tempfile.TemporaryDirectory() as home:
                mod = Path(home) / 'mod'
                squad.build(mod)
                miami_wire.scripts(mod, trial_helm=trial, autostart=start)
                source = miami_wire.HERE / ('trials/helm' if trial else 'data')
                self.assertEqual((mod / helm).read_bytes(), (source / helm).read_bytes())
                self.assertEqual((mod / story).is_file(), start)
                self.assertTrue((mod / 'nvse/user_defined_functions/Squad/Tick.txt').is_file())

    def test_stair_journeys_need_intermediate_positions(self):
        import stairs_wire

        low, high, flight = stairs_wire.course()
        west, south, east, north, bottom, top = flight
        middle = (west + east) / 2, (south + north) / 2, (bottom + top) / 2
        self.assertEqual(stairs_wire.crossing([low, high], high, flight), (True, []))
        self.assertEqual(stairs_wire.crossing([low, middle], high, flight), (False, [middle]))
        self.assertEqual(stairs_wire.crossing([low, middle, high], high, flight), (True, [middle]))
        self.assertEqual(stairs_wire.crossing([high, middle, low], low, flight), (True, [middle]))

    def test_inspector_uses_one_temporary_overlay(self):
        with tempfile.TemporaryDirectory() as home:
            old = Path(home) / 'mod/HighWater.esp'
            old.parent.mkdir()
            old.write_bytes(b'original')
            wanted = []
            for name in ('miami', 'everglades'):
                land = lands.LANDS[name]
                self.assertEqual(land.plugins, ('Squad.esp',))
                self.assertEqual(land.also, (squad.HERE.parent / 'high-water/data', squad.HERE / 'data'))
                wanted.append((replace(land, plugin=old), Path(name), ['a']))
            other = [(lands.LANDS['stop'], Path('stop'), ['b'])]

            def stage(out):
                squad.build(out)
                (out / old.name).write_bytes(b'new')

            with patch.object(lands, 'HIGH_WATER', old), patch.object(lands, '_overlay', side_effect=stage) as build:
                with lands.game_inputs(other) as rows:
                    self.assertIs(rows, other)
                with self.assertRaises(ValueError), lands.game_inputs(wanted + other):
                    self.fail('Expected a single plugin')
                build.assert_not_called()
                with self.assertRaisesRegex(RuntimeError, 'interrupted'), lands.game_inputs(wanted) as rows:
                    mod = rows[0][0].plugin.parent
                    self.assertNotEqual(mod, old.parent)
                    self.assertEqual((mod / 'Squad.esp').read_bytes(), squad.orders())
                    for (land, folder, names), original in zip(rows, wanted, strict=True):
                        self.assertEqual(land.plugin, mod / old.name)
                        self.assertEqual(land.also, ())
                        self.assertEqual((folder, names), original[1:])
                    raise RuntimeError('interrupted')
                build.assert_called_once_with(mod)
                self.assertFalse(mod.parent.exists())
                self.assertEqual(old.read_bytes(), b'original')

    def test_callees_close_their_own_loops(self):
        # A caller iterating over actors expects its next 'loop' to belong
        # to itself. xNVSE maintains a loop stack per scripting thread.
        for script in (squad.HERE / 'data').rglob('*.txt'):
            depth = 0
            for n, source in enumerate(script.read_text().splitlines(), 1):
                code = source.partition(';')[0].strip().lower()
                if code.startswith(('while ', 'foreach ')):
                    depth += 1
                elif code == 'loop':
                    depth -= 1
                    self.assertGreaterEqual(depth, 0, script.name)
                elif code == 'return':
                    self.assertEqual(depth, 0, f'{script.name} line {n}')
            self.assertEqual(depth, 0, script.name)

    def test_private_key_release(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            profile = root / 'organizer/profiles/trial'
            calls = []

            def order(kind, payload, timeout):
                calls.append((kind, payload))
                return 'keys'

            fake = SimpleNamespace(WIRE=root / 'wire', order=order)
            with patch.dict(sys.modules, wire=fake):
                with self.assertRaises(ValueError):
                    with squad_wire.held_key(root, 34):
                        self.fail('Cannot send input outside the private game')
                with self.assertRaisesRegex(RuntimeError, 'interrupted'):
                    with squad_wire.held_key(profile, 34):
                        raise RuntimeError('interrupted')
            self.assertEqual(calls, [('keys', '34'), ('keys', '')])

    def test_deck_batches(self):
        import squad_orders as deck

        rng = random.Random(1307)
        seen = set()
        for _ in range(20 * len(deck.ORDERS)):
            spots = deck.spots(3, rng)
            self.assertNotIn(tuple(spots), seen)
            seen.add(tuple(spots))
            for i, (x, y) in enumerate(spots):
                self.assertTrue(deck.DECK.west + deck.EDGE <= x <= deck.DECK.east - deck.EDGE)
                self.assertTrue(deck.DECK.south + deck.EDGE <= y <= deck.DECK.north - deck.EDGE)
                for other in spots[:i]:
                    self.assertGreater(math.dist((x, y), other), deck.APART)
        for order, key, limit in ((deck.FOLLOW, 'player', 480), (deck.WAIT, 'moved', 160),
                                  (deck.MARKER, 'flag', 300), (deck.GUARD, 'post', 500)):
            self.assertTrue(deck.obeyed({'order': order, key: limit - 1}))
            self.assertFalse(deck.obeyed({'order': order, key: limit}))

    def test_radio_uses_the_actual_crosshair(self):
        import squad_orders as deck

        commands = []
        script = iter(('0', '1'))

        def answer(source, declared):
            self.assertIn('let rSeen := GetCrosshairRefEx', source)
            self.assertNotIn('AuxVarSet', source)
            return next(script)

        team = deck.Squad.__new__(deck.Squad)
        team.game = SimpleNamespace(run=commands.append, answer=answer)
        team.offset = lambda prey: (165, 0, 0)
        team.sight = lambda prey: 'first person'
        with patch.object(deck.time, 'sleep'), patch('builtins.print'):
            self.assertTrue(team.aim('bird'))
        self.assertEqual(len(commands), 3)
        for command in commands[1:]:
            self.assertTrue(command.startswith('player.SetAngle Z 90.00\nplayer.SetAngle X '))
            self.assertGreater(float(command.split()[-1]), 0)

    def test_attack_requires_a_dead_target(self):
        import squad_orders as deck

        def sample(text):
            def until(test, seconds):
                self.assertEqual(seconds, deck.ATTACK_LASTS)
                return test()

            fake = SimpleNamespace(until=until, answer=lambda source, declared: text)
            with patch('builtins.print'):
                return deck.shot(SimpleNamespace(game=fake, men=['one']), 0, 'bird')

        self.assertFalse(sample('0 1 1 1 1 100'))
        self.assertTrue(sample('1 0 0 0 1 120'))
        with self.assertRaisesRegex(RuntimeError, 'Missing attack sample'):
            sample('does not compile')

    def test_unseen_target_stays_a_failed_attempt(self):
        import squad_orders as deck

        events = []
        ghost = iter((1, 0))

        def order(name, who='player', order=None, target='player'):
            events.append(order)
            if order == 5:
                return 0
            return 3 if who == 'player' else 1

        team = SimpleNamespace(men=['one', 'two', 'three'], call=order,
                               spawn=lambda *args: 'bird', of=lambda *args: next(ghost),
                               aim=lambda bird: False, game=SimpleNamespace(run=lambda *args: None))
        with patch('builtins.print'):
            self.assertEqual(deck.attacks(team, 1, math.inf, 0, radio=True), (0, 1))
        # Both attack calls were refusal tests, during hold and protection.
        # No direct shot is allowed to substitute for the failed radio.
        self.assertEqual(events, [6, 5, 7, 5, 7])

    def test_package_layout(self):
        entries = list(miami_wire.records(squad.orders()))
        self.assertEqual(Counter(tag for tag, *_ in entries), {b'TES4': 1, b'PACK': 16, b'FLST': 3})
        header = list(people.fields(entries[0][-1]))
        self.assertEqual([v for name, v in header if name == 'MAST'], [b'FalloutNV.esm\0'])
        forms = {form: list(people.fields(raw)) for _, form, _, raw in entries[1:]}
        self.assertEqual(len(forms), len(entries) - 1)
        self.assertEqual(set(x >> 24 for x in forms), {1})
        self.assertEqual(number(dict(header)['HEDR'][8:]), (max(forms) & 0xFFFFFF) + 1)
        follow = dict(forms[0x01000800])
        self.assertEqual(follow['PKDT'][4], 1)
        self.assertEqual(struct.unpack('<iIiI', follow['PTDT']), (0, 0x14, 200, 0))
        seen = set()
        for index, (behavior, radius) in enumerate(((5, 32), (6, 100), (14, 320))):
            members = [number(v) for k, v in forms[0x01000830 + index] if k == 'LNAM']
            self.assertEqual(len(members), 5)
            for member in members:
                self.assertNotIn(member, seen)
                seen.add(member)
                pack = dict(forms[member])
                self.assertEqual(pack['PKDT'][4], behavior)
                self.assertEqual(struct.unpack('<iIi', pack['PLDT']), (0, 0x14, radius))

    def test_build_once_and_resolve_scripts(self):
        with tempfile.TemporaryDirectory() as home:
            mod = Path(home) / 'mod'
            squad.build(mod)
            with self.assertRaises(FileExistsError):
                squad.build(mod)
            self.assertEqual((mod / 'Squad.esp').read_bytes(), squad.orders())
            for script in (mod / 'nvse').rglob('*.txt'):
                source = script.read_text(encoding='ascii')
                for ref in re.findall(r'CompileScript "([^"]+)"', source):
                    self.assertTrue((mod / 'nvse/user_defined_functions' / ref).is_file(), ref)
                for master in re.findall(r'GetFormFromMod "([^"]+)"', source):
                    self.assertIn(master, ('Squad.esp', 'FalloutNV.esm'))

    def test_no_template_crew(self):
        sliders = np.zeros((10, people.SHAPE + people.UNEVEN), dtype='<f4')
        with patch.object(people, 'drawn', return_value=sliders):
            crew = list(miami_wire.records(company.crew('HW')))
        self.assertEqual(len(crew), 3)
        for index, (tag, form, _, body) in enumerate(crew):
            self.assertEqual((tag, form), (b'NPC_', 0x01001B10 + index))
            values = dict(people.fields(body))
            self.assertFalse({'TPLT', 'SCRI', 'PKID'} & values.keys())
            self.assertEqual(values['ACBS'][-2:], bytes(2))
            contents = [struct.unpack('<Ii', raw) for tag, raw in people.fields(body) if tag == 'CNTO']
            self.assertTrue(set(company.THE_SQUAD[index].holds).issubset(contents))

    def test_loadout_checks_round_and_list(self):
        # One direct AMMO, one FLST with a second supported round.
        gun = record('WEAP', 10, field('NAM0', 30))
        gun += record('WEAP', 11, field('NAM0', 40), packed=True)
        rounds = record('FLST', 40, field('LNAM', 50) + field('LNAM', 51))
        data = group('WEAP', 0, gun) + group('FLST', 0, rounds)
        with tempfile.TemporaryDirectory() as home:
            source = Path(home) / 'base'
            source.write_bytes(plugin(data, 52, 'test'))
            first = SimpleNamespace(title='first', holds=((10, 1), (30, 20)))
            second = SimpleNamespace(title='second', holds=((11, 1), (51, 10)))
            squad_wire.validate_ammo(source, [first, second])
            second.holds = ((11, 1), (30, 10))
            with self.assertRaisesRegex(ValueError, 'second'):
                squad_wire.validate_ammo(source, [first, second])


if __name__ == '__main__':
    unittest.main()
