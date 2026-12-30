"""Replay geometry and suspension failure patterns without a game process."""
from pathlib import Path
import sys
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'vault/game-wire'))
try:
    import road_contact
    import road_course
finally:
    sys.path.pop(0)


def samples():
    for i in range(640):
        moving = i >= 180
        y = 10000. - max(i - 180, 0) * 10
        yield [i + 1, 2 if moving else 1, .016, y, 9. if moving else 0.,
               0., 0., 70., 0., 0.] + [44., 0.] * 4


class TestRide(unittest.TestCase):
    def test_dispatch_logs_require_a_mounted_player(self):
        with TemporaryDirectory() as root:
            with patch.object(road_course.private_keys, 'private_game', return_value=Path(root)):
                reader = road_course.Observer(phase=7)
            reader.path.write_bytes(b'1 3 78 89 4 100 0 7 1\n')
            self.assertEqual(reader.poll(), [[3., 78., 89., 4., 100.]])
            with reader.path.open('ab') as handle:
                handle.write(b'2 3 76 89 4 100 0 6 1\n')
            with self.assertRaisesRegex(RuntimeError, 'driver or view'):
                reader.poll()

    def test_service_approach_includes_bends_and_braking(self):
        course = road_course.Course.survey(stop=693824)
        self.assertGreater(course.north, 755092)
        self.assertEqual(course.road(755092), 0.)
        self.assertGreater(max(course.points) - min(course.points), 1000.)
        self.assertEqual(road_course.steer(course, 0., course.north, 90., 9., 0.), 0)
        self.assertEqual(road_course.steer(course, 0., course.south + 80, 90., 10., 0.), 1)
        with self.assertRaises(ValueError):
            road_course.Course.survey(stop=755092)

    def test_excess_ride_motion_fails_each_independent_check(self):
        data = list(samples())
        road_contact.validate(data, 43.)
        for i in (5, 6, 7):
            bad = list(samples())
            bad[40][i] += 20.
            with self.assertRaisesRegex(RuntimeError, 'bounce'):
                road_contact.validate(bad, 43.)
        for i in (10, 12, 14, 16):
            bad = list(samples())
            for row in bad:
                row[i] += 12.
            with self.assertRaisesRegex(RuntimeError, 'resting'):
                road_contact.validate(bad, 43.)
        with self.assertRaisesRegex(RuntimeError, 'Insufficient ride'):
            road_contact.validate(data[:230], 43.)

    def test_flat_ground_cannot_pass_as_a_crest(self):
        data = list(samples())
        with self.assertRaisesRegex(RuntimeError, 'ramp'):
            road_contact.validate(data, 43., grade=True)
        for row in data[180:]:
            rise = min(512., (10000. - row[3]) * .18)
            for index in (5, 6, 7, *range(10, 18)):
                row[index] += rise
        road_contact.validate(data, 43., grade=True)
        with self.assertRaisesRegex(RuntimeError, 'Uneven'):
            road_contact.validate(data, 43.)

    def test_partial_write_and_lost_steering_sample(self):
        with TemporaryDirectory() as root:
            with patch.object(road_course.private_keys, 'private_game', return_value=Path(root)):
                reader = road_course.Observer()
            line = b'1 3.2 78 89 4.5 100 0 0 1\r\n'
            reader.path.write_bytes(line[:-2])
            self.assertFalse(reader.poll())
            with reader.path.open('ab') as handle:
                handle.write(line[-2:])
            self.assertEqual(reader.poll(), [[3.2, 78., 89., 4.5, 100.]])
            with reader.path.open('ab') as handle:
                handle.write(b'2' + line[1:-2])
            self.assertFalse(reader.poll())
            self.assertEqual(reader.poll(closed=True), [[3.2, 78., 89., 4.5, 100.]])
            with reader.path.open('ab') as handle:
                handle.write(b'4' + line[1:])
            with self.assertRaisesRegex(RuntimeError, 'Invalid sample'):
                reader.poll()

    def test_public_road_survey_reaches_both_turns(self):
        course = road_course.Course.survey()
        self.assertEqual(course.road(course.north), course.road(course.south))
        self.assertGreaterEqual(max(course.points) - min(course.points), 1000)
        with self.assertRaises(RuntimeError):
            course.road(course.north + 1)
        actions = {road_course.steer(course, course.road(y), y, 90, 7.5, 0)
                   for y in range(course.south, course.north, 128)}
        self.assertEqual(actions, {None, 2, 3})

    def test_bridge_approach_brakes_for_both_exit_curves(self):
        course = road_course.Course.survey(over_water=True)
        self.assertGreater(course.north, course.bridge + 5120)
        self.assertLess(course.south, course.bridge - 9000)
        self.assertEqual(course.road(course.north), course.road(course.south))
        self.assertEqual(road_course.steer(course, 0., course.north, 90., 9., 0.), 0)
        self.assertEqual(road_course.steer(course, 0., course.bridge, 90., 21., 0.), 1)
        actions = {road_course.steer(course, course.road(y), y, 90., 7.5, 0.)
                   for y in range(course.south, course.bridge - 2560, 128)}
        self.assertEqual(actions, {None, 2, 3})
