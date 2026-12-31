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


if __name__ == '__main__':
    unittest.main()
