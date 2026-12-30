"""Only real exposures at the nearest timestamp can make the recorded trip."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'vault/game-wire'))
try:
    import pov_capture as pov
finally:
    sys.path.pop(0)


def trip(stamps):
    frames = []
    previous = stamps[0]
    for now in stamps:
        frames.extend(pov.nearest_frames(stamps[0], previous, now, len(frames), 3000, 1))
        previous = now
    return frames


class Recording(unittest.TestCase):
    def test_nearest_exposure_on_each_side(self):
        self.assertEqual(trip([20, 78, 116, 171, 216, 257, 322]), [20, 116, 216, 322])
        self.assertEqual(trip([10, 75, 131, 170, 257]), [10, 131, 170])

    def test_hitch_retains_real_time_without_inventing_a_frame(self):
        self.assertEqual(trip([200, 257, 610]), [200, 257, 257, 610, 610])
        stamps = list(range(2177, 5178, 50))
        self.assertEqual(trip(stamps), stamps[::2])

    def test_invalid_timestamps_and_unbounded_capture_are_rejected(self):
        with self.assertRaises(ValueError):
            trip([1, 100, 21])
        with self.assertRaises(TimeoutError):
            trip([5, 3006])
