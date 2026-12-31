"""Synthetic private trial. No game, real wire, profile or input required."""
from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import tap_probe as probe


class Trial(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))
        scratch = self.enterContext(TemporaryDirectory(dir=Path.cwd()))
        self.root = Path(scratch).resolve() / 'local/private-wire-synthetic'
        self.WIRE = self.root / 'wire'
        self.profile = self.root / 'organizer/profiles/ttw'
        for folder in (self.root / 'game', self.WIRE / 'in', self.WIRE / 'out', self.profile):
            folder.mkdir(parents=True)
        self.enterContext(patch.dict(os.environ, FC_PRIVATE_KEYS='observe', FC_TAP_PROBE='1',
                                     FC_PRIVATE_RENDERER='', FC_RT_PHASE=''))
        self.game = SimpleNamespace(HOME=self.root / 'organizer', games=lambda: {40})
        self.desktop = SimpleNamespace(guard=lambda: None)
        self.buttons = ['Take the load']
        self.enterContext(patch.dict(sys.modules, wire=self, flat_game=self.game, flat_desktop=self.desktop,
                                     boxes=SimpleNamespace(buttons=lambda: self.buttons)))
        self.enterContext(patch.object(probe.time, 'sleep'))
        self.enterContext(patch.object(probe.map_focus, 'focus', return_value=(0, 0)))
        self.commands = []
        self.key = '37'
        self.reply = self.job = self.arm = '1'
        self.target = 'form 0E000C5A kind 58'
        self.observations = [str(probe.FRAMES * 256 + 253)]
        self.counters = dict(installed=1, guard=1, notified=0, pulses=0, held=0, key=0, polls=0,
                             neutral=0, delivered=0, rejected=0, expired=0, other=0)

    def alive(self):
        return True

    def state(self):
        return dict(process='40', cell='form 0E000800 kind 57', main_menu='0', loading='0', any_menu='0')

    def script(self, text, timeout):
        self.commands.append(text)
        if text == 'GetCrosshairRef':
            return self.target
        if text == probe.READ:
            return self.observations.pop(0)
        if text == probe.STOP:
            return '1'
        if text == probe.JOB:
            return self.job
        if 'CompileScript' in text:
            return self.arm
        if re.search(r'^TapKey \d+$', text, re.M):
            return self.reply
        if 'GetCrosshairRef != rPlate' in text:
            return self.key
        self.fail(text)

    def trial(self):
        if not (self.root / 'tap-probe').exists():
            probe.prepare(self.root)
        return probe.run(self.profile, self.counters.copy)

    def taps(self):
        return [cmd for cmd in self.commands if re.search(r'^TapKey \d+$', cmd, re.M)]

    def test_exclusive_passive_observer_overlay(self):
        folder = probe.prepare(self.root)
        actual = (folder / 'NVSE/user_defined_functions' / probe.UDF).read_text('ascii')
        self.assertEqual(actual, probe.SAMPLE)
        self.assertNotRegex(actual, r'(?i)\b(TapKey|TapControl|Activate|HoldKey|SetStage|ClickMenuButton)\b')
        for flag in (1, 2, 4):
            self.assertIn(f'IsKeyPressed iKey {flag}', actual)
        self.assertIn('IsControlPressed 5', actual)
        self.assertIn('iTick >= 16', actual)
        self.assertIn('SetGameMainLoopCallback (GetCurrentScript) 0', actual)
        with self.assertRaises(FileExistsError):
            probe.prepare(self.root)

    def test_missing_or_unexpected_observer_blocks_input(self):
        with self.assertRaisesRegex(RuntimeError, 'staged callback'):
            probe.run(self.profile, self.counters.copy)
        overlay = probe.prepare(self.root)
        with (overlay / 'NVSE/user_defined_functions' / probe.UDF).open('a') as stream:
            stream.write('; changed')
        with self.assertRaisesRegex(RuntimeError, 'staged callback'):
            self.trial()
        self.assertFalse(self.commands)

    def test_reject_wrong_worker_layout_and_dead_process(self):
        self.WIRE = self.root / 'other'
        with self.assertRaises(RuntimeError):
            probe.prepare(self.root)
        self.WIRE = self.root / 'wire'
        self.game.games = lambda: {41}
        with self.assertRaisesRegex(RuntimeError, 'live game'):
            self.trial()
        self.assertFalse(self.commands)

    def test_observer_only_without_renderer(self):
        for name, value in (('FC_PRIVATE_KEYS', 'activate'), ('FC_TAP_PROBE', ''),
                            ('FC_RT_PHASE', '1'), ('FC_PRIVATE_RENDERER', '1')):
            with self.subTest(name=name), patch.dict(os.environ, {name: value}):
                with self.assertRaises(RuntimeError):
                    probe.prepare(self.root)
                with self.assertRaises(RuntimeError):
                    self.trial()
        self.assertFalse(self.commands)

    def test_clean_counters_and_binding_are_required_even_when_raw_polls_are_zero(self):
        for key, value in (('installed', 0), ('guard', 0), ('notified', 1), ('held', 1),
                           ('rejected', 1), ('delivered', 1), ('neutral', 1), ('pulses', 1)):
            with self.subTest(key=key), patch.dict(self.counters, {key: value}):
                with self.assertRaises(RuntimeError):
                    self.trial()
        self.assertFalse(self.commands)
        for self.key in ('0', '255', '37\nTapKey 37'):
            with self.assertRaises(RuntimeError):
                self.trial()
        self.target = 'form 0E000C5B kind 58'
        with self.assertRaisesRegex(RuntimeError, 'Crosshair'):
            self.trial()
        self.assertFalse(self.taps())

    def test_scripted_pass_requires_one_guarded_bound_key_and_no_other_action(self):
        self.observations.insert(0, str(256 + 77))
        report = self.trial()
        self.assertEqual(report['raw'], 0)
        self.assertEqual(report['script'], 1)
        self.assertEqual(len(self.taps()), 1)
        trigger = self.taps()[0]
        self.assertEqual(trigger.count('TapKey 37'), 1)
        for check in ('IsPC1stPerson', 'GetCrosshairRef != rPlate', 'rPlate.HasLoaded3D',
                      'rPlate.GetInteractionDisabled', 'rPlate.GetBaseForm', '000C5A', '0009A0',
                      'player.GetItemCount rCard != 1', '_FCLIssued', '_FCLTray', '_FCTripPhase',
                      'GetController', '(GetControl 5) != 37', 'IsKeyPressed 37 7', 'IsKeyDisabled 37',
                      'IsControlDisabled 5', 'IsControlPressed 5', 'FCTapIssued', 'FCTapTick'):
            self.assertLess(trigger.index(check), trigger.index('TapKey 37'))
        all_text = '\n'.join(self.commands + [probe.SAMPLE])
        self.assertNotRegex(all_text, r'(?i)\b(Activate|TapControl|HoldKey|SetStage|ClickMenuButton|SetPos)\b')
        self.assertTrue(all(name.startswith('*') and 'FCTap' in name
                            for name in re.findall(r'AuxVarSetFlt "([^"]+)"', all_text)))
        self.assertEqual(self.commands.count(probe.STOP), 1)

    def test_no_retry_after_guard_or_delivery_failure(self):
        self.arm = '0'
        with self.assertRaisesRegex(RuntimeError, 'arm'):
            self.trial()
        self.assertFalse(self.taps())
        self.arm = '1'
        self.reply = 'no answer'
        with self.assertRaisesRegex(RuntimeError, 'warm-up'):
            self.trial()
        self.assertEqual(len(self.taps()), 1)
        self.assertEqual(self.commands[-1], probe.STOP)

    def test_bad_samples_fail_closed_and_disarm(self):
        for self.observations in (['-256'], ['does not compile'], ['4352'], ['257', '512'], ['512', '256']):
            self.commands.clear()
            with self.assertRaises(RuntimeError):
                self.trial()
            self.assertEqual(len(self.taps()), 1)
            self.assertEqual(self.commands[-1], probe.STOP)

    def test_advance_count_without_signal_does_not_prove_a_press(self):
        for bits in (0, 255, 253 - 128, 253 - 64, 253 - 4, 253 - 8, 253 - 1):
            self.observations = [str(probe.FRAMES * 256 + bits)]
            with self.subTest(bits=bits), self.assertRaisesRegex(RuntimeError, 'isolated'):
                self.trial()

    def test_visible_expected_dispatch_is_required(self):
        self.job = '2'
        with self.assertRaisesRegex(RuntimeError, 'expected job'):
            self.trial()
        self.job = '1'
        self.observations = [str(probe.FRAMES * 256 + 253)]
        self.buttons = ['Other job']
        with self.assertRaisesRegex(RuntimeError, 'expected job'):
            self.trial()


if __name__ == '__main__':
    unittest.main()
