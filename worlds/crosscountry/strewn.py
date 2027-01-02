"""What the blasts threw about: round each crater, and all along the road.

The things of a town lie thickest near it and thin out along the way, where those of the next town begin, so that halfway
between two towns both lie mixed. A few went right across the country. Everything is a piece of the games themselves, it
lies as things lie that were thrown, and nothing lies on a road, a yard or another thing.
"""
import hashlib
import math
import random
import re
from functools import lru_cache

import numpy as np

from . import lining
from .records import P, SELF, rec, sources, sub

BOMB = SELF + 0x1160                            # Megaton's bomb, only to look at: the game's own has a script of its town
BOMB_MODEL = 'Architecture\\Megaton\\MegatonAtomicBomb.NIF'
# Whole cars that only stand there. The game's own (on the right) burn and blow up, one after the other along a road.
PARKED = {SELF + 0x1161 + n: twin for n, twin in enumerate((0x14e78, 0x15608, 0x1cb29, 0x1cccb, 0x22893, 0x6014e79))}
WARNING, WARNING2, WARNING3 = 0x6037fda, 0x6037fdf, 0x6037fe0
STONES, CRATER_RUBBLE, SMOKE, FIRE = 0x4003739, 0xb2316, 0x71fed, 0x17120e
CARS = 0x225e8, 0x225fe, 0x25fdc, 0x17150c
DEAD_TREES = 0x155a9, 0x155ab, 0x155ad
CHAIR, BONES, BONES2, WARHEAD, TOXIC, DRUM = 0xf203b, 0x16192c, 0x16192d, 0x40046c8, 0x47b33, 0x3d5b0
MILL, PYLON, BOATS = 0x10515e, 0x1758ce, (0x453bc, 0x45262, 0x4526c)

# What one knows a place by, west to east: the Mojave, the eight stretches, the Capital.
TOWNS = (
    (0x10b597, 0xf53af, 0xfa2e2, 0x15d75e, 0x162ca1, 0x1241bb, 0xe93a1),                       # Goodsprings and the Strip
    (0xbafe6, 0x469d2, 0x47b33, 0x3ddba, 0x137bd9, 0x25fdc),                                   # Freight Yard
    (0xa28f9, 0x15857, 0x1f557, 0x5669a, 0x50584, 0x607699c, 0xccf65, 0x15857),                # Kingman Motor Court
    (0x90f2a, 0x161991, 0x161997, 0xce9a6, 0x161994, 0x7d323),                                 # Albuquerque Depot
    (0x8f24a, 0x90a26, 0x90a27, 0x10515e, 0x10515f),                                           # Amarillo Elevator
    (0x47b34, 0x700b9ec, 0x137afd, 0x469d4, 0x47b33),                                          # Tulsa Exchange
    (0x453bc, 0x45262, 0x4526c, 0x12b4bb, 0xa007bf8, 0x6052eae, 0x45301),                      # Saint Louis Wharf
    (0x5997c, 0x5997e, 0x10a713, 0x8003766, 0x59978, 0x10a713),                                # Charleston Works
    (0x6014e79, 0x20765, 0x153ed, 0x14a8b, 0x225fe, 0x60500d3),                                  # Fairfax Motor Pool
    (0x60695d3, 0x60500d3, 0x225fe, 0x6000a58, 0x60a4b3c, 0x1f970, 0x60404c2),    # the Capital
)
# How did that get here? One of each for a stretch, never near the place it is from.
FAR = {1: (0x45262, 0xa007bf8), 2: (0x60695d3, 0x90a26), 3: (0xa007bf8, 0x453bc), 4: (0x607699c, 0x60a4b3c),
       5: (0x10b597, 0x601ec13), 6: (0x15d75e, 0x607699c), 7: (0x607699c, 0x453bc), 8: (0xe93a1, 0x10515e)}
EVERY = 4300                                    # units between two trails along a road
# What lies at the two ends of each back road, north and south: one great thing from somewhere else altogether.
# Nothing that everybody knows, such as a statue or the sign of a casino: that belongs to its own place.
GIANTS = ((0x452df, 0x90a26), (0x60b9db9, 0x452df), (0xe8d0e, 0x928f3), (0xf2043, 0x161992),
          (0x10515f, 0xf53b1), (0x90a26, 0x452df), (0x60193ca, 0xe8d0e), (0xf2043, 0x10515f))
TIPPED = 0x10515f, 0x60b9db9         # those that stand on a pole or a foot: thrown, they lie
CLEAR = 430                                     # from the middle of a road to the nearest edge of a thing
VERGE = 180                                     # and to whatever a thing that has fallen over stretches out


@lru_cache(None)
def bounds():
    """How large the game says each of these things is."""
    wanted = {base for town in TOWNS for base in town} | {base for two in (*FAR.values(), *GIANTS) for base in two} | {
        *CARS, *DEAD_TREES, *BOATS, MILL, WARHEAD, TOXIC, DRUM, CHAIR, BONES, BONES2, STONES, CRATER_RUBBLE, WARNING, WARNING2, WARNING3}
    found = {}
    for source in sources():
        for kind in (b'STAT', b'MSTT', b'SCOL', b'ACTI', b'CONT', b'TREE', b'FURN', b'LIGH'):
            for form, fields in source.named(kind):
                if form in wanted:
                    found[form] = np.array(np.frombuffer(dict(fields)[b'OBND'], '<i2').reshape(2, 3), float)
    if missing := wanted - set(found):
        raise ValueError(f'not in the games: {[hex(base) for base in sorted(missing)]}')
    found[BOMB] = np.array(((-211, -211, -94), (207, 211, 767)), float)
    return found


def definitions():
    return rec('STAT', BOMB, sub('EDID', 'FCWDud') + sub('OBND', P('<6h', -211, -211, -94, 207, 211, 767)) +
               sub('MODL', BOMB_MODEL)) + b''.join(
        rec('STAT', form, sub('EDID', f'FCWParked{n}') + sub('OBND', bytes(12)) + sub('MODL', models()[form])) for n, form in enumerate(PARKED))


def turned(yaw, pitch, roll):
    """The turn of a placed thing for points in rows, as the game does it."""
    x, y, z = -np.radians((pitch, roll, yaw))
    rx = np.array([[1, 0, 0], [0, np.cos(x), -np.sin(x)], [0, np.sin(x), np.cos(x)]])
    ry = np.array([[np.cos(y), 0, np.sin(y)], [0, 1, 0], [-np.sin(y), 0, np.cos(y)]])
    rz = np.array([[np.cos(z), -np.sin(z), 0], [np.sin(z), np.cos(z), 0], [0, 0, 1]])
    return (rx @ ry @ rz).T


def fallen(bearing, lean=86):
    """The tip and roll of a tall thing whose top lies towards ``bearing``. The game tips over fixed axes, however a thing is turned."""
    lean, bearing = math.radians(lean), math.radians(bearing)
    x, y, z = math.sin(bearing) * math.sin(lean), math.cos(bearing) * math.sin(lean), math.cos(lean)
    return math.degrees(math.atan2(y, z)), -math.degrees(math.asin(x))


def about(axis, degrees):
    """The turn round an axis, for points in columns."""
    x, y, z = axis / np.linalg.norm(axis)
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    cross = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + s * cross + (1 - c) * cross @ cross


def angles(turn):
    """Yaw, pitch and roll of a whole turn: the other way round from ``turned``."""
    x = math.atan2(-turn[1, 2], turn[2, 2])
    y = math.asin(max(-1., min(1., turn[0, 2])))
    z = math.atan2(-turn[0, 1], turn[0, 0])
    return -math.degrees(z), -math.degrees(x), -math.degrees(y)


def resting(terrain, x, y, yaw, room, axis=(0, 1, 0), over=0):
    """Yaw, pitch and roll of a thing that rolled ``over`` its own axis and now lies with the slope."""
    dx, dy = ((terrain.ground(x + a * room, y + b * room) - terrain.ground(x - a * room, y - b * room)) / (2 * room) for a, b in ((1, 0), (0, 1)))
    slope = np.eye(3) if math.hypot(dx, dy) < 1e-6 else about(np.array([-dy, dx, 0]), -math.degrees(math.atan(math.hypot(dx, dy))))
    return angles(slope @ about(np.array([0, 0, 1]), -yaw) @ about(np.array(axis, float), over))


@lru_cache(None)
def models():
    found = {BOMB: BOMB_MODEL}
    for source in sources():
        for kind in (b'STAT', b'MSTT', b'SCOL', b'ACTI', b'CONT', b'TREE', b'FURN', b'LIGH'):
            for form, fields in source.named(kind):
                if b'MODL' in dict(fields):
                    found[form] = dict(fields)[b'MODL'].split(b'\0')[0].decode('cp1252')
    found.update((form, found[twin]) for form, twin in PARKED.items())
    found.update((form, found[base]) for base, form in lining.LINED.items())        # the same shape, with backs
    return found


@lru_cache(None)
def solid_corners(file):
    """The corners of everything solid in a model, in rows. The inspector keeps what it has read, for reading one takes a second."""
    from ..inspector_files import read
    from .walkable import MODELS
    import scene as scanner
    from rays import SOLID
    raw = read('meshes\\' + file)
    shape = scanner._models({file: raw}, {file: hashlib.sha256(raw).hexdigest()[:16]}, MODELS)[file]
    return shape.corners[np.asarray(shape.kinds) & SOLID == 0].reshape(-1, 3)


@lru_cache(None)
def span(base):
    """From one corner of a thing to the far one. 0 for what is not solid, as smoke."""
    points = solid_corners(models()[base])
    return float(np.linalg.norm(np.ptp(points, axis=0))) if len(points) else 0.


@lru_cache(None)
def outline(base):
    """The points of a thing that stick out furthest, all round: whichever way it is turned, one of them is its lowest."""
    points = solid_corners(models()[base])
    if not len(points):                         # smoke and fire have no shape
        return np.zeros((1, 3))
    n = np.arange(1500)
    up, turn = 1 - (2 * n + 1) / len(n), n * math.pi * (3 - math.sqrt(5))
    ways = np.stack([np.sqrt(1 - up * up) * np.cos(turn), np.sqrt(1 - up * up) * np.sin(turn), up], 1)
    return points[np.unique([np.argmax(points @ way) for way in ways])].astype(float)


def lay(scene, base, x, y, yaw=0, pitch=0, roll=0, *, scale=1, sunk=.12):
    """Puts a thing down as it lies: its own shape touches the ground, and a part of it is in the ground."""
    t = scene.terrain
    points = outline(base) @ turned(yaw, pitch, roll) * scale
    height = np.ptp(points[:, 2])
    # The height at which the first of its points would touch. On a slope the others hang, so it sinks a little more there.
    foot = points[points[:, 2] < points[:, 2].min() + max(40, .12 * height)]
    ground = np.array([t.ground(x + dx, y + dy) for dx, dy, _ in foot])
    z = float(np.min(ground - foot[:, 2]))
    scene.stat(base, x, y, z - sunk * min(height, 420), yaw, scale=scale, pitch=pitch, roll=roll)


def lay_beside(scene, base, x, y, yaw=0, pitch=0, roll=0, *, scale=1, sunk=.12):
    """The same for a thing that was thrown, which must not reach into a road: a mast is long, and falls where it likes."""
    t = scene.terrain
    points = outline(base) @ turned(yaw, pitch, roll) * scale
    if min(t.clearance(x + dx, y + dy) for dx, dy, _ in points) < VERGE:
        return False
    lay(scene, base, x, y, yaw, pitch, roll, scale=scale, sunk=sunk)
    return True


def hang(terrain, base, x, y, yaw=0, pitch=0, roll=0, scale=1):
    """How far the ground falls away under the foot of a standing thing: so much deeper it has to stand for no corner to hang."""
    points = outline(base) @ turned(yaw, pitch, roll) * scale
    foot = points[points[:, 2] < points[:, 2].min() + max(40, .1 * np.ptp(points[:, 2]))]
    here = terrain.ground(x, y)
    return max(0., here - min(terrain.ground(x + dx, y + dy) for dx, dy, _ in foot))


HANGS = 110                                     # units: how far the ground may fall away under something that lies on it


def along_slope(terrain, x, y, bearing, long=900):
    """How far from upright a trunk leans that lies flat on the ground there, with its top towards the bearing. None: most of it would hang in the air."""
    turn = math.radians(bearing)
    here = terrain.ground(x, y)
    rises = [(far, terrain.ground(x + far * math.sin(turn), y + far * math.cos(turn)) - here) for far in np.linspace(long / 6, long, 6)]
    slope = max(rise / far for far, rise in rises)                      # it rests on whatever reaches highest under it
    if max(slope * far - rise for far, rise in rises) > HANGS:
        return None
    return 88 - math.degrees(math.atan(slope))


def reach(base, scale=1):
    low, high = bounds()[base]
    return float(np.hypot(*np.maximum(np.abs(low[:2]), np.abs(high[:2])))) * scale


UNDERSIDE = .2                                  # of what one sees from above. A heap that has less is open below
ROUGH = re.compile('rock|rubble|debris|slab|chunk|boulder|brick|tire|barrel')          # lies any way at all


@lru_cache(None)
def heap(base):
    """Whether a thing has nothing below, because the games press it into the ground. Tipped over, it would be an empty shell."""
    corners = solid_corners(models()[base]).reshape(-1, 3, 3)
    faces = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])[:, 2]
    return bool(-faces[faces < 0].sum() < UNDERSIDE * faces[faces > 0].sum())


class Thrower:
    """Finds free ground for thrown things."""

    def __init__(self, scene):
        self.scene, self.terrain = scene, scene.terrain
        self.rng = random.Random(scene.r.seed * 7919 + scene.r.number)
        # One has to be able to read a sign, so nothing lands in front of it.
        self.taken = np.array([(x, y, 90) for x, y in scene.put] + [(x, y, 420) for x, y in scene.signs] +
                              [(x, y, .8 * half) for x, y, half in scene.cliffs] or [(1e9, 1e9, 0)], float)

    def free(self, x, y, room):
        t = self.terrain
        # Nothing lies across the edge of the land.
        if not (t.x0 + room + 700 < x < t.x0 + 128 * (t.heights.shape[1] - 3) - room - 700):
            return False
        if t.clearance(x, y) < CLEAR - 91 + room or t.property(x, y, room):
            return False
        return float(np.min(np.hypot(self.taken[:, 0] - x, self.taken[:, 1] - y) - self.taken[:, 2])) > .8 * room

    def take(self, x, y, room):
        self.taken = np.vstack([self.taken, (x, y, room)])

    def throw(self, base, x, y, *, away=None, scale=1, flat=.5):
        """``away``: the bearing it was thrown to. ``flat``: how often it lies on its side."""
        rng = self.rng
        low, high = bounds()[base]
        tall = high[2] - low[2]
        if not self.free(x, y, min(reach(base, scale), 1100)):
            return False
        wide, deep = high[0] - low[0], high[1] - low[1]
        long = (1, 0, 0) if wide > deep else (0, 1, 0)
        way = rng.randrange(360) if away is None else (away + rng.uniform(-14, 14)) % 360
        over = rng.uniform(-3, 3)
        if rng.random() < flat and not heap(base):
            if tall > 1.4 * max(wide, deep):
                # It fell over, with its top away from the blast.
                long, over = (1, 0, 0), -rng.uniform(85, 90)
            elif max(wide, deep) > 1.4 * min(wide, deep):
                # A wreck rolls over its length, and comes to rest on a side or on its roof. It stands on no edge and not on its nose.
                over = rng.choice((-1, 1)) * rng.choice((rng.uniform(85, 95), rng.uniform(85, 95), rng.uniform(175, 180)))
            else:
                over = rng.choice((-1, 1)) * (rng.uniform(24, 95) if ROUGH.search(models()[base].lower()) else rng.uniform(85, 95))
        yaw, pitch, roll = resting(self.terrain, x, y, way, max(128, .5 * max(wide, deep) * scale), long, over)
        # Over a crest or a ditch one end of it would hang in the air.
        t, half = self.terrain, .45 * max(wide, deep) * scale
        ends = [t.ground(x + half * math.sin(a), y + half * math.cos(a)) + t.ground(x - half * math.sin(a), y - half * math.cos(a)) for a in np.arange(0, math.pi, math.pi / 4)]
        if max(abs(both / 2 - t.ground(x, y)) for both in ends) > HANGS:
            return False
        if not lay_beside(self.scene, base, x, y, yaw % 360, pitch, roll, scale=scale, sunk=rng.uniform(.08, .24)):
            return False
        self.take(x, y, .8 * min(reach(base, scale), 1100))
        return True


def craters(thrower):
    """What stands and lies round each hit. Everything tall fell away from it."""
    scene, rng = thrower.scene, thrower.rng
    r, t = scene.r, scene.terrain

    def ring(blast, count, near, far, bases, **more):
        for n in range(count):
            turn = 2 * math.pi * (n + rng.random() * .8) / count
            off = blast.wide * math.sqrt(rng.uniform(near ** 2, far ** 2))
            thrower.throw(rng.choice(bases), blast.x + off * math.sin(turn), blast.y + off * math.cos(turn), away=math.degrees(turn), **more)

    def felled(blast, count, near, far, bases, scale=(.9, 1.3), lean=False):
        """Trees and masts, laid down with their tops away from the blast. With ``lean`` those far out only lean."""
        for n in range(count):
            turn = 2 * math.pi * (n + rng.random()) / count
            off = blast.wide * math.sqrt(rng.uniform(near ** 2, far ** 2))
            x, y = blast.x + off * math.sin(turn), blast.y + off * math.cos(turn)
            if thrower.free(x, y, 120):
                bearing = math.degrees(turn) + rng.uniform(-9, 9)
                down = along_slope(t, x, y, bearing)
                if down is None:
                    continue
                if lean and off > .68 * far * blast.wide:
                    down = min(down, 88) * rng.uniform(.25, .6)     # on a steep slope the ground is further down than level
                lay_beside(scene, rng.choice(bases), x, y, rng.randrange(360), *fallen(bearing, down + rng.uniform(-4, 1)), scale=rng.uniform(*scale), sunk=.16)
                thrower.take(x, y, 60)

    for blast in t.blast:
        wide = blast.wide
        if blast.kind == 'dud':
            floor = t.ground(blast.x, blast.y)
            scene.stat(BOMB, blast.x, blast.y, floor + 20, 40, pitch=148, roll=9)
            # The neighbours come out in the evening to look at it. So far it has not disappointed anybody.
            for n in range(9):
                turn = math.radians(60 + 26 * n)
                x, y = blast.x + 1.5 * wide * math.sin(turn), blast.y + 1.5 * wide * math.cos(turn)
                scene.stat(CHAIR if n % 4 else BONES, x, y, t.ground(x, y) + (34 if n % 4 else 4), math.degrees(turn) + 180)
        elif blast.kind == 'air':
            felled(blast, 460, 2.2, 1.35 * blast.reach / wide, DEAD_TREES, (.9, 1.7), lean=True)
            for n in range(9):                  # straight under it the trees still stand: there the wind came from above
                turn = 2 * math.pi * n / 9
                x, y = blast.x + 1.1 * wide * math.sin(turn), blast.y + 1.1 * wide * math.cos(turn)
                scene.stat(rng.choice(DEAD_TREES), x, y, t.ground(x, y) - 14, rng.randrange(360), scale=1.2)
        elif blast.kind == 'great':
            felled(blast, 16, 1.4, 2.7, (MILL,) if r.number == 4 else (0x1f970, 0x20765), (1.1, 1.6))
            felled(blast, 34, 1.5, 3., DEAD_TREES)
            ring(blast, 26, 1.25, 2.4, CARS + (0x6014e79,), flat=.85)
        elif blast.kind == 'pond':
            ring(blast, 7, .55, 1.05, BOATS, flat=.3)
            ring(blast, 8, 1.2, 1.9, CARS, flat=.6)
        elif blast.kind == 'sink':
            # The seam under it has burned since the war.
            for n in range(5):
                turn = 2 * math.pi * n / 5 + 1
                x, y = blast.x + .45 * wide * math.sin(turn), blast.y + .45 * wide * math.cos(turn)
                scene.stat(SMOKE, x, y, t.ground(x, y) + 20, scale=2.2)
                if n % 2:
                    scene.stat(FIRE, x, y, t.ground(x, y) + 4)
            ring(blast, 5, .7, 1.1, (0x10a713, 0x5997c, DRUM), flat=.8)
            # The ground went from under the trees round it: they lean inwards.
            for n in range(16):
                turn = 2 * math.pi * (n + rng.random()) / 16
                x, y = blast.x + (off := wide * rng.uniform(.8, 1.35)) * math.sin(turn), blast.y + off * math.cos(turn)
                if thrower.free(x, y, 90):
                    lay_beside(scene, rng.choice(DEAD_TREES), x, y, rng.randrange(360), *fallen(math.degrees(turn) + 180, rng.uniform(18, 62)), scale=rng.uniform(.9, 1.4), sunk=.2)
                    thrower.take(x, y, 60)
        elif blast.kind == 'silo':
            ring(blast, 5, 1.1, 1.7, (WARHEAD, DRUM, TOXIC), flat=.8)
            felled(blast, 12, 1.3, 2.4, DEAD_TREES)
        elif blast.kind == 'hit':
            ring(blast, 12, 1.2, 2.3, CARS, flat=.8)
            felled(blast, 70 if r.number in (5, 6, 7) else 18, 1.3, 3.1, DEAD_TREES)            # in the woods it took a whole circle down
            ring(blast, 4, .5, 1., (DRUM, TOXIC), flat=.6)
        else:
            ring(blast, 3, 1.15, 1.9, (CARS[0], CARS[2], DRUM), flat=.8)
            felled(blast, 5, 1.2, 2.2, DEAD_TREES)
        # Loose earth and stone on the rim. Round a small hole they are small too, or they would hang over its edge like a roof.
        small = min(1, wide / 1800)
        for n in range(max(4, int(wide / 160))):
            turn = 2 * math.pi * (n + rng.random()) / max(4, int(wide / 160))
            x, y = blast.x + rng.uniform(.95, 1.25) * wide * math.sin(turn), blast.y + rng.uniform(.95, 1.25) * wide * math.cos(turn)
            stone = dict(base=rng.choice((STONES, STONES, CRATER_RUBBLE)), x=x, y=y, yaw=rng.randrange(360), scale=rng.uniform(.5, 1.3) * small, sunk=.35)
            if scene.legible(x, y, 480):
                lay_beside(scene, **stone)
        warned(thrower, blast)


def warned(thrower, blast):
    """The state had just enough time to put up signs. They stand where the road comes nearest."""
    scene, t = thrower.scene, thrower.terrain
    if blast.kind in ('stray', 'stick'):
        return
    for d, sign in ((-1, WARNING), (1, WARNING2 if blast.kind != 'dud' else WARNING3)):
        y = blast.y + d * (blast.wide + 700)
        road = t.route(y)[0]
        side = 1 if blast.x > road else -1
        x = road + side * 610
        if t.clearance(x, y) > 330 and not t.property(x, y, 60):
            scene.stat(sign, x, y, t.ground(x, y) - 4, 90 if d < 0 else 270)


def trail(thrower, town, x, y, away, other=None, count=10):
    """A great thing and what came off it on the way: dense behind it, then smaller and further apart, in a narrow fan."""
    rng, turn = thrower.rng, math.radians(away)
    bases = [rng.choice(TOWNS[other if other is not None and rng.random() < .4 else town]) for _ in range(count)]
    bases = sorted(bases, key=lambda base: -reach(base))
    # Never the same thing twice in a row, and small stuff at the end of every trail.
    bases = [base for n, base in enumerate(bases) if n == 0 or base != bases[n - 1]] + rng.sample((*CARS, DRUM, STONES, CRATER_RUBBLE, STONES), 4)
    put, off, bend = 0, 0., rng.choice((-1, 1)) * rng.uniform(.00006, .00016)          # a thing that tumbles does not run dead straight
    for n, base in enumerate(bases):
        size = min(reach(base), 1100)
        off += .8 * size if n else 0
        for tries in range(4):
            side = bend * off * off + rng.gauss(0, 40 + .11 * off)
            if thrower.throw(base, x + off * math.sin(turn) + side * math.cos(turn), y + off * math.cos(turn) - side * math.sin(turn), away=away, flat=.7):
                put += 1
                break
            off += 60
        off += .8 * size + rng.uniform(10, 40 + 45 * n)
    return put


def along(thrower):
    """The hodgepodge between two towns, on both roads: trails of it, with open ground between."""
    rng, t, r = thrower.rng, thrower.terrain, thrower.scene.r
    count = 0
    for low in (False, True):
        middle = r.town_y if low else 0
        for y in range(-r.mouths + 5200, r.mouths - 5200, EVERY):
            y += rng.randrange(-900, 900)
            way = abs(y - middle) / r.mouths     # 0 in the town, 1 at the tunnel
            next_town = r.number - 1 if y > 0 else r.number + 1
            mostly, other = (next_town, r.number) if rng.random() < .08 + .72 * way else (r.number, next_town)
            side = rng.choice((-1, 1))
            x = t.route(y, low)[0] + side * (CLEAR + 420 + rng.expovariate(1 / 700))
            # It all flew away from the nearest hit, and hardly ever along the road.
            hit = min(t.blast, key=lambda blast: math.hypot(blast.x - x, blast.y - y))
            away = math.degrees(math.atan2(x - hit.x, y - hit.y)) + rng.uniform(-25, 25)
            count += trail(thrower, mostly, x, y, away, other, rng.randrange(6, 12))
    # And what came from the other end of the country lies near the road, where one sees it.
    for n, base in enumerate(FAR[r.number]):
        for _ in range(40):
            y = rng.uniform(.25, .7) * (1, -1)[n] * r.fork
            x = t.route(y)[0] + rng.choice((-1, 1)) * (CLEAR + 200 + min(reach(base), 600) + rng.uniform(0, 500))
            if thrower.throw(base, x, y, flat=.5):
                count += 1
                break
    return count


def back_ways(thrower):
    """The first thing one sees on the back road, at either end."""
    t, r, rng = thrower.terrain, thrower.scene.r, thrower.rng
    for end, base in zip((1, -1), GIANTS[r.number - 1]):
        for n in range(60):
            side = (-1, 1)[n % 2]
            y = end * (r.mouths - rng.uniform(2300, 4300))
            x = t.route(y, True)[0] + side * (CLEAR + 620 + reach(base) + rng.uniform(0, 60 + 30 * n))
            if thrower.free(x, y, min(reach(base), 900)):
                pitch, roll = (rng.uniform(74, 86), 0) if base in TIPPED else (rng.uniform(5, 13), rng.uniform(-13, 13))
                lay(thrower.scene, base, x, y, rng.randrange(360), pitch, roll, sunk=.6)
                thrower.take(x, y, .8 * min(reach(base), 1100))
                trail(thrower, r.number - 1 if end == 1 else r.number + 1, x, y - end * (reach(base) + 500), 180 if end == 1 else 0, r.number, 8)
                break
        else:
            raise ValueError(f'{r.key}: no room for {base:x} at the end {end}')


def dam(thrower):
    """Where the river ends: the hillside came down into it, and what the water carried lies against that."""
    t, r, rng = thrower.terrain, thrower.scene.r, thrower.rng
    if r.bridge is None:
        return
    for n in range(46):
        x = r.side * rng.triangular(4300, 7300, 6200)
        y = r.bridge + 275 * math.sin(x / 1650) + rng.gauss(0, 1100)
        if t.clearance(x, y) < CLEAR or t.property(x, y, 200):
            continue
        base = rng.choice((0x4003739, 0x4003739, CRATER_RUBBLE, *DEAD_TREES, *CARS) if n > 8 else (0x4003739,))
        size = rng.uniform(1.6, 3.4) if base in (0x4003739, CRATER_RUBBLE) else 1
        lay(thrower.scene, base, x, y, rng.randrange(360), rng.uniform(-25, 25) if size > 1 else 82, rng.uniform(-25, 25), scale=size, sunk=.3)
        thrower.take(x, y, 100)


def build(scene):
    thrower = Thrower(scene)
    # The great things at the tunnels need their whole width, not only the spot that they stand on.
    from .mouths import pieces
    for _, _, base, x, y, _, _, size, _, _ in pieces(scene.r):
        thrower.take(x, y, .8 * size * min(float(np.hypot(*outline(base)[:, :2].T).max()), 1400))
    dam(thrower)
    craters(thrower)
    back_ways(thrower)
    print('Strewn', scene.r.key, along(thrower), 'pieces of towns,', len(scene.terrain.blast), 'craters', flush=True)
