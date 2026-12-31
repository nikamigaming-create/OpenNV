import math
import unittest
from unittest.mock import patch

import turn_walk


def sample_walk():
    plan = turn_walk.course()
    time, x, y, keys, moves = 0., 0., 0., 0, 0
    rows = []
    while time < plan[-1][0]:
        time = round(time + .02, 3)
        i = sum(time >= p[0] for p in plan)
        stop, key, target, _ = plan[min(i, len(plan) - 1)]
        begin, _, source, _ = plan[i-1] if i else (0, 4, 0, '')
        t = (time - begin) / (stop - begin) if stop != begin else 0.
        heading = (352. + source + (target - source) * t**2 * (3 - 2 * t)) % 360.
        if key != 4:
            keys += 1
            angle = math.radians(heading + (0, 180, -90, 90)[key])
            x += math.sin(angle) * 4
            y += math.cos(angle) * 4
        moved = int(target != source)
        moves += moved
        rows.append([time, heading, x, y, 100., 0 if key == 4 else (1 << key) + 0x40,
                     1, 0, 0, i, keys, moves, moved])
    return rows, [20.] * (len(rows) + 1)


class Turning(unittest.TestCase):
    def test_only_a_cell_pair_can_change_the_start(self):
        with patch.dict('os.environ', {}, clear=True):
            self.assertEqual(turn_walk.destination('default'), 'default')
        with patch.dict('os.environ', FC_TURN_CELL='-5 5'):
            self.assertEqual(turn_walk.destination('default'), 'cow WastelandNV -5 5')
        for bad in ('-32769 0', '0', '123 456\ntcl', '0 0 0'):
            with patch.dict('os.environ', FC_TURN_CELL=bad), self.assertRaises(ValueError):
                turn_walk.destination('default')

    def check(self, rows, intervals):
        with patch.object(turn_walk.stream_wire, 'say'):
            return turn_walk.checked(rows, intervals)

    def test_cross_north_both_ways_and_stop(self):
        rows, intervals = sample_walk()
        data = self.check(rows, intervals)
        self.assertEqual(data['left'], 270.)
        self.assertEqual(data['right'], 270.)
        self.assertEqual(data['floor_pct'], 100.)
        self.assertGreater(data['metres'], 35)

    def test_turn_intervals_follow_input_and_cover_every_frame(self):
        rows, intervals = sample_walk()
        i = next(i for i, row in enumerate(rows) if row[9] == 2)
        intervals[i] = 60.
        intervals[i+1] = 80.
        intervals[-1] = 55.
        report = turn_walk.sections(rows, intervals)
        self.assertEqual(report['turning']['over50'], 1)
        self.assertEqual(report['turning']['worst'], 80.)
        self.assertEqual(report['steady']['over50'], 2)
        self.assertEqual(sum(section['frames'] for section in report.values()), len(intervals))
        self.assertAlmostEqual(sum(section['elapsed_s'] for section in report.values()), sum(intervals) / 1000.)

    def test_refuse_flat_heading_blocked_movement_air_and_stuck_input(self):
        for column, fixed in ((1, 352.), (5, 1), (6, -1), (7, 1), (11, 0)):
            rows, intervals = sample_walk()
            for r in rows:
                r[column] = fixed
            with self.subTest(field=column), self.assertRaises(ValueError):
                self.check(rows, intervals)
        for factor in (0., -1.):
            rows, intervals = sample_walk()
            for r in rows:
                r[2] *= factor
                r[3] *= factor
            with self.assertRaisesRegex(ValueError, 'movement'):
                self.check(rows, intervals)

    def test_refuse_lost_or_mistimed_samples(self):
        rows, intervals = sample_walk()
        with self.assertRaisesRegex(ValueError, 'Lost'):
            self.check(rows[:-1], intervals)
        with self.assertRaisesRegex(ValueError, 'endpoint'):
            self.check(rows[:-1], intervals[:-1])
        rows[10][0] += .001
        with self.assertRaisesRegex(ValueError, 'clocks'):
            self.check(rows, intervals)
