"""Verify the complete game-ready effect library without an audio device."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import wave

import numpy as np

from mechanical import render


class Effects(unittest.TestCase):
    def test_contract(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            render(root)
            expected = {'DeskSwitch', 'DeskShutter', 'DeskPrint', 'DeskTake',
                        'RoadHorn', 'RoadImpact', 'RoadEngine'}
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


if __name__ == '__main__':
    unittest.main()
