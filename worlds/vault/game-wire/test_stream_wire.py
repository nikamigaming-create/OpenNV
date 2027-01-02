"""The timing probe must never turn an incomplete trial into a smooth one."""
import unittest

import stream_wire as stream


class Traversal(unittest.TestCase):
    def test_elapsed_clock_checks_last_move_and_terminal_frame(self):
        script = stream.wall_script()
        self.assertIn('begin function {iMicros}', script)
        self.assertIn('SetFunctionValue 2', script)
        self.assertNotIn('let fNow := GetSecondsPassed', script)
        stream.check_clock(.06, 3, [10, 20, 30, 121])
        for elapsed, steps in [(.181, 3), (.06, 4), (float('nan'), 3)]:
            with self.assertRaises(RuntimeError):
                stream.check_clock(elapsed, steps, [10, 20, 30, 121])

    def test_the_clock_only_goes_forward_and_never_far(self):
        for now, hour in ((8.2, 13), (13.4, 13), (23.5, 13), (0, 13), (12.9, 13)):
            steps = stream.clock_steps(now, hour)
            self.assertTrue(steps and all(0 < s <= 2 for s in steps))
            self.assertAlmostEqual((now + sum(steps)) % 24, hour)
        self.assertEqual(stream.clock_steps(13.05, 13), [])
        self.assertEqual(stream.clock_steps(float('nan'), 13), [])

    def test_interval_count_and_clock(self):
        self.assertEqual(stream.intervals('intervals 3 1 9.5 3'), [1, 9.5, 3])
        for invalid in ('', 'timing overflow', 'intervals 0', 'intervals 5 17', 'intervals 1 0',
                        'intervals 1 nan', 'intervals 1 -3', 'intervals 1 inf', 'intervals 1 3 4'):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                stream.intervals(invalid)

    def test_long_stall_stays_in_tail(self):
        result = stream.summary([120, 50] + 98 * [10])
        self.assertEqual(result, dict(frames=100, elapsed_s=1.15, p50=10, p95=10, p99=50, worst=120,
                                      over25=2, over50=1, over100=1, excess50_ms=70))
        self.assertEqual(stream.summary([50, 51, 81, 30])['excess50_ms'], 32)
        self.assertEqual(stream.summary([50, 33])['excess50_ms'], 0)

    def test_stereo_requires_live_uncaptured_delivery(self):
        stereo = dict(sessionRunning=True, projectionViews=2, errors=0, eventsDropped=0, captureSeq=0,
                      layeredFrames=17, refreshHz=90)
        self.assertEqual(stream.checked_stereo(stereo)[1:], (17, 90))
        for key, bad in [('sessionRunning', False), ('projectionViews', 1), ('errors', 1), ('eventsDropped', 1),
                         ('captureSeq', 1), ('layeredFrames', -5), ('refreshHz', 0), ('refreshHz', float('nan'))]:
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                stream.checked_stereo({**stereo, key: bad})

    def test_no_motion_or_bad_clock_never_counts(self):
        stream.check_motion(1, 16000, 108000, 7, 415, 414, 108000)
        stream.check_motion(2, 16000, 112000, 7, 415, 414, 108000)
        for travel, elapsed, ticks in [(0, 7, 415), (108000, float('nan'), 415), (float('inf'), 7, 415),
                                       (108000, 0, 415), (108000, 7, 390), (500, 7, 415)]:
            with self.subTest(travel=travel, elapsed=elapsed, ticks=ticks), self.assertRaises(RuntimeError):
                stream.check_motion(1, 16000, travel, elapsed, ticks, 414, 108000)

    def test_matched_speeds_and_stress_last(self):
        visits = stream.visits('all')
        self.assertEqual(len(visits), len(stream.SPEEDS) * 2)
        self.assertEqual(set(visits), {(how, speed, start) for how, start in ((1, stream.START), (2, stream.LOOP))
                                      for speed in stream.SPEEDS})
        controls = stream.visits('control')
        self.assertEqual(controls, [v for v in visits if v[0] == 2])
        self.assertEqual(stream.visits('stress'), [(1, max(stream.SPEEDS), stream.START)])
        self.assertEqual(stream.visits('stress'), visits[-1:])
        with self.assertRaises(ValueError):
            stream.visits('mistake')


if __name__ == '__main__':
    unittest.main()
