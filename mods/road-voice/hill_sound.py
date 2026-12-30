"""The long sound of the last hill, and the truck's door. Everything is computed, nothing is a recording.

HillBed begins with the blow and carries across every change of place: a second of ringing, the truck idling and a dog far below,
one shot, earth from below, a second of nothing, a shovel from the other side, one breath. begin/HillCross.txt runs by its seconds.
"""
import numpy as np

from mechanical import RATE, TAU, clack, clock, envelope

LONG = 21.7
SHOT, THROWS, NOTHING, DIGS, BREATH = 12.7, (14.6, 15.8, 16.9), (17.7, 18.7), (18.85, 19.5, 20.12), 20.7
BARKS = (3.1, 3.42, 6.8, 7.1, 7.52, 10.9, 11.24)


def band(sound, low, high, steep=2):
    """Only what lies between two pitches, with soft edges."""
    freq = np.maximum(np.fft.rfftfreq(sound.size, 1 / RATE), .1)
    gain = 1 / np.sqrt((1 + (low / freq) ** (2 * steep)) * (1 + (freq / high) ** (2 * steep)))
    return np.fft.irfft(np.fft.rfft(sound) * gain, sound.size)


def noise(rng, t, low, high):
    sound = band(rng.standard_normal(t.size), low, high)
    return sound / sound.std()


def local(t, start, end, make):
    """Work out only the part of the long sound that a short event needs."""
    sound, part = np.zeros_like(t), slice(round(start * RATE), round(end * RATE))
    sound[part] = make(t[part])
    return sound


def after(t, at):
    """Seconds since ``at``, and where that has come."""
    return np.maximum(0., t - at), t >= at


def blow(t, rng):
    """The lamp goes, then the one who holds it."""
    age, on = after(t, 0)
    sound = 1.5 * noise(rng, t, 1800, 9000) * np.exp(-age / .035)
    for _ in range(46):
        since, now = after(t, rng.uniform(.0, .42) ** 1.5 * 1.6)
        sound += now * rng.uniform(.05, .28) * np.sin(TAU * rng.uniform(2300, 8200) * since) * np.exp(-since / rng.uniform(.012, .07))
    since, now = after(t, .07)
    sound += now * 2.6 * np.sin(TAU * (54 * since + 5 * (1 - np.exp(-since / .03)))) * np.exp(-since / .11)
    sound += now * 1.1 * noise(rng, t, 120, 900) * np.exp(-since / .045)
    # What is left in the ears.
    ears = np.sin(TAU * 3180 * t) + .6 * np.sin(TAU * 3895 * t + .4)
    return sound + .11 * ears * envelope(t, .1, 1.8, .14) * np.exp(-t / .8)


def idle(t, rng):
    """Seventy-seven, forty steps behind: a slow diesel that nobody turned off."""
    crank = 10.4 * t + .05 * np.sin(TAU * .7 * t) + .02 * np.sin(TAU * 2.3 * t)
    fire = 3 * crank
    pulse = np.exp(-6 * (fire % 1)) * np.sin(TAU * (fire % 1) * 1.3)
    rough = 1 + .22 * np.sin(TAU * crank / 2) + .1 * np.sin(TAU * crank)
    engine = pulse * rough + .35 * np.sin(TAU * fire) + .16 * noise(rng, t, 200, 1400) * (.4 + pulse)
    return band(engine, 38, 1500, 1)


def dog(t, rng, barks):
    """Two hundred metres down the hill, with the hill answering."""
    sound = np.zeros_like(t)
    for at in barks:
        since, now = after(t, at)
        long = rng.uniform(.13, .19)
        pitch = 470 * (1 + .25 * np.sin(np.pi * np.clip(since / long, 0, 1)) - .5 * np.clip(since / long, 0, 1) ** 2)
        phase = TAU * np.cumsum(pitch * now) / RATE
        voice = sum(np.sin(k * phase) * w for k, w in ((1, .5), (2, 1.), (3, .8), (4, .35), (5, .2)))
        voice += .8 * noise(rng, t, 600, 2400)
        sound += now * voice * envelope(t, at, at + long, .02)
    sound = band(sound, 350, 1700)
    for late, much in ((.21, .3), (.47, .16)):
        sound = sound + much * np.roll(sound, round(late * RATE))
    return sound


def shot(t, rng):
    since, now = after(t, SHOT)
    crack = noise(rng, t, 700, 12000) * np.exp(-since / .009) * 3.2
    body = noise(rng, t, 60, 700) * np.exp(-since / .07) * 1.9 + 2.2 * np.sin(TAU * 71 * since) * np.exp(-since / .06)
    return now * (crack + body) * (since < .5) * np.clip((.5 - since) / .2, 0, 1)


def earth(t, rng, at, high):
    """One shovel of it, landing on the listener. ``high``: how much treble there still is."""
    since, now = after(t, at)
    fall = noise(rng, t, 80, 3000) * np.exp(-since / .16)
    for _ in range(34):
        late, there = after(t, at + rng.gamma(1.6, .09))
        fall += there * rng.uniform(.2, 1.1) * noise_of(rng, t, late) * np.exp(-late / rng.uniform(.004, .02))
    fall *= now
    return band(fall, 45, high, 3) * 1.1 + now * 1.6 * np.sin(TAU * 52 * since) * np.exp(-since / .075)


def noise_of(rng, t, late):
    """A cheap grain: a knock of its own pitch."""
    return np.sin(TAU * rng.uniform(160, 2600) * late + rng.uniform(0, TAU))


def dig(t, rng, at, near, cloth):
    """A blade from the other side. It comes nearer, and the last one is not earth any more."""
    scrape = noise(rng, t, 900 + 500 * near, 3500 + 5200 * near) * envelope(t, at, at + .34, .09)
    grit = .5 + .5 * np.sign(np.sin(TAU * 61 * t + 3 * np.sin(TAU * 7 * t)))
    sound = scrape * (.35 + .65 * grit) * (.45 + .5 * near)
    for k in range(5):
        sound += .3 * clack(t, noise(rng, t, 1500, 7000), at + .05 + .055 * k + rng.uniform(0, .02), rng.uniform(1900, 3400), .014) * near
    if cloth:
        since, now = after(t, at + .3)
        sound += now * (1.3 * noise(rng, t, 90, 620) * np.exp(-since / .05) + .5 * noise(rng, t, 1200, 4200) * envelope(t, at + .32, at + .52, .07))
    else:
        since, now = after(t, at + .42)
        sound += now * .5 * noise(rng, t, 200, 2600) * np.exp(-since / .06)
    return sound


def breath(t, rng):
    """In, as if for the first time."""
    air = sum(w * noise(rng, t, f * .82, f * 1.22) for f, w in ((620, .55), (1350, 1.), (2700, .8), (4300, .35)))
    rise = np.clip((t - BREATH) / .78, 0, 1)
    throat = np.clip(np.sin(TAU * 74 * t + 2 * np.sin(TAU * 9 * t)), 0, 1) * .5 + .6
    shape = rise ** 1.4 * np.clip((LONG - .06 - t) / .12, 0, 1) * (t >= BREATH)
    return air * throat * shape


def bed():
    rng = np.random.default_rng(7712)
    t = clock(LONG)
    here = np.clip((t - 1.) / 1.4, 0, 1) * (t < SHOT)
    wind = noise(rng, t, 110, 620) * (.6 + .4 * np.sin(TAU * .13 * t + 1) * np.sin(TAU * .31 * t))
    sound = .5 * local(t, 0, 2.6, lambda s: blow(s, rng)) + here * (.17 * idle(t, rng) + .035 * wind + .05 * dog(t, rng, BARKS))
    sound += .62 * local(t, SHOT, SHOT + .6, lambda s: shot(s, rng))
    # From below: the same night with the lid closing.
    under = (t > 13.6) & (t < NOTHING[0])
    below = np.zeros_like(t)
    for at, high, near in zip(THROWS, (2600, 950, 380), (.34, .36, .38)):
        below += near * local(t, at - .1, min(at + 1.6, NOTHING[0]), lambda s: earth(s, rng, at, high))
    lid = .10 * band(wind, 60, 420) + .22 * band(dog(t, rng, (14.05, 15.2, 16.3)), 90, 430, 3)
    closing = envelope(t, 13.6, NOTHING[0], .1)
    sound += under * (below * np.clip((NOTHING[0] - t) / .1, 0, 1) + lid * closing * np.clip((17.4 - t) / 2.6, .12, 1))
    for k, at in enumerate(DIGS):
        sound += .16 * local(t, at - .1, at + .85, lambda s: dig(s, rng, at, (k + 1) / 3, k == 2)) * (t > NOTHING[1])
    sound += .17 * local(t, BREATH, LONG, lambda s: breath(s, rng))
    sound[(t >= NOTHING[0]) & (t < NOTHING[1])] = 0
    return sound


def door():
    """The handle, the latch, and a hinge that has carried that door for a long time."""
    rng = np.random.default_rng(7713)
    t = clock(1.2)
    steel, sheet = noise(rng, t, 1500, 7000), noise(rng, t, 130, 900)
    sound = .5 * clack(t, steel, .02, 760, .02) + .9 * clack(t, sheet, .13, 190, .05) + .6 * clack(t, steel, .142, 1240, .025)
    swing = np.cumsum(150 + 260 * np.clip((t - .24) / .5, 0, 1) + 45 * np.sin(TAU * 6.5 * t)) / RATE
    creak = np.sign(np.sin(TAU * swing)) * .3 + np.sin(TAU * 2.98 * swing) * .5 + np.sin(TAU * 5.1 * swing) * .3
    sound += .34 * band(creak, 380, 3300) * envelope(t, .24, .84, .13) * (.6 + .4 * np.sin(TAU * 23 * t))
    since, now = after(t, .88)
    sound += now * (.9 * np.sin(TAU * 88 * since) + .5 * sheet) * np.exp(-since / .06)
    return sound


def hill():
    """Name and samples between -1 and 1, already at their level."""
    out = {}
    for name, sound, level in (('HillBed', bed(), .93), ('HillDoor', door(), .7)):
        quiet = sound == 0
        sound = np.tanh(1.15 * sound / np.abs(sound).max()) / np.tanh(1.15) * level if name == 'HillDoor' else np.tanh(sound) * level
        sound[quiet] = 0
        edge = np.linspace(0, 1, 240)
        sound[:24] *= edge[::10]
        sound[-240:] *= edge[::-1]
        out[name] = sound
    return out
