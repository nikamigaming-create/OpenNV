"""Verify the complete game-ready effect library without an audio device."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import wave

import numpy as np

from mechanical import RATE, render, tow


class Effects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory(dir=Path(__file__).parent)
        cls.addClassCleanup(scratch.cleanup)
        cls.folder = Path(scratch.name)
        render(cls.folder)

    def test_contract(self):
        root = self.folder
        expected = {'DeskSwitch', 'DeskShutter', 'DeskPrint', 'DeskTake',
                    'RoadHorn', 'RoadImpact', 'RoadEngine', 'RoadTow', 'HillBed', 'HillDoor'}
        self.assertEqual({item.stem for item in root.iterdir()}, expected)
        for name in sorted(expected):
            with self.subTest(name=name), wave.open(str(root / (name + '.wav'))) as audio:
                channels = 2 if name == 'RoadEngine' else 1
                self.assertEqual(audio.getparams()[:3], (channels, 2, 44100))
                self.assertEqual(audio.getcomptype(), 'NONE')
                pcm = np.frombuffer(audio.readframes(audio.getnframes()), '<i2')
                self.assertEqual(pcm.size, channels * audio.getnframes())
                pcm = pcm.astype(float).reshape(-1, channels) / 32768
                self.assertLess(np.max(abs(pcm)), .98)
                self.assertGreater(np.sqrt(np.mean(pcm ** 2)), .025)
                if channels == 2:
                    self.assertEqual(pcm.shape[0], 4 * 44100)
                    self.assertLess(np.abs(pcm[-1] - pcm[0]).max(), .1)
                    self.assertLess(np.corrcoef(pcm.T)[0, 1], .998)
                else:
                    self.assertFalse(pcm[[0, -1]].any())

    def test_last_hill_keeps_the_seconds_of_the_scene(self):
        import hill_sound as hill
        with wave.open(str(self.folder / 'HillBed.wav'), 'rb') as source:
            bed = np.frombuffer(source.readframes(source.getnframes()), '<i2').astype(float) / 32768

        def level(start, end):
            return np.sqrt(np.mean(bed[round(start * RATE):round(end * RATE)] ** 2))

        def bright(start, end):
            part = bed[round(start * RATE):round(end * RATE)]
            power = abs(np.fft.rfft(part))
            return (power * np.fft.rfftfreq(part.size, 1 / RATE)).sum() / power.sum()

        self.assertEqual(len(bed), round(21.7 * RATE))
        self.assertFalse(bed[round(17.71 * RATE):round(18.69 * RATE)].any())
        # One shot out of a quiet night, and then the night is gone.
        self.assertGreater(level(hill.SHOT, hill.SHOT + .1), 6 * level(11.9, 12.6))
        self.assertLess(level(13.25, 13.55), .005)
        # Every throw takes some of the treble away, and the shovel brings it back.
        below = [bright(at, at + .3) for at in hill.THROWS]
        self.assertGreater(below[0], 1.2 * below[1])
        self.assertGreater(below[1], 1.2 * below[2])
        self.assertGreater(bright(hill.DIGS[1], hill.DIGS[1] + .3), 3 * below[0])
        self.assertGreater(level(21.2, 21.5), 2 * level(20.72, 20.9))

    def test_tow_timing_and_levels(self):
        def level(signal):
            return np.sqrt(np.mean(signal ** 2))

        def read(name):
            with wave.open(str(self.folder / (name + '.wav')), 'rb') as source:
                return np.frombuffer(source.readframes(source.getnframes()), '<i2').astype(float) / 32768

        def window(start, end):
            return hook[round(start * RATE):round(end * RATE)]

        def dominant(segment):
            power = abs(np.fft.rfft(segment * np.hanning(len(segment))))
            return power.argmax() * RATE / len(segment)

        hook = read('RoadTow')
        impact = read('RoadImpact')
        np.testing.assert_array_equal(tow(), tow())
        self.assertEqual(len(hook), round(1.32 * RATE))
        self.assertLess(level(hook), level(impact))
        self.assertLess(abs(hook).max(), .55)
        self.assertGreater(dominant(window(.021, .16)), 1100)
        self.assertGreater(level(window(.4, .65)), .05)
        self.assertGreater(dominant(window(.4, .65)), dominant(window(.84, 1)) + 15)
        # The motor lets go before the latch seats, and the last ring dies
        # away before the earliest possible radio response at 1.4 seconds.
        self.assertLess(level(window(1.06, 1.08)), .005)
        self.assertGreater(level(window(1.08, 1.12)), .06)
        self.assertLess(level(window(1.25, 1.32)), .005)


if __name__ == '__main__':
    unittest.main()
