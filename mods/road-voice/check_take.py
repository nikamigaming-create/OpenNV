"""Read-only checks for a short private right-eye take. Never starts a game."""

import argparse
from fractions import Fraction
import json
from pathlib import Path
import re
import struct
import subprocess
import wave

import numpy as np


RATE = 48000
MAX_SECONDS = 30
# A whole map performance lasts 115 seconds, with a bounded lead for loading.
SCENE_SECONDS = 140
PACKET = struct.Struct("<QII")
CUES = ("WrenDispatch", "WrenPocket", "WrenLate")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def check_lighting(settings, log):
    ray_values = re.findall(r"(?im)^\s*Ray Tracing\s*=\s*(\w+)", settings)
    frame_values = re.findall(r"(?im)^\s*Frame Gen\s*=\s*(\w+)", settings)
    require(ray_values == ["On"] and frame_values == ["Off"], "Check lighting and frame generation settings")
    log = log.lower()
    require(not re.search(r"(?:ray tracing|dxr).{0,60}\b(?:off|failed|disabled|unavailable|not ready)\b", log),
            "Renderer reported a fallback")
    # A startup handshake can precede a later loss of the renderer. The
    # normal eye path alone is insufficient evidence for a showcase.
    require(not re.search(r"the eyes go the old way|dlss is off for this session|"
                          r"the helper did not finish its frames|\[rt(?: host)?\].{0,70}(?:fallback|timed out)", log),
            "Renderer changed or failed after startup")
    ready = re.search(r"\bdxr(?: 1\.[01])?\b.{0,90}\bready\b", log)
    legacy = "the ray tracing helper is ready" in log and re.search(r"ray tracing: [1-9]\d* eyes lit", log)
    # In the 1.3.1 worker the host and client report readiness separately.
    # Require both halves, in order, with an explicit hardware tier.
    host = re.search(r"\[rt host\]\s+ready \(direct3d 12,\s*dxr (1\.[01])\b", log)
    paired = host and re.search(
        r"\[rt\]\s+the ray tracing helper is ready:\s*ready:\s*dxr " + re.escape(host[1]) + r"\b",
        log[host.end():])
    require(ready or legacy or paired, "No renderer readiness evidence")


def check_frames(meta, ready, pid, *, scene=False):
    """The game world must provide both real projections on every frame."""
    return _publication(meta, ready, pid, SCENE_SECONDS if scene else MAX_SECONDS, title=False)


def check_title(meta, ready, pid, before, after):
    """The empty-profile title menu is a single UI quad without a world."""
    for snapshot in (before, after):
        require(snapshot == (pid, '1', 'no form', '1013'), "Expected the same private title menu")
    return _publication(meta, ready, pid, 15, title=True)


def _publication(meta, ready, pid, limit, *, title):
    require(pid > 0 and meta["pid"] == ready["pid"] == pid, "Wrong session")
    require(meta["source"] == "private simulator final composited stereo"
            and meta["transportVersion"] == 2 and meta["eye"] == "right", "Wrong image source")
    require(meta["audio"] is False and ready["audioStartQpcSeconds"] is None and not meta["audioErrors"],
            "Default output recording is forbidden")
    fps = meta["fps"]
    frames = meta["frames"]
    require(meta["ffmpegExit"] == 0 and fps in (24, 30, 60)
            and fps <= len(frames) <= limit * fps
            and meta["encodedFrames"] == len(frames), "Incomplete or oversized take")
    require(0 < meta["width"] <= 4096 and 0 < meta["height"] <= 4096, "Invalid picture size")
    frequency = frames[0]["qpcFrequency"]
    require(frequency > 0, "Invalid frame clock")
    previous = None
    repeats = 0
    errors = []
    mux_errors = []
    first = frames[0]["sourceQpc"] / frequency
    for index, frame in enumerate(frames):
        if title:
            require(frame["projectionViews"] == 0 and frame["layers"] == 1, "Mixed title and world")
        else:
            require(frame["projectionViews"] == 2 and frame["layers"] > 0, "Missing eye publication")
        require(frame["frame"] == index and not frame["readRetryExhausted"], "Incomplete publication")
        require(frame["qpcFrequency"] == frequency and frame["sourceQpc"] > 0, "Frame clock changed")
        number = frame["sourceFrame"]
        stamp = frame["sourceQpc"] / frequency
        repeated = False
        if previous is not None:
            old_number, old_stamp = previous
            repeated = number == old_number
            require(number >= old_number and 0 <= stamp - old_stamp <= 0.25
                    and repeated == (stamp == old_stamp), f"Invalid publication cadence at {index}, source {old_number} to {number} after {stamp - old_stamp:.4f}s")
        require(frame["repeated"] is repeated, "Incorrect repeat accounting")
        repeats += int(repeated)
        previous = number, stamp
        errors.append(abs(stamp - ready["startQpcSeconds"] - index / fps))
        mux_errors.append(abs(stamp - first - index / fps))
    require(meta["repeatedFrames"] == repeats and repeats <= len(frames) * 0.05, "Too many repeats")
    require(max(errors) <= 0.25 and np.percentile(errors, 95) <= 0.10, "Delayed frame feed")
    require(np.percentile(mux_errors, 95) <= 0.10, "Stale picture at audio start")
    return first, round(len(frames) * RATE / fps)


def clean_intervals(meta, ready, pid):
    """Eligible cuts around a loading hitch. A rejected *whole take* remains rejected.

    Each returned interval passes the same complete frame checks independently.
    Keep the original per-frame clock and its position on the process audio track.
    Never bridge a gap with a freeze frame or change the reported source counters.
    """
    frames, fps = meta["frames"], meta["fps"]
    require(len(frames) == meta["encodedFrames"] and fps == 24 and len(frames) <= SCENE_SECONDS * fps,
            "Wrong scene length")
    require(all(f["frame"] == i and not f["readRetryExhausted"] for i, f in enumerate(frames))
            and sum(f["repeated"] for f in frames) == meta["repeatedFrames"], "Invalid source ledger")
    freq = frames[0]["qpcFrequency"]
    require(freq > 0 and all(f["qpcFrequency"] == freq for f in frames), "Invalid clock")
    first = frames[0]["sourceQpc"] / freq
    require(abs(first - ready["startQpcSeconds"]) < .09, "Bad mix start")
    cuts = []
    head = None

    def check(start, end):
        if start is None or end - start < fps:
            return
        selected = [dict(f, frame=i) for i, f in enumerate(frames[start:end])]
        section = dict(meta, frames=selected, encodedFrames=len(selected),
                       repeatedFrames=sum(f["repeated"] for f in selected))
        sync = dict(ready, startQpcSeconds=ready["startQpcSeconds"] + start / fps)
        check_frames(section, sync, pid, scene=True)
        cuts.append((start, end))

    for i, frame in enumerate(frames):
        qpc = frame["sourceQpc"]
        if i:
            previous = frames[i-1]
            require(qpc >= previous["sourceQpc"] and frame["sourceFrame"] >= previous["sourceFrame"] and
                    (qpc == previous["sourceQpc"]) == (frame["sourceFrame"] == previous["sourceFrame"])
                    == frame["repeated"], "Unreliable frame sequence")
        good = (frame["layers"] > 0 and frame["projectionViews"] == 2 and
                abs(qpc / freq - first - i / fps) < .085 and
                abs(qpc / freq - ready["startQpcSeconds"] - i / fps) < .085)
        if not good:
            check(head, i)
            head = None
        elif head is None and not frame["repeated"]:
            head = i
    check(head, len(frames))
    require(bool(cuts) and sum(b-a for a,b in cuts) >= .95 * len(frames), "Too little usable footage")
    return cuts


def read_packets(stream, start, length, *, scene=False):
    """Decode the process-only float loopback with its own 100 ns packet timestamps."""
    limit = SCENE_SECONDS if scene else MAX_SECONDS
    require(0 < length <= limit * RATE, "Audio duration outside bounds")
    result = np.zeros((length, 2), np.float32)
    covered = np.zeros(length, bool)
    previous = None
    while header := stream.read(PACKET.size):
        require(len(header) == PACKET.size, "Truncated audio header")
        stamp, count, flags = PACKET.unpack(header)
        require(0 < count <= RATE and flags & 0x80000000 and not flags & 0x7FFFFFF8,
                "Unexpected packet format")
        offset = round((stamp / 1e7 - start) * RATE)
        if previous is not None:
            require(offset >= previous - 24, "Overlapping audio packets")
            if abs(previous - offset) < 24:
                offset = previous
        previous = offset + count
        if flags & 2:
            chunk = np.zeros((count, 2), np.float32)
        else:
            payload = stream.read(count * 8)
            require(len(payload) == count * 8, "Truncated PCM payload")
            chunk = np.frombuffer(payload, dtype="<f4").reshape(count, 2)
        a = max(0, offset)
        b = min(length, previous)
        if b > a:
            require(not flags & 5, "Discontinuity or uncertain timestamp in take")
            result[a:b] = chunk[a - offset:b - offset]
            covered[a:b] = True
    require(covered.mean() >= 0.97, "Missing game audio")
    filled = np.flatnonzero(covered)
    breaks = np.r_[-1, filled, length]
    gaps = np.diff(breaks)
    worst = int(gaps.argmax())
    require(gaps[worst] <= RATE // 20, f"Long hole in game audio at {breaks[worst] / RATE:.3f}s"
            f" for {(gaps[worst] - 1) / RATE:.3f}s")
    return result


def reference(path, shortest=1):
    with wave.open(str(path), "rb") as wav:
        require(wav.getparams()[:3] == (1, 2, 44100) and wav.getcomptype() == "NONE"
                and shortest * 44100 <= wav.getnframes() <= 6 * 44100, "Invalid pilot WAV")
        raw = wav.readframes(wav.getnframes())
        require(len(raw) == wav.getnframes() * 2, "Truncated pilot WAV")
    return np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768


def analysis_rate(samples, rate):
    # Average before downsampling to reduce sensitivity to the game mixer and AAC.
    width = round(rate / 8000)
    smooth = np.convolve(samples, np.ones(width) / width, mode="valid")
    return np.interp(np.arange(0, len(smooth), rate / 8000), np.arange(len(smooth)), smooth)


def find_cues(game, cues):
    """Use normalized waveform correlation. Silence or a different voice does not match."""
    require(np.isfinite(game).all() and np.max(np.abs(game)) >= 0.0001, "Silent or invalid output")
    mono = analysis_rate(game.mean(axis=1), RATE)
    matches = {}
    end = 0
    for name, samples in cues.items():
        cue = analysis_rate(samples, 44100)
        cue -= cue.mean()
        require(np.linalg.norm(cue) > 0 and len(mono) >= len(cue), "Empty cue or short take")
        size = 1 << (len(mono) + len(cue) - 2).bit_length()
        product = np.fft.rfft(mono, size) * np.fft.rfft(cue[::-1], size)
        dots = np.fft.irfft(product, size)[len(cue) - 1:len(mono)]
        energy = np.r_[0.0, np.cumsum(mono ** 2)]
        window = np.maximum(energy[len(cue):] - energy[:-len(cue)], 1e-15)
        scores = dots / (np.sqrt(window) * np.linalg.norm(cue))
        at = int(np.argmax(scores))
        require(scores[at] >= 0.45, f"Missing or obscured {name}")
        require(at + 800 >= end, "Overlapping or reordered lines")
        end = at + len(cue)
        matches[name] = {"atSeconds": round(at / 8000, 4), "similarity": round(float(scores[at]), 3)}
    return matches


def decode_movie(path, meta, length):
    def execute(command):
        return subprocess.run(command, check=True, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, timeout=45).stdout

    source = ["-v", "error", "-protocol_whitelist", "file,pipe", "-f", "mov", "-i", str(path)]
    probe = json.loads(execute(["ffprobe", *source, "-show_streams", "-of", "json"]))
    streams = probe["streams"]
    require(len(streams) == 2, "Expected only one picture stream and one game-sound stream")
    by_type = {stream["codec_type"]: stream for stream in streams}
    video = by_type["video"]
    audio = by_type["audio"]
    require(video["codec_name"] == "h264" and audio["codec_name"] == "aac"
            and audio["channels"] == 2 and int(audio["sample_rate"]) == RATE, "Unexpected tracks")
    require(Fraction(video["avg_frame_rate"]) == meta["fps"] and int(video["nb_frames"]) == meta["encodedFrames"]
            and (video["width"], video["height"]) == (meta["width"], meta["height"]), "Wrong movie geometry")
    for stream in streams:
        require(abs(float(stream["duration"]) - length / RATE) < 0.05
                and abs(float(stream["start_time"])) < 0.05, "Movie tracks out of sync")
    # An edit joins several accepted takes. Decode the whole expected timeline,
    # while capture itself still has the independent per-take limit.
    require(length > 0 and length == round(meta["encodedFrames"] * RATE / meta["fps"]),
            "Expected one audio timeline matching the picture")
    decode = ["ffmpeg", "-nostdin", "-xerror", *source, "-t", str(length / RATE + 1)]
    gray = execute([*decode, "-map", "0:v:0", "-vf", "scale=96:54,format=gray", "-f", "rawvideo", "-"])
    frames = np.frombuffer(gray, np.uint8).reshape(-1, 96 * 54).astype(np.float32)
    require(len(frames) == meta["encodedFrames"] and np.median(frames.std(axis=1)) > 3,
            "Blank or incomplete video")
    require(np.percentile(np.abs(np.diff(frames, axis=0)).mean(axis=1), 95) > 0.1, "No visible motion")
    raw = execute([*decode, "-map", "0:a:0", "-f", "f32le", "-"])
    samples = np.frombuffer(raw, dtype="<f4").reshape(-1, 2)
    require(abs(len(samples) - length) <= 2048, "Decoded audio does not span the take")
    return samples


def checked_file(directory, name, limit):
    path = directory / name
    require(path.resolve() == path and path.is_file() and path.stat().st_nlink == 1
            and 0 < path.stat().st_size <= limit, f"Missing, linked or oversized {name}")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slot")
    parser.add_argument("phase", choices=("packets", "movie"))
    parser.add_argument("--pid", required=True, type=int)
    parser.add_argument("--pilot", default="pilot")
    parser.add_argument("--cues", choices=CUES, nargs="+", default=CUES)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2] / "tmp" / "road-voice"
    for slot in (args.slot, args.pilot):
        require(re.fullmatch(r"[a-zA-Z0-9_-]+", slot), "Expected a scratch slot name")
    require(len(set(args.cues)) == len(args.cues), "Duplicate cue")
    take = root / args.slot
    pilot = root / args.pilot
    meta = json.loads(checked_file(take, "take.json", 2_000_000).read_bytes())
    ready = json.loads(checked_file(take, "take.ready.json", 8192).read_bytes())
    check_lighting(checked_file(take, "lighting.txt", 4096).read_text(),
                   checked_file(take, "renderer.txt", 65536).read_text())
    start, length = check_frames(meta, ready, args.pid)
    if args.phase == "packets":
        with checked_file(take, "take.packets", 32_000_000).open("rb") as stream:
            game = read_packets(stream, start, length)
    else:
        game = decode_movie(checked_file(take, "take.mp4", 250_000_000), meta, length)
    cues = {name: reference(checked_file(pilot, name + ".wav", 600_000)) for name in args.cues}
    print(json.dumps({"phase": args.phase, "seconds": length / RATE, "cues": find_cues(game, cues)}))


if __name__ == "__main__":
    main()
