"""The records that make a night at sea: sky, weather, black water, lamps and sounds. All numbers in them are our own choice."""
from .records import P, field, record

TIMES = 6                                 # sunrise, day, sunset, night, noon, midnight: here it is always the same night
SKY = ('high', 'fog', 'cloud', 'shade', 'light', 'sun', 'stars', 'low', 'horizon', 'far')          # the ten colours of a weather
HIDDEN = 9600                             # units at which fog hides everything: a little before the game stops drawing, at about 10,000
LOOPS, SMALL = 0x10, 0x1000               # a sound that runs on; one that comes from a place


def colour(rgb): return bytes((*rgb, 0))


def weather(form, name, colours, clear, thick, clouds, cloud_colours, wind=20, rise=1.5):
    """``colours``: {of SKY: (r, g, b)}. ``clear`` and ``thick``: units at which the fog begins and hides everything.
    ``rise``: below 1 most of the fog lies near, above 1 far away."""
    said = field('EDID', name) + b''.join(field(tag, picture) for tag, picture in zip(('DNAM', 'CNAM', 'ANAM', 'BNAM'), clouds)) + field('LNAM', 4)
    said += field('ONAM', bytes((14, 22, 0, 0))) + field('PNAM', b''.join(colour(c) * TIMES for c in cloud_colours)) + field('NAM0', b''.join(colour(colours.get(k, (0, 0, 0))) * TIMES for k in SKY))
    said += field('FNAM', P('<6f', clear, thick, clear, thick, rise, rise)) + field('INAM', P('<76f', *(1.,) * 76))
    return record('WTHR', form, said + field('DATA', bytes((wind, 40, 40, 0, 0, 0, 0, 0, 0, 255, 1, 0, 0, 0, 0))))


def tone(form, name, tint, much, bright=1.15, glow=2.):
    """How the finished picture is toned. Without one of its own a world gets the amber of the desert. ``glow``: strength of what shines."""
    light = .9, 7., 3., glow, 1.2, 1., 1.6, .55, 1.1, 1., 1., 1.1, 1.5, 1.
    bloom, hit, eyes = (.6, .03, .8), (.2, .5, .5), (.02, .2, .4, .8, 2.5)
    return record('IMGS', form, field('EDID', name) + field('DNAM', P('<38f', *light, *bloom, *hit, *eyes, 1.1, .15, 1.08, bright, *tint, much, *(0.,) * 5)))


def climate(form, name, weathers):
    """Always the weathers named: (form, chance). The sun is told to rise and set as late and early as it can."""
    said = field('EDID', name) + field('WLST', b''.join(P('<IiI', w, chance, 0) for w, chance in weathers))
    return record('CLMT', form, said + field('TNAM', bytes((36, 48, 108, 120, 0, 0x43))))


def water(form, name, near, deep, mirrored, murk=600., chop=1., ripples='Data\\Textures\\Water\\WastelandWaterPotomac.dds',
          *, fresnel=.35):
    """``near``, ``deep`` and ``mirrored``: its colours. ``murk``: units of water behind which nothing is seen any more.
    ``chop``: how rough the wind makes it. ``fresnel``: reflection falloff with viewing angle."""
    if not 0. <= fresnel <= 1.:
        raise ValueError('Water Fresnel factor must be in [0, 1]')
    head = P('<4f4f2f', 3., 90., .2, .25, 900., .85, fresnel, 0., -40., murk) + colour(near) + colour(deep) + colour(mirrored) + bytes(4)
    waves = P('<11f', .1, .6, .985, 2., .01, .4, .6, .985, 10., .05, 13.41) + P('<8f', 180., 12., 70., .07, .034, .03, 0., .012)
    rest = P('<16f', .8, 1000., 1., -1500., 3000., 600., 500., 1., 7000., 140., 0., 0., 0., .35 * chop, .5 * chop, .16 * chop)
    said = field('EDID', name) + field('NNAM', ripples) + field('ANAM', b'\x4b') + field('FNAM', b'\2') + field('MNAM', b'\0') + field('DATA', P('<H', 0))
    return record('WATR', form, said + field('DNAM', head + waves + rest) + field('GNAM', bytes(12)))


def lamp(form, name, rgb, reach, flickers=False, strength=1.):
    said = field('EDID', name) + field('OBND', bytes(12)) + field('DATA', P('<iI4BIffIf', -1, reach, *rgb, 0, 0x40 if flickers else 0, 1., 90., 0, 0.))
    return record('LIGH', form, said + field('FNAM', P('<f', strength)))


def sound(form, name, file, near, far, loops=False, quiet=0.):
    """``near`` and ``far``: units at which it begins to fade and is gone. ``quiet``: decibels taken off."""
    flags = SMALL | (LOOPS if loops else 0)
    numbers = P('<BBbBIhBB', min(255, near // 5), min(255, far // 100), 0, 0, flags, int(quiet * 100), 0, 0) + P('<5h', 100, 50, 25, 10, 0) + P('<hi', 0, 128) + bytes(8)
    return record('SOUN', form, field('EDID', name) + field('OBND', bytes(12)) + field('FNAM', file) + field('RNAM', b'\0') + field('SNDD', numbers))
