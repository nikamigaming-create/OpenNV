"""No game, device, photo or desktop access. Apply the actual DialStep arithmetic."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import re
import runpy
import sys
import unittest
from unittest.mock import patch

import dial_check as d


arithmetic = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'map-world/test_dial_step.py'))


class Check(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(sys.modules, map_focus=self, machine_wire=self))
        self.enterContext(patch.object(d.time, 'sleep'))
        self.out = self.enterContext(redirect_stdout(StringIO()))
        self.mode, self.pid = 1, '14'
        self.draft = arithmetic['request'](d.FIVES, 5)
        self.commands, self.presses, self.views = [], [], []
        self.crosshair = 'no form'
        self.miss = self.unacknowledged = self.changed = False
        self.reads = self.proofs = 0

    def _private(self, profile):
        return self, '0A'

    def _simulator(self, wire):
        self.assertIs(wire, self)

    def _keyboard(self, wire, key):
        self.assertEqual(key, '')

    def _sample(self, wire, key):
        self.assertEqual(key, '31')
        self.press()
        return 'sample'

    def order(self, name, text, seconds):
        self.assertEqual((name, text), ('key-state', ''))
        return 'installed=1 guard=1 notified=1 held=0'

    def current(self):
        return [6, 5, 5, 5, 7, 5, 7] if self.mode == 3 else list(d.FIVES)

    def value(self, key):
        self.assertEqual(key, '*FCLPhotoState')
        return str(self.mode)

    def score(self, key):
        return self.current() if key == '_FCLScores' else self.draft['Draft']

    def state(self):
        return dict(x='-319', y='-1748', z='2', process=self.pid)

    def look(self, origin, yaw, pitch):
        self.crosshair = 'no form'
        for i in range(8):
            ref, _, target = d._button(i)
            a, b = d._angles(origin, target)
            if abs((a-yaw+180) % 360-180) < .01 and abs(b-pitch) < .01 and not self.miss:
                self.crosshair = f'form 0A{ref} kind 58'

    def _pose(self, wire, lines):
        self.views.append(lines)
        yaw, down = [float(line.split()[-1]) for line in lines.splitlines()]
        self.look((-319., -1748., 117.5), yaw, down)

    def headset(self, *commands):
        if commands == ('btn a press 150',):
            self.press()
            return not self.unacknowledged
        self.assertEqual(commands[0], 'spectator off')
        self.assertEqual(commands[2].replace('grip', 'aim'), commands[3])
        x, h, back, yaw, pitch, _ = map(float, commands[3].split()[-6:])
        self.look((-319 + 70*x, -1748 - 70*back, 2 + 70*h), -yaw, 60 - pitch)
        return True

    def press(self):
        self.presses.append(self.slot)
        self.assertEqual(arithmetic['press'](self.draft, self.slot)[0], 1)

    def script(self, text, timeout):
        self.commands.append(text)
        if text == 'GetCrosshairRef':
            return self.crosshair
        if 'GetNifBlockFlag' in text:
            self.proofs += 1
            windows = re.findall(r'GetNifBlockFlag "FCLDial(\d+)" 0\) != 0', text)
            values = self.draft['Draft'] + list(divmod(self.draft['Points'][0], 10))
            self.assertEqual(list(map(int, windows)), values)
            erased = re.findall(r'GetNifBlockFlag "FCLDial(\d+)" 0\) != 1', text)
            if self.proofs > 1:
                self.assertEqual(list(map(int, erased)), [a for a, b in zip(self.old, values) if a != b])
            self.old = values
            for k in range(9):
                self.assertIn(f'"{0xA98+k:06X}"', text)
            self.assertIn(f'"*FCLMode" != {self.mode}', text)
            self.assertIn(f'"*FCLReassign" != {int(self.mode == 3)}', text)
            return '1'
        if 'ref rButton' in text:
            number = re.search(r'let rButton := GetFormFromMod "OpenNV.esp" "(\w+)"', text)[1]
            self.slot = 7 if number == '000A77' else int(number, 16) - 0xA64
            self.assertIn(d._button(self.slot)[1], text)
            if '.Activate player' in text:
                self.press()
            else:
                self.assertIn('GetCrosshairRef != rButton', text)
                self.assertEqual(self.crosshair, f'form 0A{number} kind 58')
                if 'TapControl' in text:
                    self.press()
                if 'SetFunctionValue (GetControl 5)' in text:
                    return '31'
            return '1'
        if text == 'player.AuxVarGetStr "_FCLPhotoData" 0':
            self.reads += 1
            return 'J1:Qg==' if self.changed and self.reads > 1 else 'J1:QQ=='
        if text.startswith('player.GetAngle'):
            return '0'
        if text.startswith('player.AuxVarGetStr'):
            return 'synthetic applicant'
        if text.startswith('player.AuxVarGetRef'):
            return 'form 01000004 kind 12'
        if text in ('IsPC1stPerson', 'player.AuxVarSize "_FCLPhotoData"'):
            return '1'
        self.fail(text)

    def correction(self):
        self.mode = 3
        self.draft = arithmetic['request'](self.current(), 0, 3)
        self.draft['Reassign'] = [1]

    def test_simulator_wraps_sparse_budget_and_full_reset(self):
        self.assertEqual(d.initial('test', method='xr'), [5]*7)
        self.assertEqual(self.presses, [0]*5 + [6, 0, 3, 6, 7])
        self.assertEqual(self.proofs, 11)
        self.assertEqual(self.draft['Points'], [5])
        self.assertIn('unsigned pixels not proven', self.out.getvalue())
        self.assertNotIn('synthetic applicant', self.out.getvalue())
        self.assertFalse(any('.Activate' in row for row in self.commands))

    def test_correction_does_not_sign_and_never_returns_the_previous_build(self):
        self.correction()
        result = d.signed('test')
        self.assertNotEqual(result, self.current())
        self.assertEqual(sum(result), 40)
        self.assertEqual(len(self.presses), 16)
        self.assertEqual(self.reads, 2)
        self.assertEqual(self.views[-1], 'player.SetAngle Z 0.0\nplayer.SetAngle X 0.0')
        self.assertFalse(any('000A6C' in row or 'AuxVarSet' in row for row in self.commands))

    def test_explicit_diagnostic_compares_signed_bytes(self):
        self.correction()
        self.changed = True
        with self.assertRaisesRegex(RuntimeError, 'Identity'):
            d.signed('test', method='direct')
        self.assertIn('DIAGNOSTIC Activate', self.out.getvalue())
        self.assertNotIn('J1:', self.out.getvalue())
        self.assertEqual(self.views, [])

    def test_missed_reticle_never_activates(self):
        self.miss = True
        with self.assertRaisesRegex(RuntimeError, 'Reticle missed'):
            d.initial('test')
        self.assertFalse(self.presses)

    def test_no_retry_after_lost_acknowledgement(self):
        self.unacknowledged = True
        with self.assertRaisesRegex(RuntimeError, 'unacknowledged'):
            d.initial('test', method='xr')
        self.assertEqual(self.presses, [0])

    def test_private_bound_key_requires_explicit_worker(self):
        with patch.dict(d.os.environ, FC_PRIVATE_KEYS='', FC_RT_PHASE=''):
            with self.assertRaisesRegex(RuntimeError, 'opt-in'):
                d.initial('test', method='keys')
            self.assertFalse(self.presses)
            d.os.environ['FC_PRIVATE_KEYS'] = 'activate'
            self.assertEqual(d.initial('test', method='keys'), [5]*7)

    def test_no_input_after_process_change(self):
        trial = d._Pass('test', 'xr', 1)
        self.pid = '55'
        with self.assertRaisesRegex(RuntimeError, 'game changed'):
            trial.press(7)
        self.assertFalse(self.presses)


if __name__ == '__main__':
    unittest.main()
