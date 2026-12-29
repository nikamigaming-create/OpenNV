"""Synthetic cab audio only. No recordings, subprocesses or disk output."""
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

import check_linehaul as check
from check_linehaul import FRAME, RATE


class Cab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(773)
        cls.score = rng.normal(0, .04, (24 * RATE, 2)).astype(np.float32)
        cls.score[20 * RATE, 1] = .81  # A deliberate sharp attack should not look like a click.
        cls.score[22 * RATE:] = 0
        cls.score[6 * RATE:7 * RATE] = 0
        cls.mix = np.zeros((23 * RATE, 2), np.float32)
        cls.delay = 797
        cls.mix[cls.delay:] = cls.score[:len(cls.mix) - cls.delay] * [.85, .94]
        t = np.arange(21 * RATE) / RATE
        cls.mix[:len(t)] += (.08 * np.sin(135 * np.pi * t))[:, None]

    def test_known_delay_gain_rumble_silences_and_intentional_attack(self):
        result = check.inspect(self.score, self.mix)
        self.assertEqual(result['delaySamples'], self.delay)
        self.assertAlmostEqual(result['markerFrame'], 20.1 * 24 + self.delay / FRAME)
        self.assertEqual(result['quietTailFrame'], 22 * 24 + 1)
        self.assertLessEqual(result['maxErrorSamples'], 3)
        self.assertEqual(result['silentWindows'], 3)
        self.assertEqual(result['windows'], 80)
        for field in ('clockJumps', 'weakFrames', 'holes', 'clickFrames', 'clips', 'overs'):
            self.assertFalse(result[field], field)
        json.dumps(result, allow_nan=False)

    def test_late_capture_after_master_begins(self):
        shifted = self.mix[FRAME:23 * RATE]
        self.assertEqual(check.inspect(self.score, shifted)['delaySamples'], self.delay - FRAME)

    def test_clock_slip_and_obscured_score_are_separate(self):
        take = self.mix.copy()
        take[8 * RATE:10 * RATE] = self.mix[8 * RATE - FRAME:10 * RATE - FRAME]
        take[16 * RATE:17 * RATE] = self.mix[RATE:2 * RATE]
        report = check.inspect(self.score, take)
        self.assertTrue(any(192 < frame < 230 and abs(samples - FRAME) <= 3
                            for frame, samples in report['clockJumps']))
        self.assertTrue(any(384 <= frame <= 396 for frame in report['weakFrames']))

    def test_channel_dropout_click_and_clipping(self):
        take = self.mix.copy()
        take[5 * RATE:5 * RATE + 768, 1] = 0
        take[9 * RATE + 10, 0] += .45
        take[10 * RATE:10 * RATE + 15, 0] = -1
        take[11 * RATE:11 * RATE + 4, 1] = .99998
        take[12 * RATE, 0] = 1.01  # Isolated decoded over, not a sustained run.
        report = check.inspect(self.score, take)
        self.assertEqual(report['holes'], [[1, 120, 16]])
        self.assertIn(216, report['clickFrames'])
        self.assertEqual(report['clips'], [[0, 240, 15], [1, 264, 4]])
        self.assertEqual(report['overs'], 16)

    def test_reject_unrelated_silent_short_and_invalid_mix(self):
        invalid = self.mix.copy()
        invalid[0, 0] = np.nan
        for signal in (self.mix[::-1], np.zeros_like(self.mix), self.mix[:-1], invalid):
            with self.assertRaises(ValueError):
                check.inspect(self.score, signal)


class Input(unittest.TestCase):
    def test_reject_partial_master_before_reading_cue(self):
        with patch.object(check, 'local') as local, patch.object(check.wave, 'open') as wav:
            local.return_value.stat.return_value.st_size = 44 + 24 * RATE * 4
            with self.assertRaisesRegex(ValueError, 'Incomplete'):
                check.master('partial.wav')
            wav.assert_not_called()

    def test_local_only(self):
        with patch.object(check.subprocess, 'run') as run:
            for path in ('https://example.invalid/test.mp4', '//server/volume/test.mp4', 'mix.m3u8'):
                with self.assertRaises(ValueError):
                    check.decode(path)
            run.assert_not_called()

    def test_track_length_padding_and_no_video_or_reports(self):
        picture = dict(codec_type='video', avg_frame_rate='24/1', nb_frames='552')
        audio = dict(codec_type='audio', codec_name='aac', channels=2, sample_rate='48000')
        for track in (picture, audio):
            track.update(start_time='0', duration='23')

        def probe():
            return SimpleNamespace(stdout=json.dumps({'streams': [picture, audio]}))

        with patch.object(check, 'local', return_value='mix.mp4'), patch.object(check.subprocess, 'run') as run:
            run.side_effect = [probe(), SimpleNamespace(stdout=bytes((23 * RATE + 320) * 8))]
            self.assertEqual(check.decode('mix.mp4').shape, (23 * RATE, 2))
            self.assertIn('0:a:0', run.call_args.args[0])
            self.assertEqual(run.call_args.args[0][-1], '-')
            self.assertNotIn('FFREPORT', run.call_args.kwargs['env'])
            run.side_effect = [probe(), SimpleNamespace(stdout=bytes(100))]
            with self.assertRaisesRegex(ValueError, 'Incomplete'):
                check.decode('mix.mp4')
            audio['start_time'] = '.05'
            run.side_effect = [probe()]
            with self.assertRaisesRegex(ValueError, 'start'):
                check.decode('mix.mp4')


if __name__ == '__main__':
    unittest.main()
