"""Select only known Wren speech from private, game-submitted DirectSound events."""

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
    for name, expected in cues.items():
        require(expected.dtype == np.dtype("<i2") and expected.ndim == 1 and np.any(expected),
                "Invalid pilot reference")
        matches = []
        for item in playbacks:
            event = item["play"]
            if (event.rate, event.channels, event.bits, event.hz) != (RATE, 1, 16, RATE):
                continue
            start = item["offset"]
            end = start + len(expected)
            samples = item["samples"]
            if start < 0 or end > len(timeline) or item["written"] < len(expected):
                continue
            if samples.dtype != np.dtype("<i2") or samples.shape != timeline.shape:
                continue
            observed = samples[start:end]
            if np.array_equal(observed, expected):
                matches.append((start, end, observed, event))
        require(len(matches) == 1, f"Expected one complete game submission for {name}")
        start, end, observed, event = matches[0]
        require(start >= stop, "Overlapping or reordered speech")
        timeline[start:end] = observed
        events[name] = {"offset": start, "buffer": event.id, "playClock": event.clock}
        stop = end
    return timeline, events
