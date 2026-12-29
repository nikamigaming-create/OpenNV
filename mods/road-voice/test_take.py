"""Synthetic recorder tests. No game, headset, microphone or desktop is involved."""

import io
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
import wave

import numpy as np

from check_take import PACKET, RATE, check_frames, check_lighting, check_title, decode_movie, find_cues, read_packets
from spoken_take import select_submissions, speech_pcm, stage_cue


def session():
    frames = []
    for index in range(48):
        frames.append(dict(frame=index, sourceFrame=100 + index, sourceQpc=2400 + 100 * index,
                           qpcFrequency=2400, layers=1, projectionViews=2,
                           repeated=False, readRetryExhausted=False))
    meta = dict(pid=99, source="private simulator final composited stereo", transportVersion=2, eye="right",
                audio=False, audioErrors=[], width=320, height=180, fps=24, frames=frames,
                encodedFrames=48, repeatedFrames=0, ffmpegExit=0)
    ready = dict(pid=99, startQpcSeconds=1.0, audioStartQpcSeconds=None)
    return meta, ready


def fixture():
    # A band-limited noise burst exercises time and sample-rate conversion.
    rng = np.random.default_rng(7201)
    cue = np.convolve(rng.normal(0, 0.1, 44100), np.ones(12) / 12, mode="same")
    burst = np.interp(np.arange(RATE) / RATE, np.arange(44100) / 44100, cue)
    game = np.zeros((2 * RATE, 2), dtype="<f4")
    game[12000:60000, :] = burst[:, None]
    return cue, game


class CaptureChecks(unittest.TestCase):
    def test_only_clean_sections_of_a_hitch_are_usable(self):
        from check_take import clean_intervals
        meta, ready = session()
        rows = meta["frames"]
        for i in range(48, 120):
            rows.append(dict(rows[0], frame=i, sourceFrame=100+i, sourceQpc=2400+100*i))
        meta.update(encodedFrames=len(rows), repeatedFrames=0)
        self.assertEqual(clean_intervals(meta, ready, 99), [(0, 120)])
        rows[51]["projectionViews"] = 0
        self.assertEqual(clean_intervals(meta, ready, 99), [(0, 51), (52, 120)])
        with self.assertRaises(ValueError):
            check_frames(meta, ready, 99, scene=True)
        for index in range(51, 56):
            rows[index].update(repeated=True, sourceQpc=7400, sourceFrame=150)
        meta["repeatedFrames"] = 5
        self.assertEqual(clean_intervals(meta, ready, 99), [(0, 51), (56, 120)])
        with self.assertRaises(ValueError):
            clean_intervals(meta, ready, 98)
        with self.assertRaises(ValueError):
            clean_intervals(meta, dict(ready, startQpcSeconds=.5), 99)
        rows[59]["sourceQpc"] = 1
        with self.assertRaises(ValueError):
            clean_intervals(meta, ready, 99)

    def test_settings_are_not_evidence_of_rendering(self):
        settings = "Ray Tracing=On\nFrame Gen=Off\n"
        check_lighting(settings, "DXR 1.1 ready")
        host = "[rt host] ready (Direct3D 12, DXR 1.1, DLSS Ray Reconstruction)"
        worker = "[rt] the ray tracing helper is ready: ready: DXR 1.1, DLSS Ray Reconstruction"
        check_lighting(settings, host + "\n" + worker)
        for partial in (host, worker, worker + "\n" + host, host + "\n" + worker.replace("1.1", "1.0"),
                        host + "\n" + worker + "\n[rt] Ray Tracing OFF",
                        host + "\n" + worker + "\n[dlss] DLSS is off for this session",
                        host + "\n" + worker + "\n[rt] helper timed out"):
            with self.assertRaises(ValueError):
                check_lighting(settings, partial)
        check_lighting(settings, "the ray tracing helper is ready\nray tracing: 240 eyes lit")
        for log in ("", "DXR not ready", "DXR 1.1 ready\nRay Tracing is off for this session",
                    "the ray tracing helper is ready\nray tracing: 0 eyes lit"):
            with self.assertRaises(ValueError):
                check_lighting(settings, log)
        with self.assertRaises(ValueError):
            check_lighting(settings + "Ray Tracing=Off\n", "DXR 1.1 ready")

    def test_eye_and_clock(self):
        meta, ready = session()
        self.assertEqual(check_frames(meta, ready, 99), (1, 96000))
        for wrong in (dict(pid=1), dict(audio=True), dict(eye="left"), dict(eye="stereo"),
                      dict(ffmpegExit=1), dict(repeatedFrames=1), dict(transportVersion=1)):
            with self.assertRaises(ValueError):
                check_frames(meta | wrong, ready, 99)
        for change in (dict(readRetryExhausted=True), dict(sourceFrame=1), dict(projectionViews=1),
                       dict(sourceQpc=35000), dict(qpcFrequency=0), dict(frame=0)):
            broken, _ = session()
            broken["frames"][8].update(change)
            with self.assertRaises(ValueError):
                check_frames(broken, ready, 99)

    def test_title_and_world_are_disjoint(self):
        meta, ready = session()
        title = (99, "1", "no form", "1013")
        with self.assertRaisesRegex(ValueError, "Mixed title"):
            check_title(meta, ready, 99, title, title)
        for frame in meta["frames"]:
            frame["projectionViews"] = 0
        with self.assertRaisesRegex(ValueError, "Missing eye"):
            check_frames(meta, ready, 99, scene=True)
        self.assertEqual(check_title(meta, ready, 99, title, title), (1, 96000))
        for mismatch in ((98, "1", "no form", "1013"), (99, "0", "no form", "1013"),
                         (99, "1", "cell", "1013"), (99, "1", "no form", "1007")):
            with self.assertRaises(ValueError):
                check_title(meta, ready, 99, title, mismatch)
        for wrong in (dict(projectionViews=2), dict(layers=2), dict(readRetryExhausted=True)):
            changed = session()[0]
            changed['frames'] = [frame.copy() for frame in meta['frames']]
            changed['frames'][6].update(wrong)
            with self.assertRaises(ValueError):
                check_title(changed, ready, 99, title, title)

    def test_stale_mux_origin(self):
        meta, ready = session()
        # The reader was briefly behind before its first complete frame.
        meta["frames"][0]["sourceQpc"] -= 432
        with self.assertRaisesRegex(ValueError, "Stale picture"):
            check_frames(meta, ready, 99)

    def test_process_packets(self):
        cue, game = fixture()
        # The game recorder starts before the video, and marks silence without a payload.
        data = PACKET.pack(9_000_000, 4800, 0x80000002)
        for index in range(20):
            part = game[index * 4800:(index + 1) * 4800]
            data += PACKET.pack(10_000_000 + index * 1_000_000, 4800, 0x80000000) + part.tobytes()
        decoded = read_packets(io.BytesIO(data), 1, 96000)
        np.testing.assert_array_equal(decoded, game)
        match = find_cues(decoded, {"fixture": cue})["fixture"]
        self.assertAlmostEqual(match["atSeconds"], 0.25, delta=0.003)
        for bad in (data[:-1], data[:16], data + b"x", PACKET.pack(10_000_000, 100, 0),
                    PACKET.pack(10_000_000, 48000, 0x80000006)):
            with self.assertRaises(ValueError):
                read_packets(io.BytesIO(bad), 1, 96000)

    def test_silent_wrong_and_reordered_audio(self):
        cue, game = fixture()
        with self.assertRaises(ValueError):
            find_cues(np.zeros_like(game), {"one": cue})
        with self.assertRaises(ValueError):
            find_cues(game, {"one": cue[::-1]})
        both = np.concatenate((game, game[::-1]))
        with self.assertRaises(ValueError):
            find_cues(both, {"last": cue[::-1], "first": cue})

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Requires local FFmpeg")
    def test_movie_round_trip(self):
        cue, game = fixture()
        root = Path(__file__).resolve().parents[2] / "tmp" / "road-voice"
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as scratch:
            clip = Path(scratch) / "synthetic.mp4"
            command = [
                "ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "lavfi", "-i",
                "testsrc2=size=320x180:rate=24:duration=2", "-f", "f32le", "-ar", "48000",
                "-ac", "2", "-i", "pipe:0", "-c:v", "libx264", "-threads", "2",
                "-c:a", "aac", "-b:a", "192k", str(clip),
            ]
            subprocess.run(command, input=game.tobytes(), timeout=20, check=True)
            meta, _ = session()
            sound = decode_movie(clip, meta, len(game))
            match = find_cues(sound, {"fixture": cue})["fixture"]
            self.assertAlmostEqual(match["atSeconds"], 0.25, delta=0.003)
            with self.assertRaises(ValueError):
                decode_movie(clip, meta | {"width": 400}, len(game))


class SpeechOnlyChecks(unittest.TestCase):
    def test_cue_and_submission_identity(self):
        cue, _ = fixture()
        root = Path(__file__).resolve().parents[2] / "tmp" / "road-voice"
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as scratch:
            source = Path(scratch) / "WrenDispatch.wav"
            staged = Path(scratch) / "staged.wav"
            with wave.open(str(source), "wb") as wav:
                wav.setparams((1, 2, 44100, 0, "NONE", "not compressed"))
                wav.writeframes(np.rint(cue * 32768).astype("<i2").tobytes())
            stage_cue(source, staged)
            with self.assertRaises(FileExistsError):
                stage_cue(source, staged)
            with wave.open(str(staged), "rb") as wav:
                self.assertEqual(wav.getparams()[:3], (1, 2, 22050))
                actual = np.frombuffer(wav.readframes(wav.getnframes()), "<i2")
            expected = {"WrenDispatch": speech_pcm(source)}
            event = SimpleNamespace(id=48, clock=500000, rate=22050, channels=1, bits=16, hz=22050)
            signal = np.zeros(44100, "<i2")
            signal[3000:3000 + len(actual)] = actual
            good = dict(play=event, samples=signal, offset=3000, written=len(actual))
            unrelated = good | {"samples": np.ones_like(signal)}
            timeline, info = select_submissions([good, unrelated], 2, expected)
            np.testing.assert_array_equal(timeline, signal)
            self.assertEqual(info["WrenDispatch"]["offset"], 3000)
            for bad in ([unrelated], [good, good], [good | {"written": len(actual) - 1}]):
                with self.assertRaises(ValueError):
                    select_submissions(bad, 2, expected)
            signal[4000] ^= 1
            with self.assertRaisesRegex(ValueError, "mismatch=1 first=1000"):
                select_submissions([good], 2, expected)
            with self.assertRaisesRegex(ValueError, "no playback events"):
                select_submissions([], 2, expected)
            event.hz = 44100
            with self.assertRaisesRegex(ValueError, "rate=22050/44100 .* format"):
                select_submissions([good], 2, expected)


if __name__ == "__main__":
    unittest.main()
