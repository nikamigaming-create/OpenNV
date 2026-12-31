"""All fixtures are small synthetic patterns in memory. No media files or devices."""
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import cv2
import numpy as np

import performance as p


HEAD = (31, 16, 132, 128)
MOUTH = (74, 83, 46, 24)
CUE = (.5, 1.75)


def pattern(onset=None, *, shift=0, stop=42, cut=None, occlude=None, frames=48):
    rng = np.random.default_rng(913)
    background = cv2.GaussianBlur(rng.integers(40, 219, (158, 192), dtype=np.uint8), (3, 3), .8)
    for index in range(frames):
        frame = background.copy()
        # Pattern on a textured card. No anatomy model or speaker reference.
        frame[83:107, 74:120] = 150
        size = 1
        if onset is not None and onset <= index < stop:
            size += (2, 4, 6, 4, 2, 0)[(index - onset) % 6]
        cv2.ellipse(frame, (97, 95), (17, size), 0, 0, 360, 57, -1, cv2.LINE_AA)
        if cut is not None and index >= cut:
            frame = cv2.flip(frame, 1)
        if occlude is not None and index >= occlude:
            frame[83:107, 74:120] = 10
        if shift:
            dx = shift * np.sin(index * .45)
            dy = shift * np.cos(index * .31) - shift
            frame = cv2.warpAffine(frame, np.float32([[1, 0, dx], [0, 1, dy]]), frame.shape[::-1])
            frame = cv2.add(frame, float(8 * np.sin(index * .7)))
        yield cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)


def sample(**options):
    return p.check(pattern(**options), 0, 48, HEAD, MOUTH, [CUE])


class Performance(unittest.TestCase):
    def test_still_and_moving_camera_fail_without_local_changes(self):
        for shift in (0, 4):
            result = sample(shift=shift)
            self.assertEqual(result['status'], 'not proven')
            self.assertIsNone(result['cues'][0]['onset_s'])

    def test_sustained_changes_survive_translation_and_exposure(self):
        for shift in (0, 4):
            for delay in (-2, 0, 3):
                with self.subTest(shift=shift, delay=delay):
                    result = sample(shift=shift, onset=12 + delay)
                    self.assertEqual(result['status'], 'localized motion', result)
                    cue = result['cues'][0]
                    self.assertAlmostEqual(cue['lag_ms'], delay * 1000 / 24, delta=1)
                    self.assertGreater(cue['mouth_rms_p90'], 2 * cue['control_rms_p90'])

    def test_late_gesture_early_noise_and_single_burst_are_not_evidence(self):
        late = sample(onset=20)
        self.assertEqual(late['status'], 'not proven')
        self.assertAlmostEqual(late['cues'][0]['lag_ms'], 333.3)
        for options in ({'onset': 1}, {'onset': 12, 'stop': 16}, {'onset': 12, 'stop': 13}):
            self.assertEqual(sample(**options)['status'], 'not proven')

    def test_cut_and_covered_mouth_invalidate_even_a_preceding_good_signal(self):
        for event in ({'cut': 32}, {'occlude': 32}):
            with self.assertRaisesRegex(ValueError, 'Cut|obscured|occlusion'):
                sample(onset=12, **event)
        # A matching foreground cannot rescue a cut in the rest of the shot.
        swap = (np.pad(frame, ((0, 140), (0, 180), (0, 0)), constant_values=255 * (i >= 30))
                for i, frame in enumerate(pattern(12)))
        with self.assertRaisesRegex(ValueError, 'Cut'):
            p.check(swap, 0, 48, HEAD, MOUTH, [CUE])

    def test_motion_must_exceed_the_controls_and_the_quiet_floor(self):
        times = np.arange(1, 48) / p.FPS
        for magnitude, control in ((1.8, 0), (6, 5.5)):
            scores = np.zeros((len(times), 2))
            scores[times >= .5] = (magnitude, control)
            result = p.assess(times, scores, *CUE)
            self.assertIsNone(result['onset_s'])
            self.assertIsNotNone(result['reason'])

    def test_featureless_context_and_bad_boxes(self):
        with self.assertRaisesRegex(ValueError, 'context'):
            p.check((np.zeros((160, 200), np.uint8) for _ in range(48)), 0, 48, HEAD, MOUTH, [CUE])
        for head, mouth in ((HEAD, (29, 14, 30, 15)), (HEAD, (74, 83, 3, 5)),
                            ((31, 16, 328, 128), MOUTH)):
            with self.assertRaises(ValueError):
                p.check(pattern(), 0, 48, head, mouth, [CUE])

    def test_local_lighting_and_textured_obstruction(self):
        lighting = list(pattern())
        for index in range(12, 42, 2):
            lighting[index][83:107, 74:120] += 9
        result = p.check(lighting, 0, 48, HEAD, MOUTH, [CUE])
        self.assertEqual(result['status'], 'not proven')
        obstructed = list(pattern(12))
        obstructed[36][83:107, 74:89] = obstructed[36][5:29, 4:19]
        with self.assertRaisesRegex(ValueError, 'occlusion'):
            p.check(obstructed, 0, 48, HEAD, MOUTH, [CUE])

    def test_absolute_clip_times_and_multiple_cues(self):
        cues = [(3.5, 4.75), (5.5, 6.75)]
        first, stop = p.interval(3, 7, cues)
        images = list(pattern(12)) + list(pattern(14))
        result = p.check(images, first, stop, HEAD, MOUTH, cues)
        self.assertEqual(result['status'], 'localized motion')
        self.assertEqual([c['onset_s'] for c in result['cues']], [3.5, 5.5833])
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            p.check(images[:-1], first, stop, HEAD, MOUTH, cues)

    def test_unbounded_missing_or_overlapping_cues(self):
        for args in ((0, 31, [CUE]), (-1, 2, [CUE]), (0, float('inf'), [CUE]),
                     (0, 2, []), (0, 2, [(0, 1)]), (0, 2, [(1, 4)]), (0, 2, [CUE, (.7, 1.5)])):
            with self.assertRaises(ValueError):
                p.interval(*args)


class Capture:
    def __init__(self, rate=24, jump=0):
        self.images = iter(pattern(12))
        self.rate = rate
        self.jump = jump
        self.index = 0
        self.closed = False

    def isOpened(self):
        return True

    def set(self, prop, index):
        if prop != cv2.CAP_PROP_POS_FRAMES:
            raise AssertionError(prop)
        self.index = index
        return True

    def get(self, prop):
        return {cv2.CAP_PROP_FPS: self.rate, cv2.CAP_PROP_FRAME_COUNT: 100,
                cv2.CAP_PROP_POS_MSEC: (self.index - 1 + self.jump) * 1000 / self.rate}[prop]

    def read(self):
        self.index += 1
        return True, next(self.images)

    def release(self):
        self.closed = True


class Input(unittest.TestCase):
    def test_cli_window_and_capture_release_on_clock_failure(self):
        argv = ['performance.py', 'synthetic.mp4', '--start', '1', '--end', '3',
                '--cue', '1.5', '2.75', '--head', *map(str, HEAD), '--mouth', *map(str, MOUTH)]
        for fake, expected in ((Capture(), 0), (Capture(30), 2), (Capture(jump=1), 2)):
            stream = io.StringIO()
            header = io.BytesIO(b'\0\0\0\x18ftypisom')
            with patch.object(Path, 'is_file', return_value=True), patch.object(Path, 'open', return_value=header), \
                    patch('sys.argv', argv), \
                    patch.object(cv2, 'VideoCapture', return_value=fake), patch('sys.stdout', stream):
                self.assertEqual(p.main(), expected, stream.getvalue())
            self.assertTrue(fake.closed)
            report = json.loads(stream.getvalue())
            if not expected:
                self.assertEqual(report['cues'][0]['onset_s'], 1.5)
                self.assertEqual(fake.index, 72)

    def test_nonlocal_input_rejected_before_decoder(self):
        with patch.object(cv2, 'VideoCapture') as open_movie:
            for path in ('https://invalid/path.mp4', '//invalid/path.mp4', 'movie.m3u8'):
                with self.assertRaises(ValueError):
                    list(p.frames(Path(path), 0, 48))
            with patch.object(Path, 'is_file', return_value=True), \
                    patch.object(Path, 'open', return_value=io.BytesIO(b'#EXTM3U')), \
                    self.assertRaisesRegex(ValueError, 'file type'):
                list(p.frames(Path('synthetic.mp4'), 0, 48))
            open_movie.assert_not_called()


if __name__ == '__main__':
    unittest.main()
