"""The swamp west of Miami: black water, cypresses with moss, sawgrass, the boat stand on stilts, and the nest of the gators.

Metres; x is east, y is north, the water stands at 0. The nest is in the middle.
"""
from functools import lru_cache

import numpy as np

import growth
import station
from growth import drape, floats
from kit.building import Build, lattice, turn
from kit.surfaces import MATERIALS

HALF = 117.                               # from the middle to the edge of what is built
NEST, HUT, HUT_TURN = np.array((0., 14.)), np.array((25., -13.)), 24.
CAMP = np.array((27., -34.))               # a dry hummock where the skinners sleep
DECK = 1.15                               # height of the boards of the stand
SUNK = (18.4, -16.6)                       # where a rowing boat lies full of water at its rope
WAY_IN = np.array(((-20., -117.), (-12., -84.), (-2., -58.), (6., -36.), (4., -18.), (-14., -7.), (-36., -2.), (-62., 10.), (-90., 4.), (-117., 12.)))      # the deep channel
CHANNEL = np.vstack([(500., -168.), (70., -160.), (10., -143.), WAY_IN, (-143., 40.), (-160., 100.), (-168., 500.)])   # it bends behind trees, so that nobody looks out of the swamp along it


# ---- the ground ----

LUCK = np.random.default_rng(404).random((64, 64))


def lumps(x, y, wide, seed=0):
    """Soft hills, -1 to 1, about ``wide`` metres across."""
    x, y = np.asarray(x) / wide + 31.7 + seed * 5.3, np.asarray(y) / wide + 17.2 + seed * 9.1
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    f, g = x - i, y - j
    f, g = f * f * (3 - 2 * f), g * g * (3 - 2 * g)
    at = lambda a, b: LUCK[a % 64, b % 64]
    return 2 * ((at(i, j) * (1 - f) + at(i + 1, j) * f) * (1 - g) + (at(i, j + 1) * (1 - f) + at(i + 1, j + 1) * f) * g) - 1


def beside(x, y, line):
    """How far a place is from a line."""
    far = np.full(np.shape(x), 1e9)
    for a, b in zip(line, line[1:]):
        t = np.clip(((x - a[0]) * (b - a)[0] + (y - a[1]) * (b - a)[1]) / ((b - a) ** 2).sum(), 0, 1)
        far = np.minimum(far, np.hypot(x - a[0] - t * (b - a)[0], y - a[1] - t * (b - a)[1]))
    return far


def ease(v, a, b):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def wild(x, y):
    """Height of the ground before anybody built a road. Most of it lies a little under water; hummocks stand out, and the channel is deep."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    high = -.62 + .85 * lumps(x, y, 21) + .30 * lumps(x, y, 8, 1) + .08 * lumps(x, y, 3, 2)
    bank = np.hypot((x - NEST[0]) / 1.35, y - NEST[1] - 1) + 1.6 * lumps(x, y, 7, 3)
    high = high + (.95 + .14 * lumps(x, y, 4, 4) - high) * (1 - ease(bank, 8.5, 16.))
    stand = np.hypot(x - HUT[0], y - HUT[1])
    high = high + (-.95 - high) * (1 - ease(stand, 6, 11))
    camp = np.hypot(x - CAMP[0], y - CAMP[1]) + 1.2 * lumps(x, y, 6, 12)
    high = high + (.52 + .08 * lumps(x, y, 4, 13) - high) * (1 - ease(camp, 5.2, 11.5))
    deep = beside(x, y, CHANNEL) + .8 * lumps(x, y, 6, 5)
    high = high + (.30 + .42 * lumps(x, y, 9, 21) + .16 * lumps(x, y, 4, 23) - high) * .9 * ease(np.maximum(abs(x), abs(y)) + 8 * lumps(x, y, 17, 22) + 3 * lumps(x, y, 6, 24), HALF + 4, HALF + 15)     # a bank closes the swamp off
    return high + (-2.35 - high) * (1 - ease(deep, 3.2, 9.5))


def ground(x, y):
    """Height of the ground. The Low Road lies on a dam that has sunk."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    high = wild(x, y)
    return high + (station.crown(y) - .16 - high) * (1 - ease(beside(x, y, station.ROAD), 3.9, 7.2))


# ---- where things grow ----

# Every shape of tree, by its number in the lists of places. Those from NEAR on are plain ones that only stand in the haze.
@lru_cache
def kinds():
    return [growth.cypress(301), growth.cypress(302, 21., 1.35, .60, 15, (3., 6.2), 'flat', rise=.42, thick=.13, moss=4, grain=1.4), growth.cypress(303, 15., 1.2, .46, 13, (1.8, 4.6), 'loose', (5.2, 1.6), moss=6),
            growth.snag(304), growth.cypress(305, 26., 2.7, .30, 15, (4.5, 8.2), 'loose', thick=.30, rise=.3, moss=7, tuft=1.4, sides=57, grain=2.1), growth.claw(306), growth.twins(307), growth.cypress(309, 8.5, .5, .30, 24, (.5, 1.7), 'cone', (.7, .3), moss=1, tuft=.72, thick=.03, sides=17),
            growth.cypress(310, 18.5, 1.3, .36, 14, (1.2, 4.8), 'cone', (-1.6, 1.8), moss=3, grain=1.3),
            growth.claw(320, 17., 1.7, 13, (1.6, 3.4), .3), growth.claw(323, 9.5, 1.9, 5, (3.4, 6.2), 1.9), growth.twins(326, ((16., .9, (.3, 3.4), (.2, .9)), (11., .8, (-2., -1.2), (-.8, -.3)))),
            growth.cypress(331, 16.5, 1.35, .34, 15, (1.5, 3.4), 'loose', (-2.6, 3.4), moss=5, grain=1.2), growth.cypress(334, 23., 1.5, .22, 24, (1.4, 4.4), 'cone', (.8, -.6), moss=4, grain=1.5), growth.cypress(336, 10.5, 1.9, .5, 12, (2.2, 5.2), 'flat', (1.1, -.9), rise=.35, thick=.15, moss=6, grain=1.7),
            growth.cypress(311, 19., 1.3, .40, 9, (2.6, 5.2), 'loose', sides=17, moss=3, tuft=1.7, full=.7), growth.cypress(312, 24., 1.7, .52, 9, (3.4, 6.4), 'flat', rise=.4, thick=.14, sides=17, moss=3, tuft=1.9, full=.7), growth.cypress(313, 14., 1.1, .25, 9, (2., 4.6), 'cone', (2.6, -1.), sides=17, moss=2, tuft=1.6, full=.7), growth.claw(341, 15., 1.4, 7, (2., 4.4)),
            growth.snag(351, 13.5, .85, 7), growth.snag(356, 4.4, 1.7, 2)]


FOOT = 1.15, 1.35, 1.2, 1., 2.7, 1.5, 1.6, .5, 1.3, 1.7, 1.9, 1.7, 1.35, 1.5, 1.9, 1.3, 1.7, 1.1, 1.4, .85, 1.7      # half width of the foot of each
SNAG, GRANDMOTHER, CLAW, YOUNG, NEAR = 3, 4, 5, 7, 15
SNAGS = SNAG, 19, 20                                     # a crooked one, a tall thin one, a stump
DEAD, OFTEN = (*SNAGS, CLAW, 9, 10), (.10, .10, .08, .05, .07, .04, .05, .09, .09, .04, .04, .05, .08, .08, .04)      # how often each kind stands there
ROOM = {GRANDMOTHER: 2.6, YOUNG: -2.2}                   # metres more than others that these keep from their neighbours


def lies_free(x, y, hut=6.2, camp=5.6): return np.hypot((x - NEST[0]) / 1.2, y - NEST[1] + 2) > 6.5 and np.hypot(x - HUT[0], y - HUT[1]) > hut and np.hypot(x - CAMP[0], y - CAMP[1]) > camp and all(np.hypot(x - a, y - b) > 5 for a, b, *_ in GIANTS) and np.hypot(x - LOTS[0], y - LOTS[1]) > 5 and np.hypot(x + 98, y + 24.6) > 4


def off_the_road(x, y, room=4.6):
    """Whether a place keeps so many metres from the Low Road and from the station at its end."""
    return beside(x, y, station.ROAD) > room and not station.covers(x, y, room - 3.4)


def settled(kind, x, y, size):
    """How high a tree stands: its foot reaches the ground on the low side of a slope too."""
    reach, ring = .8 * size * FOOT[kind], np.linspace(0, 2 * np.pi, 9)[:-1]
    return float(ground(x + reach * np.cos(ring), y + reach * np.sin(ring)).min()) + .12


def trees():
    """Where they stand: (which, x, y, turn, size). Thick towards the edge, with a clearing round the nest and the stand."""
    chance, found = np.random.default_rng(77), [(0, -9.8, 21.5, 40, 1.15), (1, 11.2, 23.4, 200, 1.05), (6, -13.6, 9.2, 90, .95), (SNAG, 13.9, 11.6, 10, 1.), (8, 2.4, 28.2, 300, 1.1), (2, 33.4, -4.6, 120, 1.)]
    for _ in range(16000):
        x, y = chance.uniform(-HALF + 3, HALF - 3, 2)
        z, far, edge = wild(x, y), np.hypot(x, y - 5), max(abs(x), abs(y))
        if len(found) >= 330: break
        if not -1.7 < z < .8 or far < 17 or not lies_free(x, y, 11, 7) or beside(x, y, WAY_IN) < 6: continue
        kind = int(chance.choice(NEAR, p=OFTEN))
        if kind == SNAG: kind = int(chance.choice(SNAGS))
        if min(np.hypot(x - t[1], y - t[2]) - ROOM.get(kind, 0) - ROOM.get(t[0], 0) for t in found) < (4.4 if edge > 85 else 5.2): continue
        if lumps(x, y, 26, 7) < -.35 and edge < 85: continue
        if any(t[0] == kind and np.hypot(x - t[1], y - t[2]) < (26 if kind != YOUNG else 9) for t in found): continue      # never two alike in one view
        found.append((kind, x, y, chance.uniform(0, 360), chance.uniform(.8, 1.25)))
    return [t for t in found if off_the_road(t[1], t[2], 6.2)]                # whoever built the road felled the rest


def trees_beyond():
    """The same swamp goes on past the edge of what is walked, as a wall of outlines in the haze."""
    chance, found, end = np.random.default_rng(78), [], HALF + 52
    near = [t for t in trees() if max(abs(t[1]), abs(t[2])) > HALF - 15]
    for _ in range(9000):
        x, y = chance.uniform(-end, end, 2)
        if len(found) == 500: break
        if max(abs(x), abs(y)) < HALF - 1 or not -2.1 < ground(x, y) < .8 or beside(x, y, CHANNEL) < 6 or not off_the_road(x, y, 6.2): continue
        if min(np.hypot(x - t[1], y - t[2]) for t in near + found) < 4.2: continue
        found.append((int(chance.choice(4, p=(.34, .28, .28, .10))) + NEAR, x, y, chance.uniform(0, 360), chance.uniform(.8, 1.25)))
    return found


def fallen():
    """Where dead trunks lie, between those that stand: (x, y, turn, size)."""
    chance, found = np.random.default_rng(79), []
    for _, x, y, _, _ in trees()[6:]:
        p, q = x + chance.normal(0, 3), y + chance.normal(0, 3)
        if len(found) < 26 and chance.random() < .16 and -.7 < ground(p, q) < .5 and beside(p, q, WAY_IN) > 7 and lies_free(p, q, 8, 8) and off_the_road(p, q, 8): found.append((p, q, chance.uniform(0, 360), chance.uniform(.65, 1.5)))
    return found


LOTS = 58., 21., 128.                                     # the board of the man who sold the swamp: x, y, turn
GIANTS = (-27., -99., 35.), (57., 92., 205.)              # those that a storm has thrown: x, y, turn
WALK = -88., -26., 172.                                   # where the visitors' walk begins, and its turn
TILES = 12                                                # undergrowth lies in so many pieces along each side


def undergrowth():
    """Everything low, in square pieces that follow the ground: {(column, row): Build}. Places in metres from the middle of all."""
    chance, made, standing = np.random.default_rng(91), {}, trees()
    wide = 2 * HALF / TILES
    piece = lambda x, y: made.setdefault((int((x + HALF) // wide), int((y + HALF) // wide)), Build(1))
    inside = lambda x, y: abs(x) < HALF - 1 and abs(y) < HALF - 1
    spot = lambda x, y: (x, y, float(ground(x, y)))
    for kind, x, y, _, size in standing:
        foot = size * FOOT[kind]
        if chance.random() < (.45 if kind in DEAD else .04) and inside(x, y):     # foxfire winds up a trunk, on dead ones most
            way, high = chance.uniform(0, 2 * np.pi), float(ground(x, y)) + chance.uniform(.7, 1.2)
            many = chance.integers(6, 13)
            for n in range(many):                                          # close together, the largest in the middle
                up = high + .115 * n + chance.normal(0, .03)
                out = foot * (.30 + .50 * np.exp(-(up - ground(x, y)) / (1.17 * foot)))
                turned = way + .13 * n + chance.normal(0, .42)
                growth.shelf(piece(x, y), (x + out * np.cos(turned), y + out * np.sin(turned), up), turned, chance.uniform(.10, .17) + .16 * np.sin(np.pi * (n + .5) / many))
        if kind == YOUNG: continue
        for _ in range(chance.integers(2, 5)):                             # its knees crowd round the foot, the tall ones close to it
            way = chance.uniform(0, 2 * np.pi)
            for _ in range(chance.integers(2, 7)):
                off = chance.exponential(.7)
                p, q = x + (foot * .95 + off) * np.cos(way + chance.normal(0, .3)), y + (foot * .95 + off) * np.sin(way + chance.normal(0, .3))
                if inside(p, q) and ground(p, q) > -1.1 and lies_free(p, q) and off_the_road(p, q): growth.knee(piece(p, q), spot(p, q), max(.10, -ground(p, q)) + chance.beta(1.2, 3) * 1.1 * np.exp(-off / 1.4) + .05, chance)
    def on_trunk(tree, high):
        """The middle of a trunk so many metres above its foot, leaning as it does."""
        kind, x, y, way, size = tree
        return turn('z', -way) @ kinds()[kind].middle(high / size) * size + (x, y, float(ground(x, y)) + .15)
    for n, one in enumerate(standing):                                     # creepers from trunk to trunk
        _, x, y, _, _ = one
        for other in standing[n + 1:]:
            kind, p, q, _, _ = other
            if kind == YOUNG or not 4 < np.hypot(p - x, q - y) < 9.5 or chance.random() > .30 or not inside(x, y) or beside((x + p) / 2, (y + q) / 2, WAY_IN) < 6: continue
            if one[0] == YOUNG: continue
            growth.vine(piece((x + p) / 2, (y + q) / 2), on_trunk(one, chance.uniform(3.4, 7.)), on_trunk(other, chance.uniform(3.4, 7.)), chance)
    def scatter(many, fits, put, rows=60):
        """Puts ``many`` things where the ground and the soft hills of chance allow it."""
        for _ in range(many * rows):
            x, y = chance.uniform(-HALF + 1, HALF - 1, 2)
            z = float(ground(x, y))
            if not fits(x, y, z) or not lies_free(x, y) or not off_the_road(x, y): continue
            put(piece(x, y), (x, y, z))
            many -= 1
            if not many: return
    scatter(1250, lambda x, y, z: -.75 < z < .7 and lumps(x, y, 9, 6) > .05, lambda b, at: growth.tuft(b, 'blades', at, chance.uniform(.8, 2.0), chance))
    scatter(430, lambda x, y, z: -.6 < z < .06 and lumps(x, y, 12, 14) > .32, lambda b, at: growth.tuft(b, 'reeds', at, chance.uniform(1.7, 2.9), chance, (.24, .32)))
    scatter(330, lambda x, y, z: -.45 < z < .8 and lumps(x, y, 8, 15) > .12 and beside(x, y, WAY_IN) > 7, lambda b, at: growth.bush(b, at, chance.uniform(1.2, 3.4), chance))
    scatter(950, lambda x, y, z: z > -.03 and lumps(x, y, 6, 16) > -.3, lambda b, at: growth.fern(b, at, chance))
    scatter(900, lambda x, y, z: z > .04, lambda b, at: growth.lies(b, 'litter', at, chance.uniform(.4, 1.1), chance, ground, chance.uniform(.55, .9)))
    def stick(b, at):
        way, long = chance.uniform(0, 6.28), chance.uniform(.5, 2.4)
        line = np.array([(at[0] + t * long * np.cos(way + .3 * t), at[1] + t * long * np.sin(way + .3 * t)) for t in (0, .35, .7, 1)])
        b.rod('bark', np.c_[line, ground(*line.T) + .03 + chance.uniform(0, .10, 4)], np.array((1, .8, .6, .2)) * long * .022, 5, .7, caps=False)
    scatter(620, lambda x, y, z: z > -.02, stick)
    scatter(70, lambda x, y, z: -.25 < z < .8, lambda b, at: growth.limb(b, np.add(at, (0, 0, .10)), growth.around(chance.uniform(0, 6.28), .12), chance.uniform(1.6, 3.8), chance.uniform(.05, .11), chance))      # limbs that a storm brought down
    def raft(b, at):
        """Lilies drift together; a flower stands beside its own leaf."""
        for n in range(chance.integers(5, 20)):
            p, q = np.array(at[:2]) + chance.normal(0, 1.1, 2)
            if ground(p, q) > -.30 or not inside(p, q) or not off_the_road(p, q): continue
            u, v = ((0, .5), (.5, .5), (0, 0))[chance.choice(3, p=(.5, .3, .2))]
            half = chance.uniform(.15, .36)
            growth.floats(piece(p, q), 'pads', (p, q), half, chance, .022 + .002 * n, (u, v, u + .5, v + .5))
            if chance.random() < .07: growth.floats(piece(p, q), 'pads', (p + half * .8, q), .11, chance, .07, (.5, 0, 1, .5), .8)
    scatter(64, lambda x, y, z: z < -.2 and lumps(x, y, 11, 8) > .05, raft)
    scatter(330, lambda x, y, z: z < -.2 and lumps(x, y, 14, 9) > .2, lambda b, at: growth.floats(b, 'weed', at[:2], chance.uniform(.9, 1.9), chance, .017 + chance.uniform(0, .006)))
    line = HALF + 1
    for _ in range(13000):                                                  # a thicket past the edge, so that nobody sees the end of the water
        x, y = chance.uniform(-line - 26, line + 26, 2)
        far, z = max(abs(x), abs(y)) - line, float(ground(x, y))
        if far < 0 or z < -.6 or beside(x, y, CHANNEL) < 5 or not off_the_road(x, y) or chance.random() < far / 40: continue
        pick = chance.random()
        if pick < .22: growth.bush(piece(x, y), (x, y, z), chance.uniform(2.2, 4.6), chance)
        elif pick < .60: growth.tuft(piece(x, y), 'blades', (x, y, z), chance.uniform(1.2, 2.6), chance)
        elif pick < .78 and z > .05: growth.fern(piece(x, y), (x, y, z), chance, 1.5)
        elif pick < .82 and z > .0: stick(piece(x, y), (x, y, z))
        elif pick < .97 and z < .1: growth.tuft(piece(x, y), 'reeds', (x, y, z), chance.uniform(2., 3.2), chance, (.24, .32))
    return made


def lots():
    """Where a man once sold the swamp by the acre: his board, one front door with steps, and a letter box. Looks to -Y."""
    from street import lettering
    b = Build(71)
    for x in (-3.4, 0, 3.4): b.box('planks', (x - .13, .06, -3.), (x + .13, .32, 5.9), .02, .8), b.rod('planks', [(x, .2, 4.2), (x, 2.6, -1.)], .09, 6, .6)
    for n in range(9):                                                     # boards, the last ones bitten or gone
        z, east = 1.75 + n * .44, 4.1 - (.0, .5, .1, 0, 0, 0, .9, 1.9, 2.6)[n]
        lies = turn('y', b.chance.normal(0, .35))
        b.box('cream', (-4.1, .0, z), (east, .05, z + .425), .008, b.chance.uniform(.75, 1.), turned=lies), b.box('planks', (-4.1, .051, z + .01), (east, .075, z + .415), .006, b.chance.uniform(.45, .8), turned=lies)
    for z, east in ((2.0, 4.0), (3.6, 4.0), (5.2, 2.0)): b.box('planks', (-4.0, .076, z), (east, .15, z + .16), .01, .7)
    b.rod('planks', [(-3.3, .19, 1.9), (1.2, .19, 5.3)], .05, 4, .6)
    for n, r in enumerate((.10, .15, .17, .14, .08)): b.turned('bone', [(r * .7, 0), (r, .035), (r * .7, .07)], (1.4, .30, 4.75 - .075 * n), sides=14, shade=.75 - .07 * n)      # wasps have moved in
    for x0, z0, x1, z1 in ((-4.2, 1.62, 4.2, 1.74), (-4.2, 1.62, -4.08, 5.8), (-4.2, 5.70, 1.4, 5.82)): b.box('red', (x0, -.06, z0), (x1, .08, z1), .01, .85)
    for word, x, foot, size, thick in (('DRY LOTS', .0, 2.45, 1.06, .062), ('YOUR DREAM HOME HERE', -.35, 4.05, .42, .026)):
        for _, line in lettering(word, size): b.rod('red', np.c_[line[:, 0] + x, np.full(len(line), -thick * .55), line[:, 1] + foot], thick, 6, .9)
    b.box('planks', (-4.2, -1.0, 1.05), (4.0, -.15, 1.12), .01, .7)        # where the painter stood
    for x in (-3.4, 0, 3.4): b.rod('rust', [(x, .1, 1.05), (x, -1.0, 1.05), (x, .1, .3)], .03, 5)
    door = Build(72)                                                       # the first house got as far as this
    door.box('planks', (-1.1, -1.5, .42), (1.1, .35, .50), .01, .85)
    for x in (-.95, .95):
        for y in (-1.35, .2): door.rod('planks', [(x, y, -2.6), (x, y, .45)], .085, 7, .6)
    for n in range(3): door.box('planks', (-.7, -1.85 - .3 * n, .24 - .2 * n), (.7, -1.52 - .3 * n, .30 - .2 * n), .01, .75)
    for x in (-.60, .50): door.box('cream', (x, -.07, .5), (x + .10, .09, 2.72), .01, .9)
    door.box('cream', (-.72, -.10, 2.66), (.72, .12, 2.80), .015, .95)
    door.box('turquoise', (-.49, -.045, .52), (.49, .03, 2.64), .01, .9, turned=turn('z', -14))
    for x in (-.36, .06):
        for z in (.75, 1.65): door.box('turquoise', (x, -.062, z), (x + .30, -.04, z + .74), .012, .7, turned=turn('z', -14))
    door.turned('yolk', [(0, 0), (.03, .01), (.035, .04), (0, .06)], (.37, -.16, 1.55), turn('x', 90), 12)
    door.box('rubber', (-.45, -1.1, .50), (.45, -.5, .525), .008, .8)      # the mat
    b.add(door, (6.6, -3.2, 0), turn('z', 9))
    post = Build(73)
    post.rod('planks', [(0, 0, -2.6), (.12, .02, 1.05)], .055, 7, .8), post.box('red', (-.12, -.30, 1.05), (.32, .24, 1.36), .05, .9), post.box('steel', (.33, -.02, 1.2), (.35, .02, 1.55), .004)
    b.add(post, (4.9, -5.1, 0), turn('z', 24) @ turn('x', 6))
    b.solid_box((-4.2, -.1, -1), (4.2, .3, 5.8)), b.solid_box((5.5, -4.8, -1), (7.8, -2.8, .5))
    return b


DRAGGED = (-18.6, 33.), (-17.2, 28.6), (-14., 24.), (-9.6, 18.2), (-3.6, 16.2), (-1.8, 15.3)     # out of the shallow water on the side of the road, and up to the nest


def walked_on(x, y):
    """Height of the ground as the game draws it: straight between points that are 128 units apart, in steps of 8."""
    apart = 128 / 70
    left, low = np.floor(np.asarray(x) / apart), np.floor(np.asarray(y) / apart)
    east, north = np.asarray(x) / apart - left, np.asarray(y) / apart - low
    corner = lambda a, b: np.round(ground((left + a) * apart, (low + b) * apart) * 70 / 8) * 8 / 70
    return (corner(0, 0) * (1 - east) + corner(1, 0) * east) * (1 - north) + (corner(0, 1) * (1 - east) + corner(1, 1) * east) * north


def drag():
    """What the mother brings home she pulls through the mud: a wet groove with high edges, wide enough to be seen from the road, a smear of
    what she was pulling, the marks of her claws, and what fell off on the way."""
    b, chance = Build(12), np.random.default_rng(12)
    t = np.linspace(0, len(DRAGGED) - 1, 110)
    line = np.c_[[np.interp(t, range(len(DRAGGED)), [p[k] for p in DRAGGED]) for k in (0, 1)]].T
    for _ in range(12): line[1:-1] = (line[:-2] + 2 * line[1:-1] + line[2:]) / 4
    line += .25 * np.c_[np.sin(t * 5), np.cos(t * 4)]
    along = np.gradient(line, axis=0)
    along /= np.linalg.norm(along, axis=1)[:, None]
    aside = np.c_[-along[:, 1], along[:, 0]]

    def strip(what, across, rise, shade, rough=0.):
        """A band over the ground beside the line, from its left to its right, so that it is seen from above."""
        rows = np.stack([np.c_[line - a * aside, walked_on(*(line - a * aside).T) + up + chance.normal(0, rough, len(t))] for a, up in zip(across, rise)], 1)
        up = np.cross(np.gradient(rows, axis=1), np.gradient(rows, axis=0))
        up /= np.linalg.norm(up, axis=2, keepdims=True)
        b.points(what, rows.reshape(-1, 3), up.reshape(-1, 3), rows[..., :2].reshape(-1, 2) / MATERIALS[what][1], lattice(*rows.shape[:2]), np.full(rows[..., 0].size, shade))

    strip('mud', (-.95, -.6, 0, .6, .95), (.10, .05, .04, .05, .10), .28)
    for side in (-1, 1): strip('mud', [side * a for a in (.80, .95, 1.15, 1.40, 1.65)][::side], [.05, .20, .27, .16, -.10][::side], .62, .025)
    strip('rust', (-.30, 0, .26), (.062, .065, .062), .42)
    for n in range(4, len(t) - 2, 4):
        side = 1 if n % 8 else -1
        for claw in (-.14, 0, .14):
            x, y = line[n] + side * 2. * aside[n] + claw * along[n]
            way = aside[n] * side * .26
            places = [(x + k * way[0], y + k * way[1]) for k in (-1, 0, 1)]
            b.rod('mud', np.array([(*at, float(walked_on(*at)) + .03) for at in places]), (.012, .032, .008), 5, .34)
    for n, way, size in ((30, 70, 1.5), (60, 200, 1.2), (92, 120, 1.4)):
        x, y = line[n] + 2. * aside[n] * (1 if n % 4 else -1)
        ribs(b, (x, y, float(walked_on(x, y))), way, chance, size)
    return b


def ribs(b, at, way, chance, size=1.):
    """The chest of something large, on its back."""
    part, line = Build(3), np.linspace(-.65, .65, 11)
    part.rod('bone', np.c_[line, .03 * np.sin(line * 5), np.full(11, .05)], .035 * (1 + .25 * (np.arange(11) % 2)), 8)
    for n, x in enumerate(np.linspace(-.5, .5, 7)):
        for side in (-1, 1):
            if chance.random() < .16: continue
            a, big = np.linspace(-.35, np.pi * chance.uniform(.62, .78), 11), .34 * np.sin(np.pi * (n + 2) / 10)
            part.rod('bone', np.c_[x + .10 * np.sin(a), side * big * (1 - np.cos(a + .35)) * .85, .05 + big * 1.35 * np.sin(np.clip(a, 0, 3)) * 1.1], np.linspace(.017, .009, 11), 6)
    b.add(part, at, turn('z', way), size)


# ---- the stand of the airboats ----

WORDS = (('AIRBOATS', .62, .46), ('SEE THE GATORS', .16, .27))
SIGN = -5.95, .35, DECK + 1.95                             # its west end and its foot


def stand():
    """The board over the shop on stilts whose owner is long gone, painted by hand and nailed to two posts. The shop itself is the game's."""
    from street import lettering
    b, chance, part = Build(71), np.random.default_rng(71), Build(2)
    for z in (.02, .30, .58, .86): part.box('turquoise', (0, 0, z), (4.3, .035, z + .27), .01, chance.uniform(.8, 1.), turned=turn('y', chance.normal(0, .3)))
    for word, foot, size in WORDS:
        for _, line in lettering(word, size): part.rod('letters', np.c_[line[:, 0] + 2.15, np.full(len(line), -.004), line[:, 1] + foot], .021 if size > .4 else .013, 6)
    x0, y, z = SIGN
    b.add(part, SIGN, turn('y', 2.6))
    for x in (x0 + .6, x0 + 4.0): b.rod('bark', [(x, y + .1, DECK - .05), (x, y + .1, z + 1.1)], .06, 10), b.solid_box((x - .06, y + .04, DECK), (x + .06, y + .16, z + 1.1))
    return b




def boardwalk():
    """A walk for visitors, from the time when people paid to see gators. It leads out over the water and ends in a bite. Along x."""
    from street import lettering
    b, chance = Build(83), np.random.default_rng(83)
    sag = lambda x: DECK - .35 - .34 * np.exp(-((x - 9.5) / 2.2) ** 2) - .95 * np.clip((x - 15.5) / 5, 0, 1) ** 1.5
    for x in np.arange(0, 21, 2.3):
        for y in (-.85, .85):
            lean = chance.normal(0, .05, 2)
            if chance.random() > .1: b.rod('bark', [(x, y, -2.8), (x + lean[0] * 2, y + lean[1] * 2, sag(x) - .04 + (1.0 if chance.random() < .72 else chance.uniform(.1, .5)))], (.10, .085), 9, .75)
        if x < 18.5:
            for y in (-.62, .62): b.rod('planks', [(x, y, sag(x) - .10), (x + 2.35, y, sag(x + 2.35) - .10)], .06, 6, .6)
    x = 0.
    while x < 20.3:
        bitten = max(0, x - 18.6)
        if chance.random() > .10 + .2 * bitten:
            side = chance.uniform(.2, .95) if bitten else 0
            b.box('planks', (-.09, -.95 + chance.normal(0, .03) + side, -.02), (.09, .95 + chance.normal(0, .03), .022), .006, chance.uniform(.55, .95), turned=turn('y', -np.degrees(np.arctan(sag(x + .5) - sag(x - .5))) + chance.normal(0, 1.2)) @ turn('z', chance.normal(0, 2.) + 9 * bitten), at=(x, 0, sag(x)))
        x += .215
    for y in (-.86, .86):                                                  # rails, where they have not gone
        for low, top in ((0, 4.6), (6.9, 9.2), (11.5, 16.1)):
            if chance.random() < .85: b.rod('planks', [(a, y + chance.normal(0, .02), sag(a) + .93 + chance.normal(0, .03)) for a in np.arange(low, top + .1, 2.3)], .045, 6, .8)
    b.solid_box((0, -.9, DECK - .75), (8.2, .9, DECK - .33)), b.solid_box((8.2, -.9, -.2), (11, .9, sag(9.5) + .05)), b.solid_box((11, -.9, DECK - .8), (17, .9, DECK - .42))
    part = Build(84)                                                       # the board, with a bite taken out of its corner
    for n, z in enumerate((.0, .27, .54, .81)): part.box('turquoise', (0, 0, z), (2.7 - (0, 0, .28, .62)[n], .04, z + .255), .01, chance.uniform(.75, 1.), turned=turn('y', chance.normal(0, .4)))
    for word, foot, size in (('PLEASE DO NOT', .80, .15), ('FEED', .42, .30), ('THE GATORS', .10, .19)):
        for _, line in lettering(word, size): part.rod('letters', np.c_[line[:, 0] + 1.12, np.full(len(line), -.006), line[:, 1] + foot], .016 if size > .2 else .010, 6)
    for x in (.35, 1.9): part.rod('bark', [(x, .09, -3.4), (x, .09, .95)], .05, 8, .7)
    b.add(part, (-1.9, -2.1, 1.25), turn('z', 12) @ turn('y', 4))
    for x in (3.1, 8.0, 12.9): growth.tuft(b, 'reeds', (x, chance.choice((-1.3, 1.3)), -.4), 2.2, chance, (.24, .32))
    for _ in range(9): drape(b, (chance.uniform(1, 16), chance.choice((-.86, .86)), DECK + .5), 0, chance, chance.uniform(.3, .8))
    return b


# ---- pictures of it all ----

def everything():
    b = Build(1)
    shapes = kinds()
    for which, x, y, way, size in trees():
        if np.hypot(x, y) < 60: b.add(shapes[which], (x, y, float(ground(x, y)) + .15), turn('z', -way), size)
    for part in undergrowth().values(): b.add(part)
    line = np.linspace(-60, 60, 81)
    x, y = np.meshgrid(line, line)
    b.sheet('mud', np.stack([x, y, ground(x, y)], -1), both=False)
    b.add(stand(), (*HUT, 0), turn('z', HUT_TURN))
    return b


def shapes():
    """The board from behind, a thrown giant, and trees with bare arms, side by side, to look at."""
    b = Build()
    b.add(lots(), (0, 0, 0), turn('z', 180)), b.add(growth.fallen_giant(401), (14, 4, 0), turn('z', 40)), b.add(kinds()[CLAW], (26, 0, 0)), b.add(kinds()[1], (38, 4, 0)), b.add(kinds()[SNAG], (32, -6, 0))
    for n, kind in enumerate((*SNAGS, 6, 2)): b.add(kinds()[kind], (-30 + 6 * n, 30, 0))
    for n in range(9): growth.shelf(b, (-18 + .52 * np.cos(-1.4 + .13 * n), 30 + .52 * np.sin(-1.4 + .13 * n), 1. + .115 * n), -1.4 + .13 * n, .13 + .16 * np.sin(np.pi * (n + .5) / 9))
    for n in range(7): growth.knee(b, (22 + .5 * n, -6 + .3 * (n % 3), -.2), .5 + .1 * n, b.chance)
    growth.vine(b, (26, 0, 5), (33, -6, 4), b.chance)
    return b
