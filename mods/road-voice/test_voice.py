"""Exercise the pilot's selection gates without a model, GPU or a game."""

import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

from voice import RATE, inspect_pcm, prepare, refuse_network, write_checked


def tone(seconds, rate=24000):
    return 0.2 * np.sin(2 * np.pi * 260 * np.arange(int(seconds * rate)) / rate)


class PilotAudioTests(unittest.TestCase):
    def test_wav_round_trip(self):
        # Silence at the boundaries is trimmed. A natural internal pause stays.
        samples = np.concatenate((np.zeros(18000), tone(1), np.zeros(7200), tone(1), np.zeros(16000)))
        prepared = prepare(samples, 24000)
        self.assertEqual(prepared.dtype, np.dtype("<i2"))
        self.assertTrue(2.45 < len(prepared) / RATE < 2.62)
        self.assertLess(abs(prepared).max(), 30000)
        self.assertFalse(prepared[int(1.15 * RATE):int(1.25 * RATE)].any())
        root = Path(__file__).resolve().parents[2] / "tmp" / "road-voice"
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as temp:
            output = Path(temp) / "fixture.wav"
            write_checked(output, prepared)
            with wave.open(str(output), "rb") as wav:
                self.assertEqual(wav.getparams()[:3], (1, 2, 44100))
                self.assertEqual(wav.getnframes(), len(prepared))
            with self.assertRaises(FileExistsError):
                write_checked(output, prepared)

    def test_invalid_input(self):
        for samples in (np.zeros(48000), np.ones(48000), np.array([np.nan]),
                        np.zeros((48000, 2)), np.array([])):
            with self.subTest(shape=samples.shape):
                with self.assertRaises(ValueError):
                    prepare(samples, 24000)

    def test_short_long_and_interrupted_takes(self):
        interrupted = np.concatenate((tone(1), np.zeros(27000), tone(1)))
        for samples in (tone(0.2), tone(7.5), interrupted):
            with self.assertRaises(ValueError):
                inspect_pcm(prepare(samples, 24000))

    def test_no_network(self):
        for event in ("socket.connect", "socket.getaddrinfo", "socket.sendto"):
            with self.assertRaises(RuntimeError):
                refuse_network(event, ())


if __name__ == "__main__":
    unittest.main()
