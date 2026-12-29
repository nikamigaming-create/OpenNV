"""Every blow, bang and hiss of the film, made from noise and strings of numbers. Nothing in here is recorded or taken from a game."""
import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

RATE = 48000
chance = np.random.default_rng(1957)


def seconds(length):
    return np.arange(int(length * RATE)) / RATE


def noise(length):
    return chance.standard_normal(int(length * RATE))


def band(sound, low, high):
    if low <= 0:
        return sosfilt(butter(2, high, 'low', fs=RATE, output='sos'), sound)
    if high >= RATE / 2:
        return sosfilt(butter(2, low, 'high', fs=RATE, output='sos'), sound)
    return sosfilt(butter(2, (low, high), 'band', fs=RATE, output='sos'), sound)


def fades(length, half):
    """Falls to half its strength every ``half`` seconds."""
    return .5 ** (seconds(length) / half)


def glide(length, begins, ends, half):
    """A tone that sinks from one pitch to another."""
    pitch = ends + (begins - ends) * fades(length, half)
    return np.sin(2 * np.pi * np.cumsum(pitch) / RATE)


def swells(length, peak):
    """Rises until ``peak`` and dies away after it."""
    t = seconds(length)
    return np.where(t < peak, (t / peak) ** 2, np.exp(-(t - peak) * 5 / (length - peak)))


def driven(sound, how):
    return np.tanh(sound * how) / np.tanh(how)


def full(sound, peak=.9):
    return sound * peak / np.abs(sound).max()


def together(length, *parts):
    """Lays (moment, strength, sound) over each other."""
    whole = np.zeros(int(length * RATE))
    for moment, strength, sound in parts:
        at = int(moment * RATE)
        sound = sound[:len(whole) - at]
        whole[at:at + len(sound)] += strength * sound
    return whole


def ringing(length, pitches, half):
    """Something of metal or glass: tones that do not belong together, the high ones die first."""
    t = seconds(length)
    return sum(np.sin(2 * np.pi * p * t + chance.uniform(0, 6)) * .5 ** (t / (half * (pitches[0] / p) ** .6)) / (1 + k * .3)
               for k, p in enumerate(pitches))


def slap(length=.12):
    return band(noise(length), 700, 5200) * fades(length, .014)


def crunch(length=.22):
    """Wood and celery: many small cracks close together."""
    cracks = [(chance.uniform(0, length * .5), chance.uniform(.3, 1), band(noise(.03), chance.uniform(500, 1500), 6500) * fades(.03, .004))
              for _ in range(16)]
    return together(length, *cracks)


def whoosh(length=.3, high=1900):
    return full(band(noise(length), 280, high) * swells(length, length * .55), .5)


def punch(weight=.5):
    """weight 0 is a jab, 1 sends somebody across the room."""
    length = .35 + .75 * weight
    body = glide(length, 190 - 50 * weight, 62 - 26 * weight, .035) * fades(length, .05 + .11 * weight)
    meat = band(noise(length), 90, 750) * fades(length, .03 + .03 * weight)
    parts = [(0, 1.1, body), (0, .8, meat), (0, .9, slap()), (.012, .25 + 1.1 * weight, crunch())]
    return full(driven(together(length, *parts), 2.2 + 1.8 * weight))


def boom(length=2.2):
    """What a big word sounds like when it arrives."""
    deep = glide(length, 120, 31, .08) * fades(length, .42)
    air = band(noise(length), 40, 420) * fades(length, .16)
    crack = band(noise(length), 1200, 9000) * fades(length, .03)
    return full(driven(together(length, (0, 1.3, deep), (0, .8, air), (0, .8, crack)), 3))


def clatter(length=1.5, pieces=34, lights=True):
    """Tin letters that break and fall, with their bulbs."""
    parts = []
    for _ in range(pieces):
        moment = min(chance.exponential(.33), length - .25)
        base = chance.uniform(420, 1700)
        parts.append((moment, chance.uniform(.15, .6), ringing(.22, [base, base * 1.83, base * 2.71, base * 4.1], .035)))
    if lights:
        for _ in range(pieces // 2):
            base = chance.uniform(2900, 7200)
            parts.append((chance.uniform(0, length * .6), chance.uniform(.05, .22), ringing(.2, [base, base * 1.41, base * 1.93], .03)))
    return full(together(length, *parts), .7)


def fall():
    """A whole person arrives on a tiled floor, the heels last."""
    thud = glide(.6, 105, 42, .05) * fades(.6, .09) + .7 * band(noise(.6), 60, 500) * fades(.6, .05)
    return full(driven(together(.9, (0, 1, thud), (.13, .5, thud), (.24, .3, slap()), (.31, .2, slap())), 2))


def vanishes():
    t = seconds(.8)
    shimmer = sum(np.sin(2 * np.pi * (p + p * 1.6 * t) * t) for p in (610, 917, 1390)) * np.sin(2 * np.pi * 31 * t) ** 2
    return full((shimmer + 1.2 * band(noise(.8), 1500, 9000)) * swells(.8, .1), .6)


def returns():
    return full(together(.6, (0, 1, vanishes()[:int(.45 * RATE)][::-1]), (.42, 1.2, punch(.1))), .6)


def cold():
    """The gas bottle: a hiss with a rattle in it."""
    rattle = 1 + .5 * np.sin(2 * np.pi * 23 * seconds(.9))
    return full(band(noise(.9), 2600, 14000) * rattle * swells(.9, .07), .6)


def freezes():
    cracks = [(chance.uniform(0, .7) ** 1.5, chance.uniform(.2, 1), ringing(.3, [p := chance.uniform(1900, 5200), p * 1.37, p * 2.2], .05))
              for _ in range(30)]
    return full(together(1.2, *cracks, (0, .5, band(noise(.5), 3000, 12000) * fades(.5, .06))), .75)


def thaws():
    return full(together(1.3, (0, 1, clatter(1.1, 14)), (0, 1.2, freezes()), (0, 1, punch(.35))), .85)


def steam(length=1.4):
    kettle = band(noise(length), 900, 11000) + .8 * band(noise(length), 120, 600)
    return full(kettle * swells(length, length * .2), .75)


def shot():
    length = 1.6
    crack = band(noise(length), 500, 16000) * fades(length, .012)
    body = band(noise(length), 60, 1100) * fades(length, .05) + glide(length, 210, 48, .03) * fades(length, .08)
    room = band(noise(length), 180, 2600) * fades(length, .2)
    return full(driven(together(length, (0, 2, crack), (0, 1.5, body), (.02, .28, room)), 4), .95)


def stamp():
    """Four hundredweight of rubber stamp, from the ceiling."""
    squash = band(noise(.5), 150, 1400) * swells(.5, .03) * (1 + np.sin(2 * np.pi * 47 * seconds(.5)))
    return full(driven(together(2.8, (0, 1.3, boom(2.6)), (0, 1.1, punch(1)), (.02, .6, squash), (0, .4, ringing(1.6, [96, 171, 263, 410], .3))), 1.8), .97)


def squelch():
    """The stamp leaves the floor, and something stays."""
    t = seconds(.45)
    wet = band(noise(.45), 260, 2100) * np.sin(2 * np.pi * (9 + 40 * t) * t) ** 2 * swells(.45, .3)
    pop = glide(.12, 260, 720, .05) * fades(.12, .02)
    return full(together(.6, (0, 1, wet), (.4, .9, pop)), .6)


def steel(weight=.6):
    """A drawer, a hatch: sheet metal meets sheet metal."""
    base = 210 - 90 * weight
    return full(driven(together(1.4, (0, .8, ringing(1.2, [base, base * 1.71, base * 2.63, base * 3.9, base * 5.3], .16)), (0, 1.1, punch(.3 + .5 * weight)),
                                (.05, .4, clatter(.4, 8, False))), 2), .9)


def creak(length=.7):
    t = seconds(length)
    pitch = 240 + 130 * np.sin(2 * np.pi * 1.3 * t)
    scrape = np.sign(np.sin(2 * np.pi * np.cumsum(pitch) / RATE)) * (.6 + .4 * np.sin(2 * np.pi * 17 * t))
    return full(band(scrape, 500, 3800) * swells(length, length * .5), .3)


def bubbles(length=3.):
    parts = []
    for _ in range(int(length * 17)):
        long = chance.uniform(.03, .09)
        low = chance.uniform(160, 620)
        parts.append((chance.uniform(0, length - .1), chance.uniform(.2, 1), glide(long, low, low * 2.2, long) * swells(long, long * .3)))
    return full(together(length, *parts) + .25 * band(noise(length), 100, 500), .5)


def splash():
    return full(band(noise(1.), 300, 6500) * swells(1., .05) + .9 * together(1., (0, 1, bubbles(.9))), .8)


def cough():
    """A drain pipe clears its throat."""
    bark = band(noise(.3), 130, 900) * swells(.3, .04)
    pipe = np.exp(-seconds(.25) * 16) * np.sin(2 * np.pi * 118 * seconds(.25))
    return full(driven(fftconvolve(together(.9, (0, 1, bark), (.33, 1.4, bark)), pipe), 2), .8)


def pour(length=1.2):
    return full(band(noise(length), 900, 7000) * swells(length, .15) + .5 * bubbles(length), .5)


def cry():
    """A very offended baby, three times. It has only noticed what it is wearing."""
    whole = []
    for long, high in ((.62, 470), (.5, 500), (.85, 520)):
        t = seconds(long)
        pitch = high * (1 + .16 * np.sin(np.pi * t / long)) * (1 + .018 * np.sin(2 * np.pi * 7 * t))
        throat = np.cumsum(pitch) / RATE % 1 * 2 - 1 + .12 * noise(long)
        mouth = 1.3 * band(throat, 850, 1250) + band(throat, 1500, 2100) + .5 * band(throat, 3000, 3900)
        whole += [mouth * np.sin(np.pi * np.clip(t / long, 0, 1)) ** .5, np.zeros(int(.17 * RATE))]
    return full(np.concatenate(whole), .5)


def chop():
    """A cleaver, what it goes through, and the block under it."""
    wet = band(noise(.25), 260, 1900) * swells(.25, .02)
    block = glide(.3, 330, 150, .03) * fades(.3, .035)
    blade = ringing(.5, [2700, 4350, 6900], .05)
    return full(driven(together(.6, (0, .9, slap()), (0, 1, wet), (.02, 1.1, block), (.02, .16, blade)), 2.2), .85)


def bell(strokes=2):
    """The bell of a ring: a hard brass one, struck with a hammer."""
    stroke = ringing(2.2, [523, 1057, 1391, 1712, 2430, 3380], .5) * np.minimum(seconds(2.2) * 900, 1) + .5 * together(2.2, (0, 1, slap(.05)))
    return full(together(2.2 + .2 * strokes, *[(k * .2, 1, stroke) for k in range(strokes)]), .6)


def chime():
    """Somebody wants to say something over the loudspeaker: two notes, and neither is quite in tune."""
    note = lambda pitch: (np.sin(2 * np.pi * pitch * seconds(.9)) + .35 * np.sin(2 * np.pi * pitch * 2.01 * seconds(.9))) * fades(.9, .16)
    return full(band(together(1.4, (0, 1, note(659)), (.32, 1, note(519))), 350, 3300), .4)


def ding():
    return full(ringing(1.8, [2093, 4214, 6391], .35), .35)


def drips():
    drop = glide(.07, 900, 1900, .05) * fades(.07, .02)
    return full(together(1.4, *[(k * .19, chance.uniform(.5, 1), drop) for k in range(6)]), .3)


def far(sound, howFar=.35, long=.5):
    """The padded room answers a little."""
    tail = band(noise(long), 200, 4200) * fades(long, long / 7)
    answer = fftconvolve(sound, tail / np.sqrt((tail ** 2).sum()))
    whole = np.zeros(len(answer))
    whole[:len(sound)] += sound
    return whole + howFar * answer
