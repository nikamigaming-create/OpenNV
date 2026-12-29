"""Select only known Wren speech from private, game-submitted DirectSound events."""

import time
import wave

import numpy as np

from check_take import CUES, MAX_SECONDS, reference, require


RATE = 22050


def speech_pcm(path):
    """Make the exact 22,050 Hz PCM expected by the private speech observer."""
    original = reference(path)
    # Remove energy above the new Nyquist limit before 2:1 decimation.
    taps = np.sinc(np.arange(-48, 49) * 0.46) * np.hamming(97)
    samples = np.convolve(original, taps / taps.sum(), mode="same")[::2]
    require(np.max(abs(samples)) < 1, "Resampling would clip")
    return np.rint(samples * 32768).astype("<i2")


def stage_cue(source, destination):
    """Use only in an empty, disposable build. Never replace a file."""
    require(source.stem in CUES and source.suffix == ".wav", "Unexpected pilot name")
    pcm = speech_pcm(source)
    with destination.open("xb") as stream:
        with wave.open(stream, "wb") as wav:
            wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            wav.writeframes(pcm.tobytes())


def select_submissions(playbacks, seconds, cues):
    """Consume speech.playbacks rows on the same timeline as the first final eye.

    Use the original references only to identify intervals. The returned signal is
    built entirely from the corresponding DirectSound output, or this fails.
    """
    require(0 < seconds <= MAX_SECONDS and cues and set(cues) <= set(CUES), "Invalid pilot window")
    timeline = np.zeros(round(seconds * RATE), "<i2")
    stop = 0
    events = {}
    playbacks = list(playbacks)
    for name, expected in cues.items():
        require(expected.dtype == np.dtype("<i2") and expected.ndim == 1 and np.any(expected),
                "Invalid pilot reference")
        matches = []
        notes = []
        for item in playbacks:
            event = item["play"]
            start = item["offset"]
            notes.append(f"id={event.id} rate={event.rate}/{event.hz} ch={event.channels} "
                         f"bits={event.bits} at={start} written={item['written']}")
            if (event.rate, event.channels, event.bits, event.hz) != (RATE, 1, 16, RATE):
                notes[-1] += " format"
                continue
            end = start + len(expected)
            samples = item["samples"]
            if start < 0 or end > len(timeline) or item["written"] < len(expected):
                notes[-1] += " short" if item["written"] < len(expected) else " window"
                continue
            if samples.dtype != np.dtype("<i2") or samples.shape != timeline.shape:
                notes[-1] += f" shape={samples.shape} dtype={samples.dtype}"
                continue
            observed = samples[start:end]
            if np.array_equal(observed, expected):
                matches.append((start, end, observed, event))
                notes[-1] += " match"
            else:
                delta = observed != expected
                notes[-1] += f" mismatch={np.count_nonzero(delta)} first={delta.argmax()}"
        detail = " | ".join(notes[:6]) if notes else "no playback events"
        require(len(matches) == 1, f"Expected one complete game submission for {name}. "
                f"events={len(notes)} matches={len(matches)} need={len(expected)} "
                f"window={len(timeline)}. {detail}")
        start, end, observed, event = matches[0]
        require(start >= stop, "Overlapping or reordered speech")
        timeline[start:end] = observed
        events[name] = {"offset": start, "buffer": event.id, "playClock": event.clock}
        stop = end
    return timeline, events


def wall_offset():
    """Estimate Unix seconds minus the Windows performance counter in seconds."""
    before = time.perf_counter()
    wall = time.time_ns() / 1e9
    after = time.perf_counter()
    require(after - before < 0.005, "Uncertain wall-clock sample")
    return wall - (before + after) / 2


def submission_start(eye_seconds, before, after):
    """DirectSound uses Unix ticks. Final eyes and WASAPI use performance ticks."""
    require(abs(after - before) <= 0.010, "Private recording clock changed")
    return eye_seconds + (before + after) / 2


def observe_lines(speech, pid, window, expected, trigger):
    """Arm the worker's private speech adapter before trigger loads the sounds.

    No PCM, picture, device or desktop output is exposed. The caller supplies
    an action from its own bounded trial, and receives only measured timing.
    """
    with speech.Voices(pid, window) as recorder:
        offset = wall_offset()
        begin = time.perf_counter()
        trigger()
        elapsed = time.perf_counter() - begin
        events = recorder.read()
        start = submission_start(begin, offset, wall_offset())
    require(0 < elapsed <= MAX_SECONDS, "Speech action ran outside its window")
    submitted = speech.playbacks(events, elapsed, start)
    print("Private speech buffers", speech.info(events), "playbacks", len(submitted), flush=True)
    _, matches = select_submissions(submitted, elapsed, expected)
    return {name: {"offset": match["offset"], "frames": len(expected[name]), "rate": RATE}
            for name, match in matches.items()}
