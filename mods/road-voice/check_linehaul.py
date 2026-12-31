"""Check the original 24 s Linehaul cue against a 22–24 s in-cab take.

python -B check_linehaul.py Linehaul.wav FirstLight.mp4

No exports. All positions are zero-based 24 fps movie frames. Positive delay
means the master plays later in the take. The last three score seconds decay
under the engine, so only the first 21 s anchor the clock. The whole decoded
mix is checked for holes, clicks and full-scale runs. This cannot establish
lip sync, visual timing or whether a transient sounds good.
"""
import argparse
from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess
import wave

import numpy as np

from check_take import RATE, analysis_rate, require


FPS = 24
FRAME = RATE // FPS
HZ = 8000  # check_take.analysis_rate
BLOCK = RATE // 500  # 2 ms


def local(path, suffix, limit):
    path = Path(path).absolute()
    require(path.suffix.lower() == suffix and not path.as_posix().startswith('//')
            and ':' not in str(path)[len(path.drive):] and '..' not in path.parts,
            'Expected a local ' + suffix)
    require(path.resolve() == path and path.is_file() and 0 < path.stat().st_size <= limit,
            'Missing, redirected or oversized ' + suffix)
    return path


def master(path):
    path = local(path, '.wav', 22_000_000)
    require(path.stat().st_size == 44 + 110 * RATE * 4, 'Incomplete Linehaul master')
    with wave.open(str(path), 'rb') as wav:
        require(wav.getparams()[:5] == (2, 2, RATE, 110 * RATE, 'NONE'), 'Wrong Linehaul format')
        raw = wav.readframes(24 * RATE)
        require(len(raw) == 24 * RATE * 4, 'Incomplete opening cue')
    return np.frombuffer(raw, '<i2').reshape(-1, 2).astype(np.float32) / 32768


def decode(path):
    # Read only the audio. Do not resample, normalize, or extend the tail with AAC padding.
    path = local(path, '.mp4', 250_000_000)
    source = ['-v', 'error', '-protocol_whitelist', 'file,pipe', '-f', 'mov', '-i', str(path)]
    env = os.environ.copy()
    env.pop('FFREPORT', None)

    def run(*args):
        return subprocess.run(args, check=True, stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=30, env=env).stdout

    probe = json.loads(run('ffprobe', *source, '-show_streams', '-of', 'json'))['streams']
    streams = {s['codec_type']: s for s in probe}
    require(len(probe) == 2 and streams.keys() == {'video', 'audio'}, 'Unexpected tracks')
    video, audio = streams['video'], streams['audio']
    count = int(video['nb_frames'])
    require(Fraction(video['avg_frame_rate']) == FPS and 22 * FPS <= count <= 24 * FPS
            and audio['codec_name'] == 'aac' and audio['channels'] == 2
            and int(audio['sample_rate']) == RATE, 'Expected a 24 fps cab take with stereo 48 kHz AAC')
    for stream in probe:
        require(abs(float(stream['start_time'])) < .001 and abs(float(stream['duration']) - count / FPS) < .002,
                'Check track start or duration')
    raw = run('ffmpeg', '-nostdin', '-xerror', *source, '-map', '0:a:0', '-t', '24', '-f', 'f32le', '-')
    length = count * FRAME
    require(length * 8 <= len(raw) < (length + 1024) * 8 and len(raw) % 8 == 0, 'Incomplete decoded audio')
    return np.frombuffer(raw, '<f4', count=2 * length).reshape(-1, 2)


def match(cue, strip):
    """Peak normalized cross-correlation over complete overlaps only."""
    n = len(cue)
    size = 1 << (len(strip) + n - 2).bit_length()
    product = np.fft.rfft(strip, size) * np.fft.rfft(cue[::-1], size)
    dots = np.fft.irfft(product, size)[n - 1:len(strip)]
    energy = np.r_[0., np.cumsum(strip ** 2)]
    norm = (energy[n:] - energy[:-n]) * np.sum(cue ** 2)
    scores = dots / np.sqrt(np.maximum(norm, 1e-20))
    at = int(scores.argmax())
    return at, float(scores[at])


def clock(score, mix):
    # A first difference reduces engine rumble and spurious whole-note matches.
    x, y = (np.diff(analysis_rate(s.mean(axis=1), RATE)) for s in (score, mix))
    at, _ = match(x[HZ:21 * HZ], y)
    lag = at - HZ
    require(abs(lag) < HZ, 'No reliable opening clock')
    # Resolve the nearest full-rate sample using the attack around the impact.
    cue, strip = (np.diff(s.mean(axis=1)) for s in (score, mix))
    lo, hi = 19 * RATE, 21 * RATE
    stride = RATE // HZ
    centre = lag * stride
    candidates = range(centre - stride, min(centre + stride, len(strip) - hi) + 1)
    delay = max(candidates, key=lambda d: np.sum(cue[lo:hi] * strip[lo+d:hi+d]))
    # Compare like sampling phases. A half-bin phase difference can suppress
    # the correlation for wideband transients even when the clocks agree.
    lag, phase = divmod(delay, stride)
    y = np.diff(analysis_rate(mix[phase:].mean(axis=1), RATE))
    at, confidence = match(x[HZ:21 * HZ], y)
    require(confidence >= .35 and abs(at - HZ - lag) <= 1, 'No reliable opening clock')
    # Reacquire every quarter second. Flag both a shifted clock and a missing one.
    weak, jumps, errors = [], [], []
    width = HZ // 2
    silent = 0
    for start in range(max(0, -lag), 21 * HZ - width + 1, width // 2):
        # A difference across the last sample may include the next attack.
        # An otherwise silent half second has no independent clock evidence.
        if np.count_nonzero(np.abs(x[start:start+width]) > 1e-6) < 4:
            silent += 1
            continue
        centre = start + lag
        left = max(0, centre - HZ // 5)
        at, similarity = match(x[start:start+width], y[left:centre+width+HZ//5])
        frame = (centre * stride + phase) // FRAME
        error = (left + at - start - lag) * stride
        if similarity < .35:
            weak.append(frame)
        else:
            errors.append(abs(error))
            if abs(error) > RATE * .002:
                jumps.append([frame, error])
    require(errors, 'No confirmed local clock')
    return delay, dict(delaySamples=delay, similarity=round(confidence, 4), windows=len(errors), silentWindows=silent,
                       maxErrorSamples=max(errors), weakFrames=weak, clockJumps=jumps)


def runs(mask, minimum):
    edges = np.flatnonzero(np.diff(np.r_[False, mask, False]))
    return [(int(a), int(b)) for a, b in edges.reshape(-1, 2) if b - a >= minimum]


def inspect(score, mix):
    """Report [channel, frame, ms] holes and [channel, frame, sample count] clips.

    Clock jumps give the first frame of the suspect window and the extra delay
    in 48 kHz samples, measured on the 8 kHz grid. Check the edit around these
    windows. A sharp step is a candidate click, not an audibility verdict.
    """
    require(score.shape == (24 * RATE, 2) and mix.shape == (len(mix), 2)
            and len(mix) % FRAME == 0 and 22 * RATE <= len(mix) <= 24 * RATE
            and np.isfinite(score).all() and np.isfinite(mix).all(), 'Invalid PCM')
    delay, report = clock(score, mix)
    aligned = np.zeros_like(mix)
    start, stop = max(0, delay), min(len(mix), len(score) + delay)
    aligned[start:stop] = score[start-delay:stop-delay]

    def power(samples, step):
        return np.mean(samples[:len(samples)//step*step].reshape(-1, step, 2) ** 2, axis=1)

    # At least 8 ms below -72 dBFS while the same source channel exceeds -50.
    missing = (power(mix, BLOCK) < 10 ** -7.2) & (power(aligned, BLOCK) > 1e-5)
    holes, clips = [], []
    for ch in range(2):
        for a, b in runs(missing[:, ch], 4):
            holes.append([ch, a * BLOCK // FRAME, round((b-a) * BLOCK * 1000 / RATE)])
        # Distinguish an isolated AAC overshoot from sustained hard clipping.
        for sign in (-1, 1):
            for a, b in runs(sign * mix[:, ch] >= .9999, 3):
                clips.append([ch, a // FRAME, b - a])

    # Look for isolated steps after removing the aligned score's own attacks.
    gain = np.sum(mix * aligned, axis=0) / np.maximum(np.sum(aligned ** 2, axis=0), 1e-12)
    residual = mix - aligned * gain
    step = np.diff(residual, axis=0, prepend=residual[:1]).reshape(-1, FRAME, 2)
    threshold = np.maximum(.18, 12 * np.sqrt(np.mean(step ** 2, axis=1)))
    clicks = np.flatnonzero((np.max(np.abs(step), axis=1) > threshold).any(axis=1))
    audible = np.flatnonzero(power(mix, FRAME).mean(axis=1) >= 1e-7)

    def strongest(samples):
        return int(np.argmax(np.abs(np.diff(samples, axis=0))) // 2)

    report.update(frames=len(mix) // FRAME, markerFrame=(round(20.1 * RATE) + delay) / FRAME,
                  masterStepFrame=(strongest(score) + delay) / FRAME, mixStepFrame=strongest(mix) / FRAME,
                  peak=float(np.max(np.abs(mix))), overs=int(np.sum(np.abs(mix) >= 1)),
                  startPeak=float(np.max(np.abs(mix[0]))),
                  quietTailFrame=int(audible[-1]) + 1 if len(audible) else 0,
                  holes=holes, clips=clips, clickFrames=clicks.tolist())
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('score')
    parser.add_argument('movie')
    args = parser.parse_args()
    result = inspect(master(args.score), decode(args.movie))
    print(json.dumps(result))
    if any(result[k] for k in ('clockJumps', 'weakFrames', 'holes', 'clips', 'clickFrames')):
        raise SystemExit(1)
