"""Our own sounds, made by arithmetic: breath and throats, wings and bills, an engine, a sign and the sea.

python -m kit.sounds <folder> [name ...]        writes <name>.wav, one channel, so that the game can place it in the world
"""
import sys
from pathlib import Path

import numpy as np

RATE = 44100


def clock(seconds): return np.arange(int(seconds * RATE)) / RATE
def hiss(seconds, seed): return np.random.default_rng(seed).standard_normal(int(seconds * RATE))


def shaped(sound, *bands, round_=False):
    """Lets bands through: (middle, width in octaves, how loud). ``round_``: the end meets the beginning, for sounds that run on."""
    room = 0 if round_ else RATE // 4
    spectrum = np.fft.rfft(np.r_[sound, np.zeros(room)])
    pitch = np.maximum(np.fft.rfftfreq(len(sound) + room, 1 / RATE), 1)
    spectrum *= sum(loud * np.exp(-(np.log2(pitch / middle) / wide) ** 2) for middle, wide, loud in bands)
    return np.fft.irfft(spectrum, len(sound) + room)[:len(sound)]


def envelope(t, *points):
    """Loudness along time: (second, loudness) with straight ways between."""
    return np.interp(t, *zip(*points))


def wander(seconds, often, seed):
    """A slow drift between -1 and 1."""
    chance = np.random.default_rng(seed).uniform(-1, 1, int(seconds * often) + 3)
    t = clock(seconds) * often
    n, part = t.astype(int), t % 1
    part = part * part * (3 - 2 * part)
    return chance[n] * (1 - part) + chance[n + 1] * part


def throat(pitch, sharp, seed, trembling=.02):
    """Folds that beat ``pitch`` times a second (a row of values): a pulse for every beat, never two alike."""
    seconds = len(pitch) / RATE
    beat = np.cumsum(pitch * (1 + trembling * wander(seconds, 60, seed))) / RATE
    luck = np.random.default_rng(seed + 1).uniform(.65, 1, int(beat[-1]) + 2)
    return np.exp(-(beat % 1) * sharp) * luck[beat.astype(int)] - 1 / sharp


def room(sound, seconds, loud, seed, dull=1200):
    """What comes back from the walls and the water."""
    tail = shaped(hiss(seconds, seed) * np.exp(-clock(seconds) * 6 / seconds), (dull, 1.6, 1.))
    tail /= np.sqrt((tail ** 2).sum())
    long = len(sound) + len(tail)
    back = np.fft.irfft(np.fft.rfft(sound, long) * np.fft.rfft(tail, long), long)
    return np.r_[sound, np.zeros(len(tail))] + loud * back


def bellow(low=1., seconds=2.6, seed=3):
    """A gator calls: a growl far below, felt more than heard, that opens and closes like a door."""
    t = clock(seconds)
    pitch = low * envelope(t, (0, 38), (.5, 56), (1.5, 50), (seconds, 30))
    voice = throat(pitch, 5, seed, .06)
    dark, open_ = shaped(voice, (75 * low, .8, 1.), (190 * low, .5, .5)), shaped(voice, (150 * low, .6, 1.), (420 * low, .5, .8), (950 * low, .5, .3))
    mouth = envelope(t, (0, 0), (.6, 1), (1.4, .8), (seconds, 0))
    breath = shaped(hiss(seconds, seed + 5), (600, 1., .10)) * mouth
    loud = envelope(t, (0, 0), (.25, .8), (.9, 1), (1.7, .7), (seconds, 0))
    return room(np.tanh(2.2 * (dark * (1 - .6 * mouth) + open_ * mouth) + breath) * loud, .9, .35, seed + 9, 500)


def gator_hiss(seconds=1.3, seed=11):
    t = clock(seconds)
    air = shaped(hiss(seconds, seed), (1500, .7, 1.), (3800, .6, .7), (420, .7, .35))
    rattle = 1 + .35 * throat(np.full(len(t), 31.), 4, seed + 2, .2)
    return air * rattle * envelope(t, (0, 0), (.12, .9), (.5, 1), (.9, .6), (seconds, 0))


def snap(seed=21, heavy=1.):
    """Jaws that shut: bone on bone, and the hollow of the mouth behind it."""
    t = clock(.45)
    crack = shaped(hiss(.45, seed), (2600 / heavy, 1., 1.), (900 / heavy, .7, 1.2)) * np.exp(-t * 85)
    hollow = np.sin(2 * np.pi * np.cumsum(120 / heavy + 90 * np.exp(-t * 40)) / RATE) * np.exp(-t * 22) * 2.2
    teeth = sum(np.roll(crack, int(RATE * at)) * loud for at, loud in ((.011, .5), (.019, .35)))
    return room(np.tanh(crack + teeth + hollow), .35, .2, seed + 1)


def bill(seed=31, times=3):
    """A pelican claps its bill: hollow, dry, a bit silly."""
    out, chance = np.zeros(int(RATE * (.25 + times * .13))), np.random.default_rng(seed)
    for n in range(times):
        t = clock(.12)
        clap = sum(loud * np.sin(2 * np.pi * pitch * t * chance.uniform(.96, 1.04)) * np.exp(-t * fade) for pitch, fade, loud in ((610, 60, 1.), (1370, 85, .7), (2480, 120, .4)))
        clap += shaped(hiss(.12, seed + n), (2200, 1., .8)) * np.exp(-t * 160)
        at = int(RATE * (n * .115 + chance.uniform(0, .015)))
        out[at:at + len(clap)] += clap * chance.uniform(.7, 1)
    return room(out, .3, .15, seed + 9, 1800)


def croak(seed=41, seconds=.75):
    """The rude noise of a pelican that has something of yours."""
    t = clock(seconds)
    voice = throat(envelope(t, (0, 95), (.2, 135), (seconds, 70)), 9, seed, .16)
    return shaped(voice, (480, .4, 1.), (1150, .35, .9), (2500, .4, .35)) * envelope(t, (0, 0), (.04, 1), (.3, .8), (.36, .3), (.42, .9), (seconds, 0))


def wing(seed=51, seconds=.42):
    """One beat of big wings."""
    t = clock(seconds)
    push = shaped(hiss(seconds, seed), (170, .9, 1.), (650, .8, .5), (2600, .9, .14))
    return push * np.sin(np.pi * np.clip(t / seconds, 0, 1) ** .55) ** 3


def honk(seed=61, seconds=.55, high=1.):
    """A flamingo out of the fog: a goose with a cracked reed, and a second voice that does not quite agree."""
    t = clock(seconds)
    pitch = high * envelope(t, (0, 290), (.08, 415), (.3, 380), (seconds, 250))
    voice = throat(pitch, 7, seed, .05) + .55 * throat(pitch * 1.057, 7, seed + 3, .08)
    return room(shaped(voice, (820 * high, .35, 1.), (1650 * high, .3, .9), (3100, .4, .35)) * envelope(t, (0, 0), (.03, 1), (seconds * .6, .8), (seconds, 0)), 1.4, .45, seed + 6, 900)


def splash(seed=71, seconds=1.5):
    t, chance = clock(seconds), np.random.default_rng(seed)
    water = shaped(hiss(seconds, seed), (420, 1.2, 1.), (1900, 1.1, .5)) * (envelope(t, (0, 0), (.03, 1), (.25, .35), (seconds, 0)))
    for _ in range(46):                                                    # drops fall back
        at, long = chance.uniform(.12, seconds - .1), chance.uniform(.012, .04)
        d = clock(long)
        drop = np.sin(2 * np.pi * np.cumsum(chance.uniform(500, 1700) * (1 + 9 * d)) / RATE) * np.exp(-d * 4 / long) * chance.uniform(.03, .14)
        water[int(at * RATE):int(at * RATE) + len(d)] += drop
    return water


def engine(turns=11., seconds=4., seed=81):
    """The airboat's flat six and its propeller, without beginning or end. ``turns``: of the shaft in a second."""
    turns = round(turns * seconds) / seconds
    t = clock(seconds)
    chance = np.random.default_rng(seed)
    out = np.zeros(len(t))
    firing = np.exp(-clock(.05) * 95) * np.sin(2 * np.pi * 82 * clock(.05))
    strength = chance.uniform(.65, 1, 6)
    for n in range(round(turns * 3 * seconds)):                            # three cylinders fire on every turn
        at = int((n + chance.uniform(-.05, .05)) / (turns * 3) * RATE)
        where = (at + np.arange(len(firing))) % len(out)
        out[where] += firing * strength[n % 6] * chance.uniform(.85, 1.1)
    out = np.tanh(out * 1.6)
    blade = .5 + .5 * np.cos(2 * np.pi * turns * 2 * t)
    wind = shaped(hiss(seconds, seed + 1), (260, 1., 1.), (1200, 1.2, .4), round_=True)
    metal = shaped(hiss(seconds, seed + 2), (2900, .3, .35), (4300, .2, .2), round_=True) * (.4 + .6 * blade ** 3)
    return shaped(out, (95, .9, 1.), (330, .9, .7), (1000, .8, .2), round_=True) * 1.5 + wind / wind.std() * (.10 + .20 * blade ** 2) + metal / metal.std() * .035


def buzz(seconds=3., seed=91):
    """Neon and its tired transformer: 120 beats a second and all that follows them."""
    t = clock(seconds)
    hum = sum(loud * np.sin(2 * np.pi * 120 * n * t + n * n) for n, loud in ((1, 1.), (2, .6), (3, .34), (4, .3), (6, .16), (9, .10), (14, .06), (21, .04)))
    spit = shaped(hiss(seconds, seed), (6500, .5, 1.), round_=True) * np.clip(np.cos(2 * np.pi * 120 * t), 0, 1) ** 6
    return hum * .5 + spit / spit.std() * .06


def strike(seed=95, seconds=1.1):
    """The sign tries to come on: three clicks and a hum that catches."""
    t, out = clock(seconds), np.zeros(int(seconds * RATE))
    for at, loud in ((.02, 1.), (.19, .6), (.43, .9)):
        c = clock(.06)
        out[int(at * RATE):int(at * RATE) + len(c)] += (shaped(hiss(.06, seed + int(at * 100)), (3800, .9, 1.)) * np.exp(-c * 130) + .5 * np.sin(2 * np.pi * 900 * c) * np.exp(-c * 90)) * loud
    lit = envelope(t, (0, 0), (.03, .8), (.09, 0), (.19, 0), (.2, .7), (.3, 0), (.43, 0), (.45, 1), (.9, .5), (seconds, 0))
    return out + buzz(seconds, seed)[:len(out)] * lit * .5


def sea(seconds=9., seed=101):
    """Black water against walls, without beginning or end."""
    t = clock(seconds)
    swell = sum((.5 + .5 * np.cos(2 * np.pi * (n * t / seconds + part))) ** 3 for n, part in ((2, .1), (3, .55), (5, .8))) / 3
    low = shaped(hiss(seconds, seed), (140, 1.2, 1.), (420, .9, .5), round_=True)
    lap = shaped(hiss(seconds, seed + 1), (900, .9, 1.), (2400, .8, .3), round_=True) * swell ** 2
    return low / low.std() * (.25 + .5 * swell) + lap / lap.std() * .16


def deep(seconds=6., seed=111):
    """Old Glory goes by: hardly a sound, only something very big that moves the sea."""
    t = clock(seconds)
    push = shaped(hiss(seconds, seed), (52, .6, 1.), (130, .7, .35))
    groan = shaped(throat(envelope(t, (0, 21), (3, 29), (seconds, 18)), 3, seed + 1, .1), (62, .7, 1.), (170, .5, .3))
    return push / push.std() * envelope(t, (0, 0), (2.4, 1), (seconds, 0)) * .5 + groan / groan.std() * envelope(t, (0, 0), (1.6, 0), (3, .8), (seconds, 0)) * .5


def frogs(seconds=12., seed=131):
    """The swamp in the evening: crickets that beat against each other, small frogs near and large ones far away. It runs on."""
    t = clock(seconds)
    whole = lambda speed: round(speed * seconds) / seconds                 # so many beats that the end meets the beginning
    chirps = sum(np.sin(2 * np.pi * whole(pitch) * t) * np.clip(np.sin(2 * np.pi * whole(beat) * t + n), 0, 1) ** 3 * (.6 + .4 * np.sin(2 * np.pi * whole(slow) * t + 2 * n)) * loud
                 for n, (pitch, beat, slow, loud) in enumerate(((4310, 17.2, .17, .5), (4720, 21.4, .25, .4), (3890, 13.1, .33, .35), (5230, 33., .42, .22))))
    out = shaped(hiss(seconds, seed), (4600, .5, 1.), (260, 1., .5), round_=True) * .35 + .16 * chirps
    chance = np.random.default_rng(seed + 1)
    def call(sound, at, loud):
        out[(int(at * RATE) + np.arange(len(sound))) % len(out)] += sound / np.abs(sound).max() * loud
    for _ in range(26):                                                    # peepers
        c = clock(chance.uniform(.10, .16))
        call(np.sin(2 * np.pi * np.cumsum(chance.uniform(2350, 2950) * (1 + 1.1 * c)) / RATE) * np.clip(np.sin(np.pi * c / c[-1]), 0, 1) ** .7, chance.uniform(0, seconds), chance.uniform(.10, .5))
    for _ in range(7):                                                     # bullfrogs
        long = chance.uniform(.5, .8)
        c = clock(long)
        low = shaped(throat(envelope(c, (0, 84), (.2, 104), (long, 92)), 6, seed + _, .03), (210, .5, 1.), (640, .4, .35)) * np.clip(np.sin(np.pi * c / long), 0, 1) ** .6
        call(room(low, 1.4, .5, seed + 40 + _), chance.uniform(0, seconds), chance.uniform(.25, .8))
    return out


def static(seconds=2.4, seed=121):
    """The radio dies: a crackle that breaks off."""
    t = clock(seconds)
    gaps = (wander(seconds, 23, seed) > -.25) * envelope(t, (0, 1), (1.3, .9), (1.5, .4), (1.9, .7), (1.92, 0), (seconds, 0))
    whistle = np.sin(2 * np.pi * np.cumsum(1500 + 700 * wander(seconds, 5, seed + 1)) / RATE) * .25
    return (shaped(hiss(seconds, seed + 2), (1700, .9, 1.)) * 2 + whistle) * gaps


# name: (how it is made, how loud its peak is)
SOUNDS = {
    'gator_bellow': (bellow, .9), 'gator_bellow2': (lambda: bellow(1.12, 2., 7), .85), 'gator_hiss1': (gator_hiss, .6), 'gator_hiss2': (lambda: gator_hiss(.9, 14), .6),
    'gator_snap1': (snap, .9), 'gator_snap2': (lambda: snap(25, 1.15), .9), 'glory_bellow': (lambda: bellow(.6, 4.4, 17), .95), 'glory_deep': (deep, .8),
    'pelican_bill1': (bill, .7), 'pelican_bill2': (lambda: bill(36, 5), .7), 'pelican_croak1': (croak, .7), 'pelican_croak2': (lambda: croak(46, .5), .7), 'pelican_wing1': (wing, .55), 'pelican_wing2': (lambda: wing(55, .5), .55),
    'flamingo_honk1': (honk, .75), 'flamingo_honk2': (lambda: honk(66, .4, 1.13), .75), 'flamingo_honk3': (lambda: honk(68, .8, .88), .75),
    'splash1': (splash, .7), 'splash2': (lambda: splash(77, 1.), .6), 'boat_idle': (engine, .7), 'boat_run': (lambda: engine(31., 4., 85), .85),
    'sign_buzz': (buzz, .4), 'sign_strike': (strike, .7), 'sea': (sea, .5), 'swamp': (frogs, .5), 'radio_dies': (static, .6)}


def write(folder, name):
    import soundfile
    make, peak = SOUNDS[name]
    sound = make()
    sound = sound - sound.mean()
    if name not in ('boat_idle', 'boat_run', 'sign_buzz', 'sea', 'swamp'):          # these run on; the others end softly
        end = RATE // 50
        sound[-end:] *= np.linspace(1, 0, end)
    soundfile.write(Path(folder) / f'{name}.wav', sound / np.abs(sound).max() * peak, RATE, subtype='PCM_16')
    return name, len(sound) / RATE, np.sqrt((sound ** 2).mean()) / np.abs(sound).max(), abs(sound[0] - sound[-1]) / np.abs(sound).max()


if __name__ == '__main__':
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[2:] or SOUNDS: print('{}: {:.2f} s, level {:.2f}, seam {:.3f}'.format(*write(out, name)))
