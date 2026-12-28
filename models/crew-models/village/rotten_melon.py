"""A melon that has gone bad on dry ground: brown, wet, fallen in on one side and running out, with old vines over it and a fly.

    blender -b -P rotten_melon.py [-- look]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from props_base import *
from kit import *
from surfaces import *

NAME = 'film_rotten_melon'
RANDOM = np.random.default_rng(4)
MIDDLE = np.array([0, 0, .085], np.float32)


def rind(p):
    """The melon lies on its side, sags where it touches the ground, and has caved in at its left end."""
    q = p - MIDDLE
    q = q @ turned(z=16, y=-7).astype(np.float32)
    around = np.arctan2(q[:, 2], q[:, 1])
    body = ellipsoid(q, (0, 0, 0), (.215, .140, .112))
    ribs = .0035 * np.cos(around * 9 + .6 * np.sin(q[:, 0] * 11)) * step(.21, .10, np.abs(q[:, 0]))
    folds = .0050 * np.abs(noise(q * vec(16, 30, 30), 3)) + .0022 * np.abs(noise(q * vec(50, 80, 80), 5))
    caved = .030 * np.exp(-(((q[:, 0] + .13) / .075) ** 2 + ((q[:, 1] + .085) / .06) ** 2 + ((q[:, 2] - .01) / .06) ** 2))
    pits = .0016 * step(.35, .62, noise(q * 95, 8))
    return body + ribs + folds + caved + pits


def juice(p):
    """What has run out of the melon and lies on the ground in tongues."""
    pools = [((-.165, -.115, .006), (.075, .055, .011)), ((-.215, -.150, .004), (.070, .045, .007)), ((-.120, -.165, .004), (.060, .038, .007)), ((-.150, -.075, .045), (.045, .035, .040)), ((-.255, -.105, .003), (.040, .030, .006))]
    d = ellipsoid(p, *pools[0])
    for at, size in pools[1:]:
        d = blend(d, ellipsoid(p, at, size), .022)
    return d + .0025 * noise(p * 34, 2) + .0008 * noise(p * 120, 6)


def rotten():
    def build(t):
        big, small, fine = t.noise(9, 5), t.noise(38, 5, .65), t.noise(240, 3, .7)
        colour = t.mix(srgb('7a4a22'), srgb('4a2814'), t.step(big, .35, .65))
        colour = t.mix(colour, srgb('8f6a34'), t.step(t.noise(6, 4), .56, .72) * .5)
        colour = t.mix(colour, srgb('1d100a'), t.step(small, .55, .74) * .75)
        colour = t.mix(colour, srgb('140b07'), t.step(t.edges(), .49, .42) * .8)
        t.done(colour, (.20 + small * .22 + fine * .10).clamp(), 0., fine * .0009 + small * .0016)
    return surface('rotten', build)


def syrup():
    def build(t):
        big, small = t.noise(22, 4), t.noise(130, 3)
        colour = t.mix(srgb('8a4a12'), srgb('4d2208'), t.step(big, .35, .68))
        t.done(t.mix(colour, srgb('b0752a'), t.step(small, .60, .75) * .5), .07 + small * .08, 0., small * .0008)
    return surface('syrup', build)


def soil():
    def build(t):
        big, mid, grit, sand = t.noise(5, 5), t.noise(26, 5, .6), t.noise(150, 4, .7), t.noise(620, 3, .7)
        stones = t.step(t.cells(70), .30, .16) * t.step(mid, .48, .6)
        colour = t.mix(srgb('8a6f4a'), srgb('5b452c'), t.step(big, .35, .65))
        colour = t.mix(colour, srgb('a48a62'), t.step(grit, .52, .70) * .6)
        colour = t.mix(colour, srgb('33261a'), t.step(grit, .46, .30) * .7)
        colour = t.mix(colour, srgb('9b8b70'), stones * .6)
        t.done(t.times(colour, .7 + sand * .6), .93, 0., grit * .006 + sand * .0022 + mid * .010 + stones * .005)
    return surface('soil', build)


def bark():
    def build(t):
        long = t.stretch(t.rest, (1, 1, .16))
        cord, wart, fine = t.noise(90, 5, .65, long), t.noise(70, 4, .6), t.noise(420, 3, .7)
        colour = t.mix(srgb('6f6a50'), srgb('38362a'), t.step(cord, .38, .66))
        colour = t.mix(colour, srgb('8d8468'), t.step(wart, .58, .70) * .5)
        t.done(t.times(colour, .75 + fine * .5), .86, 0., cord * .0035 + wart * .0025 + fine * .0006)
    return surface('bark', build)


def height(x, y):
    p = np.stack([np.ravel(x), np.ravel(y), np.zeros(np.size(x))], 1).astype(np.float32)
    return (.016 * noise(p * 3.1, 1) + .007 * noise(p * 11, 2) + .0035 * np.abs(noise(p * 34, 3)) + .05 * step(.9, 2.6, length(p[:, :2])) * noise(p * 1.3, 7) - .004).reshape(np.shape(x))


def ground():
    """Fine where it is looked at and coarse at the rim, in its shape and in its picture alike."""
    n = 170
    line = np.linspace(-1, 1, n)
    spread_ = np.sign(line) * (.28 * np.abs(line) + 2.4 * np.abs(line) ** 3)
    x, y = np.meshgrid(spread_, spread_)
    v = np.stack([x, y, height(x, y)], -1).reshape(-1, 3)
    u, w = np.meshgrid((line + 1) / 2, (line + 1) / 2)
    return Part(v, grid_faces(n, n), soil(), uv=np.stack([u.ravel(), w.ravel()], 1))


def vine(path, thick, sides, n, knots=.16):
    path = smooth_path(path, n)
    lumps = 1 + knots * fbm(np.stack([np.linspace(0, n * .11, n), np.zeros(n), np.zeros(n)], 1).astype(np.float32), 3, int(RANDOM.integers(99)))
    return tube(path, np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(thick)), thick) * lumps, sides, STUFF)


def curl(at, across, up, size, turns, n=40):
    """The end of a tendril, wound in on itself."""
    k = np.linspace(0, 1, n)
    angle = k * turns * 2 * math.pi
    away = size * (1 - .78 * k)
    return np.array(at) + (size * np.array(across))[None] - (away * np.cos(angle))[:, None] * np.array(across) - (away * np.sin(angle))[:, None] * np.array(up)


def growth():
    out = []
    # One old stem climbs from the left over the melon, and another hangs in from the right with its end wound up.
    out.append(vine([(-.95, .10, .02), (-.62, -.12, .06), (-.42, -.20, .16), (-.20, -.17, .265), (.02, -.05, .335), (.22, .16, .43), (.45, .45, .62)], [.060, .058, .050, .042, .034, .030, .026], 18, 110))
    end = curl((.335, -.03, .235), (.62, .25, .74), (-.74, .1, .62), .052, 1.35)
    out.append(vine(np.concatenate([[(1.0, .30, .72), (.78, .18, .56), (.60, .08, .42), (.44, .0, .30)], end[::3]]), [.046, .042, .036, .032, .026, .020, .016, .010], 16, 160))
    lies = lambda points, lift: [(x, y, float(height(np.array([x]), np.array([y]))[0]) + lift) for x, y in points]
    out.append(vine(lies([(.20, .06), (.34, .14), (.52, .12), (.74, .24), (1.1, .22)], .010), [.013, .010, .010, .009, .007], 10, 70))
    out.append(vine(lies([(-.60, .30), (-.34, .26), (-.05, .30), (.22, .24), (.50, .34), (.95, .30)], .009), [.010, .011, .010, .010, .008], 10, 90))
    out.append(vine(lies([(-.52, -.16), (-.40, -.27), (-.22, -.31), (.02, -.28), (.20, -.33), (.42, -.30)], .008), [.012, .010, .009, .008, .005], 10, 90))
    out.append(vine(lies([(.15, .55), (-.2, .62), (-.6, .55), (-1.0, .7)], .010), [.014, .012, .012, .009], 8, 60))
    out.append(vine([(.198, .055, .115), (.235, .070, .150), (.262, .060, .148), (.285, .070, .110), (.33, .12, .03)], [.012, .010, .009, .009, .009], 10, 36))
    for x, y, size, turn in ((-.47, -.25, .13, 20), (-.55, -.05, .15, 130), (.50, -.12, .11, 250), (.40, .34, .14, 60)):
        out.append(leaf(size).move((x, y, float(height(np.array([x]), np.array([y]))[0]) + .020), turned(x=RANDOM.uniform(-25, 25), y=RANDOM.uniform(-25, 25), z=turn)))
    return out


def leaf(size):
    """A dead leaf with five points, curled up at its rim."""
    rows, cols = 12, 44
    k, g = np.meshgrid(np.linspace(.02, 1, rows), np.linspace(0, 2 * math.pi, cols, endpoint=False), indexing='ij')
    reach = size * (.62 + .30 * np.abs(np.cos(2.5 * g)) ** 1.4 + .05 * np.sin(g * 23)) * (1 - .35 * np.exp(-((g - math.pi) / .3) ** 2))
    v = np.stack([k * reach * np.cos(g), k * reach * np.sin(g), size * (.34 * k ** 2.4 * (.7 + .5 * np.sin(g * 3 + 1)) + .05 * np.sin(g * 9) * k)], -1)
    return Part(v.reshape(-1, 3), grid_faces(rows, cols, True), STUFF)


def stones(floor):
    out = []
    for _ in range(230):
        away, turn = .16 + abs(RANDOM.normal(0, .42)), RANDOM.uniform(0, 2 * math.pi)
        x, y, r = away * math.cos(turn), away * math.sin(turn), float(np.clip(RANDOM.lognormal(-5.3, .55), .002, .020))
        rock_ = lathe([(.001, -.8), (.72, -.55), (1, 0), (.70, .55), (.001, .78)], 7, floor)
        rock_.v = rock_.v * (1 + .22 * noise(rock_.v * 1.7 + x * 90, 5))[:, None] * r
        out.append(rock_.move((x, y, float(height(np.array([x]), np.array([y]))[0]) + r * .25), turned(RANDOM.uniform(0, 360), RANDOM.uniform(0, 360), 0)))
    return out


def fly():
    """About as long as a thumb nail, its head along +X."""
    parts = []
    def egg(at, size, mat):
        p = lathe([(.001, -1), (.5, -.86), (.87, -.5), (1, 0), (.87, .5), (.5, .86), (.001, 1)], 14, mat)
        p.v = p.v[:, [2, 1, 0]] * vec(*size) + vec(*at)
        p.f = [q[::-1] for q in p.f]
        parts.append(p)
    def simple(name, colour, rough, metal_=0., alpha=1.):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']
        for key, value in (('Base Color', (*colour, 1)), ('Roughness', rough), ('Metallic', metal_), ('Alpha', alpha)): b.inputs[key].default_value = value
        if alpha < 1: m.surface_render_method = 'BLENDED'
        return m
    black, blue, red, clear = simple('fly_black', srgb('15161a'), .45), simple('fly_blue', srgb('2c5a78'), .22, .8), simple('fly_eye', srgb('5a1a12'), .3), simple('fly_wing', srgb('9aa0a0'), .15, 0., .35)
    egg((-.0050, 0, .0040), (.0056, .0034, .0031), blue)
    egg((.0010, 0, .0044), (.0030, .0028, .0028), black)
    egg((.0050, 0, .0042), (.0017, .0024, .0020), black)
    for side in (-1, 1):
        egg((.0053, side * .0016, .0046), (.0015, .0013, .0017), red)
        parts.append(Part([(.0015, side * .0012, .0068), (-.0040, side * .0062, .0070), (-.0098, side * .0070, .0062), (-.0112, side * .0036, .0060), (-.0050, side * .0010, .0066)], [[0, 1, 2, 3, 4]], clear))
        for x, reach in ((.0028, .0036), (.0010, .0002), (-.0010, -.0042)):
            parts.append(tube(np.array([(x, side * .0016, .0030), (x + reach * .5, side * .0050, .0046), (x + reach, side * .0078, .0002)]), .00028, 5, black))
    return together('fly', parts)


if not ARGS or ARGS[0] != 'look':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    STUFF = bark()
    floor = ground()
    fruit, fruit_full = sculpt(rind, (-.25, -.18, -.03), (.25, .18, .23), .0022, 11000, rotten(), keep=True)
    spill, spill_full = sculpt(juice, (-.33, -.23, -.02), (-.04, -.02, .11), .0024, 3000, syrup(), keep=True)
    wood_ = growth()
    print('melon', len(fruit.f), 'juice', len(spill.f), 'vines', sum(len(p.f) for p in wood_), flush=True)
    earth = mesh_object('ground', floor)
    pebbles = together('pebbles', stones(plain('pebble', (srgb('8d7a5c'), srgb('4d4030')), .9)))
    melon, melon_full = together('melon', [fruit, spill]), together('melon_full', [fruit_full, spill_full])
    vines = together('vines', wood_)
    insect = fly()
    insect.location = (-.050, -.105, .148)
    bake(earth, 'melon_ground', 2048, small={'orm': 1024})
    for thing, name, size, full in ((melon, 'melon', 2048, [melon_full]), (vines, 'melon_vines', 2048, None), (pebbles, 'melon_pebbles', 512, None)):
        unwrap(thing, 60, .002)
        bake(thing, name, size, full, .006, small={'orm': size // 2}, two_sided=name == 'melon_vines')
    export(NAME, [earth, melon, vines, pebbles, insect], quality=88)
look(NAME, {'film': ((.03, 0, .10), (.12, -.80, .40), 33, (1280, 720)), 'near': ((-.05, -.05, .08), (-.10, -.50, .26), 40, (1280, 720))},
     [('SPOT', (-.75, -.80, 1.20), (0, 0, .08), 60, (1, .87, .68), 48), ('SPOT', (.9, 1.1, .7), (0, 0, .08), 14, (.64, .71, .82), 50)], world=(.05, .055, .065), power=.25, samples=48, ground=None)
