"""The takes of the voice model, made fit to be heard: which one is taken, how long a name is held, and through what each of them speaks."""
import subprocess
from functools import cache
from math import gcd
from pathlib import Path

import numpy as np
import soundfile
from scipy.signal import resample_poly

import sounds as s
from lines import LINES
from weigh import weigh

HERE, RATE = Path(__file__).parent, s.RATE

# How many seconds the strongest vowel of a call is held: nobody but a ring announcer speaks like this.
HELD = dict(agnes_name=1.25, deacon_name=1.4, wick_name=1.2, pleasant_name=1.1, ladies=.6, resolve=.6, round2=.5, round3=.3, conclude=.4, denied=.5, sold=.3, closes=.5, childhood=.45,
            reconciled=.5, goodbye=.7, leaves=.6)
# Where the measure alone picks badly: the take whose words are clearest.
CHOSEN = dict(agnes_name=7, deacon_name=2, wick_name=4, pleasant_name=3, ladies=0, goodbye=0, leaves=0, nobody=2, big0=2, big1=1, big2=1, big3=0, big4=1, row0=0, row1=0,
              nearly0=0, nearly1=0, ten=0, sold=1, closes=2, agnes_is1=2, deacon_is1=1, wick_is1=2, pleasant_is1=0, agnes_down1=1, deacon_down1=2, wick_down0=0,
              pleasant_down0=1, pleasant_down1=2, agnes_special0=1, agnes_special1=1, deacon_special1=2, wick_special1=0, pleasant_special0=1, pleasant_special1=2)
WANTED = 267                                                                # how high the announcer of 1953 stood while he called


def takes_of(name):
    return sorted((HERE / 'voice').glob(f'{name}-?.wav'))


@cache
def best(name):
    """Of an announcer's takes the one that comes nearest to a chant; of everybody else's the middle one by length."""
    if name in CHOSEN:
        return HERE / 'voice' / f'{name}-{CHOSEN[name]}.wav'
    takes = takes_of(name)
    if LINES[name][0] != 'caller':
        return sorted(takes, key=lambda take: soundfile.info(take).duration)[len(takes) // 2]

    def away(take):
        _, middle, _, wide, held = weigh(take)
        return abs(12 * np.log2(max(middle, 1) / WANTED)) + .3 * wide - 6 * held
    return min(takes, key=away)


def slower(sound, times):
    """The stretcher swallows the end of whatever it gets, so it gets half a second more on both sides."""
    more = np.pad(sound, RATE // 2, 'reflect')
    done = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'f64le', '-ar', str(RATE), '-ac', '1', '-i', '-', '-af',
                           f'rubberband=tempo={1 / times:.4f}:formant=preserved:transients=smooth:window=long', '-f', 'f64le', '-'],
                          input=more.astype('f8').tobytes(), capture_output=True, check=True)
    begins = int(RATE // 2 * times)
    return np.frombuffer(done.stdout, 'f8')[begins:begins + int(len(sound) * times)]


def joined(*parts, over=int(.012 * RATE)):
    whole = parts[0]
    ramp = np.linspace(0, 1, over)
    for part in parts[1:]:
        whole = np.concatenate([whole[:-over], whole[-over:] * (1 - ramp) + part[:over] * ramp, part[over:]])
    return whole


def holding(sound, long):
    """Stretches the strongest vowel of the last word, and leaves everything round it alone."""
    level = np.sqrt(np.convolve(sound ** 2, np.ones(1920) / 1920, 'same'))
    late = len(sound) * 2 // 5
    top = late + int(np.argmax(level[late:]))
    soft = np.flatnonzero(level < .6 * level[top])
    begins = max(soft[soft < top], default=0)
    ends = min(soft[soft > top], default=len(sound) - 1)
    edge = (ends - begins) // 5
    begins, ends = begins + edge, ends - edge
    over = int(.012 * RATE)
    if ends - begins < .05 * RATE:
        return sound
    vowel = slower(sound[begins - over:ends + over], max(1, long * RATE / (ends - begins)))
    return joined(sound[:begins], vowel, sound[ends:])


def opened(take):
    sound, rate = soundfile.read(take)
    common = gcd(RATE, rate)
    return trimmed(resample_poly(sound, RATE // common, rate // common))


@cache
def read(name):
    sound = opened(best(name))
    return holding(sound, HELD[name]) if name in HELD else sound


def trimmed(sound):
    loud = np.flatnonzero(np.abs(sound) > .03 * np.abs(sound).max())
    return sound[max(0, loud[0] - 400):loud[-1] + 2400]


def even(sound, level=.17):
    """Quiet words come up to the loud ones, and every line is as loud as the next."""
    power = np.sqrt(np.convolve(sound ** 2, np.ones(4800) / 4800)[2400:2400 + len(sound)])          # a cry can be shorter than what it is measured by
    power += .02
    sound = sound / power ** .45
    return sound * level / np.sqrt((sound[np.abs(sound) > .05 * np.abs(sound).max()] ** 2).mean())


def ringside(sound):
    """A large voice in an old microphone, and a hall that gives it back."""
    rich = s.driven(s.band(even(sound + .35 * s.band(sound, 120, 420), .24), 130, 6500), 1.5) * .7
    echo = np.zeros(len(rich) + int(.62 * RATE))
    for late, strength in ((0, 1), (.13, .20), (.27, .13), (.41, .08), (.60, .04)):
        i = int(late * RATE)
        echo[i:i + len(rich)] += (rich if not late else s.band(rich, 200, 2600)) * strength
    return s.far(echo, .16, .9)


def loudspeaker(sound):
    """RobCo's own, a hand wide and older than everybody in the room."""
    thin = s.driven(s.band(s.band(even(sound, .3), 420, 3300), 420, 3300), 3)
    click = s.band(s.noise(.03), 600, 4000) * s.fades(.03, .005)
    return s.far(np.concatenate([click * .3, np.zeros(1200), thin * .45, click * .3]), .3, .4)


def close(sound):
    return s.far(even(sound, .2), .22, .4)


THROUGH = dict(caller=ringside, committee=loudspeaker)


def shouts(name):
    """The single cries of a line that is nothing but cries, out of all its takes."""
    return [cry for take in takes_of(name) for cry in cries(opened(take))]


def cries(sound):
    loud = np.convolve(np.abs(sound), np.ones(2400) / 2400, 'same') > .06 * np.abs(sound).max()
    edges = np.flatnonzero(np.diff(np.r_[0, loud.astype(int), 0]))
    return [close(sound[a:b]) for a, b in zip(edges[::2], edges[1::2]) if .08 * RATE < b - a < .9 * RATE]
