import unittest
from unittest.mock import call, patch

import switch_walk as walk
import round_trip


def samples(xs=(0, 40, 80, 120, 120)):
    return [(i, 'form cell', (x, 20., -8.)) for i, x in enumerate(xs)]


class Walk(unittest.TestCase):
    def test_input_devices_are_private_to_flat_walk_legs(self):
        env = dict(FC_PRIVATE_KEYS='unexpected', FC_TURN_TEST='1')
        for leg in ('flat-out', 'stereo', 'flat-in'):
            self.assertEqual(round_trip.private_controls(env, leg), {})
            actual = round_trip.private_controls(dict(env, FC_SWITCH_WALK='1'), leg)
            self.assertEqual(actual.get('FC_PRIVATE_KEYS'), None if leg == 'stereo' else 'activate')
            self.assertEqual(actual.get('FC_TURN_TEST'), None if leg == 'stereo' else '1')

    def test_our_picture_settings_stay_out_of_the_headset(self):
        for leg in ('flat-out', 'stereo', 'flat-in'):
            kept = 'FC_PLAYER_LOOK' in round_trip.private_controls(dict(FC_PLAYER_LOOK='quality'), leg)
            self.assertEqual(kept, leg != 'stereo')

    def test_stereo_uses_simulator_and_requires_acknowledgement(self):
        with patch.object(walk.stream_wire, 'RENDERER', True), patch.object(walk.wire, 'script') as script, \
                patch.object(walk.wire, 'headset', return_value=True) as stick:
            for code in (0, 1):
                walk.control('Hold', code)
                walk.control('Release', code)
            self.assertEqual(stick.call_args_list, [call('stick l 0 1'), call('stick l 0 0'),
                                                    call('stick l 0 -1'), call('stick l 0 0')])
            stick.return_value = 'error'
            with self.assertRaises(RuntimeError):
                walk.control('Hold', 0)
            with self.assertRaises(ValueError):
                walk.control('Hold', 3)
            script.assert_not_called()

    def test_forward_then_backward(self):
        delta = walk.validate(0, samples(), 0x241, 0x40, None)
        self.assertEqual(delta, (120, 0))
        self.assertEqual(walk.validate(1, samples([120, 80, 40, 0, 0]), 0x142, 0x40, delta), (-120, 0))
        with self.assertRaisesRegex(RuntimeError, 'reverse'):
            walk.validate(1, samples(), 2, 0, delta)

    def test_blocked_jump_and_release(self):
        for xs in ((0, 0, 0, 0, 0), (0, 0, 0, 120, 120), (0, 40, 80, 120, 160)):
            with self.subTest(xs=xs), self.assertRaisesRegex(RuntimeError, 'Blocked'):
                walk.validate(0, samples(xs), 1, 0, None)
        for flags, release in ((0, 0), (2, 0), (1, 1), (-1, 0), (1, -1)):
            with self.assertRaisesRegex(RuntimeError, 'flags'):
                walk.validate(0, samples(), flags, release, None)
        with self.assertRaisesRegex(RuntimeError, 'ordered'):
            walk.validate(0, samples() * 2, 1, 0, None)

    def test_control_is_released_on_failure_only_in_own_process(self):
        for current in ('42', '43'):
            with patch.object(walk, 'supported', return_value=3), patch.object(walk, 'pose'), \
                    patch.object(walk, 'read_int', side_effect=[0, RuntimeError('no reply')]), \
                    patch.object(walk.wire, 'state', return_value={'process': current}), \
                    patch.object(walk.time, 'sleep'), patch.object(walk, 'control') as button:
                with self.assertRaisesRegex(RuntimeError, 'no reply'):
                    walk.segment(42, 'form world', 0, None)
                calls = [call('Hold', 0)]
                if current == '42':
                    calls.append(call('Release', 0))
                self.assertEqual(button.call_args_list, calls)

    def test_fall_death_and_lost_game(self):
        for fields in ([2, 0, 1], [2, 1], [-1, 0, 0]):
            with patch.object(walk, 'read_int', side_effect=fields), self.assertRaises(RuntimeError):
                walk.supported()
        valid = dict(process='42', loading='0', any_menu='0', world='form world', cell='form cell',
                     x='1', y='2', z='3', frame='29')
        with patch.object(walk.wire, 'alive', return_value=True):
            with patch.object(walk.wire, 'state', return_value=valid):
                self.assertEqual(walk.pose(42, 'form world')[2], (1, 2, 3))
            for changed in (dict(process='44'), dict(loading='1'), dict(any_menu='1'), dict(world='form other')):
                with patch.object(walk.wire, 'state', return_value=valid | changed), self.assertRaises(RuntimeError):
                    walk.pose(42, 'form world')
