"""The last hill: what the drive to Goodsprings ends in, and the other hill, among the crosses.

Both are in the cell of the road, so that a change of place is half a second of black and no loading. The road runs along y = 0,
the hill of the crosses lies at HILL. The boy with the lamp is the first of road_cast.py. Here are the driver's own hands (a double
who kneels where the driver kneels, without a head), whoever takes the parcel, the ground, the grave, and the small things.
begin/LastHill.txt plays it. The grave and the crosses are New Vegas's own pieces and are only named here, never copied.
"""
from math import pi, radians, sin
from pathlib import Path
import struct

import numpy as np

import build as b
import road_cast
from hazards import Coachwork, KNOT  # noqa: F401  the coachwork's finishes belong to the road's textures
from wastes.classic import nif
from wastes.crosscountry.records import group, rec, ref, sub

P = struct.pack
PERSON, PACKAGE, VOICE, HERE = (b.OWN | k for k in (0x1C00, 0x1C04, 0x1C08, 0x1C10))
BASE, FIRST, IDLE = b.OWN | 0x1C20, b.OWN | 0x1C40, b.OWN | 0x1C60
HILL = 0, -24000
FOLDER = Path(b.FOLDER) / 'LastHill'
KIT, CHECKS, GLOVES = b.OWN | 0xB10, 0x104C23, 0
OPEN_GRAVE, CROSSES = 0x10549F, (0x105855, 0x105867, 0x10585C, 0x105862, 0x105857, 0x105860, 0x10585A, 0x105865)
GRAVE = 136                                                             # its middle lies this far before the knees
RIM = 46                                                                # how far the rim of the game's open grave lies over its middle

# Where the driver's eyes and hands are, in the double's own space. The script has the same numbers and a test compares them.
EYES = 0, 5, 88
HANDS = (-5.2, 34, 78), (5.2, 34, 78)

AMBER, ROPE, EARTH, NIGHT = (255, 176, 74), (150, 124, 84), (74, 56, 42), (0, 0, 0)


class Poses(road_cast.Poses):
    def kneeling(self, wave, press):
        """On both knees, sitting back a little, wrists together before the chest, a thumb on the key."""
        pose = dict(self.rest)
        turn, _ = self.rest[self.rig.BODY]
        pose[self.rig.BODY] = turn, np.array((0., -6., 38. + .25 * wave))
        for side, x in (('L', -8), ('R', 8)):
            pose = self.body.reach(pose, side + ' leg', (x, -30, 7), (.1 * np.sign(x), 1, -.35))
        for side, x, hand in zip('LR', (-1, 1), HANDS):
            pose = self.grasp(pose, side, hand, (x, -.2, -1), (0, .75, .66), (-x, 0, .15))
        if press:
            pose = self.body.turned(pose, b'Bip01 R Thumb1', (1, 0, 0), -16)
        return self.look(pose, 0, -14)

    def sleeve(self, t):
        """Bends out of the dark, closes on the parcel at 1.1 seconds and is gone again."""
        out = np.clip(min(t / 1.0, (2.7 - t) / 1.1), 0, 1)
        out = out * out * (3 - 2 * out)
        pose = self.body.turned(self.rest, b'Bip01 Spine', (1, 0, 0), -38 * out)
        rest = self.body.world(self.rest)[b'Bip01 R Hand'][1]
        target = rest * (1 - out) + np.array((22., 49., 66.)) * out
        if out < .02:
            return pose
        return self.grasp(pose, 'R', target, (1, -.3, -.4), (0, .8, -.6), (-1, 0, 0))

    def boy(self, legs, t, grip, right, turn=0, nod=0):
        """The lamp hand is the same in every movement, so the script can hang the lamp in it."""
        pose = {**self.rest, **legs} if legs else self.rest
        pose = self.grasp(pose, 'L', grip, (-1, 0, -1), (0, .86, .5), (0, .5, -.86))
        if right is not None:
            pose = self.body.reach(pose, 'R arm', right, (1, 0, -1))
        return self.look(pose, turn, nod)

    def written(self, name, seconds, pose_at, goes_on):
        def at(t):
            pose = pose_at(t)
            return {bone: (self.body.held(pose, bone)[0], offset) for bone, (_, offset) in pose.items()}
        return self.motion.drawn(self.like, 'Hill' + name, seconds, at, self.motion.SEAM if goes_on else 0)

    def movements(self):
        """Name and file of each, in the order of their numbers from IDLE on."""
        wave = lambda t, period: sin(2 * pi * np.clip((t - self.motion.SEAM) / period, 0, 1))
        loop = lambda period: period + 2 * self.motion.SEAM
        step = self.motion.GAME + r'locomotion\child\mtforward.kf'
        import shapes
        walking = self.motion.opened(shapes.taken({step})[step]).roots[0]
        stride = float(walking.stop_time - walking.start_time)

        def walk(t):
            whole = self.motion.on_the_spot(self.motion.pose(walking, t % stride))
            legs = {bone: value for bone, value in whole.items() if bone in self.rest}
            return self.boy(legs, t, LOW, None, 0, -4)

        yield 'Kneel', self.written('Kneel', loop(3.4), lambda t: self.kneeling(wave(t, 3.4), False), True)
        yield 'Press', self.written('Press', loop(3.4), lambda t: self.kneeling(wave(t, 3.4), True), True)
        yield 'Sleeve', self.written('Sleeve', 2.8, self.sleeve, False)
        yield 'Walk', self.written('Walk', stride, walk, True)
        yield 'Window', self.written('Window', loop(2.), lambda t: self.boy(None, t, HIGH, (22, 24, 126), 16, 8 + 2 * wave(t, 2.)), True)
        yield 'Offer', self.written('Offer', loop(1.8), lambda t: self.boy(None, t, OUT, (6, 30, 100), 0, 14 + wave(t, 1.8)), True)
        yield 'Shake', self.written('Shake', loop(.5), lambda t: self.boy(None, t, LOW, (8, 12, 92), -6 + 1.5 * wave(t, .5), -12), True)
        yield 'Turn', self.written('Turn', loop(.5), lambda t: self.boy(None, t, LOW, (8, 12, 92), 52 + 1.5 * wave(t, .5), 10), True)


# The boy is four fifths of a grown body. These are the grips in the grown body's space.
LOW, HIGH, OUT = (-18, 22, 110), (-12, 24, 140), (-10, 38, 104)


def people(faces, folk):
    him = faces.Face(faces.HISPANIC, 0, 0, 7, 1., 0x987D8, (40, 31, 27), 0, 0x4252)
    her = faces.Face(faces.HISPANIC, 0, 1, 3, 1., 0x32D37, (22, 20, 22), 0, 0x4256)
    checks = faces.Face(faces.CAUCASIAN, 0, 0, 5, 1., 0x44528, (30, 24, 20), 0, 0x4253)
    for name, face, wears in (('HandsM', him, KIT), ('HandsF', her, KIT), ('Sleeve', checks, CHECKS)):
        yield folk.Person(name, face.woman, face, (0, HILL[1] - 3000, -900, 0), 0, (wears,), 0, None, True)


def plain(meshes, colour, glow=None):
    return nif.Skin(b.art('white'), b.art('flat_n'), shine=.1, gloss=10., glow=glow or (0, 0, 0))


def solid(v, t, colour, glow=None):
    """Any closed or open sheet in one colour, lit from its own faces."""
    v, t = np.asarray(v, float), np.asarray(t)
    corner = v[t]
    n = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    rgb = np.broadcast_to(np.asarray(colour, float) / 255, (len(v), 3)) if np.ndim(colour) == 1 else colour
    points, shades = corner.reshape(-1, 3), np.asarray(rgb)[t].reshape(-1, 3)
    return nif.Mesh(plain(None, colour, glow), points, np.repeat(n, 3, 0), points[:, :2] / 40,
                    np.c_[shades, np.ones(len(points))], np.arange(len(points)).reshape(-1, 3))


def blind():
    """Half a second of black: a box round the eyes, seen from the inside."""
    box = b.box((-16, -16, -16), (16, 16, 16), NIGHT)
    box.t = box.t[:, ::-1]
    box.n = -box.n
    return [box]


def radio():
    """The hand piece of the truck's radio on its curled cord."""
    body = Coachwork()
    body.box((-3.1, -1.3, -4.6), (3.1, 1.3, 4.6), (34, 36, 40), 'matte')
    body.box((-2.6, -1.7, -3.9), (2.6, -1.3, 1.2), (96, 102, 104), 'metal')
    for z in np.arange(-3.2, 1, .8):
        body.box((-2, -1.85, z), (2, -1.7, z + .3), (18, 20, 22), 'matte')
    turns = np.linspace(0, 26 * pi, 260)
    drop = turns / turns[-1]
    body.rod(np.c_[1.1 * np.cos(turns) + 6 * drop ** 2, 1.1 * np.sin(turns) + 10 * drop ** 2, -4.6 - 26 * drop], .28, (26, 28, 30), 'matte', 5)
    return body.meshes()


def key():
    """The key under the thumb. It is lit as long as nobody presses it."""
    body = Coachwork()
    body.box((-1.5, -2.2, 2), (1.5, -1.3, 3.9), AMBER, 'coal')
    return body.meshes()


def rope():
    """Four turns round both wrists, and one between them."""
    body = Coachwork()
    turn = np.linspace(0, 2 * pi, 25)
    for k, z in enumerate((-1.8, -.6, .6, 1.8)):
        body.rod(np.c_[8.4 * np.cos(turn), 3.3 * np.sin(turn), z + .35 * np.sin(turn * 2 + k)], .62, ROPE, 'worn', 6, caps=False)
    body.rod(np.c_[.4 * np.cos(turn), 3.9 * np.cos(turn), 2.9 * np.sin(turn)], .6, ROPE, 'worn', 6, caps=False)
    body.rod(((0, 3.7, 1), (2.5, 5, -1), (3, 5.4, -5)), .5, ROPE, 'worn', 6)
    return body.meshes()


def parcel():
    """Small enough for one hand. Brown paper, string, a seal."""
    body = Coachwork()
    body.box((-5.5, -3.6, 0), (5.5, 3.6, 3.4), (150, 118, 78), 'worn')
    for low, high in (((-.25, -3.75, -.05), (.25, 3.75, 3.6)), ((-5.65, -.25, -.05), (5.65, .25, 3.6))):
        body.box(low, high, (222, 210, 180), 'worn')
    body.lathe((0, 0, 3.5), (0, 0, 1), [(0, 1.5), (.35, 1.2)], (150, 24, 20), 'pearl', 12)
    return body.meshes()


def handle():
    """The inside handle of the left door."""
    body = Coachwork()
    body.lathe((0, 0, 0), (1, 0, 0), [(0, 2.6), (1.2, 2.4), (1.6, 1.2)], (205, 214, 218), 'metal', 16)
    body.rod(((1.4, 0, 0), (2.6, 0, 0), (3., 2.5, -.4), (3., 9.5, -1.6)), (.8, .8, .75, .95), (205, 214, 218), 'metal', 8)
    return body.meshes()


def glass():
    """What is left of the lamp's red glass, in flight."""
    luck, v, t = np.random.default_rng(77), [], []
    for k in range(70):
        way = luck.normal(size=3)
        way /= np.linalg.norm(way)
        at, size = way * luck.uniform(3, 26), luck.uniform(.7, 3.4)
        v += [at + luck.normal(size=3) * size for _ in range(3)]
        t += [(3 * k, 3 * k + 1, 3 * k + 2), (3 * k, 3 * k + 2, 3 * k + 1)]
    return [solid(v, t, (205, 28, 14), (.9, .05, .02))]


def clod():
    """A ball of 42 corners. Every clod is this one, dented its own way."""
    g = (1 + 5 ** .5) / 2
    v = [np.array(p, float) for p in ((-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g),
                                      (0, -1, -g), (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1))]
    t = ((0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
         (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1))
    middle, finer = {}, []

    def between(a, c):
        if (key := (min(a, c), max(a, c))) not in middle:
            middle[key] = len(v)
            v.append((v[a] + v[c]) / 2)
        return middle[key]
    for a, c, d in t:
        ac, cd, da = between(a, c), between(c, d), between(d, a)
        finer += [(a, ac, da), (c, cd, ac), (d, da, cd), (ac, cd, da)]
    v = np.array(v)
    return v / np.linalg.norm(v, axis=1)[:, None], np.array(finer)


def shovelful(seed, wide, count):
    """One throw of earth as it lies on what looks up: many crumbs, a few lumps, light between them, thick in the middle."""
    luck, (ball, faces) = np.random.default_rng(seed), clod()
    v, n, shades = [], [], []
    for _ in range(count):
        at = np.r_[luck.normal(size=2) * wide, luck.uniform(0, 5)]
        size = min(.35 + luck.gamma(1.3, .55), 3.2)
        dents = luck.normal(size=(3, 3)) * 2.4
        lump = ball * (size * (1 + .16 * np.sin(ball @ dents.T + luck.uniform(0, 6, 3)).sum(1)))[:, None] * luck.uniform(.7, 1.2, 3)
        v.append(at + lump)
        n.append(ball)
        shades.append(np.full((len(ball), 3), luck.uniform(.45, .95)))
    v, n, shades = np.vstack(v), np.vstack(n), np.vstack(shades)
    skin = nif.Skin('textures\\landscape\\scrubdirtstripNV01.dds', 'textures\\landscape\\scrubdirtcanyon01_n.dds', shine=0., gloss=10.)
    t = (faces + len(ball) * np.arange(count)[:, None, None]).reshape(-1, 3)
    return [nif.Mesh(skin, v, n, (v[:, :2] + v[:, 2:]) / 24, np.c_[shades, np.ones(len(v))], t)]


def slope(x, y):
    """The hill about its middle: level by the graves, a lip, then down to the town."""
    far = np.clip((y - 380) / 2600, 0, 1)
    bumps = 9 * np.sin(x / 130 + 1) * np.cos(y / 170) + 22 * np.sin(x / 610 - y / 720) * np.clip((np.hypot(x, y) - 300) / 500, 0, 1)
    under = 16 * (np.hypot(x - 15, y - GRAVE) < 330)
    pit = 60 * ((np.abs(x - 5) < 90) & (np.abs(y - GRAVE) < 135))
    return bumps * np.clip((np.hypot(x, y - 60) - 240) / 200, 0, 1) - 620 * far * far * (3 - 2 * far) - under - pit


def land():
    side = np.r_[-5200:-900:215, -900:901:45, 1115:5201:215].astype(float)
    along = np.r_[-1800:-500:130, -500:900:45, 900:6400:220].astype(float)
    x, y = (k.ravel() for k in np.meshgrid(side, along))
    z, a, step = slope(x, y), len(side), 6.
    n = np.c_[(slope(x - step, y) - slope(x + step, y)) / (2 * step), (slope(x, y - step) - slope(x, y + step)) / (2 * step), np.ones(len(x))]
    n /= np.linalg.norm(n, axis=1)[:, None]
    i = (np.arange(a - 1) + np.arange(len(along) - 1)[:, None] * a).ravel()
    skin = nif.Skin('textures\\landscape\\scrubdirtstripNV01.dds', 'textures\\landscape\\scrubdirtcanyon01_n.dds', shine=0., gloss=10.)
    return [nif.Mesh(skin, np.c_[x, y, z], n, np.c_[x, y] / 512, np.ones((len(x), 4)), np.r_[np.c_[i, i + 1, i + a + 1], np.c_[i, i + a + 1, i + a]])]


def town():
    """Goodsprings by night, from above: a dozen windows, two lamps at the road, the saloon's red letters."""
    body, luck = Coachwork(), np.random.default_rng(12)
    def light(x, y, up, wide, tall, colour, kind='coal'):
        z = slope(np.array(float(x)), np.array(float(y))) + up
        body.box((x - wide, y - 4, z - tall), (x + wide, y + 4, z + tall), colour, kind)
    for x, y in ((-900, 3300), (-520, 3000), (-260, 3500), (60, 3200), (240, 3650), (420, 3050), (700, 3420), (980, 3150), (1240, 3700), (-1300, 3650)):
        for k in range(luck.integers(1, 4)):
            light(x + 46 * k, y, 70 + 6 * k, 9, 12, (255, int(luck.integers(176, 214)), 104))
    light(330, 3040, 170, 60, 7, (255, 58, 34), 'tail')
    for x, y in ((-60, 2900), (620, 2960)):
        light(x, y, 230, 7, 7, (255, 230, 190), 'beam')
    return body.meshes()


# name, model, mouse-over name, solid block. The order is the order of their numbers from BASE on, and of their places from FIRST on.
THINGS = (('Blind', blind), ('Radio', radio), ('Key', key), ('Rope', rope), ('Parcel', parcel), ('Glass', glass),
          ('Earth1', lambda: shovelful(3, 9, 260)), ('Earth2', lambda: shovelful(5, 14, 700)), ('Earth3', lambda: shovelful(8, 20, 1500)),
          ('Handle', handle), ('Lamp', None), ('Floor', None), ('Land', land), ('Town', town))
USED = {'Handle': ('Door handle', (-3, -4, -6), (7, 14, 5)), 'Lamp': ('Lamp', (-10, -10, -26), (10, 10, 8))}
FLOOR = (-300, -300, -8), (300, 300, 0)
AWAY = (0, HILL[1] - 3000, -900, 0)


def speck():
    return b.box((0, 0, 0), (.02, .02, .02), NIGHT)


def assets(script):
    files, stats, uses, held, still = {}, [], [], [], []
    for k, (name, make) in enumerate(THINGS):
        meshes = list(make()) if make else [speck()]
        block = USED[name][1:] if name in USED else FLOOR if name == 'Floor' else None
        if block:
            box = b.box(*block, NIGHT)
            raw = b.nif.static('FCHill' + name, meshes, (box.v, box.t))
        else:
            raw = b.nif.static('FCHill' + name, meshes)
        path = FOLDER / (name + '.nif')
        files[Path('meshes') / path] = raw
        points = np.vstack([m.v for m in meshes] + ([np.array(block)] if block else []))
        fields = sub('EDID', 'FCHill' + name) + sub('OBND', P('<6h', *np.floor(points.min(0)).astype(int), *np.ceil(points.max(0)).astype(int)))
        if name in USED:
            fields += sub('FULL', USED[name][0])
        fields += sub('MODL', str(path).replace('/', '\\'))
        if name in USED:
            uses.append(rec('ACTI', BASE + k, fields + sub('SCRI', script)))
        else:
            stats.append(rec('STAT', BASE + k, fields))
        if name in ('Land', 'Town'):
            still.append(ref(FIRST + k, BASE + k, (*HILL, 0), 0, name='FCHill' + name + 'Ref'))
        else:
            held.append(ref(FIRST + k, BASE + k, AWAY[:3], 0, name='FCHill' + name + 'Ref', persist=True))
    return files, stats, uses, held, still


def graves():
    """The open one before the knees, the others about it as they happened to be dug."""
    x, y = HILL
    rows = [(OPEN_GRAVE, x, y + GRAVE, -RIM, 0)]
    places = ((-168, 60, 8), (-215, 190, -14), (150, 150, 11), (232, 40, -6), (-120, 300, 17), (96, 330, -9), (260, 260, 5), (-300, -40, 12))
    for number, (dx, dy, turn) in zip(CROSSES, places):
        rows.append((number, x + dx, y + dy, float(slope(np.array(float(dx)), np.array(float(dy)))) + 6, turn))
    return b''.join(ref(FIRST + len(THINGS) + k, base, (px, py, pz), turn) for k, (base, px, py, pz, turn) in enumerate(rows))


# What lights the crosses: the lamps of the truck behind, low and warm, and a little of the moon from the side.
GLOW = (('TruckLamps', (62, -190, 78), 900, (255, 206, 150), 1.5), ('Moon', (-420, 380, 420), 1300, (96, 118, 160), .8))


def lamps():
    return b''.join(rec('LIGH', b.OWN | 0x1C30 + k, sub('EDID', 'FCHill' + name) + sub('OBND', bytes(12))
                        + sub('DATA', P('<iI4BIffIf', -1, reach, *rgb, 0, 0, 1., 90., 0, 0.)) + sub('FNAM', P('<f', power)))
                    for k, (name, _, reach, rgb, power) in enumerate(GLOW))


def glow():
    return b''.join(ref(b.OWN | 0x1C5C + k, b.OWN | 0x1C30 + k, (HILL[0] + x, HILL[1] + y, z), 0) for k, (_, (x, y, z), *_) in enumerate(GLOW))


def made(out, script, data=None):
    """Gives (groups of people, their movements and the things one can use; statics; persistent places; still places)."""
    faces, folk = road_cast.sources(data)
    files, stats, uses, held, still = assets(script)
    people_, packages, voices = [], [], []
    for k, person in enumerate(people(faces, folk)):
        borrowed = faces.book()['NPC_', folk.PLAIN[person.woman]]
        people_.append(folk._person(k, person, borrowed, ids=(PERSON + k, PACKAGE + k, VOICE + k)))
        packages.append(folk._routine(PACKAGE + k, f'FCHill{person.name}Wait', 0, True, 0))
        voices.append(rec('VTYP', VOICE + k, sub('EDID', f'FCHill{person.name}Voice') + sub('DNAM', bytes([1 + 2 * person.woman]))))
        held.append(road_cast.placement('ACHR', HERE + k, 'Hill' + person.name, PERSON + k, person.at))
        for path, pixels in faces.skins(person.face, b.PLUGIN, PERSON + k):
            files[Path(path.replace('\\', '/'))] = pixels
    idles = []
    for k, (name, raw) in enumerate(Poses().movements()):
        path = Path('Characters/_Male/IdleAnims/FCRoad') / f'Hill{name}.kf'
        files[Path('meshes') / path] = raw
        idles.append(rec('IDLE', IDLE + k, sub('EDID', 'FCHill' + name) + sub('MODL', str(path).replace('/', '\\')) + sub('ANAM', bytes(8))
                         + sub('DATA', bytes((0x47, 255, 255, 0, 0, 0, 0, 0)))))
    for path, raw in files.items():
        target = Path(out) / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(raw)
    groups = b''.join(group(kind, 0, b''.join(rows)) for kind, rows in (('NPC_', people_), ('IDLE', idles), ('PACK', packages), ('VTYP', voices), ('ACTI', uses)))
    return groups, b''.join(stats), b''.join(held), b''.join(still) + graves() + glow()
