"""Builds what stands in the old photographs of the opening films. Every one of them is a scene of our own.

    blender -b --python film_photographs.py -- <parliament|arch|dome|gadget|bomber|city|street> [deliver] [renders]

Metres, Z up; what is looked at faces -Y. Only light and dark matter: the films show all of it in black and white.
"""
import os
import sys

PLACE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(PLACE), 'vault'))
import vault_kit                                                              # noqa: E402
from vault_kit import *                                                       # noqa: E402,F403

vault_kit.OUT = os.path.join(PLACE, 'out')
steel_kit.PICTURES = os.path.join(PLACE, 'renders')
WHICH = ARGUMENTS[0]
PALE, DARK, BLACK = 'stone_pale', 'stone', 'char'


def rubble(count, low, high, sizes, material=PALE, heap=lambda x, y: 0.):
    """Broken stone strewn over the ground, more small than large."""
    for _ in range(count):
        x, y = CHANCE.uniform(low, high)
        size = sizes[0] * (sizes[1] / sizes[0]) ** (CHANCE.random() ** 2.2)
        half = size * CHANCE.uniform(.35, 1., 3) / 2
        box((x, y, heap(x, y) + half[2] * .6), half, (material, DARK)[CHANCE.random() < .35], turned(*CHANCE.uniform(-50, 50, 3)), chamfer=size * .08)


def pierced(x0, x1, y, z0, z1, bays, storeys, deep, broken=lambda x: 1e9, material=PALE):
    """A wall seen from the front with an opening in every bay of every storey. Above `broken` nothing is left."""
    wide, high = (x1 - x0) / bays, (z1 - z0) / storeys
    for k in range(bays + 1):
        x = x0 + k * wide
        top = min(z1, broken(x))
        box((x, y, (z0 + top) / 2), (wide * .24, deep, (top - z0) / 2), material, chamfer=.08)
        box((x, y - deep, (z0 + top) / 2), (wide * .11, deep * .4, (top - z0) / 2), material, chamfer=.06)
    for j in range(storeys + 1):
        z = z0 + j * high
        for k in range(bays):
            x = x0 + (k + .5) * wide
            if z + high * .35 < min(broken(x - wide / 2), broken(x + wide / 2), broken(x)):
                box((x, y, z + (high * .05 if j < storeys else -high * .05)), (wide * .30, deep * .9, high * .15), material, chamfer=.06)
                box((x, y - deep * .7, z + high * .22), (wide * .30, deep * .6, high * .03), material, chamfer=.02)


def pillar(x, y, z0, z1, r, material=PALE):
    turned_shaft((x, y), [(r * 1.35, z0), (r * 1.35, z0 + r * .4), (r, z0 + r * .7), (r * 1.02, z0 + (z1 - z0) * .4), (r * .84, z1 - r * 1.1), (r * 1.25, z1 - r * .5), (r * 1.3, z1)], 14, material, crease=30)


def gable(x0, x1, y0, y1, z, high, material=PALE):
    m = (x0 + x1) / 2
    loft([[(x0, y, z), (x1, y, z), (m, y, z + high)] for y in (y0, y1)], material, crease=10)


def parliament():
    """A great house of a people, burnt out: two broken towers, a porch with a gable, the ribs of a dome."""
    teeth = lambda x: 15.5 + 2.6 * math.sin(x * 1.7) + 1.8 * math.sin(x * .63 + 2) - (5 if -19 < x < -13 else 0) - (4 if 21 < x < 24 else 0)
    for a, b, bays in ((-26, -9.5, 5), (9.5, 26, 5)):
        pierced(a, b, 0, 1, 15.5, bays, 3, .8, teeth)
    pierced(-9.5, 9.5, 3, 1, 17, 5, 2, .8)
    box((0, 9, 7.2), (25.6, 5.4, 7.2), BLACK, chamfer=.1)
    for side, lost in ((-1, 0), (1, 4.5)):
        for face in (-1, 1):
            pierced(side * 31 - 5.2, side * 31 + 5.2, face * 5 + 2, 1, 25 - lost, 3, 4, .9, lambda x, s=side, q=lost: 24.5 - q + 1.8 * math.sin(x * 2.1 + s))
        for x in (-5.2, 5.2):
            box((side * 31 + x, 2, 12 - lost / 2), (.9, 4.6, 11.5 - lost / 2), PALE, chamfer=.1)
        box((side * 31, 2, 10 - lost / 2), (4.4, 4.2, 9 - lost / 2), BLACK, chamfer=.1)
    for x in np.linspace(-8, 8, 6):                                           # the porch
        pillar(x, -4.5, 2.6, 13.6, .82)
    box((0, -3.2, 14.4), (9.8, 2.6, .8), PALE, chamfer=.08)
    gable(-10.2, 10.2, -6.1, .4, 15.2, 4.2)
    gable(-8.4, 8.4, -6.25, -6.0, 15.75, 3.0, DARK)
    for k in range(6):
        box((0, -7.4 - k * .55, 2.4 - k * .4), (10.6 + k * .2, 1.6, .2), PALE, chamfer=.03)
    for x, high in ((-10, 3.1), (0, 3.6), (10, 2.6), ):  # figures on the roof line, worn to posts
        z = 19.4 if x == 0 else 15.6
        turned_shaft((x, -4.2 if abs(x) < 11 else 0), [(.7, z), (.62, z + .5), (.42, z + high * .45), (.55, z + high * .68), (.22, z + high * .8), (.27, z + high * .92), (.1, z + high)], 9, DARK, crease=60)
    turned_shaft((0, 10), [(8.6, 14), (8.6, 18.4), (8.9, 18.6), (8.9, 19.2)], 20, PALE)
    for k in range(18):                                                       # what is left of the dome
        a = 2 * math.pi * k / 18
        rise = np.linspace(0, 1.40 if k not in (3, 4, 10) else .8, 12)
        tube(np.c_[8.4 * np.cos(rise) * math.cos(a), 10 + 8.4 * np.cos(rise) * math.sin(a), 19 + 8.2 * np.sin(rise)], .17, 'rust_dark', 5)
    for t in (.35, .75, 1.1):
        a = np.linspace(0, 2 * math.pi, 40, endpoint=False)
        tube(np.c_[8.4 * math.cos(t) * np.cos(a), 10 + 8.4 * math.cos(t) * np.sin(a), np.full(40, 19 + 8.2 * math.sin(t))], .12, 'rust_dark', 5, closed=True)
    heap = lambda x, y: .9 * max(0, math.sin(x * .33) * math.sin(y * .41 + 1)) + 1.4 * math.exp(-((x + 16) / 5) ** 2 - ((y + 5) / 3) ** 2)
    rubble(620, (-38, -34), (38, -3.5), (.25, 2.2), heap=heap)
    for _ in range(34):                                                       # beams
        x, y = CHANCE.uniform((-34, -30), (34, -6))
        a, long = CHANCE.uniform(0, math.pi), CHANCE.uniform(1.5, 4)
        tube([(x, y, .3), (x + long * math.cos(a), y + long * math.sin(a), CHANCE.uniform(.4, 2.4))], .11, 'wood_dark', 4)
    keep('house')
    return dict(reach=3.5, aims=((-30, 30), (-10, 10), (1, 20)), eyes=[(0, -60, 8), (-30, -50, 14), (30, -50, 10)],
                views={'far': ((-12, 2.2, 46), (1, 11, 0), 34, HD)}, lamps=[((-50, 60, 60), 190000, (1, 1, 1), 3)])


def arch():
    """The mouth of a railway tunnel, from inside."""
    r, n = 4.6, 64
    angles = np.linspace(-.22, math.pi + .22, n)
    ys = np.linspace(-15, 0, 76)
    rings = []
    for y in ys:
        wave = np.array([.10 * math.sin(a * 7 + y * 2.3) + .07 * math.sin(a * 13 - y * 3.1) for a in angles])
        rib = -.22 if int(round((y + 15) / .6)) % 5 == 0 else 0
        edge = 1.6 * math.exp(-(y / .7) ** 2) * np.array([max(0, math.sin(a * 9) * math.sin(a * 4 + 1)) for a in angles]) * .35
        rings.append(np.c_[(r + wave + rib + edge) * np.cos(angles), np.full(n, y), 1.1 + (r + wave + rib + edge) * np.sin(angles)])
    p = np.array(rings).reshape(-1, 3)
    faces = [(i * n + k, i * n + k + 1, (i + 1) * n + k + 1, (i + 1) * n + k) for i in range(len(ys) - 1) for k in range(n - 1)]
    p += CHANCE.normal(0, .025, p.shape)
    kept = []
    for f in faces:                                                           # turned toward the tunnel's axis
        c = p[list(f)]
        kept.append(f if np.cross(c[1] - c[0], c[2] - c[0]) @ (np.array([0, c[:, 1].mean(), 1.1]) - c.mean(0)) > 0 else f[::-1])
    put(p, kept, DARK, crease=20)
    for k in range(40):                                                      # the ring of stones round the mouth
        a = math.pi * (k + .5) / 40
        if k not in (9, 10, 27):
            box(((r + .35) * math.cos(a), .1, 1.1 + (r + .35) * math.sin(a)), (.34, .3, .17), PALE, turned(y=-math.degrees(a)), chamfer=.04)
    put([(-9, -16, 0), (9, -16, 0), (9, 30, 0), (-9, 30, 0)], [(0, 1, 2, 3)], 'dirt', toward=(0, 0, 50))
    for x in (-.75, .75):
        box((x, 6, .16), (.05, 22, .07), 'rust_dark', chamfer=.01)
    for k in range(48):
        box((0, -14 + k * .85, .05), (1.25, .13, .07), 'wood_dark', turned(z=CHANCE.uniform(-5, 5)), chamfer=.02)
    side = lambda x, y: .9 * np.clip((abs(x) - 1.7) / 2.4, 0, 1)
    rubble(420, (-4.4, -14), (4.4, 6), (.10, .75), DARK, side)
    rubble(160, (-9, 1), (9, 16), (.2, 1.5), PALE)
    for x, y, a in ((-3.2, -3, 20), (3.4, -6, -35), (2.9, 2, 60)):            # beams that came down
        tube([(x, y, .2), (x + 1.6 * math.sin(math.radians(a)), y + 1, 2.3)], .10, 'wood_dark', 4)
    keep('arch')
    return dict(reach=2.5, aims=((-3, 3), (-12, 0), (1, 4)), eyes=[(0, -14, 1.7), (0, -8, 2)],
                views={'far': ((-.4, 1.7, 12.5), (.4, 2.5, 0), 48, HD)}, lamps=[((0, 9, -14), 6000, (1, 1, 1), 3)])


def dome():
    """A great church on its hill, and the roofs of small houses before it."""
    ring = lambda r, z, n=28: [pillar(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z, z + 9, .55) for k in range(n)]
    box((0, 0, 8), (15, 24, 8), PALE, chamfer=.2)
    turned_shaft((0, 0), [(12.6, 15), (12.6, 19), (10.4, 19.2), (10.4, 29)], 36, DARK)
    ring(11.7, 19)
    turned_shaft((0, 0), [(12.8, 28), (12.8, 29.4), (11, 29.5), (11, 33), (11.4, 33.2), (11.4, 34)], 36, PALE)
    turned_shaft((0, 0), [(11 * math.cos(t), 34 + 12.5 * math.sin(t)) for t in np.linspace(0, 1.38, 14)], 36, 'stone', crease=50)
    for k in range(18):
        a, t = 2 * math.pi * k / 18, np.linspace(0, 1.36, 12)
        tube(np.c_[11.1 * np.cos(t) * math.cos(a), 11.1 * np.cos(t) * math.sin(a), 34 + 12.6 * np.sin(t)], .16, PALE, 5)
    turned_shaft((0, 0), [(2.6, 46), (2.6, 47), (1.9, 47.2), (1.9, 52), (2.3, 52.2), (1.6, 54), (.3, 55.6), (.3, 57)], 12, PALE)
    box((0, 0, 58.4), (.16, .16, 1.8), PALE)
    box((0, 0, 58.8), (.9, .16, .16), PALE)
    for side in (-1, 1):                                                      # the two towers of the front
        x, y = side * 13, -25
        box((x, y, 13), (4, 4, 13), PALE, chamfer=.15)
        for i, (half, z, high) in enumerate(((3.2, 26, 5), (2.3, 31, 4), (1.4, 35, 2.6))):
            for u in (-1, 1):
                for v in (-1, 1):
                    pillar(x + u * half * .8, y + v * half * .8, z, z + high, .36)
            box((x, y, z + high + .25), (half * 1.15, half * 1.15, .3), PALE)
            box((x, y, z + high / 2), (half * .5, half * .5, high / 2), DARK)
        turned_shaft((x, y), [(1.5, 38), (1.2, 39.5), (.4, 41), (.12, 43)], 12, DARK)
    for x in np.linspace(-7.5, 7.5, 6):
        pillar(x, -26, 1, 14, .8)
    gable(-9, 9, -27.2, -20, 15, 4.5)
    keep('church')
    for k in range(16):                                                       # a street of roofs, seen from an attic
        row = k % 2
        x, y = -44 + k * 5.9, -88 - row * 7 + CHANCE.uniform(-1, 1)
        wide, high = 2.9, CHANCE.uniform(5.2, 7.4) - row * 1.6
        box((x, y, high / 2), (wide, 4.6, high / 2), 'brick', chamfer=.05)
        loft([[(x - wide - .2, y + v, high), (x + wide + .2, y + v, high), (x, y + v, high + 2.9)] for v in (-4.9, 4.9)], 'char', crease=10)
        for u in ((-.55, .5) if k % 3 else (.2,)):
            top = high + 3.4 + CHANCE.uniform(0, .5)
            box((x + u * wide, y + 1, high + 1.6), (.62, .5, top - high - 1.6), 'brick', chamfer=.04)
            for v in (-.35, 0, .35):
                turned_shaft((x + u * wide + v, y + 1), [(.13, top - .05), (.12, top + .7), (.15, top + .75)], 8, 'brick')
        for u in (-.45, .45):
            box((x + u * wide, y - 4.62, high * .62), (.52, .05, .8), 'wood_dark', chamfer=.01)
            box((x + u * wide, y - 4.68, high * .62), (.42, .02, .7), 'lamp_glow' if (k * 7 + int(u > 0) * 3) % 5 == 0 else 'gun_dark', chamfer=.005)
    keep('roofs', tint=lambda p: np.broadcast_to(np.array((1., .8, .5)), p.shape))
    return dict(reach=3.5, aims=((-10, 10), (-24, 0), (6, 45)), eyes=[(0, -140, 12), (-40, -120, 14)],
                views={'far': ((-22, 9.5, 118), (-9, 19, 0), 30, HD)}, lamps=[((-80, 70, 60), 400000, (1, 1, 1), 5)])


def gadget():
    """The first of them, hung in a tin shed: a ball of plates with its cables, as tall as a man."""
    r, high = .78, 1.35
    seams = np.linspace(-1.42, 1.42, 15)
    with On((0, 0, high), (1, 0, 0), (0, 0, 1)):
        rings = lambda s: [np.c_[s * r * math.cos(t) * np.cos(a), np.full(40, s * r * math.sin(t)), s * r * math.cos(t) * np.sin(a)] for t in seams]
        a = np.linspace(0, 2 * math.pi, 40, endpoint=False)
        loft(rings(1.), 'gun_steel', crease=60)
    ways = []
    golden = math.pi * (3 - math.sqrt(5))
    for k in range(32):                                                       # a cap on every plate
        z = 1 - 2 * (k + .5) / 32
        way = np.array([math.sqrt(1 - z * z) * math.cos(golden * k), math.sqrt(1 - z * z) * math.sin(golden * k), z])
        side = np.cross(way, (0, 0, 1))
        ways.append(way)
        with On(way * (r - .01) + (0, 0, high), side, np.cross(way, side)):
            pressed((0, 0), .34, .34, ((0, 0), (0, .022), (.012, .030)), 'gun_plate', .15, 5)
            pressed((0, 0), .13, .13, ((0, .028), (0, .085), (.012, .095)), 'gun_black', .02)
            for u, v in ((-.13, 0), (.13, 0), (0, .13), (0, -.13)):
                bolt((u, v), .014, .012, 'gun_chrome', base=.030)
    ways = np.array(ways)
    for k in range(32):                                                       # from cap to cap, slack
        near = np.argsort(-(ways @ ways[k]))[1:5]
        for j in near[:3]:
            t = np.linspace(0, 1, 14)[:, None]
            arc = ways[k] * (1 - t) + ways[j] * t
            arc = arc / np.linalg.norm(arc, axis=1, keepdims=True) * (r + .09 + CHANCE.uniform(.03, .15) * np.sin(np.pi * t))
            tube(arc + (0, 0, high) + CHANCE.normal(0, .02, 3) * np.sin(np.pi * t), CHANCE.uniform(.008, .015), ('gun_rubber', 'gun_plastic', 'rag_white')[(k + j) % 3], 6)
    box((-.05, -r - .10, high + .12), (.13, .07, .19), 'gun_white', chamfer=.012)  # the box that everything runs into
    for k in range(9):
        end = np.array([CHANCE.uniform(-1.6, -.5), CHANCE.uniform(-1.2, -.4), .02])
        t = np.linspace(0, 1, 18)[:, None]
        begin_ = np.array([-.05 + CHANCE.uniform(-.1, .1), -r - .14, high - .05])
        tube(begin_ * (1 - t) + end * t + (0, 0, -.35) * np.sin(np.pi * t) * (1 - t) + (0, -.2, 0) * np.sin(np.pi * t), .013, ('gun_rubber', 'gun_plastic')[k % 2], 6)
    for x in (-.55, .55):                                                     # its cradle
        for y in (-.45, .45):
            box((x, y, .32), (.06, .06, .32), 'gun_dark', chamfer=.01)
        box((x, 0, .62), (.07, .55, .05), 'gun_dark', chamfer=.01)
    box((0, 0, .10), (.62, .52, .03), 'wood_dark', chamfer=.01)
    tube([(0, 0, high + r), (0, 0, 4.2)], .03, 'gun_steel', 8)
    keep('gadget')
    box((0, 0, -.05), (5, 4, .05), 'wood', chamfer=.01)
    for k in range(16):
        box((-4.7 + k * .62, 0, .003), (.006, 4, .004), 'char', chamfer=.001)
    with On((0, 2.6, 0), (1, 0, 0), (0, 0, 1)):
        corrugated(-4, 4, 0, 3.6, .035, 52, 'tin')
    with On((-3.2, 0, 0), (0, 1, 0), (0, 0, 1)):
        corrugated(-4, 2.6, 0, 3.6, .035, 42, 'tin')
    for x in (-3.1, -1, 1.2, 3.3):
        box((x, 2.5, 1.8), (.06, .06, 1.8), 'wood_dark', chamfer=.01)
        tube([(x, -3, 4.3), (x, 2.5, 3.4)], .06, 'wood_dark', 4)
    for y in (-.6, .9, 2.2):
        box((0, y, 3.95 - y * .16), (4, .04, .05), 'wood_dark', chamfer=.01)
    for k, x in enumerate(np.arange(-3.6, 4, .8)):                            # the roof, with panes left out for the light
        for y in (-1.8, 1.4):
            if (k, y) not in ((5, 1.4), (6, 1.4), (7, 1.4), (6, -1.8)):
                box((x, y, 4.02 - y * .16), (.39, 1.58, .012), 'tin', turned(x=-9.1), chamfer=.004)
    for x, y in ((1.6, 1.1), (2.0, .8), (1.75, .4)):                          # tins and a stool
        turned_shaft((x, y), [(.16, 0), (.16, .34), (.15, .36)], 16, 'gun_olive', start=True)
    box((2.45, 1.7, .45), (.4, .3, .45), 'wood', chamfer=.02)
    keep('shed')
    return dict(reach=1.2, aims=((-.6, .6), (-.6, .3), (.8, 2)), eyes=[(.5, -3.4, 1.6), (-1, -3.2, 1.8)],
                views={'far': ((.35, 1.55, 3.3), (.25, 1.5, 0), 46, HD)}, lamps=[((1.6, 3.9, 1.2), 260, (1, 1, 1), .3), ((-2.4, 2.6, 2.6), 60, (1, 1, 1), .5)])


def bomber():
    """A heavy bomber with four engines. Its nose points to -Y."""
    section = lambda y, r, z=0.: np.c_[r * np.cos(np.linspace(0, 2 * math.pi, 16, endpoint=False)), np.full(16, y), z + r * 1.12 * np.sin(np.linspace(0, 2 * math.pi, 16, endpoint=False))]
    loft([section(y, r, z) for y, r, z in ((-9, .15, 0), (-8.6, .75, 0), (-7.4, 1.15, 0), (-2, 1.25, 0), (3, 1.1, .1), (8, .6, .45), (10, .2, .7))], 'gun_olive', crease=60)
    wing = lambda x, front, back, thick, z: [(x, front, z), (x, (front * 2 + back) / 3, z + thick), (x, back, z), (x, (front * 2 + back) / 3, z - thick * .6)]
    loft([wing(x, f, b, t, z) for x, f, b, t, z in ((-15, .2, 1.6, .08, .9), (-6, -1.6, 2.0, .22, .3), (0, -2.4, 2.2, .34, -.1), (6, -1.6, 2.0, .22, .3), (15, .2, 1.6, .08, .9))], 'gun_olive', crease=40)
    loft([wing(x, f, b, .08, .8) for x, f, b in ((-5, 8.6, 9.8), (0, 7.6, 10), (5, 8.6, 9.8))], 'gun_olive', crease=40)
    loft([[(-.07, y0, z), (.07, y0, z), (.07, y1, z), (-.07, y1, z)] for y0, y1, z in ((6.2, 10, .8), (8.4, 10.3, 3.6))], 'gun_olive', crease=20)
    for x, y, z in ((-8.4, -1.6, .45), (-4.3, -2.4, .15), (4.3, -2.4, .15), (8.4, -1.6, .45)):
        loft([section(q, r, 0) * (1, 1, 1) + (x, y, z) for q, r in ((-1.3, .5), (-1.1, .62), (.6, .55), (2.2, .15))], 'gun_dark', crease=50)
        a = np.linspace(0, 2 * math.pi, 24, endpoint=False)
        put(np.concatenate([[(x, y - 1.45, z)], np.c_[x + 1.5 * np.cos(a), np.full(24, y - 1.42), z + 1.5 * np.sin(a)]]), [(0, 1 + k, 1 + (k + 1) % 24) for k in range(0, 24, 3)], 'gun_black', toward=(x, y - 60, z))
    keep('bomber')
    return dict(reach=1., aims=((-8, 8), (-5, 5), (-1, 1)), eyes=[(0, -20, -14), (10, 10, -20)],
                views={'far': ((6, -16, 24), (0, 0, 0), 50, HD)}, lamps=[((20, 40, 30), 90000, (1, 1, 1), 5), ((0, -40, 10), 30000, (1, 1, 1), 5)])


def city():
    """The city as it was: terraces of stone that climb to one great house."""
    def house(x, y, wide, deep, high, steps=1, material=PALE, ribs=0):
        z = 0.
        for k in range(steps):
            w, d, h = wide * (1 - .21 * k), deep * (1 - .21 * k), high * (.42, .27, .18, .13)[k] if steps > 1 else high
            box((x, y, z + h / 2), (w / 2, d / 2, h / 2), material, chamfer=.2)
            storeys = max(1, int(h / 3.6))
            if ribs or k:                                                     # upright strips of windows
                for i in range(max(2, int(w / 3.2))):
                    u = x - w / 2 + (i + .5) * w / max(2, int(w / 3.2))
                    box((u, y - d / 2, z + h * .5), (.62, .12, h * .43), 'gun_dark', chamfer=.02)
                    box((u + 1.2, y - d / 2 - .25, z + h * .52), (.28, .3, h * .5), material, chamfer=.05)
            else:
                for j in range(storeys):
                    for i in range(max(2, int(w / 3.4))):
                        n = max(2, int(w / 3.4))
                        box((x - w / 2 + (i + .5) * w / n, y - d / 2, z + (j + .55) * h / storeys), (.72, .10, h / storeys * .30), 'lamp_glow' if CHANCE.random() < .12 else 'gun_dark', chamfer=.02)
            box((x, y, z + h + .3), (w / 2 + .35, d / 2 + .35, .35), material, chamfer=.05)
            z += h
        return z
    top = house(62, 150, 62, 48, 118, 4, ribs=1)
    turned_shaft((62, 150), [(9, top), (9, top + 6), (6, top + 7), (6, top + 13), (2.4, top + 15), (.5, top + 32)], 12, PALE)
    box((62, 125, 52), (17, .5, 3), DARK)
    for x in np.arange(-190, 200, 27):                                        # streets of houses
        for y in np.arange(10, 300, 33):
            if (abs(x - 62) < 46 and 90 < y < 200) or y < 24 and abs(x) < 40:
                continue
            tall = CHANCE.uniform(13, 27) + 16 * math.exp(-((x - 62) / 80) ** 2 - ((y - 150) / 80) ** 2) + (CHANCE.uniform(10, 38) if CHANCE.random() < .12 else 0)
            house(x + CHANCE.uniform(-2, 2), y + CHANCE.uniform(-2, 2), CHANCE.uniform(17, 23), CHANCE.uniform(18, 26), tall, 1 + (tall > 38) * 2, (PALE, DARK, 'brick')[int(CHANCE.integers(0, 3))])
    LEVEL[0] = 3
    for _ in range(170):                                                      # far away only their outlines are left
        x, y = CHANCE.uniform((-420, 320), (420, 760))
        tall = CHANCE.uniform(14, 40) + (CHANCE.uniform(20, 90) if CHANCE.random() < .2 else 0)
        box((x, y, tall / 2), (CHANCE.uniform(9, 17), CHANCE.uniform(9, 17), tall / 2), PALE)
    put([(-600, -80, 0), (600, -80, 0), (600, 900, 0), (-600, 900, 0)], [(0, 1, 2, 3)], DARK, toward=(0, 0, 500))
    keep('city', tint=lambda p: np.broadcast_to(np.array((1., .85, .6)), p.shape))
    return dict(reach=9., aims=((-60, 90), (20, 160), (8, 80)), eyes=[(0, -90, 70), (-30, -80, 60)],
                views={'far': ((-10, 62, 70), (12, 44, -120), 36, HD)}, lamps=[((-300, 260, 100), 9e6, (1, 1, 1), 9)])


def street():
    """A house front in a town that has been taken: steps between two cheeks up to a broken door, barred windows, and torn
    concrete with its wires in front. The pavement's edge is at y = 0, the wall at y = 2.6; the camera stands at y = -8."""
    wall, inside = 2.6, 3.0
    door, sash = (-.75, .75, 1.5, 4.3), ((-4.3, -2.7, 1.9, 4.2), (2.9, 4.5, 1.9, 4.2))
    def masonry(x0, x1, z0, z1):                                              # rendered brick between the openings
        box(((x0 + x1) / 2, wall + .2, (z0 + z1) / 2), ((x1 - x0) / 2, .2, (z1 - z0) / 2), DARK, chamfer=.01)
    edges = [-7.0, -4.3, -2.7, -.75, .75, 2.9, 4.5, 8.0]
    for a, b in zip(edges[::2], edges[1::2]):
        masonry(a, b, 0, 7.5)
    for (a, b, low, high) in (*sash, door):
        masonry(a, b, high, 7.5)
        if low < 1.6:
            continue
        masonry(a, b, 0, low)
    box((0, inside + .5, 3.4), (8, .05, 3.4), BLACK, chamfer=.01)             # it is dark in there
    for a, b, low, high in sash:
        m = (a + b) / 2
        box((m, wall - .08, low - .09), ((b - a) / 2 + .16, .16, .09), PALE, chamfer=.02)
        box((m, wall - .02, high + .10), ((b - a) / 2 + .12, .08, .10), PALE, chamfer=.02)
        for x in np.linspace(a + .05, b - .05, 4):
            box((x, wall + .14, (low + high) / 2), (.030, .03, (high - low) / 2), 'steel_dark', chamfer=.004)
        for z in np.linspace(low + .05, high - .05, 7):
            box((m, wall + .12, z), ((b - a) / 2, .03, .028), 'steel_dark', chamfer=.004)
        for k in range(5):                                                    # some panes are left
            i, j = CHANCE.integers(3), CHANCE.integers(6)
            box((a + .05 + (i + .5) * (b - a - .1) / 3, wall + .15, low + .05 + (j + .5) * (high - low - .1) / 6), ((b - a) / 6 - .05, .006, (high - low) / 12 - .04), 'glass_dark', chamfer=.001)
    a, b, low, high = door                                                    # a door case with posts and a lintel
    for x in (a - .06, b + .06):
        box((x, wall - .10, (low + high) / 2), (.12, .14, (high - low) / 2), PALE, chamfer=.03)
        box((x, wall - .16, high + .05), (.17, .20, .10), PALE, chamfer=.02)
    box((0, wall - .12, high + .28), (b + .34, .20, .17), PALE, chamfer=.03)
    box((0, wall - .06, high + .62), (b + .10, .10, .16), PALE, turned(y=2), chamfer=.03)
    box((.42, wall + .32, 2.62), (.40, .035, 1.1), 'wood_dark', turned(x=4, y=-3, z=-24), chamfer=.01)
    for z in (2.1, 2.75, 3.3):
        box((.42, wall + .26, z), (.26, .03, .24), 'wood', turned(x=4, y=-3, z=-24), chamfer=.01)
    treads = 8                                                                # the steps and their cheeks
    for k in range(treads):
        top = 1.5 * (k + 1) / treads
        box((0, 1.02 + (k + 1) * .19 + .5, top - .1), (.86, .62, .1), PALE, chamfer=.02)
    for x in (-1.02, 1.02):
        with On((x, 0, 0), (0, 1, 0), (0, 0, 1)):
            put_plate = [(.75, 0), (2.6, 0), (2.6, 2.28), (2.25, 2.28), (.95, .92), (.75, .86)]
            sheet([put_plate], -.15, .15, PALE)
    box((0, 1.3, .07), (12, 1.3, .07), PALE, chamfer=.02)                     # pavement, kerb, road
    for x in np.arange(-11, 12, 1.4):
        box((x, 1.3, .142), (.012, 1.3, .002), BLACK, chamfer=.0005)
    for x in np.arange(-11.3, 12, 1.9):
        box((x, -.09, .06), (.93, .10, .085), PALE, turned(*CHANCE.uniform(-1.2, 1.2, 3)), chamfer=.025)
    box((0, -12, -.05), (24, 12, .05), 'stone_dark', chamfer=.01)
    box((-5.0, 1.55, .42), (.85, .65, .30), PALE, chamfer=.05)                # a pillar's foot and what is left of it
    for x, high in ((-5.3, 4.6), (-4.75, 3.3)):
        tube([(x, 1.5, .6), (x, 1.5, high)], .085, 'steel_dark', 10)
        ring_on((x, 1.5, 2.2), (0, 0, 1), .085, .13, .10, 'steel_dark')
    pipe([(5.0, 2.45, .95), (6.0, 2.45, .95), (6.0, 2.45, 3.4), (6.6, 2.45, 3.4)], .06, 'steel_dark')
    pipe([(6.9, 2.4, .1), (6.9, 2.4, 7)], .16, 'steel_dark')
    for x, z, r in ((-1.75, 3.55, .34), (2.1, 5.2, .5), (-5.9, 3.6, .7), (5.4, 1.6, .3)):  # render has fallen off the brick
        a = np.linspace(0, 2 * math.pi, 15, endpoint=False)
        bite = r * CHANCE.uniform(.55, 1.15, 15)
        put(np.concatenate([[(x, wall - .012, z)], np.c_[x + bite * np.cos(a), np.full(15, wall - .010), z + bite * np.sin(a)]]), [(0, 1 + k, 1 + (k + 1) % 15) for k in range(15)], 'stone_pale', toward=(x, -60, z))
    rubble(70, (-9, .1), (9, 2.4), (.05, .32))
    rubble(50, (-8, -4.5), (8, -.3), (.03, .16), DARK)
    keep('front')

    def slab(ring, thick, at, turn):                                          # torn concrete, its edge bitten
        with On(at, turned(*turn)[:, 0], turned(*turn)[:, 2]):
            sheet([[tuple(p) for p in ring]], -thick, thick, PALE)
    def bitten(points, much):
        out = []
        for p, q in zip(points, points[1:] + points[:1]):
            for t in np.linspace(0, 1, 7)[:-1]:
                out.append(np.array(p) * (1 - t) + np.array(q) * t + CHANCE.uniform(-much, much, 2))
        return out
    slab(bitten([(-.9, -1.2), (2.9, -1.2), (2.9, 1.1), (1.7, .75), (1.1, -.1), (.2, -.2), (-.2, .55), (-.55, .35)], .07), .11, (1.35, -4.0, .95), (-14, 0, 4))
    slab(bitten([(-.5, -.6), (.4, -.6), (.3, .15), (-.2, .3)], .05), .09, (-.75, -4.1, .70), (-20, 0, -8))
    slab(bitten([(-.3, -.5), (.4, -.4), (.3, .5), (-.1, .7)], .05), .08, (2.7, -1.2, .75), (-10, 24, 20))
    for k in range(15):                                                       # its steel, bent by the blow
        foot = np.array([CHANCE.uniform(-.6, 3.6), CHANCE.uniform(-4.2, -3.6), CHANCE.uniform(.6, 1.5)])
        lean = np.array([CHANCE.uniform(-.8, 1.0), CHANCE.uniform(.3, 1.2), CHANCE.uniform(.5, 1.7)])
        t = np.linspace(0, 1, 9)[:, None]
        tube(foot + lean * t + np.array([.22, 0, -.28]) * CHANCE.uniform(-1, 1) * t * t, .016, 'rust_dark', 6)
    rubble(60, (0, -5.4), (4.6, -3), (.06, .5))
    keep('torn')
    return dict(reach=2., aims=((-7, 7), (0, 4), (0, 5)), eyes=[(0, -8, 2.3), (-3, -7, 2)],
                views={'far': ((-.4, 2.45, 8.2), (-.4, 1.9, -2), 40, HD)}, lamps=[((-7, -9, 9), 1500, (1, 1, 1), 1.5), ((6, -3, 6), 300, (1, 1, 1), 1)])


def main():
    begin()
    LEVEL[0] = 1
    title = {'bomber': 'film_bomber', 'street': 'film_news_street'}.get(WHICH, 'film_photo_' + WHICH)
    made = globals()[WHICH]()
    finish(title, made['reach'], made['eyes'], made['aims'], .012)
    GLOWS['lamp_glow'] = ((1., .8, .5), 4.)
    deliver(title)
    photograph(title, made['views'], made['lamps'], (.45, .5, .55), .35)


main()
