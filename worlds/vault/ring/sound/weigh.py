"""weigh.py: measures every take the way the ring announcer of 1953 was measured: how long, how high, how steady, how much of it is held notes.
He held 0.45 to 0.8 of the time, near 270 Hz, and stayed within two or three half tones until a thought was over."""
from pathlib import Path

import numpy as np
import soundfile
from scipy.signal import resample_poly

from lines import LINES

RATE, HOP, WIN = 8000, 400, 480
LAGS = np.arange(18, 115)


def pitches(sound):
    """Loudness and pitch twenty times a second, 0 where there is no note."""
    rows = []
    for i in range(0, len(sound) - WIN - LAGS[-1], HOP):
        here = sound[i:i + WIN]
        there = np.stack([sound[i + lag:i + lag + WIN] for lag in LAGS])
        alike = there @ here / np.sqrt((here ** 2).sum() * (there ** 2).sum(1) + 1e-9)
        best = int(np.argmax(alike > alike.max() - .02))
        rows.append((np.sqrt((here ** 2).mean()), RATE / LAGS[best] if alike[best] > .72 else 0))
    return np.array(rows)


def weigh(path):
    sound, rate = soundfile.read(path)
    rows = pitches(resample_poly(sound, RATE, rate))
    loud = rows[:, 0] > .06 * rows[:, 0].max()
    first, last = np.flatnonzero(loud)[[0, -1]]
    rows, loud = rows[first:last + 1], loud[first:last + 1]
    notes = rows[loud & (rows[:, 1] > 0), 1]
    if not len(notes):
        return len(rows) / 20, 0, 0, 0, 0
    wide = 12 * np.log2(np.percentile(notes, 85) / np.percentile(notes, 15))
    return len(rows) / 20, np.median(notes), notes.max(), wide, len(notes) / len(rows)


if __name__ == '__main__':
    for path in sorted((Path(__file__).parent / 'voice').glob('*.wav')):
        name = path.stem[:-2]
        long, middle, top, wide, held = weigh(path)
        print(f'{path.stem:20} {LINES[name][0] if name in LINES else "old":10} {long:4.1f} s  middle {middle:4.0f}  top {top:4.0f}  spread {wide:4.1f}  held {held:.2f}')
