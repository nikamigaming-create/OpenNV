"""Synthetic voice archive and process mix. No game files or temporary files."""
import io
import os
from pathlib import Path
import struct
import subprocess
import unittest
from unittest.mock import patch

import numpy as np

import check_take
import verify_dialogue as verify


FOLDER = b"Sound\\Voice\\FalloutNV.esm\\StudioA"
RESPONSE = b"synthetic_cue_001234ab_1.ogg"
INFO = 0x1234AB


def archive(rows):
    """Assemble a v104 directory and payloads in memory, including name padding."""
    folders = bytearray()
    table = bytearray()
    names = bytearray()
    media = bytearray()
    count = sum(len(entries) for _, entries in rows)
    strings = sum(len(path) + 1 for path, _ in rows)
    offset = 36 + len(rows) * 16
    for _, entries in rows:
        for name, _ in entries:
            names.extend(name + b"\0")
    names.extend(bytes(5))
    data_at = offset + strings + len(rows) + count * 16 + len(names)
    for path, entries in rows:
        table.extend(struct.pack("<QII", 0, len(entries), offset + len(folders) + len(names)))
        folders.extend(bytes([len(path) + 1]) + path + b"\0")
        for _, content in entries:
            folders.extend(struct.pack("<QII", 0, len(content), data_at + len(media)))
            media.extend(content)
    header = struct.pack("<4s8I", b"BSA\0", 104, 36, 3, len(rows), count, strings, len(names), 24)
    return bytearray(header) + table + folders + names + media


class Dialogue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # A short changing noise signal avoids periodic correlation peaks.
        signal = np.random.default_rng(64).normal(0, .1, 24000)
        command = ["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "pipe",
                   "-f", "f32le", "-ar", "24000", "-ac", "1", "-i", "pipe:0",
                   "-c:a", "libvorbis", "-f", "ogg", "pipe:1"]
        env = os.environ.copy()
        env.pop("FFREPORT", None)
        cls.ogg = subprocess.run(command, input=signal.astype("<f4").tobytes(), check=True,
                                 capture_output=True, timeout=15, env=env,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout

    def read(self, data, number=1):
        with patch.object(verify, "_open", return_value=io.BytesIO(data)):
            return verify.reference(Path("synthetic.bsa"), "studioA", INFO, number, "FalloutNV.esm")

    def test_exact_speaker_and_number_only(self):
        fake = b"never read this payload"
        raw = archive([(FOLDER + b"2", [(RESPONSE, fake)]),
                       (FOLDER, [(RESPONSE, fake), (b"test_001234AB_2.OGG", self.ogg),
                                 (b"test_001234ab_2.lip", fake)])])

        class CheckedStream(io.BytesIO):
            def read(self, count=-1):
                part = super().read(count)
                if fake in part:
                    raise AssertionError("Read another payload")
                return part

        with patch.object(verify, "_open", return_value=CheckedStream(raw)):
            audio = verify.reference(Path("synthetic.bsa"), "studioa", INFO, 2)
        self.assertEqual((audio.ndim, audio.dtype), (1, np.float64))
        self.assertAlmostEqual(len(audio) / 44100, 1, delta=.02)
        self.assertTrue(np.isfinite(audio).all())
        self.assertGreater(np.max(np.abs(audio)), .05)
        self.assertLess(np.max(np.abs(audio)), 1)

    def test_existing_matcher(self):
        cue = self.read(archive([(FOLDER, [(RESPONSE, self.ogg)])]))
        stream = np.interp(np.arange(0, len(cue), 44100 / 48000), np.arange(len(cue)), cue)
        game = np.pad(stream, (12000, 12000))
        stereo = np.stack((game, game * .7), axis=1)
        hit = check_take.find_cues(stereo, {"trial": cue})["trial"]
        self.assertAlmostEqual(hit["atSeconds"], .25, delta=.001)
        self.assertGreater(hit["similarity"], .90)
        with self.assertRaisesRegex(ValueError, "Missing or obscured"):
            check_take.find_cues(stereo[::-1], {"trial": cue})

    def test_request_never_selects_arbitrary_path(self):
        with patch.object(verify, "_open") as opened:
            for speaker, info, number, master in (
                ("../bad", INFO, 1, "falloutnv.esm"),
                ("a\\b", INFO, 1, "falloutnv.esm"),
                ("studioa", INFO, 1, "other.esp"),
                ("studioa", INFO, 1, "../falloutnv.esm"),
                ("studioa", -1, 1, "falloutnv.esm"),
                ("studioa", 1 << 32, 1, "falloutnv.esm"),
                ("studioa", INFO, 0, "falloutnv.esm"),
            ):
                with self.assertRaises(ValueError):
                    verify.reference(Path("fake.bsa"), speaker, info, number, master)
            opened.assert_not_called()

    def test_missing_ambiguous_or_unsafe_entries(self):
        entry = (RESPONSE, self.ogg)
        with patch.object(verify, "_decode") as decoder:
            for rows in ([(FOLDER, [(b"other.ogg", self.ogg)])],
                         [(FOLDER, [entry, (b"duplicate_001234ab_1.ogg", self.ogg)])],
                         [(FOLDER, [entry]), (FOLDER.lower(), [entry])],
                         [(FOLDER + b"\\..", [entry])],
                         [(FOLDER, [(b"../" + RESPONSE, self.ogg)])]):
                with self.assertRaises(ValueError):
                    self.read(archive(rows))
            decoder.assert_not_called()

    def test_bad_tables_and_extents(self):
        raw = archive([(FOLDER, [(RESPONSE, self.ogg), (b"next.ogg", self.ogg)])])
        first = 36 + 16 + len(FOLDER) + 2
        with patch.object(verify, "_decode") as decoder:
            for at, value in ((0, 0), (4, 103), (12, 7), (16, 0xFFFFFFFF), (20, 3),
                              (24, 1), (28, 0xFFFFFFFF), (44, 1), (48, 0),
                              (first + 8, 0), (first + 8, 0x40000000 | len(self.ogg)),
                              (first + 12, 0), (first + 12, len(raw) - 1),
                              (first + 28, len(raw) - 2 * len(self.ogg))):
                data = raw.copy()
                struct.pack_into("<I", data, at, value)
                with self.subTest(at=at, value=value), self.assertRaises(ValueError):
                    self.read(data)
            for data in (raw[:10], raw[:-1]):
                with self.assertRaises(ValueError):
                    self.read(data)
            decoder.assert_not_called()

    def test_no_partial_or_chained_audio(self):
        for content in (b"not a voice", self.ogg[:-5], self.ogg + self.ogg):
            with self.assertRaises(ValueError):
                self.read(archive([(FOLDER, [(RESPONSE, content)])]))

    def test_decoder_uses_pipes_and_rejects_invalid_output(self):
        raw = archive([(FOLDER, [(RESPONSE, self.ogg)])])
        for samples in (np.zeros(44100), np.full(44100, np.nan), np.arange(200.)):
            output = subprocess.CompletedProcess([], 0, samples.astype("<f8").tobytes(), b"")
            with patch.dict(os.environ, {"FFREPORT": "never-write"}):
                with patch.object(verify.subprocess, "run", return_value=output) as decode:
                    with self.assertRaises(ValueError):
                        self.read(raw)
            command = decode.call_args.args[0]
            self.assertEqual(command[command.index("-protocol_whitelist") + 1], "pipe")
            self.assertEqual(command[command.index("-i") + 1], "pipe:0")
            self.assertEqual(command[-1], "pipe:1")
            self.assertEqual(decode.call_args.kwargs["input"], self.ogg)
            self.assertNotIn("FFREPORT", decode.call_args.kwargs["env"])


if __name__ == "__main__":
    unittest.main()
