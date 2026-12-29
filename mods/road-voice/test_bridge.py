"""Exercise the private speech trial with generated sample data and no live session."""

import io
from pathlib import Path
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave

import numpy as np

from trials import license_wire as trial
from plugin_records import fields, records
from spoken_take import RATE, observe_lines, submission_start


class SpeechProbeTests(unittest.TestCase):
    def test_only_probe_sounds_are_staged(self):
        root = trial.TREE / "tmp" / "road-voice"
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as temp:
            folder = Path(temp)
            originals = folder / "pilot"
            originals.mkdir()
            for number, name in enumerate(trial.CUES):
                samples = np.random.default_rng(number).integers(-3000, 3000, 44100, dtype="<i2")
                with wave.open(str(originals / (name + ".wav")), "wb") as out:
                    out.setparams((1, 2, 44100, 0, "NONE", "not compressed"))
                    out.writeframes(samples.tobytes())
            probe = trial.stage(folder, originals)
            with self.assertRaises(FileExistsError):
                trial.stage(folder, originals)
            data = (probe / trial.PLUGIN).read_bytes()
            parsed = list(records(data))
            self.assertEqual([row[0] for row in parsed], [b"TES4"] + [b"SOUN"] * 3)
            _, _, _, at, size, _ = parsed[0]
            header = dict(fields(data[at:at + size]))
            self.assertEqual(header[b"MAST"], b"FalloutNV.esm\0")
            self.assertEqual(struct.unpack("<fII", header[b"HEDR"])[1:], (4, 0x803))
            for number, row in enumerate(parsed[1:]):
                _, form, flags, at, size, groups = row
                self.assertEqual((form, flags, groups), (0x01000800 + number, 0, ((0, b"SOUN"),)))
                record = dict(fields(data[at:at + size]))
                self.assertEqual(len(record[b"SNDD"]), 36)
                self.assertEqual(int.from_bytes(record[b"SNDD"][4:8], "little"), 0x44)
                name = trial.CUES[number]
                path = record[b"FNAM"].rstrip(b"\0").decode().replace("\\", "/")
                self.assertEqual(path, f"fx/FCWrenProbe/{name}.wav")
                with wave.open(str(probe / "sound" / path), "rb") as emitted:
                    self.assertEqual(emitted.getparams()[:4], (1, 2, RATE, RATE))
        self.assertFalse(folder.exists())

    def test_reject_wrong_worker_or_sibling_pid(self):
        wire = SimpleNamespace(__file__=str(trial.VOICE / "wire.py"), WIRE=trial.VOICE / "wire",
                               alive=lambda: True, state=lambda: {"process": "42"})
        with self.assertRaises(ValueError):
            trial.verify_location(trial.VOICE, wire)
        with self.assertRaises(ValueError):
            trial.owned_pid(wire, SimpleNamespace(games=lambda: {41}))
        with self.assertRaises(ValueError):
            trial.play(wire, trial.FIRST + len(trial.CUES))

    def test_clock_drift(self):
        self.assertEqual(submission_start(4.5, 1700000000, 1700000000), 1700000004.5)
        with self.assertRaises(ValueError):
            submission_start(4.5, 1700000000, 1700000001)

    def test_gate_and_timeline(self):
        phases = []
        expected = {name: np.array([i + 7] * RATE, "<i2") for i, name in enumerate(trial.CUES)}

        class Gate:
            def __enter__(self):
                phases.append("armed")
                return self

            def read(self):
                phases.append("read")
                return []

            def __exit__(self, *args):
                phases.append("disarmed")

        def buffers(events, duration, start):
            self.assertEqual((duration, start), (7, 1700000010))
            for i, samples in enumerate(expected.values()):
                offset = (1 + 2 * i) * RATE
                timeline = np.zeros(7 * RATE, "<i2")
                timeline[offset:offset + RATE] = samples
                event = SimpleNamespace(rate=RATE, channels=1, bits=16, hz=RATE,
                                        id=i, clock=int((start + offset / RATE) * 1e7))
                yield dict(play=event, samples=timeline, written=RATE, offset=offset)

        fake = SimpleNamespace(Voices=lambda pid, handle: Gate(),
                               playbacks=lambda *args: list(buffers(*args)), info=lambda events: {})
        with patch("spoken_take.time.perf_counter", side_effect=[10, 10, 10, 17, 17, 17]), \
                patch("spoken_take.time.time_ns", side_effect=[1700000010 * 10**9, 1700000017 * 10**9]), \
                patch("sys.stdout", new_callable=io.StringIO):
            report = observe_lines(fake, 42, "hwnd=5", expected, lambda: phases.append("request"))
        self.assertEqual(phases, ["armed", "request", "read", "disarmed"])
        self.assertEqual([row["offset"] for row in report.values()], [RATE, 3 * RATE, 5 * RATE])

        def interrupted():
            raise RuntimeError("Interrupted")

        phases.clear()
        with self.assertRaises(RuntimeError):
            observe_lines(fake, 42, "hwnd=5", expected, interrupted)
        self.assertEqual(phases, ["armed", "disarmed"])


if __name__ == "__main__":
    unittest.main()
