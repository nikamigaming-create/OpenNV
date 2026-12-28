"""What the film props are made of: every surface drawn by nodes, read from the resting place of each part."""
from kit import *


def grime(t, colour, dirt=(.05, .035, .02), amount=.5, size=6.):
    """Dirt that gathers in hollows and lies about in clouds."""
    hollow = t.step(t.edges(), .505, .44); cloud = t.step(t.noise(size, 5), .45, .72)
    return t.mix(colour, dirt, ((hollow * .8 + cloud * .5) * amount).clamp())


def bone(name='bone', pale=srgb('cdbb95'), dark=srgb('6d4f2c'), old=1.):
    """Along z is along the bone. extra: 1 at worn, polished places."""
    def build(t):
        long = t.stretch(t.rest, (1, 1, .07)); grain = t.noise(260, 3, .6, long); streak = t.noise(60, 4, .6, long); big = t.noise(9, 5)
        crack = t.step(t.noise(38, 3, .5, long, .4, True), .955, .995) * t.step(big, .42, .6)
        c = t.mix(pale, dark, (t.step(streak, .42, .78) * .45 + t.step(big, .45, .75) * .5 * old).clamp())
        c = t.mix(c, tuple(x * .3 for x in dark), (crack * .85 + t.step(t.edges(), .49, .40) * .7).clamp())
        c = t.mix(c, tuple(min(1, x * 1.15) for x in pale), (t.step(t.edges(), .52, .60) * .55 + t.extra * .35).clamp())
        pits = t.step(t.cells(420), .32, .1) * t.step(t.noise(30, 3), .5, .7)
        t.done(t.times(c, .82 + t.tone * .3), (.62 - t.extra * .18 + grain * .14 + crack * .2).clamp(), 0., grain * .0004 + streak * .0012 - crack * .0014 - pits * .0006)
    return surface(name, build)


def antler():
    def build(t):
        long = t.stretch(t.rest, (1, 1, .10)); groove = t.noise(130, 4, .62, long, .6); fine = t.noise(420, 3, .6, long); big = t.noise(7, 4)
        base = (1 - t.extra * 1.25).clamp()
        c = t.mix(srgb('b3956a'), srgb('4a2f1a'), (t.step(groove, .60, .36) * (.35 + base * .6) + t.step(big, .4, .7) * .35 * base).clamp())
        c = t.mix(c, srgb('dccba4'), (t.step(t.extra, .72, 1.) * .75 + t.step(t.edges(), .52, .62) * .35).clamp())
        c = t.mix(c, srgb('241509'), t.step(t.edges(), .485, .40) * .75)
        t.done(t.times(c, .8 + t.tone * .35), (.66 - t.step(t.extra, .6, 1.) * .22 + fine * .1), 0., (groove * .0026 + fine * .0004) * (.25 + base))
    return surface('antler', build)


def fibre(name, pale, dark, coarse=1.):
    """Rope and cord: x and y across the strand, z along."""
    def build(t):
        long = t.stretch(t.rest, (1, 1, .06)); hair = t.noise(900 / coarse, 3, .7, long); big = t.noise(24, 4)
        c = t.mix(pale, dark, (t.step(hair, .35, .75) * .6 + t.step(big, .4, .7) * .5).clamp())
        c = t.mix(c, tuple(x * .25 for x in dark), t.step(t.open(.012), .75, .25) * .8)
        t.done(t.times(c, .8 + t.tone * .35), .9, 0., hair * .0009 * coarse)
    return surface(name, build)


def leather(name, tone=srgb('5a371d'), dark=srgb('24140a'), pale=srgb('9a7147'), stitch=False):
    def build(t):
        cell = t.cells(240, 'DISTANCE_TO_EDGE'); big = t.noise(9, 4); mid = t.noise(40, 2.5); crease = t.step(t.noise(34, 1.5, .4, t.stretch(t.rest, (1, 1, .45)), .6, True), .93, 1.) * t.step(big, .42, .66)
        c = t.mix(tone, dark, (t.step(big, .35, .7) * .55 + t.step(mid, .35, .8) * .25).clamp()); c = t.mix(c, tuple(x * .4 for x in dark), (crease * .7 + t.step(t.edges(), .49, .42) * .7).clamp())
        c = t.mix(c, pale, (t.step(t.edges() + (mid - .5) * .05, .53, .60) * .75 + t.step(big, .55, .75) * .22).clamp())
        t.done(t.times(c, .82 + t.tone * .3), (.50 + mid * .22 + crease * .2 - t.step(t.edges(), .52, .6) * .1), 0., t.step(cell, 0., .25) * .00022 + mid * .0010 - crease * .0011)
    return surface(name, build)


def rock(name='rock', pale=srgb('8d8069'), dark=srgb('3f372c'), warm=srgb('7a5a3a'), fine=1.):
    def build(t):
        big = t.noise(1.6, 5); mid = t.noise(9, 7, .62); grit = t.noise(130 * fine, 4, .7); bed = t.noise(3.2, 5, .6, t.stretch(t.rest, (.35, .35, 3.2)), .5)
        crack = t.step(t.noise(5.5, 6, .6, None, .8, True), .965, 1.); pit = t.step(t.cells(85), .30, .08) * t.step(t.noise(14, 3), .5, .65)
        c = t.mix(dark, pale, t.step(mid * .6 + bed * .4, .32, .66)); c = t.mix(c, warm, t.step(big, .5, .72) * .5); c = t.mix(c, tuple(x * .35 for x in dark), (crack * .55 + pit * .4).clamp())
        c = t.times(c, .72 + grit * .56); c = t.mix(c, srgb('b9ab8e'), t.step(t.edges(), .53, .62) * .45); c = t.mix(c, srgb('1b150e'), t.step(t.edges(), .485, .35) * .55)
        c = t.mix(c, t.mix(srgb('6e2715'), srgb('9a4a22'), mid), t.extra * t.step(t.noise(40, 5, .7), .66, .46) * .85)
        moss = t.step(t.noise(4.5, 6, .65), .62, .74) * t.step(t.upward(), .1, .8); c = t.mix(c, srgb('6f6f45'), moss * .35)
        t.done(t.times(c, .8 + t.tone * .4), (.80 + grit * .16 - t.step(t.edges(), .53, .62) * .08), 0., mid * .008 + grit * .0016 * fine - crack * .006 - pit * .0022)
    return surface(name, build)


def wax():
    def build(t):
        big = t.noise(22, 4); drip = t.noise(130, 3)
        c = t.mix(srgb('d2bf90'), srgb('a88b56'), t.step(big, .35, .75)); c = t.mix(c, srgb('5b4527'), (t.step(t.edges(), .49, .42) * .5 + t.step(t.noise(9, 5), .58, .75) * .4).clamp()); c = t.mix(c, srgb('eadfbd'), t.step(t.edges(), .53, .62) * .5)
        soot = t.step(t.noise(60, 4), .55, .75) * t.step(t.upward(), .3, .9); c = t.mix(c, srgb('3a2b1a'), soot * .45)
        t.done(t.times(c, .85 + t.tone * .25), .36 + big * .22 + soot * .3, 0., drip * .0008 + big * .0016)
    return surface('wax', build)


def clay(name='clay', tone=srgb('8f5a36'), band=True):
    """extra runs up the pot; painted bands are drawn round it."""
    def build(t):
        big = t.noise(16, 5); grit = t.noise(260, 3, .7); x, y, z = t.xyz(t.rest)
        c = t.mix(tone, tuple(v * .35 for v in tone), t.step(big, .4, .75) * .8)
        if band:
            ring = (((t.extra * 26).fract() - .5).abs() - .25); mask = t.step(ring + (t.noise(90, 3) - .5) * .12, .0, .05) * t.step(t.extra, .30, .32) * t.step(t.extra, .44, .42)
            c = t.mix(c, srgb('d8c59b'), mask * t.step(t.noise(120, 4), .62, .45) * .85)
        c = t.mix(c, srgb('1f1209'), t.step(t.edges(), .49, .41) * .8); c = t.mix(c, srgb('c08a5b'), t.step(t.edges(), .53, .62) * .5)
        t.done(t.times(c, .8 + grit * .4), .82, 0., grit * .0006 + big * .001 + (z * 420).sin() * .00022)
    return surface(name, build)


def plain(name, tones, rough=.8, metal=0., grain=300, relief=.0005, stretch=(1, 1, 1), wear=.4):
    """Small things: a few colours in clouds."""
    def build(t):
        v = t.stretch(t.rest, stretch); a, b = t.noise(grain, 4, .6, v), t.noise(grain * .12, 4, .6, v)
        c = t.mix(tones[0], tones[1], t.step(a * .4 + b * .6, .36, .66)); c = t.mix(c, tuple(x * .25 for x in tones[1]), t.step(t.edges(), .49, .41) * .7); c = t.mix(c, tuple(min(1., x * 1.5) for x in tones[0]), t.step(t.edges(), .53, .63) * wear)
        t.done(t.times(c, .75 + t.tone * .5), (rough + (a - .5) * .25), metal, a * relief)
    return surface(name, build)


def wood(name='wood', pale=srgb('8a6a45'), dark=srgb('3a2614'), polish=0., carved=0.):
    """z runs along the grain."""
    def build(t):
        long = t.stretch(t.rest, (1, 1, .05)); ring = t.noise(26, 3, .5, long, 1.2); hair = t.noise(260, 4, .65, long); split = t.step(t.noise(42, 3, .5, long, .3, True), .955, .995) * t.step(t.noise(5, 3), .42, .58); big = t.noise(5, 5)
        band = (((ring * 9).fract() - .5).abs() * 2)
        c = t.mix(pale, dark, (t.step(band, .3, .9) * .5 + t.step(hair, .45, .8) * .4 + t.step(big, .45, .75) * .35).clamp()); c = t.mix(c, tuple(x * .22 for x in dark), (split * .9 + t.step(t.edges(), .488, .41) * .75).clamp())
        c = t.mix(c, tuple(min(1., x * 1.35) for x in pale), t.step(t.edges() + hair * .02, .535, .61) * (.45 + .2 * polish))
        t.done(t.times(c, .8 + t.tone * .4), (.78 - polish * .35 + hair * .18 + split * .1), 0., hair * .0009 + band * .0006 - split * .0025)
    return surface(name, build)


def metal(name, tone, tarnish, rough=.32, dents=1., dull=.5):
    """Worn metal: tarnish in hollows and clouds, bright rubbed edges, fine scratches."""
    def build(t):
        big = t.noise(12, 6); mid = t.noise(70, 5, .65); hair = t.noise(500, 2, .5, t.stretch(t.rest, (1, 1, .04))); cut = t.step(t.noise(55, 2, .4, None, 2.5, True), .985, 1.)
        old = (t.step(t.edges(), .505, .43) + t.step(big * .55 + mid * .45, .5 - dull * .1, .68) * dull * 1.4).clamp(); bright = t.step(t.edges(), .525, .60)
        c = t.mix(tone, tarnish, (old * (1 - bright * .8)).clamp()); c = t.mix(c, tuple(min(1., x * 1.25) for x in tone), (bright * .6 + cut * .4).clamp())
        t.done(t.times(c, .85 + t.tone * .2), (rough + old * .34 + (mid - .5) * .16 - bright * .08 + cut * .1).clamp(), (1 - old * .45).clamp(), hair * .00006 * dents + big * .0007 * dents + mid * .00012 - cut * .00012)
    return surface(name, build)
