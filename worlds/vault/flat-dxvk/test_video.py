"""Reject misleading comparisons before either timestamped take is rendered."""
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import measure
import video


class Video(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(route=dict(inputs='same', smooth=bool(i), renderer=str(i), control='dxvk',
                                     size=[1280, 720], metres=1543.05, low=0, kmh=411.48),
                          start=7., end=7.15, intervals=[20., 110., 20.],
                          pictures=[6.95, 7.021, 7.131, 7.151, 7.171]) for i in (0, 1)]

    def test_shared_time_holds_a_long_frame(self):
        self.assertEqual(video.matched(self.rows)['inputs'], 'same')
        self.assertEqual(video.stats([50., 80.] + 98 * [16.]), (50., 80., 1))
        self.assertEqual(video.stats(self.rows[0]['intervals']), (110., 110., 1))

    def test_control_must_change_only_renderer_and_mod(self):
        for key, bad in [('smooth', False), ('inputs', 'different'), ('renderer', '0'),
                         ('size', [1920, 1080]), ('low', 600), ('kmh', 155.), ('control', 'windows')]:
            with self.subTest(key=key), patch.dict(self.rows[1]['route'], {key: bad}), self.assertRaises(ValueError):
                video.matched(self.rows)

    def test_full_run_keeps_the_final_interval(self):
        take = object.__new__(video.Take)
        take.done, take.length = [.02, .13, .15000000000001], .15
        self.assertEqual(take.frames_until(.149), 2)
        self.assertEqual(take.frames_until(.15), 3)
        for row in self.rows:
            row['route'].pop('control')
        with self.assertRaises(ValueError):
            video.matched(self.rows)

    def test_missing_or_duplicated_backbuffer(self):
        for frames in [[], [6.95, 7.021, 7.151, 7.171], [6.95, 7.021, 7.022, 7.151, 7.171],
                       [6.95, 7.021, 7.021, 7.151, 7.171], [6.95, float('nan'), 7.131, 7.151, 7.171]]:
            with self.subTest(frames=frames), patch.dict(self.rows[0], pictures=frames), self.assertRaises(ValueError):
                video.matched(self.rows)
        for wrong in [dict(start=6.9), dict(intervals=[20., 100., 20.]), dict(intervals=[20., float('nan'), 20.])]:
            with self.subTest(wrong=wrong), patch.dict(self.rows[0], wrong), self.assertRaises(ValueError):
                video.matched(self.rows)

    def test_recording_is_a_bounded_explicit_profile(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(measure, 'LOCAL', Path(folder).resolve()):
            take = Path(folder) / 'opennv-comparison-test'
            take.mkdir()
            base = ['flat', '--mod', folder, '--rate', '60', '--flights', '1', '--totals']
            self.assertNotIn('FC_FILM', measure.trial(measure.arguments(base))[1])
            recording = [*base, '--record-to', str(take)]
            env = measure.trial(measure.arguments(recording))[1]
            self.assertEqual(Path(env['FC_FILM']), take.resolve())
            self.assertEqual(env['FC_ROUTE_CLOCK'], '1')
            for flags in [[], ['--rate', '90'], ['--flights', '2'], ['--stock-game'], ['--storage'], ['--profile', 'OpenNV']]:
                bad = recording + flags if flags else base + ['--record-to', folder]
                with self.subTest(flags=flags), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    measure.arguments(bad)

    def test_on_foot_checks_starting_pose_and_clock_without_forcing_the_same_positions(self):
        rows = []
        for i in (0, 1):
            motion = dict(world='exterior', cell='street', samples=[[1., 359. + i, i, 2, 3],
                                                                   [22., 10., i * 60, 30, 3]])
            rows.append(dict(route=dict(inputs='common', renderer=str(i), smooth=bool(i), size=[1280, 720],
                                        control='windows', course=video.turn_walk.signature(), movement=motion),
                             start=1., end=23.1, intervals=[1000., 21000., 100.],
                             pictures=[.95, 2.01, 23.01, 23.11]))
        self.assertEqual(video.matched(rows)['control'], 'windows')
        for field, change in (('cell', 'other'), ('world', 'other'), ('samples', []),
                              ('samples', [[1., 5., 20., 2., 3.], [22., 10., 30., 30., 3.]]),
                              ('samples', [[1.1, 359., 1., 2., 3.], [22., 10., 30., 30., 3.]])):
            with patch.dict(motion, {field: change}), self.assertRaises(ValueError):
                video.matched(rows)

    def test_compare_poses_on_the_output_clock_without_wrapping_through_south(self):
        before = [[.01, 359, 0, 0, 0], [.5, 1, 30, 40, 0], [.65, 1, 30, 40, 0]]
        after = [[.01, 1, 0, 0, 0], [.6, 1, 30, 40, 0]]
        result = video.separation([before, after], 1.)
        self.assertEqual(result['degrees']['maximum'], 2.)
        self.assertEqual(result['metres']['maximum'], round(50 * video.turn_walk.stream_wire.METRES, 4))
        self.assertEqual(result['metres']['last'], 0.)
        self.assertEqual(result['metres']['median'], 0.)

    def test_private_controls_are_separate_from_flight(self):
        with tempfile.TemporaryDirectory() as folder:
            common = ['--mod', folder, '--turns', '--flights', '1', '--totals', '--rate', '60', '--system-pair']
            for case in (['flat'], ['windows', '--stock-game']):
                env = measure.trial(measure.arguments(common + case))[1]
                self.assertEqual(env['FC_TURN_TEST'], '1')
                self.assertEqual(env['FC_PRIVATE_KEYS'], 'activate')
                self.assertNotIn('FC_FILM', env)
                targeted = measure.trial(measure.arguments(common + case + ['--turn-cell', '-5', '5']))[1]
                self.assertEqual(targeted['FC_TURN_CELL'], '-5 5')
            for case in (['flat', '--ground'], ['stereo'], ['flat', '--flights', '2'],
                         ['flat', '--turn-cell', '-32769', '0']):
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    measure.arguments(common + case)

    def test_camera_off_matches_input_and_pose_and_accounts_for_every_frame(self):
        import compare
        import json
        section = dict(frames=600, elapsed_s=11.01, p99=24, worst=57, over25=5, over50=1, over100=0)
        row = dict(path='turns', frames=1200, elapsed_s=22.02, p50=16.66, p95=18, p99=24, worst=57,
                   over25=10, over50=2, over100=0, excess50_ms=14, metres=40., achieved_kmh=6.54,
                   cells_seen=1, transitions=0, returned=False, clock='wall', keyboard=600, mouse=350,
                   left=270, right=270, floor_pct=100,
                   course=video.turn_walk.signature(), origin=['exterior', 'street', 359., 0, 1, 2],
                   sections=dict(steady=section, turning=section))
        trace = dict(counts={}, read_ops=1, read_bytes=12345, cpu_ms=964,
                     host=dict(read_bytes=1024, free_min_mib=2200, group_busy_pct=65.9))

        def run(ours, **changes):
            mods = ('Fly shared plugin\nFly settings settings\n' if ours else '')
            data = (mods + 'Fly profile same\nFly inputs common\nFly graphics sha256 ' + str(ours)
                    + '\nFly graphics test direct []\nFly result ' + json.dumps(dict(row, **changes))
                    + '\nFly trace ' + json.dumps(trace) + '\nFly complete')
            return compare.parse('OpenNV' if ours else 'DXVK', data, 1, turns=True)

        control = run(False)
        other = run(True, origin=['exterior', 'street', 0., 0, 4, 2], metres=39., achieved_kmh=6.38)
        with patch('builtins.print'):
            compare.side_by_side([control, other])
        for field, value in (('course', 'x' * 64), ('right', 23), ('mouse', 0), ('frames', 1201),
                             ('elapsed_s', 20), ('over50', 1), ('worst', 65), ('clock', 'game'),
                             ('returned', True), ('cells_seen', 2)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                run(True, **{field: value})
        with self.assertRaises(ValueError):
            compare.side_by_side([control, run(True, origin=['exterior', 'elsewhere', 359., 0, 1, 2])])


if __name__ == '__main__':
    unittest.main()
