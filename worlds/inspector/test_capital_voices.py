"""Synthetic only. Run python -B worlds/inspector/test_capital_voices.py."""
import contextlib
import io
import json
from pathlib import Path
import struct
import tempfile
import types
import unittest
from unittest import mock
import wave
import zlib

import capital_voices as cv


def u32(n):
    return struct.pack("<I", n)


def field(tag, value):
    if isinstance(value, int):
        value = u32(value)
    if isinstance(value, str):
        value = value.encode() + b"\0"
    return struct.pack("<4sH", tag, len(value)) + value


def record(tag, fid, data, flags=0):
    if flags & 0x40000:
        data = u32(len(data)) + zlib.compress(data)
    return struct.pack("<4sIII8x", tag, len(data), flags, fid) + data


def group(label, data, kind=0):
    return struct.pack("<4sI4sI8x", b"GRUP", len(data) + 24, label, kind) + data


def header(*masters):
    return record(b"TES4", 0, b"".join(field(b"MAST", s) for s in masters))


def ctda(op, arg, value, flag=0, second=0, target=0):
    return struct.pack("<B3xfH2xIIII", flag, value, op, arg, second, target, 0)


def ogg(seconds=2.5):
    def page(n, flags, granule, payload):
        return struct.pack("<4sBBQIIIBB", b"OggS", 0, flags, granule, 42, n, 0, 1, len(payload)) + payload

    ident = b"\x01vorbis" + bytes(5) + u32(24000) + bytes(14)
    return page(0, 2, 0, ident) + page(1, 4, int(24000 * seconds), bytes(5))


def archive(entries):
    folder = b"sound\\voice\\fallout3.esm\\fixture\0"
    names = b"".join(name.encode() + b"\0" for name in entries) + bytes(4)
    head = struct.pack("<4s8I", b"BSA\0", 104, 36, 3, 1, len(entries), len(folder), len(names), 24)
    head += struct.pack("<QII", 0, len(entries), 0) + bytes([len(folder)]) + folder
    start = len(head) + len(entries) * 16 + len(names)
    data = b""
    for content in entries.values():
        packed = u32(len(content)) + zlib.compress(content)
        head += struct.pack("<QII", 0, len(packed) | 0x40000000, start + len(data))
        data += packed
    return head + names + data


def response(info, stage, flags=0):
    fields = (field(b"QSTI", 0x10) + field(b"DATA", b"\0\0\x04") +
              field(b"CTDA", ctda(136, 0x21, 1)) + field(b"CTDA", ctda(58, 0x10, stage)) +
              field(b"TRDT", bytes(12) + b"\x03" + bytes(7)) +
              field(b"NAM1", "redacted fixture") + field(b"SCDA", b"redacted fixture"))
    return record(b"INFO", info, fields, flags)


class ProfileTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(tmp.cleanup)
        self.local = Path(tmp.name)
        base = self.local / "route-2077/player"
        self.profile = base / "profiles/Flat TTW"
        self.profile.mkdir(parents=True)
        self.data = self.local / "cast-runtime/local/flat-capture/game/Data"
        self.data.mkdir(parents=True)
        self.mod = base / "mods/Fixture"
        self.mod.mkdir(parents=True)
        self.profile.joinpath("modlist.txt").write_text("# test\n+Fixture\n-Disabled\n")
        self.profile.joinpath("plugins.txt").write_text(
            "FalloutNV.esm\nGap.esm\nFallout3.esm\nTaleOfTwoWastelands.esm\nYUPTTW.esm\n")
        self.profile.joinpath("archives.txt").write_text("Test.bsa\n")
        self.data.joinpath("FalloutNV.esm").write_bytes(header())
        self.data.joinpath("Gap.esm").write_bytes(header())
        self.mod.joinpath("TaleOfTwoWastelands.esm").write_bytes(header())
        self.patch = self.mod / "YUPTTW.esm"
        # Real profile slot 02 is master zero in the patch.
        self.patch.write_bytes(header("Fallout3.esm") + group(b"DIAL", group(
            u32(0x30), response(0x40, 80, 0x40000) + record(b"INFO", 0x41, b"", 0x20), 7)))
        actor = field(b"ACBS", bytes(22) + b"\x01\0") + field(b"TPLT", 0x23)
        parent = field(b"ACBS", bytes(24)) + field(b"VTCK", 0x24)
        ref = field(b"EDID", "CG00DadREF") + field(b"NAME", 0x22)
        quest = field(b"EDID", "CG00") + field(b"INDX", b"\x50\0")
        self.mod.joinpath("Fallout3.esm").write_bytes(
            header() + group(b"QUST", record(b"QUST", 0x10, quest)) +
            group(b"CELL", record(b"ACHR", 0x21, ref)) +
            group(b"NPC_", record(b"NPC_", 0x22, actor) + record(b"NPC_", 0x23, parent)) +
            group(b"VTYP", record(b"VTYP", 0x24, field(b"EDID", "Fixture"))) +
            group(b"DIAL", record(b"DIAL", 0x30, field(b"EDID", "CG00DadSpeech")) +
                  group(u32(0x30), response(0x40, 70) + response(0x41, 70), 7)))
        self.bank = self.mod / "Test.bsa"
        self.filename = "fixture_00000040_3.ogg"
        self.bank.write_bytes(archive({self.filename: ogg(), "fixture_00000040_3.lip": b"lip",
                                       "other_00000040_1.ogg": ogg(5)}))

    def test_overrides_deletion_owner_template_and_redaction(self):
        before = {f: f.read_bytes() for f in self.local.rglob("*") if f.is_file()}
        report = cv.inspect_profile(self.local)
        self.assertEqual(before, {f: f.read_bytes() for f in self.local.rglob("*") if f.is_file()})
        row, = report["cues"]
        self.assertEqual(report["quests"]["CG00"], {"form": "02000010", "stages": [80]})
        self.assertEqual((row["base"], row["voice_type"], row["info"], row["winning_slot"]),
                         ("02000022", "02000024", "02000040", 4))
        self.assertEqual(row["role"], "birth_father")
        self.assertEqual(row["risks"], ["limited_history", "result_script"])
        self.assertEqual(row["overlap_at_entry"], "possible")
        self.assertEqual(row["responses"], [{"response": 3, "lip": True, "status": "timed", "seconds": 2.5}])
        self.assertFalse(report["complete"])
        for private in ("fixture", self.local.name, ".ogg", ".lip", "test.bsa"):
            self.assertNotIn(private, json.dumps(report).lower())

    def test_priority_and_ambiguity(self):
        folder = self.mod / "sound/voice/fallout3.esm/fixture"
        folder.mkdir(parents=True)
        (folder / self.filename).write_bytes(ogg(4))
        row, = cv.inspect_profile(self.local)["cues"]
        self.assertEqual(row["responses"][0]["seconds"], 4)
        (folder / "second_00000040_3.ogg").write_bytes(ogg(7))
        response_row = cv.inspect_profile(self.local)["cues"][0]["responses"][0]
        self.assertIsNone(response_row["seconds"])
        self.assertEqual(response_row["status"], "ambiguous")

    def test_stage_is_a_gate_not_a_timer(self):
        self.patch.write_bytes(header())
        rows = cv.inspect_profile(self.local)["cues"]
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(r["overlap_at_entry"] == "blocked_by_stage" for r in rows))
        self.assertEqual(rows[1]["responses"][0]["status"], "unavailable")

    def test_clinician_bound_to_own_topic_only(self):
        ref = field(b"EDID", "CG00DoctorLiREF") + field(b"NAME", 0x22)
        topic = field(b"EDID", "CG00Fixture")
        self.patch.write_bytes(header("Fallout3.esm") +
                               group(b"CELL", record(b"ACHR", 0x21, ref)) +
                               group(b"DIAL", record(b"DIAL", 0x30, topic)))
        data = cv.inspect_profile(self.local)
        self.assertEqual(data["cues"][0]["role"], "birth_clinician")
        self.assertEqual(data["cues"][0]["overlap_at_entry"], "blocked_by_stage")
        self.assertTrue(data["coverage"]["clinician_cue_confirmed"])
        self.assertIn("birth_father", data["coverage"]["untimed_roles"])

    def test_mismatched_speaker_does_not_borrow_another_voice(self):
        clinician = field(b"EDID", "CG00DoctorLiREF") + field(b"NAME", 0x22)
        father = field(b"EDID", "CG00DadREF") + field(b"NAME", 0x23)
        self.patch.write_bytes(header("Fallout3.esm") + group(
            b"CELL", record(b"ACHR", 0x21, clinician) + record(b"ACHR", 0x25, father)))
        data = cv.inspect_profile(self.local)
        self.assertIn("speaker_mismatch", data["cues"][0]["risks"])
        self.assertIsNone(data["cues"][0]["responses"][0]["seconds"])
        self.assertFalse(data["coverage"]["clinician_cue_confirmed"])

    def test_missing_plugin_and_archive(self):
        self.profile.joinpath("archives.txt").write_text("Missing.bsa\n")
        self.profile.joinpath("plugins.txt").write_text(self.profile.joinpath("plugins.txt").read_text() +
                                                      "Missing.esp\n")
        data = cv.inspect_profile(self.local)
        self.assertEqual(data["coverage"]["missing_plugins"], 1)
        self.assertEqual(data["coverage"]["missing_archives"], 1)
        self.assertEqual(data["cues"][0]["responses"][0]["status"], "unavailable")


    def test_reparse_point_blocked_before_descent(self):
        original = Path.lstat

        def fake_lstat(p):
            if p == self.mod:
                return types.SimpleNamespace(st_mode=0o040755, st_file_attributes=0x400)
            self.assertNotIn(self.mod, p.parents)
            return original(p)

        with mock.patch.object(Path, "lstat", fake_lstat):
            report = cv.inspect_profile(self.local)
        self.assertEqual(report["coverage"]["skipped_roots"], 1)
        self.assertEqual(report["cues"], [])

    def test_malformed_groups_and_traversal_fail_closed(self):
        for invalid in ("+../other", "+..\\other", "+Z:other", "+//remote/share", "+NUL"):
            with self.subTest(invalid=invalid):
                self.profile.joinpath("modlist.txt").write_text(invalid)
                with self.assertRaises(ValueError):
                    cv.inspect_profile(self.local)
        self.profile.joinpath("modlist.txt").write_text("+Fixture")
        self.patch.write_bytes(header() + b"GRUP" + bytes(20))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cv.main([str(self.local)]), 2)
        self.assertFalse(json.loads(out.getvalue())["complete"])
        self.assertNotIn(str(self.local), out.getvalue())


class CueTest(unittest.TestCase):
    def test_role_cannot_be_guessed_from_ambiguous_conditions(self):
        gates, stages, risks, _ = cv.analyse([
            (b"CTDA", ctda(72, 1, 1, flag=1)), (b"CTDA", ctda(72, 2, 1)),
            (b"CTDA", ctda(72, 3, 1, target=1)), (b"CTDA", ctda(58, 4, 80, flag=4)),
            (b"CTDA", ctda(59, 4, 1, second=70))], lambda x: x)
        self.assertEqual(gates, [])
        self.assertIn("compound_condition", risks)
        self.assertEqual(stages, [{"quest": "00000004", "op": "=", "value": 1, "done": 70}])
        self.assertEqual(cv.entry_risk(4, "CG00", stages), "possible")

    def test_conflicting_voices_and_templates(self):
        catalog = cv.Catalog()
        catalog.actors = {1: (2, None), 3: (4, 3)}
        self.assertEqual(catalog.speaker(1, [(427, 2)]), (1, 2))
        self.assertEqual(catalog.speaker(1, [(427, 9)]), (1, None))
        self.assertEqual(catalog.speaker(1, [(72, 3)]), (None, None))
        self.assertEqual(catalog.speaker(3, []), (3, None))

    def test_split_unsupported_and_truncated_streams(self):
        for raw in (b"", ogg()[:-1], ogg() + ogg(), b"not a stream", ogg(0)):
            self.assertIsNone(cv.duration(raw))
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav:
            wav.setparams((1, 2, 8000, 0, "NONE", "none"))
            wav.writeframes(bytes(4000))
        self.assertEqual(cv.duration(buf.getvalue()), 0.25)
        self.assertIsNone(cv.duration(buf.getvalue()[:-1]))

    def test_multiple_responses_and_duplicate_numbers(self):
        a = (b"TRDT", bytes(12) + b"\x02")
        b = (b"TRDT", bytes(12) + b"\x01" + bytes(3) + u32(7))
        _, _, risks, numbers = cv.analyse([a, b], lambda x: x)
        self.assertEqual(numbers, [2, 1])
        self.assertTrue({"multi_response", "sound_override", "stage_unspecified"} <= risks)
        with self.assertRaises(ValueError):
            cv.analyse([a, a], lambda x: x)


if __name__ == "__main__":
    unittest.main()
