"""Synthetic ray and private-wire checks. No game, desktop input or simulator."""
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import map_focus as m


def ray(origin, yaw, down, target):
    yaw, down = map(math.radians, (yaw, down))
    direction = (math.sin(yaw) * math.cos(down), math.cos(yaw) * math.cos(down), -math.sin(down))
    length = math.dist(origin, target)
    return math.dist([a + b * length for a, b in zip(origin, direction)], target)


class Sightlines(unittest.TestCase):
    def test_plate_centers_from_begins_and_flat_angles(self):
        # (x, y) and capitals in words.LABELS, foot Z from the authored
        # lettering. Independently rotate the plate's local halfway point.
        for i, (x, y, z, cap, lines) in enumerate([(-2.2, .16, 53.2452, .070, 1),
                                                  (2.4, .42, 47.00053, .064, 2)]):
            h = cap * (1.72 + 1.36 * (lines - 1)) * 70
            turn = .55 * math.atan2(-x, y + 3.05)
            lean = math.atan2(1.8 - (z / 70 - .022), math.hypot(x, y + 3.05)) + math.radians(6)
            shift = h * math.sin(lean) / 2
            center = (70 * x - math.sin(turn) * shift, -1408 + 70 * y + math.cos(turn) * shift,
                      z + h * math.cos(lean) / 2)
            self.assertLess(math.dist(center, m.PLATES[i].center), .001)
            self.assertLess(ray((0, -1752, 131.6), *m.angles(i), center), .001)
            self.assertLess(math.dist((0, -1752, 131.6), center), 700)

    def test_suggested_head_hand_and_camera_converge(self):
        for i in (0, 1):
            head, grip, aim = m.xr_pose(i)
            self.assertEqual(grip.replace('grip', 'aim'), aim)
            wide, push = m.xr_reveal(i)
            self.assertTrue(wide.startswith('spectator pose '))
            self.assertTrue(push.endswith(' 3400'))
            for line, tilt in [(head, 0), (aim, 60), (push.rsplit(' ', 1)[0], 0)]:
                x, y, z, yaw, pitch, _ = map(float, line.split()[-6:])
                origin = (x * 70, -1752 - z * 70, (y + .23) * 70)
                self.assertLess(ray(origin, -yaw, tilt - pitch, m.PLATES[i].center), .01)


class Input(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name).resolve() / 'private-wire-trial'
        self.WIRE = root / 'wire'
        self.profile = root / 'organizer/profiles/ttw'
        for path in (self.WIRE / 'in', self.WIRE / 'out', self.profile):
            path.mkdir(parents=True)
        self.game = SimpleNamespace(HOME=root / 'organizer', games=lambda: {21})
        self.desktop = SimpleNamespace(guard=lambda: None)
        self.enterContext(patch.dict(sys.modules, wire=self, flat_game=self.game, flat_desktop=self.desktop))
        self.enterContext(patch.object(m.time, 'sleep'))
        self.current = dict(process='21', cell='form 0A000800 kind 57', loading='0', main_menu='0',
                            any_menu='0', x='0', y='-1752', z='16')
        self.crosshair = 'form 0A000C5A kind 58'
        self.binding, self.result = '42', '1'
        self.orders, self.commands, self.buttons = [], [], []
        self.misses = 0
        self.failed = None
        self.sample = '3'

    def alive(self):
        return True

    def state(self):
        return self.current

    def script(self, command, timeout):
        self.commands.append(command)
        if command == 'GetCrosshairRef':
            if self.misses:
                self.misses -= 1
                return 'no form'
            return self.crosshair
        if 'GetCrosshairRef != rPlate' in command:
            for check in ('GetCrosshairRef != rPlate', 'rPlate.GetBaseForm', '_FCLIssued',
                          'player.GetItemCount rCard != 1', '_FCLTray', '_FCTripPhase'):
                self.assertIn(check, command)
            return self.binding if 'GetControl 5' in command else '1'
        if 'IsKeyPressed' in command:
            self.assertEqual(self.orders[-1], ('keys', self.binding))
            self.assertIn('IsControlPressed 5', command)
            return self.sample
        if '_FCTripTo' in command:
            self.assertIn('"_FCTripPhase" == 1', command)
            self.assertIn('"*FCTripPage" == 1 && MenuMode 1001', command)
            return self.result
        if command == 'GetNumericGameSetting "iActivatePickLength"':
            return '700'
        if 'player.SetAngle' in command or command == 'IsPC1stPerson':
            return '1'
        self.fail(command)

    def order(self, name, key, timeout):
        self.orders.append((name, key))
        if len(self.orders) == self.failed:
            raise RuntimeError('Lost acknowledgement')
        return 'keys sound'

    def headset(self, command):
        self.buttons.append(command)
        return True

    def simulator(self, **changes):
        state = dict(pid=21, sessionRunning=True, actionsAttached=True, controls={'a': False})
        state.update(changes)
        path = self.WIRE / 'xr/state.json'
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(state))
        return path.parent

    def test_flat_framing_with_correction_does_not_select_by_default(self):
        self.misses = 2
        yaw, pitch = m.focus(self.profile, m.MOJAVE)
        self.assertAlmostEqual(yaw, -23.422, places=3)
        self.assertAlmostEqual(pitch, 10.84048 - .6, places=4)
        self.assertEqual(self.orders, [])
        self.assertTrue(m.press(self.profile, m.MOJAVE))
        self.assertEqual(self.orders, [('keys', '')])
        self.assertIn('"000C5A"', self.commands[-2])
        self.assertIn('"0009A0"', self.commands[-2])
        self.assertIn('if (GetControl 5) != 42', self.commands[-2])
        self.assertEqual(sum(cmd.count('TapControl 5') for cmd in self.commands), 1)

    def test_capital_uses_binding_and_verifies_real_job(self):
        self.crosshair, self.result = 'form 0A000C5B kind 58', '2'
        m.focus(self.profile, m.CAPITAL, press=True)
        self.assertEqual(self.orders, [('keys', '')])
        self.assertIn('"000C5B"', self.commands[-2])
        self.assertIn('"0009A1"', self.commands[-2])
        self.assertIn('TaleOfTwoWastelands.esm', self.commands[-2])
        for line in self.commands:
            self.assertNotIn('.Activate', line)
            self.assertNotIn('AuxVarSet', line)

    def test_wrong_plate_load_order_base_or_key_fails_before_input(self):
        for self.crosshair in ['form 0B000C5A kind 58', 'form 0A0009A0 kind 21',
                               'form 0A000C5B kind 58', 'no form']:
            with self.assertRaises(RuntimeError):
                m.press(self.profile, m.MOJAVE)
        self.crosshair = 'form 0A000C5A kind 58'
        for self.binding in ['0', '-1', '255', '256', 'does not compile']:
            with self.assertRaises(RuntimeError):
                m.press(self.profile, m.MOJAVE)
        self.assertEqual(self.orders, [])

    def test_private_process_profile_cell_and_menu_guards(self):
        for key, value in [('process', '22'), ('cell', 'form 0A000A00 kind 57'),
                           ('any_menu', '1'), ('loading', '1'), ('main_menu', '1')]:
            with patch.dict(self.current, {key: value}), self.assertRaises(RuntimeError):
                m.press(self.profile, m.MOJAVE)
        with self.assertRaises(RuntimeError):
            m.press(self.profile.parent, m.MOJAVE)
        with self.assertRaises(ValueError):
            m.focus(self.profile, -1)
        self.assertEqual(self.commands, [])
        self.assertEqual(self.orders, [])

    def test_failed_stand_or_missed_label_cannot_be_selected(self):
        with patch.dict(self.current, x='-319'), self.assertRaises(RuntimeError):
            m.focus(self.profile, m.MOJAVE, press=True)
        self.misses = 20
        with self.assertRaises(RuntimeError):
            m.focus(self.profile, m.MOJAVE, press=True)
        self.assertEqual(self.orders, [])

    def test_release_even_on_timeout_and_never_retry_wrong_job(self):
        for failed, result in [(2, '1'), (3, '1'), (None, '0'), (None, '2'), (None, '-1')]:
            self.orders.clear()
            self.failed, self.result = failed, result
            with self.assertRaises(RuntimeError):
                m.press(self.profile, m.MOJAVE, method='keys')
            self.assertEqual(self.orders, [('keys', ''), ('keys', '42'), ('keys', '')])

    def test_keyboard_observation_alone_never_claims_selection(self):
        self.result = '0'
        self.sample = '1'
        with self.assertRaisesRegex(RuntimeError, 'key 42 down=1 Use=0 menu=0'):
            m.press(self.profile, m.MOJAVE, method='keys')
        self.assertEqual(self.orders, [('keys', ''), ('keys', '42'), ('keys', '')])
        self.assertEqual(sum('IsKeyPressed 42' in cmd for cmd in self.commands), 1)
        self.assertEqual(self.buttons, [])
        self.assertFalse(any('TapControl' in cmd for cmd in self.commands))

    def test_neutral_tick_then_lost_target_or_adapter_aborts(self):
        self.failed = 1
        with self.assertRaises(RuntimeError):
            m.press(self.profile, m.MOJAVE)
        self.assertEqual(self.orders, [('keys', '')])

        def lost(*args):
            self.crosshair = 'no form'
            return 'keys sound'

        with patch.object(self, 'order', lost), self.assertRaises(RuntimeError):
            m.press(self.profile, m.MOJAVE)
        self.assertFalse(any('TapControl' in cmd for cmd in self.commands))

    def test_unsupported_transport_cannot_count_as_keyboard_acknowledgement(self):
        with patch.object(self, 'order', return_value='unknown kind: keys'), self.assertRaises(RuntimeError):
            m.press(self.profile, m.MOJAVE)
        self.assertFalse(any('TapControl' in cmd for cmd in self.commands))

    def test_failed_tap_never_falls_back_to_another_input(self):
        self.result = '0'
        with self.assertRaisesRegex(RuntimeError, 'TapControl 5'):
            m.press(self.profile, m.MOJAVE)
        self.assertEqual(self.orders, [('keys', '')])
        self.assertEqual(sum(cmd.count('TapControl 5') for cmd in self.commands), 1)
        self.assertEqual(self.buttons, [])

    def test_simulator_must_be_live_local_idle_and_have_actions(self):
        for bad in ({'pid': 22}, {'sessionRunning': False}, {'actionsAttached': False},
                    {'controls': {'a': True}}, {'controls': {}}, {'controls': None}):
            self.simulator(**bad)
            with self.assertRaises(RuntimeError):
                m.press(self.profile, m.MOJAVE, method='xr')
        folder = self.simulator()
        (folder / 'state.json').write_text('{')
        with self.assertRaises(RuntimeError):
            m.press(self.profile, m.MOJAVE, method='xr')
        self.simulator()
        (folder / 'command.txt').write_text('busy')
        with self.assertRaises(RuntimeError):
            m.press(self.profile, m.MOJAVE, method='xr')
        self.assertEqual((folder / 'command.txt').read_text(), 'busy')
        self.assertEqual(self.orders, [])
        self.assertEqual(self.buttons, [])

    def test_previous_pose_must_be_fully_acknowledged_before_press(self):
        folder = self.simulator(cmdSeq=33)
        batch = folder / 'command.txt'
        batch.write_text('spectator off\nhead pose 0 1 0 0 0 0\n')
        ack = folder / 'ack.txt'
        text = 'seq=33 frame=239 error=-\nlast=spectator off | head pose 0 1 0 0 0 0\n'
        for bad in (text.replace('seq=33', 'seq=31'), text.replace('error=-', 'error=bad'),
                    text.replace('pose 0', 'pose 1')):
            ack.write_text(bad)
            with self.assertRaises(RuntimeError):
                m.press(self.profile, m.MOJAVE, method='xr')
        self.assertEqual(self.buttons, [])
        ack.write_text(text)
        self.assertTrue(m.press(self.profile, m.MOJAVE, method='xr'))
        self.assertEqual(self.buttons, ['btn a press 150'])
        self.assertEqual(self.orders, [])
        self.assertFalse(any('IsControlDisabled 5' in cmd for cmd in self.commands))

    def test_simulator_no_keyboard_required_and_no_double_press(self):
        self.simulator()
        self.binding = '255'
        self.assertTrue(m.confirm(self.profile, m.MOJAVE, xr=True))
        self.assertEqual(self.buttons, [])
        self.assertTrue(m.press(self.profile, m.MOJAVE, method='xr'))
        self.assertEqual(self.buttons, ['btn a press 150'])
        self.assertEqual(self.orders, [])
        self.assertFalse(any('TapControl' in cmd for cmd in self.commands))
        with self.assertRaises(ValueError):
            m.focus(self.profile, m.MOJAVE, press=True, method='xr')


if __name__ == '__main__':
    unittest.main()
