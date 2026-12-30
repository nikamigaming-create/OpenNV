"""Conform the selected original dispatch reads. Only on the local voice machine."""
import hashlib
import json
from pathlib import Path
import tempfile

import numpy as np
from scipy import signal
import soundfile as sf

from direction import BEATS, VOICES
import voice

WORK = Path(__file__).resolve().parents[2] / "tmp/road-voice"
READS = WORK / "reads"
OUT = Path(__file__).resolve().parent / "takes"         # kept with the source: nobody can record the same take twice
# Take, audition signature, tape speed in thousandths, and cuts (dry seconds).
# Preserve the intake after the collision. Shorten only empty gaps, never words.
CHOSEN = {
    "WrenDispatch": (2, "9a1d03160e39104e", 1000, [[2.08, 2.35]]),
    "WrenDesk": (4, "03adc8623f4a6f7a", 965, [[1.5, 1.68]]),
    "WrenLens": (4, "91c02c5ca78d011c", 979, []),
    "WrenDials": (2, "d91f735fb54ae0f8", 970, [[1.38, 1.51]]),
    "WrenLever": (3, "979efd27c42e47c6", 992, []),
    "WrenMap": (4, "c40cec45d10c51de", 936, []),
    "WrenGoods": (4, "65f85abfabd96fe8", 980, []),
    "WrenSlip": (4, "ca0c76f118cfefaf", 1000, [[2.69, 2.86]]),
    "WrenLamp": (3, "678ee2ee836c3ae1", 978, []),
    "WrenWhite": (3, "3fc427af16dd6af0", 974, []),
    "WrenGone": (2, "697595311f9a5f47", 990, []),
    "WrenPocket": (2, "cd6903148e14f7ec", 1000, [[1.71, 2.07], [3.01, 3.21]]),
    "WrenLate": (4, "30df7468b4a78092", 1000, []),
    "WrenCapital": (2, "e9ede50adbc57a67", 986, [[2.23, 2.66]]),
    "WrenBridge": (3, "ca3b76a0a0570cde", 975, []),
    "WrenCold": (3, "d9731d13f18b91a3", 965, []),
    "WrenMercy": (2, "54d55913d9279ff3", 1000, []),
    "WrenReturn": (4, "26cc137c9f51230a", 985, []),
    "WrenGhoul": (3, "2fe57efc4150017e", 990, [[1.78, 2.02]]),
    "WrenMutant": (2, "df51313a5586d281", 992, []),
    "WrenRobot": (2, "ecbda31e6c71b3f3", 1000, []),
    "HillKid": (4, "631ebc7df994dc26", 1000, [[0.92, 1.24]]),
    "HillAlone": (3, "005047a90ba3a2c7", 970, []),
    "HillNo": (2, "0e8b1d69f0edc774", 1000, []),
    "HillStay": (3, "7c1a98bd5e206edb", 1000, []),
    "HillLamp": (7, "f08034863a7fba53", 1000, []),
    "HillWhat": (2, "238c04e982e63ba7", 1000, []),
    "HillPie": (2, "6fdb056a02eba6fa", 1000, [[1.8, 1.98], [2.1, 2.38]]),
    "HillHeard": (4, "fff9e52a6334f5db", 1000, []),
    "HillSulk": (4, "1e7cbb14d279db4e", 1000, []),
    "HillTruck": (6, "531fc80df965b991", 1000, []),
    "HillTalk": (5, "271982827687a8cb", 1050, [[0.8, 1.0]]),
}


# Lines of a word or two may be shorter than a sentence.
SHORTEST = 0.35
# Seconds of the finished line after which somebody else ends it.
ENDED = {'HillTalk': 1.62}


def shortest(name):
    return SHORTEST if name.startswith('Hill') else 1.5


def key_click(hz):
    """Her end of the line opens: a relay, and the first of the hiss."""
    rng = np.random.default_rng(2977)
    t = np.arange(round(.11 * hz)) / hz
    sound = .5 * np.sin(2*np.pi*1650*t) * np.exp(-t/.004) + .3 * rng.standard_normal(t.size) * np.exp(-t/.003)
    late = np.maximum(0, t - .021)
    sound += (t >= .021) * .35 * np.sin(2*np.pi*930*late) * np.exp(-late/.006)
    return sound + .012 * rng.standard_normal(t.size)


def tighten(signal_in, hz, cuts):
    x = signal_in.copy()
    overlap = round(.007 * hz)
    previous = len(x)
    for start, stop in reversed(cuts):
        left, right = round(start * hz), round(stop * hz)
        if not overlap < left < right < previous - overlap:
            raise ValueError('Invalid edit points')
        if np.max(np.abs(x[left-overlap:right+overlap])) > .025:
            raise ValueError('Cut would affect a spoken sound')
        a = np.linspace(0, 1, overlap)
        edge = (1-a)*x[left-overlap:left] + a*x[right-overlap:right]
        x = np.r_[x[:left-overlap], edge, x[right:]]
        previous = left
    return x


def direct(name):
    take, signature, speed, cuts = CHOSEN[name]
    source = READS / f"{name}Vox{take}.wav"
    cue = source.with_suffix(".json")
    if source.resolve() != source or cue.resolve() != cue:
        raise ValueError("No redirected performances")
    meta = json.loads(cue.read_text())
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    text, note = BEATS[name]
    if (not meta.get("original") or meta["script"] != text or meta["direction"] != note
            or digest != meta["sha256"] or not digest.startswith(signature)
            or meta["model"] != "Vox" or meta["rate"] != 48000):
        raise ValueError("Review a new take before editing " + name)
    raw, hz = sf.read(source)
    voice.speech_bounds(raw, hz)
    if hz != 48000:
        raise ValueError("Unexpected casting rate")
    x = tighten(raw, hz, cuts)
    # Retain a little air above the intercom band. Do not add a gate over
    # breaths or a click at the end of every line.
    # Only Wren is on the radio. The others stand at the door.
    if name not in VOICES:
        narrow = signal.sosfilt(signal.butter(2, [150, 6100], btype="bandpass", fs=hz, output="sos"), x)
        x = .23*x + .77*narrow
    x = signal.resample_poly(x, 1000, speed)
    pcm = voice.prepare(x, hz)
    if name == 'HillHeard':
        click = np.rint(key_click(voice.RATE) * 9000).astype('<i2')
        pcm = np.r_[np.zeros(voice.RATE // 40, '<i2'), click, pcm[voice.RATE // 25:]]
    if name in ENDED:
        # Cut in the middle of the word, with only enough of an edge to be free of a click of our own.
        pcm = pcm[:round(ENDED[name] * voice.RATE)].copy()
        edge = voice.RATE // 250
        pcm[-edge:] = np.rint(pcm[-edge:] * np.linspace(1, 0, edge)).astype('<i2')
        pcm = np.r_[pcm, np.zeros(voice.RATE // 14, '<i2')]
    voice.inspect_pcm(pcm, shortest(name))
    return pcm


def main():
    if OUT.resolve() != OUT or WORK.resolve() != WORK or set(CHOSEN) != set(BEATS):
        raise ValueError("Unexpected voice directory or incomplete cast")
    with tempfile.TemporaryDirectory(dir=WORK) as temp:
        voice.use_scratch(Path(temp))
        for name in BEATS:
            voice.write_checked(Path(temp) / (name + ".wav"), direct(name), shortest(name))
        OUT.mkdir(exist_ok=True)
        for name in BEATS:
            path = Path(temp) / (name + ".wav")
            dest = OUT / path.name
            if dest.exists() and (dest.resolve() != dest or dest.read_bytes() != path.read_bytes()):
                raise FileExistsError("Check the current selection before replacing " + name)
        for name in BEATS:
            path = Path(temp) / (name + ".wav")
            if not (OUT / path.name).exists():
                path.rename(OUT / path.name)


if __name__ == "__main__":
    main()
