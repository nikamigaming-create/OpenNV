"""Synthetic feedback, interruptions and simulator isolation. Never open a game."""
from dataclasses import replace
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import follow_actor as follow


class Floor:
    """Feed back the actual displacement of each pulse in a synthetic corridor."""
    def __init__(self, *, speed=235., turn=120., door=False):
        self.now = 0.
        self.speed = speed
        self.turn = turn
        self.trace = []
        self.samples = []
        self.current = follow.View(follow.PACK if door else follow.BED, 7361, 101 if door else 180,
                                   (2293, 1654), True, (2110, 1532),
                                   (1, 0) if door else (0, 1), 110, False)

    def observe(self):
        self.now += .26
        self.samples.append(self.current)
        return self.current

    def pulse(self, left, right, duration):
        assert 0 < duration <= .34
        assert math.hypot(*left) <= .611 and abs(right) <= .85
        self.trace.append((left, right, duration))
        self.now += duration
        v = self.current
        a = math.radians(v.yaw)
        dx = math.cos(a) * left[0] + math.sin(a) * left[1]
        dy = -math.sin(a) * left[0] + math.cos(a) * left[1]
        x, y = v.feet
        self.current = replace(v, feet=(x + dx * self.speed * duration, y + dy * self.speed * duration),
                               yaw=(v.yaw + right * self.turn * duration) % 360)

    def run(self, *, door=False, timeout=75):
        return follow._walk(self, follow.APPROACH if door else follow.HALL, follow=not door,
                            timeout=timeout, log=None, clock=lambda: self.now)


class RouteTests(unittest.TestCase):
    def test_follows_the_partition_in_both_turn_directions_and_faces_the_bag(self):
        for speed, turn in [(125, 90), (235, 120), (380, 155)]:
            with self.subTest(speed=speed, turn=turn):
                floor = Floor(speed=speed, turn=turn)
                result = floor.run()
                self.assertLessEqual(math.dist(result.view.feet, follow.PACK), 12)
                self.assertGreater(result.sightings, 0)
                self.assertLessEqual(abs(follow._error(follow.bearing(result.view.feet, result.view.bag),
                                                       result.view.yaw)), 8)
                self.assertEqual(result.pulses, len(floor.trace))
                self.assertTrue(any(r > 0 for _, r, _ in floor.trace))
                self.assertTrue(any(r < 0 for _, r, _ in floor.trace))
                for v in floor.samples:
                    x, y = v.feet
                    if y < 1800:
                        self.assertLess(x, 2140)
                    if 1700 <= y <= 1750:
                        self.assertLess(x, 1370)

    def test_waits_behind_a_stationary_actor_without_walking(self):
        floor = Floor()
        floor.current = replace(floor.current, guide=(2257, 2280))
        with self.assertRaisesRegex(RuntimeError, 'deadline'):
            floor.run(timeout=3)
        self.assertFalse(floor.trace)

    def test_trails_a_moving_guide_without_cutting_a_corner_or_overtaking(self):
        trail = follow.HALL + ((2293, 1654),)

        class MovingGuide(Floor):
            def observe(self):
                remaining = 30 + self.now * 65
                position = trail[-1]
                for a, b in zip(trail, trail[1:]):
                    length = math.dist(a, b)
                    if remaining <= length:
                        k = remaining / length
                        position = tuple(x + (y - x) * k for x, y in zip(a, b))
                        break
                    remaining -= length
                self.current = replace(self.current, guide=position, visible=not 7 < self.now < 16)
                return super().observe()

        floor = MovingGuide(speed=330)
        result = floor.run()
        self.assertGreater(result.sightings, 0)
        self.assertTrue(any(not v.visible for v in floor.samples))
        for v in floor.samples:
            self.assertLess(follow._progress(v.feet, trail), follow._progress(v.guide, trail))

    def test_missing_sight_and_permanent_wall_do_not_count_as_arrival(self):
        floor = Floor()
        floor.current = replace(floor.current, visible=False)
        with self.assertRaisesRegex(RuntimeError, 'No sighting'):
            floor.run()
        floor = Floor(speed=0)
        with self.assertRaisesRegex(RuntimeError, 'No progress'):
            floor.run()
        self.assertEqual(sum(math.hypot(*l) > 0 for l, _, _ in floor.trace), 4)
        floor = Floor(turn=0)
        with self.assertRaisesRegex(RuntimeError, 'No turning progress'):
            floor.run()
        self.assertEqual(sum(r != 0 for _, r, _ in floor.trace), 4)

    def test_floor_control_and_inventory_changes_stop_input(self):
        for change in [dict(feet=(2010, 1440)), dict(z=7500), dict(keys=(1, 1)),
                       dict(stage=115), dict(locked=True)]:
            floor = Floor()
            floor.current = replace(floor.current, **change)
            with self.assertRaises(RuntimeError):
                floor.run()
            self.assertFalse(floor.trace)

    def test_second_leg_needs_exact_key_transfer_and_turns_towards_guide(self):
        for keys in [(0, 1), (0, 0), (2, 0), (1, 1)]:
            floor = Floor(door=True)
            floor.current = replace(floor.current, keys=keys)
            with self.assertRaisesRegex(RuntimeError, 'keys'):
                floor.run(door=True)
            self.assertFalse(floor.trace)
        floor = Floor(door=True)
        result = floor.run(door=True, timeout=20)
        self.assertLessEqual(math.dist(result.view.feet, follow.EXIT), 12)
        self.assertLessEqual(abs(follow._error(122, result.view.yaw)), 8)
        self.assertEqual(result.reason, 'on foot')

    def test_stop_immediately_on_early_native_handoff_near_exit(self):
        class Handoff(Floor):
            def pulse(self, *args):
                super().pulse(*args)
                if math.dist(self.current.feet, follow.EXIT) < 60:
                    self.current = replace(self.current, stage=115, locked=True)

        floor = Handoff(door=True)
        result = floor.run(door=True, timeout=20)
        self.assertEqual(result.reason, 'native handoff')
        self.assertLessEqual(abs(follow._error(122, result.view.yaw)), 8)
        self.assertEqual(sum(sample.locked for sample in floor.samples), 1)


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.game = object.__new__(follow._Private)
        self.game._ready = Mock()
        self.centered = ({}, {'controls': {'stickL': [0, 0], 'stickR': [0, 0]}})
        self.game._owned = Mock(return_value=self.centered)
        self.game.sim = Mock()

    def test_sticks_always_center_after_a_pulse_or_uncertain_acknowledgement(self):
        for refuse in (False, True):
            self.game.sim.reset_mock()
            if refuse:
                self.game.sim.side_effect = [RuntimeError('late ack'), None]
                with self.assertRaisesRegex(RuntimeError, 'late ack'):
                    self.game.pulse((.2, .3), 0., .05)
            else:
                with patch.object(follow.time, 'sleep'):
                    self.game.pulse((.2, .3), 0., .05)
            self.assertEqual(self.game.sim.call_count, 2)
            self.assertEqual(self.game.sim.call_args_list[0].args, ('stick l 0.2000 0.3000', 'stick r 0.0000 0'))
            self.assertEqual(self.game.sim.call_args.args, follow.NEUTRAL)

    def test_ack_must_be_followed_by_neutral_without_new_commands(self):
        live = ({}, {'controls': {'stickL': [.5, 0], 'stickR': [0, 0]}})
        self.game._owned.side_effect = [live, live, self.centered]
        with patch.object(follow.time, 'sleep'):
            self.game.pulse((.5, 0.), 0., .05)
        self.assertEqual(self.game.sim.call_count, 2)
        self.assertEqual(self.game._owned.call_count, 3)

    def test_interrupt_retries_a_failed_release_in_the_same_worker(self):
        self.game.sim.side_effect = [None, RuntimeError('first release'), None]
        with patch.object(follow.time, 'sleep', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.game.pulse((0., .45), 0., .15)
        self.assertEqual([c.args for c in self.game.sim.call_args_list[1:]], [follow.NEUTRAL] * 2)
        self.assertEqual(self.game._owned.call_count, 3)  # two releases and the observed neutral frame

    def test_no_command_on_refused_worker_and_no_retarget_after_replacement(self):
        self.game._ready.side_effect = RuntimeError('wrong worker')
        with self.assertRaisesRegex(RuntimeError, 'wrong worker'):
            self.game.pulse((.6, 0.), 0., .1)
        self.game.sim.assert_not_called()
        self.game._ready.side_effect = None
        self.game._owned.side_effect = RuntimeError('changed process')
        with patch.object(follow.time, 'sleep'):
            with self.assertRaisesRegex(RuntimeError, 'changed process'):
                self.game.pulse((0., 0.), -.85, .12)
        self.assertEqual(self.game.sim.call_count, 1)

    def test_only_the_disposable_workers_own_neutral_simulator_is_eligible(self):
        with TemporaryDirectory(prefix='private-wire-', dir=Path(__file__).parent) as directory:
            root = Path(directory).resolve()
            folder = root / 'wire'
            profile = root / 'organizer/profiles/ttw'
            for path in (profile, folder / 'in', folder / 'out', folder / 'xr'):
                path.mkdir(parents=True)
            state = dict(process='73', cell=follow.CELL, main_menu='0', loading='0', any_menu='0')
            xr = dict(pid=73, sessionRunning=True, actionsAttached=True,
                      controls=dict(a=False, stickL=[0, 0], stickR=[0, 0]))
            snapshot = folder / 'xr/state.json'
            snapshot.write_text(json.dumps(xr))
            wire = SimpleNamespace(WIRE=folder, state=lambda: state, alive=lambda: True)
            simulator = Mock()
            guard = Mock()
            modules = dict(wire=wire, eye_check=SimpleNamespace(sim=simulator),
                           flat_game=SimpleNamespace(HOME=root / 'organizer', games=lambda: {73}),
                           flat_desktop=SimpleNamespace(guard=guard))
            with patch.dict(sys.modules, modules):
                game = follow._Private(profile)
                guard.assert_called_once()
                with self.assertRaises(RuntimeError):
                    follow._Private(root / 'wrong-profile')
                for key, bad in [('process', '74'), ('loading', '1'), ('main_menu', '1'),
                                 ('any_menu', '1'), ('cell', 'another room')]:
                    with patch.dict(state, {key: bad}), self.assertRaises(RuntimeError):
                        game.pulse((0., .45), 0., .1)
                for key, bad in [('pid', 74), ('sessionRunning', False), ('actionsAttached', False),
                                 ('controls', dict(xr['controls'], stickR=[0, .3]))]:
                    snapshot.write_text(json.dumps(dict(xr, **{key: bad})))
                    with self.assertRaises(RuntimeError):
                        game.pulse((0., .45), 0., .1)
                simulator.assert_not_called()

    def test_bad_or_unbounded_inputs_never_reach_the_simulator(self):
        for left, right, duration in [((.6, .6), 0, .2), ((0., 0.), 1., .1),
                                      ((0., float('nan')), 0., .2), ((0., .4), 0., -.1),
                                      ((0., .4), 0., 2.)]:
            with self.assertRaises(ValueError):
                self.game.pulse(left, right, duration)
        self.game.sim.assert_not_called()

    def test_missing_or_stale_frame_is_not_a_walk(self):
        state = dict(x='2257', y='2315', z='7361', facing='180', frame='14')
        reply = '2293|1654|7361|1|2110|1532|7361|0|1|110|0'
        self.game.frame = 0
        self.game.wire = SimpleNamespace(script=Mock(return_value=reply))
        self.game._ready.return_value = state
        self.assertEqual(self.game.observe().keys, (0, 1))
        with self.assertRaisesRegex(RuntimeError, 'Stale'):
            self.game.observe()
        for value in ('nothing', reply.replace('2293', 'nan'), reply.replace('2110', '1210')):
            with self.assertRaises(RuntimeError):
                follow._decode(state, value)
        self.game.sim.assert_not_called()


if __name__ == '__main__':
    unittest.main()
