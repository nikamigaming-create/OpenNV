"""Original, deterministic sound effects for the physical desk and the cab."""
import wave

import numpy as np

RATE = 44100
TAU = 2 * np.pi


def clock(seconds):
    return np.arange(round(RATE * seconds)) / RATE


def hiss(t, rng, low, high):
    # All frequency components repeat on the loop boundary.
    freq = np.fft.rfftfreq(t.size, 1 / RATE)
    spectrum = np.fft.rfft(rng.standard_normal(t.size))
    spectrum /= np.sqrt((1 + (low / np.maximum(freq, .1)) ** 6) * (1 + (freq / high) ** 8))
    result = np.fft.irfft(spectrum, t.size)
    return result / result.std()


def envelope(t, start, end, edge):
    return np.sin(np.pi * .5 * np.clip(np.minimum(t - start, end - t) / edge, 0, 1)) ** 2


def clack(t, rustle, when, fundamental, release=.032):
    dt = np.maximum(0., t - when)
    tone = np.sin(TAU * fundamental * dt) + .4 * np.sin(TAU * 2.67 * fundamental * dt)
    return (dt > 0) * (tone * np.exp(-dt / release) + 1.24 * rustle * np.exp(-dt / .004))


def counter(rng):
    t = clock(1.6)
    air = hiss(t, rng, 2000, 7000)
    case = hiss(t, rng, 310, 1750)

    def tap(at, tone=540, decay=.027):
        return clack(t, air, at, tone, decay)

    switch = tap(.02, 620) + .88 * clack(t, case, .067, 240, .045)
    shutter = tap(.024, 928) + .7 * tap(.039, 413) + tap(.155, 315, .051)
    shutter += .4 * envelope(t, .12, .34, .06) * (case + .35 * np.sin(TAU * (240 * t + 800 * t * t)))
    shutter += .5 * tap(.328, 880)
    # Slight acceleration as the platen pulls the card under the head.
    step = 29 * t + 1.7 * np.sin(5 * t)
    motor = .48 * np.sin(TAU * 5 * step) + .12 * np.sin(TAU * 20 * step)
    motor += case * (.22 + .36 * np.maximum(0., np.cos(TAU * step)) ** 7)
    printing = tap(.017, 285) + motor * envelope(t, .08, 1.02, .09)
    printing += .19 * air * envelope(t, .19, .98, .23)
    printing += tap(1.015, 198, .065) + .72 * tap(1.074, 837) + .42 * tap(1.08, 1955, .11)
    taking = (.42 * air + .18 * case) * envelope(t, .025, .205, .061) + .66 * tap(.172, 577)
    return dict(DeskSwitch=switch[:round(.3 * RATE)], DeskShutter=shutter[:round(.6 * RATE)],
                DeskPrint=printing, DeskTake=taking[:round(.4 * RATE)])


def diesel(rng):
    t = clock(4)
    # Six cylinders, four strokes, 1350 rpm. Slight variation in crank speed.
    crank = 22.5 * t + .031 * np.sin(TAU * 1.25 * t) + .086 * np.sin(TAU * .5 * t)
    fire = 3 * crank
    pulse = np.exp(-7.4 * (fire % 1)) * np.sin(TAU * (fire % 1) * 1.4)
    engine = 2.9 * pulse * (1 + .17 * np.sin(TAU * crank / 2))
    engine += .42 * np.sin(TAU * fire) + .26 * np.sin(TAU * crank * 2)
    engine += hiss(t, rng, 90, 320) * (.23 + .32 * pulse)
    engine += .064 * hiss(t, rng, 360, 3100) * (1 + .36 * np.sin(TAU * crank))
    wheel = .145 * hiss(t, rng, 150, 850)
    return np.column_stack([engine + wheel, engine + .145 * hiss(t, rng, 150, 850)])


def highway(rng):
    t = clock(2.4)
    air = hiss(t, rng, 1100, 7400)
    rumble = hiss(t, rng, 37, 180)
    horn = np.zeros_like(t)
    for h in (176, 232):
        phase = TAU * h * (t - .003 * np.exp(-t / .046) + .0004 * np.sin(21 * t))
        horn += np.tanh(1.9 * np.sin(phase)) + .49 * np.sin(2 * phase) + .33 * np.sin(4 * phase)
    horn += .055 * air
    horn *= envelope(t, .028, 1.04, .08)
    horn += .12 * np.roll(horn, 4200)
    crash = 2 * rumble * envelope(t, .06, .84, .08) * np.exp(-3 * t)
    crash += (air + rumble) * envelope(t, .072, 1.84, .028) * np.exp(-3.3 * t)
    for at in (.068, .17, .29, .64, .78):
        crash += clack(t, rumble, at, rng.uniform(70, 178), .17) * np.exp(-at)
    for at in rng.uniform(.2, 1.96, 65):
        crash += .54 * clack(t, air, at, rng.uniform(1600, 7200), .039) * np.exp(-at)
    return dict(RoadEngine=diesel(rng), RoadHorn=horn[:round(1.32 * RATE)], RoadImpact=crash)


def tow():
    """Called as the tow is accepted. The hook seats 1.08 seconds later."""
    # An independent seed leaves all earlier recordings reproducible.
    rng = np.random.default_rng(7707)
    t = clock(1.32)
    steel = hiss(t, rng, 1700, 8100)
    case = hiss(t, rng, 165, 1450)

    # Each link kicks its neighbour a few milliseconds after striking the bed.
    sound = np.zeros_like(t)
    for at, ring, weight in ((.021, 1523, .75), (.067, 1912, .53), (.093, 1349, .71),
                             (.152, 1735, .45), (.187, 1460, .32), (.272, 1779, .26)):
        sound += weight * clack(t, steel, at, ring, .033)
        sound += .38 * weight * clack(t, steel, at + .008, ring * 1.47, .017)

    # The motor takes up slack, then labours against the axle. Keep the
    # gear teeth and casing on the same shaft even as the speed changes.
    free = np.clip((t - .18) / .17, 0, 1)
    load = np.clip((t - .58) / .47, 0, 1)
    shaft = TAU * np.cumsum(23 + 31 * free - 20 * load + .7 * case) / RATE
    gear = np.sin(13 * shaft + .44 * np.sin(shaft))
    motor = .23 * np.sin(3 * shaft) + .14 * gear
    motor += (.13 + .08 * load) * case + .055 * steel
    pawl = np.maximum(0., np.cos(.4 * shaft)) ** 9
    sound += motor * (1 + .56 * pawl) * envelope(t, .175, 1.063, .072)

    sound += .53 * clack(t, case, 1.08, 235, .042)
    sound += .24 * clack(t, steel, 1.109, 671, .027)
    return sound


def write(folder, name, sound):
    with wave.open(str(folder / (name + '.wav')), 'wb') as output:
        output.setparams((sound.shape[1] if sound.ndim == 2 else 1, 2, RATE, 0, 'NONE', 'PCM'))
        output.writeframes(np.rint(sound * 32767).astype('<i2').tobytes())


def render(folder):
    rng = np.random.default_rng(2077)
    sounds = counter(rng) | highway(rng) | {'RoadTow': tow()}
    for name, sound in sounds.items():
        sound -= sound.mean(axis=0)
        level = {'RoadEngine': .77, 'RoadTow': .55}.get(name, .92)
        normal = np.tanh(sound * 1.6 / np.max(abs(sound))) * level
        if name != 'RoadEngine':
            edge = np.linspace(0, 1, 240)
            normal[:240] *= edge
            normal[-240:] *= edge[::-1]
        write(folder, name, normal)
    import hill_sound                                                 # it is made of the parts above
    for name, sound in hill_sound.hill().items():
        write(folder, name, sound)
