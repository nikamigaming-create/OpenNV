"""People of our own on New Vegas's own head: a face of their own, a complexion we draw, and clothes that nobody else wears together.

The game shapes a head with fifty sliders and thirty more for its unevenness. How far each may go, and which of them move together, is
measured over everybody in the player's own game. New faces are drawn from that spread, and those farthest from each other and from
everybody known are kept, so that nobody looks like somebody from the game. The complexion is a small picture of ours that the game lays
over the skin. Clothes and weapons are only named by their numbers. Nothing of the game's is written into a file of ours.
"""
import os
import struct
import zlib
from collections import namedtuple
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from .painting import save
from .records import P, field, record

GAME = Path(os.environ.get('FC_NEW_VEGAS', 'D:/SteamLibrary/steamapps/common/Fallout New Vegas')) / 'Data/FalloutNV.esm'
WHITE, HISPANIC, ASIAN, BLACK = 0x19, 0x38e5, 0x38e6, 0x424a
AGED = {WHITE: 0x42c3, HISPANIC: 0x42c5, ASIAN: 0x42c1, BLACK: 0x42bf}      # the same people with an old skin
SHAPE, UNEVEN, SKIN = 50, 30, 50                                            # how many sliders each list has
SKETCHES, WAYS = 1500, 24                                                   # faces drawn before the best are kept; the strongest ways in which faces differ

# Which of the drawn faces, how far from the average, and everything that is not a slider. ``tint``: steps of red, green and blue from the game's plain skin.
# ``marks``: what is drawn on the skin, by the names of the functions under MARKS. ``head``: beard, eyepatch and the like.
Face = namedtuple('Face', 'race old woman seed bold tint marks hair colour head eyes tall', defaults=(1.,))
# ``wears``: numbers of garments; ``holds``: numbers and how many of each.
Person = namedtuple('Person', 'title face voice wears holds')


# --- the sliders
def fields(raw):
    at = 0
    while at + 6 <= len(raw):
        size = struct.unpack_from('<H', raw, at + 4)[0]
        yield raw[at:at + 4].decode('latin1'), raw[at + 6:at + 6 + size]
        at += 6 + size


@lru_cache
def everybody():
    """The people of the game: each one's fields by name."""
    raw, people = GAME.read_bytes(), []
    at = 24 + struct.unpack_from('<I', raw, 4)[0]
    while at < len(raw):
        size, here = struct.unpack_from('<I', raw, at + 4)[0], at + 24
        while raw[at + 8:at + 12] == b'NPC_' and here < at + size:
            long, flags = struct.unpack_from('<2I', raw, here + 4)
            said = raw[here + 24:here + 24 + long]
            people.append(dict(fields(zlib.decompress(said[4:]) if flags & 0x40000 else said)))
            here += 24 + long
        at += size
    return people


@lru_cache
def known(race, woman):
    """The sliders of everybody of a race in the game, each face once."""
    rows = [np.frombuffer(p['FGGS'] + p['FGGA'], np.float32) for p in everybody() if 'FGGS' in p and struct.unpack('<I', p['RNAM'])[0] == race and p['ACBS'][0] & 1 == woman]
    return np.unique(np.round(rows, 4), axis=0)


@lru_cache
def drawn(race, woman, bold, many=10):
    """New faces of a race: ``many`` of them, as far from each other and from everybody known as they get."""
    old = known(race, woman)
    mean, spread = old.mean(0), old.std(0) + 1e-3
    plain = (old - mean) / spread
    _, long, ways = np.linalg.svd(plain, full_matrices=False)
    long = long[:WAYS] / np.sqrt(len(old))
    sketches = np.clip(np.random.default_rng([race, woman, 1994]).normal(size=(SKETCHES, len(long))), -2, 2) * bold @ (long[:, None] * ways[:WAYS])
    apart = np.array([np.linalg.norm(plain - sketch, axis=1).min() for sketch in sketches])
    picked = []
    for _ in range(many):
        picked.append(int(apart.argmax()))
        apart = np.minimum(apart, np.linalg.norm(sketches - sketches[picked[-1]], axis=1))
    return (mean + sketches[picked] * spread).astype('<f4')


# --- the complexion. Places on the head go from 0 to 1, from the left and from the top; the nose is at (.50, .48), the mouth at (.50, .58).
SIDE = 256
ACROSS, DOWN = np.meshgrid(np.linspace(0, 1, SIDE), np.linspace(0, 1, SIDE))
CHEEKS = (.35, .50), (.65, .50)


def spot(x, y, wide, tall): return np.exp(-((ACROSS - x) / wide) ** 2 - ((DOWN - y) / tall) ** 2)


def mottled(chance, size):
    """Soft blotches of about ``size`` points, from 0 to 1."""
    few = chance.random((SIDE // size + 2,) * 2).astype(np.float32)
    return np.asarray(Image.fromarray(few).resize((SIDE, SIDE), Image.BICUBIC))


def dots(chance, where, many, size):
    """Small round dots, thickest where ``where`` is high."""
    ink = np.zeros((SIDE, SIDE), np.float32)
    at = chance.choice(SIDE * SIDE, many, p=(where / where.sum()).ravel())
    ink[at // SIDE, at % SIDE] = chance.uniform(.5, 1, many)
    ink = np.asarray(Image.fromarray((ink * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(size)), np.float32)
    return np.clip(ink / ink.max() * 1.6, 0, 1)


def line(points, wide):
    """A thin line through some places."""
    points = np.array(points, float)
    steps = np.concatenate([np.linspace(a, b, 40) for a, b in zip(points, points[1:])])
    return np.exp(-(np.min([(ACROSS - x) ** 2 + (DOWN - y) ** 2 for x, y in steps], 0) / wide ** 2))


def sunburn(chance):
    """Red over the nose, the cheeks and the forehead, peeling at the nose."""
    red = np.clip(spot(.5, .47, .07, .07) + .8 * sum(spot(x, y, .11, .07) for x, y in CHEEKS) + .6 * spot(.5, .25, .20, .06), 0, 1) * (.7 + .5 * mottled(chance, 14))
    peeled = spot(.5, .48, .05, .04) * (mottled(chance, 5) > .62)
    return red[..., None] * (26, -20, -20) + peeled[..., None] * (24, 30, 28)


def freckles(chance):
    where = spot(.5, .46, .22, .10) + .3 * spot(.5, .26, .24, .08)
    return dots(chance, where, 420, .7)[..., None] * (-22, -26, -26)


def goggles(chance):
    """Pale round the eyes, where the goggles sit all day; everything else has seen the sun."""
    round_eyes = np.clip(1.4 * (spot(.39, .39, .10, .065) + spot(.61, .39, .10, .065)) + .8 * spot(.5, .385, .07, .03), 0, 1) ** 2
    return (1 - round_eyes)[..., None] * (-16, -24, -28) * spot(.5, .45, .34, .30)[..., None]


def stubble(chance):
    where = np.clip(spot(.5, .65, .20, .09) + spot(.34, .60, .07, .10) + spot(.66, .60, .07, .10) + .7 * spot(.5, .54, .10, .02) - 1.2 * spot(.5, .585, .08, .025), 0, 1)
    return (where * (.55 + .45 * dots(chance, where + .01, 4200, .6)))[..., None] * (-34, -30, -24)


def bitten(chance):
    """Scars from teeth, torn down over one cheek. No two bites are alike."""
    side, start, lean = chance.choice((-1, 1)), chance.uniform(.40, .47), chance.uniform(-.05, .06)
    pale = edge = 0
    for tooth in range(chance.integers(2, 5)):
        down = np.linspace(0, chance.uniform(.07, .20), 6)
        across = .5 + side * (.09 + tooth * chance.uniform(.028, .040) + lean * down / .1 + chance.normal(0, .004, 6))
        cut = np.c_[across, start + tooth * chance.uniform(-.012, .022) + down]
        pale, edge = pale + line(cut, chance.uniform(.003, .007)), edge + line(cut, .013)
    return np.clip(pale, 0, 1)[..., None] * (34, 20, 18) + np.clip(edge - pale, 0, 1)[..., None] * (-6, -26, -24)


def mud(chance):
    """Dried mud from the swamp: high on the forehead, along the jaw, and a hand wiped through it."""
    where = np.clip(spot(.38, .24, .16, .08) + spot(.68, .62, .12, .10) + .7 * spot(.30, .55, .06, .09), 0, 1)
    caked = np.clip((where + .8 * mottled(chance, 9) - 1.) * 4, 0, 1)
    wiped = 1 - .8 * line([(.30, .22), (.46, .27)], .02)
    return (caked * wiped)[..., None] * (-52, -50, -46)


def warpaint(chance):
    """A band across the eyes, put on with two fingers and long since rubbed, and three dots under the lip."""
    height = .040 + .022 * mottled(chance, 18) - .05 * (ACROSS - .5) ** 2
    band = np.clip((height - np.abs(DOWN - .40 - .04 * (ACROSS - .5))) * 90, 0, 1) * np.clip((.25 + .05 * mottled(chance, 6) - np.abs(ACROSS - .5)) * 30, 0, 1)
    worn = np.clip(1.5 * mottled(chance, 5) + .25, .15, 1)
    under = sum(spot(x, y, .009, .008) for x, y in ((.47, .632), (.503, .640), (.535, .630)))
    return (band * worn)[..., None] * (-64, -46, -30) + under[..., None] * (60, 56, 40)


def spots_of_age(chance):
    where = spot(.5, .30, .30, .14) + .6 * sum(spot(x, y, .10, .08) for x, y in CHEEKS)
    return dots(chance, where, 60, 2.2)[..., None] * (-26, -30, -30)


def crease(points, wide, deep):
    """A fold of the skin along a soft curve through three places: dark in the middle, thin at both ends, with a lit edge under it."""
    start, middle, end = np.array(points, float)
    along = np.linspace(0, 1, 60)[:, None]
    way = (1 - along) ** 2 * start + 2 * along * (1 - along) * middle + along ** 2 * end
    dark = light = 0
    for (x, y), full in zip(way, np.sin(np.pi * np.clip(along[:, 0] * .9 + .05, 0, 1)) ** .6):
        dark = np.maximum(dark, full * spot(x, y, wide, wide))
        light = np.maximum(light, full * spot(x, y + 1.9 * wide, wide * 1.3, wide * 1.3))
    return deep * (dark - .45 * light)


def lines_of_age(chance):
    """Folds across the forehead, from the nose past the mouth, beside and under the eyes, and sunken cheeks. No two sides are the same."""
    near = lambda x, y: (x + chance.normal(0, .004), y + chance.normal(0, .003))
    folds = 0
    for y, half, deep in ((.215, .115, .55), (.240, .135, .75), (.266, .105, .6)):
        gap = chance.uniform(-.03, .03)                    # a line over the forehead is two that nearly meet
        for side in (-1, 1): folds = folds + crease([near(.5 + gap + side * .006, y + .006), near(.5 + side * half * .55, y - .012), near(.5 + side * half, y + .006)], .0045, deep)
    for side in (-1, 1):
        folds = folds + crease([near(.5 + side * .052, .500), near(.5 + side * .100, .545), near(.5 + side * .092, .625)], .0070, .8)
        folds = folds + crease([near(.5 + side * .050, .605), near(.5 + side * .066, .635), near(.5 + side * .058, .675)], .0055, .6)
        folds = folds + crease([near(.5 + side * .050, .420), near(.5 + side * .095, .452), near(.5 + side * .145, .425)], .0055, .65)
        for drop in (-.022, 0, .024): folds = folds + crease([near(.5 + side * .172, .392 + .3 * drop), near(.5 + side * .192, .392 + .7 * drop), near(.5 + side * .220, .392 + 1.5 * drop)], .0036, .6)
    for x in np.linspace(-.036, .036, 5): folds = folds + crease([near(.5 + x, .548), near(.5 + x * 1.05, .556), near(.5 + x * 1.1, .564)], .0026, .4)
    sunken = sum(spot(.5 + side * .155, .565, .045, .075) for side in (-1, 1))
    return np.clip(folds, -.5, 1)[..., None] * (-74, -72, -66) + sunken[..., None] * (-24, -27, -25)


MARKS = {f.__name__: f for f in (sunburn, freckles, goggles, stubble, bitten, mud, warpaint, spots_of_age, lines_of_age)}


def complexion(face):
    """How the skin differs from the game's plain one, as the game wants it: half as strong, round the middle grey."""
    chance = np.random.default_rng([face.race, face.seed, face.woman])
    skin = np.array(face.tint, np.float32) + (mottled(chance, 24) - .5)[..., None] * (9, 5, 4)
    for mark in face.marks: skin = skin + MARKS[mark](chance)
    return np.clip(skin * .5 + 128, 0, 255).astype(np.uint8)


def write_skins(out, plugin, people):
    """The two pictures that the game looks for beside a person of a mod: the skin of the face, and the one colour of the body.

    It finds them only if the plugin says that it is a master."""
    for form, person in people.items():
        number, body = form & 0xffffff, np.tile(np.uint8(np.array(person.face.tint) * .5 + 128), (8, 8, 1))
        folder = Path(out) / 'textures/characters'
        save(folder / f'facemods/{plugin.lower()}/{number:08x}_0.dds', complexion(person.face))
        save(folder / f"bodymods/{plugin.lower()}/{number:08x}modbody{'female' if person.face.woman else 'male'}.dds", body)


# --- the record
STATS, FACTIONS, SPELLS, MIND, DAY, SCRIPT = 0x2, 0x4, 0x8, 0x10, 0x20, 0x200      # what somebody can take over from somebody else. Not 0x40: that is the head too
SURE = 0x10                                                                  # the game works out the skills


def human(form, name, person, like, taken_over, day=(), level=1, health=50):
    """Somebody of ours who looks, dresses and is called like nobody. ``taken_over`` says what they have from ``like``, somebody of the game: how
    they fight, think and spend the day. Without it they have only what is said here."""
    face = person.face
    sliders = drawn(face.race, face.woman, face.bold)[face.seed]
    said = field('EDID', name) + field('OBND', P('<6h', -23, -17, 0, 23, 17, 132)) + field('FULL', person.title) + field('MODL', r'Characters\_Male\Skeleton.NIF')
    said += field('ACBS', P('<IHHhHHHfhH', SURE | face.woman, 50, 0, level, 0, 0, 100, 0., 35, taken_over))
    said += field('VTCK', person.voice) + (field('TPLT', like) if like else b'') + field('RNAM', AGED[face.race] if face.old else face.race) + field('EAMT', P('<H', 0xff))
    said += b''.join(field('CNTO', P('<Ii', thing, many)) for thing, many in (*((g, 1) for g in person.wears), *person.holds))
    said += field('AIDT', P('<4B', 1, 3, 50, 50) + bytes(16)) + b''.join(field('PKID', p) for p in day) + field('CNAM', 0x10801)
    said += field('DATA', P('<i7B', health, *(5,) * 7)) + field('DNAM', bytes((5,)) * 14 + bytes(14))
    said += b''.join(field('PNAM', part) for part in face.head) + field('HNAM', face.hair) + field('LNAM', P('<f', .5)) + field('ENAM', face.eyes) + field('HCLR', bytes((*face.colour, 0))) + field('NAM4', 6)
    said += field('FGGS', sliders[:SHAPE].tobytes()) + field('FGGA', sliders[SHAPE:].tobytes()) + field('FGTS', bytes(SKIN * 4))
    said += field('NAM5', P('<H', 0xff)) + field('NAM6', P('<f', face.tall)) + field('NAM7', P('<f', 1.))
    return record('NPC_', form, said)
