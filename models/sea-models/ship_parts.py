"""Fittings of an old ship: doors, windows, winches, bollards, chains, lanterns. Each stands where it is told to, in kit directions."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sea_kit import *                                                         # noqa: E402,F403

COLOURS.update({'lamp_glow': (1., 1., 1.), 'lamp_glow.red': (.8, .03, .02), 'lamp_glow.green': (.02, .7, .2), 'glass_dark': (.016, .022, .024)})
RUSTY = 'gun_rust'
LIGHTS = []                                                                   # the glass of every lantern, which becomes a node of its own


def door_(at, paint='steel_rusty', wide=.78, high=1.85):
    """A weathertight door: a proud frame, a pressed leaf, two clips and a peephole."""
    x, y = at
    loop = lambda d, z: np.c_[rounded(wide + d, high + d, .14 + d / 2, 2, at), np.full(12, z)]
    loft([loop(.24, -.01), loop(.20, .06), loop(.02, .06), loop(.0, .02)], RUSTY, False, False, crease=30)
    loft([loop(.0, .02), loop(-.02, .045), loop(-.18, .05), loop(-.22, .035)], paint, False, True, crease=30)
    for v in (-.6, .1):
        put([(x + wide * .18, y + v - .02, .075), (x + wide * .55, y + v + .01, .075), (x + wide * .55, y + v + .05, .075), (x + wide * .18, y + v + .02, .075), (x + wide * .36, y + v - .06, .03), (x + wide * .36, y + v + .08, .03)], [(0, 1, 2, 3), (4, 1, 0), (2, 5, 3)], 'steel', toward=(x, y, 60), crease=20)
    turned_shaft((x, y + high * .24), [(.15, .045), (.14, .075), (.11, .06)], 8, 'steel_dark', end=False, crease=30)
    put(np.c_[polygon(8, .11) + (x, y + high * .24), np.full(8, .058)], [tuple(range(8))], 'glass_dark', toward=(x, y, 60))


def porthole(at, r, base=0.):
    """A round window in its ring."""
    turned_shaft(at, [(r * 1.42, base - .01), (r * 1.42, base + .03), (r * 1.25, base + .05), (r, base + .012)], 12, 'brass_dark', end=False, crease=30)
    turned_shaft(at, [(r * 1.02, base + .010), (r * .9, base + .014)], 12, 'glass_dark')
    if r > .3:
        for k in range(4):
            a = math.pi * k / 2 + .4
            bolt((at[0] + r * 1.33 * math.cos(a), at[1] + r * 1.33 * math.sin(a)), r * .11, .012, 'brass_dark', 6, base + .035)


def bollards(x, y, z, turn=0., big=1.):
    """Two posts on one foot that ropes are laid round."""
    c, s = math.cos(turn), math.sin(turn)
    box((x, y, z + .05), (.95 * big, .38 * big, .08), 'steel_dark', turned(z=math.degrees(turn)), .03)
    for k in (-1, 1):
        q = (x + k * .55 * big * c, y + k * .55 * big * s)
        turned_shaft(q, [(.23 * big, z + .1), (.21 * big, z + .16), (.205 * big, z + .80 * big), (.27 * big, z + .84 * big), (.27 * big, z + .90 * big), (.24 * big, z + .94 * big)], 12, 'steel_rusty', crease=40)


def fairlead(x, y, z):
    """Rollers in the bulwark that ropes run over."""
    box((x, y, z + .12), (.28, .95, .14), 'steel_dark', chamfer=.04)
    for k in (-.55, 0, .55):
        turned_shaft((x, y + k), [(.17, z + .26), (.12, z + .30), (.12, z + .52), (.17, z + .56), (.17, z + .62)], 10, 'steel_rusty')


def winch(x, y, z, turn=0., big=1.):
    """A steam winch: bed, engine, gear cases, drums with wire on them and warping heads."""
    with On((x, y, z), (math.cos(turn), math.sin(turn), 0), (-math.sin(turn), math.cos(turn), 0)):
        b = big
        for v in (-.55, .55):
            box((0, v * b, .10 * b), (1.7 * b, .09 * b, .14 * b), 'steel_dark', chamfer=.02)
        box((0, .85 * b, .48 * b), (.52 * b, .34 * b, .40 * b), 'steel_rusty', chamfer=.05)
        turned_part((.2 * b, .85 * b, .9 * b), (0, 0, 1), [(.16 * b, 0), (.16 * b, .2 * b), (.1 * b, .25 * b)], 'steel_rusty')
        for u in (-.86, .86):
            loft([[(u * b + t * b, .62 * b * math.cos(a) * .9, .72 * b + .58 * b * math.sin(a)) for a in np.linspace(0, 2 * np.pi, 12, endpoint=False)] for t in (-.09, .09)], 'steel_rusty', crease=40)
            box((u * b, 0, .28 * b), (.08 * b, .42 * b, .28 * b), 'steel_dark', chamfer=.02)
        rod((-1.9 * b, 0, .72 * b), (1.9 * b, 0, .72 * b), .075 * b, 'steel', 10)
        turned_part((-.72 * b, 0, .72 * b), (1, 0, 0), [(.46 * b, 0), (.46 * b, .05 * b), (.33 * b, .06 * b), (.33 * b, .30 * b), (.335 * b, .60 * b), (.33 * b, 1.38 * b), (.46 * b, 1.39 * b), (.46 * b, 1.44 * b)], 'steel_rusty', 14)
        turned_part((-.66 * b, 0, .72 * b), (1, 0, 0), [((.35 + .03 * (i % 2)) * b, 1.30 * b * i / 14) for i in range(15)], 'steel_dark', 9, 80)      # wire on the drum
        for s in (-1, 1):
            turned_part((s * 1.30 * b, 0, .72 * b), (s, 0, 0), [(.30 * b, 0), (.30 * b, .04 * b), (.19 * b, .10 * b), (.165 * b, .26 * b), (.19 * b, .44 * b), (.29 * b, .52 * b), (.29 * b, .56 * b)], 'steel', 11)
            tube([(s * .4 * b, .9 * b, .55 * b), (s * .4 * b, 1.35 * b, .55 * b), (s * .4 * b, 1.35 * b, 0)], .05 * b, 'rust', 8)
        for u in (-.3, .1):
            rod((u * b, -.62 * b, .2 * b), (u * b, -.95 * b, 1.05 * b), .02 * b, 'steel', 6)
            box((u * b, -.98 * b, 1.08 * b), (.03, .03, .05), 'gun_red', chamfer=.012)


def turned_part(at, way, profile, material, sides=12, crease=40):
    way = np.asarray(way, float)
    u = np.cross(way, (0, 0, 1.) if abs(way[2]) < .9 else (1., 0, 0))
    u /= np.linalg.norm(u)
    with On(at, u, np.cross(way, u)):
        turned_shaft((0, 0), profile, sides, material, crease=crease, start=True)


def hand_wheel(r, high, material='steel_dark', spokes=4):
    """A wheel on a stem, drawn with few corners."""
    a = np.linspace(0, 2 * np.pi, 11, endpoint=False)
    tube(np.c_[r * np.cos(a), r * np.sin(a), np.full(11, high)], r * .08, material, 4, closed=True)
    tube([(0, 0, 0), (0, 0, high + .02)], r * .09, 'steel', 6)
    for k in range(spokes // 2):
        q = math.pi * k / (spokes // 2) + .4
        tube([(r * math.cos(q), r * math.sin(q), high), (-r * math.cos(q), -r * math.sin(q), high)], r * .06, material, 4)


def flange(at, way, r, out, long, material='steel_dark', sides=12, bolts=6):
    """A collar with stubs of bolts, drawn with few corners."""
    way = np.asarray(way, float) / np.linalg.norm(way)
    u = np.cross(way, (0, 0, 1.) if abs(way[2]) < .9 else (1., 0, 0))
    v = np.cross(way, u / np.linalg.norm(u))
    with On(np.asarray(at) - way * long / 2, np.cross(v, way), v):
        turned_shaft((0, 0), [(r, 0), (out, 0), (out, long), (r, long)], sides, material, end=False, crease=30)
        for k in range(bolts):
            a = 2 * math.pi * (k + .5) / bolts
            q = polygon(3, (out - r) * .27, a) + ((r + out) / 2 * math.cos(a), (r + out) / 2 * math.sin(a))
            for z, d in ((long, 1),) if r < .3 else ((0, -1), (long, 1)):
                loft([np.c_[q, np.full(3, z)], np.c_[q, np.full(3, z + d * .035)]], 'steel_rusty', False, True, crease=20)


def drum(at, material='gun_red', turn=None, dent=0.):
    """An oil drum, standing at a place or thrown over."""
    mark = len(PARTS)
    profile = [(.285, 0), (.295, .012), (.295, .03), (.285, .04), (.285, .27), (.297, .285), (.297, .305), (.285, .32), (.285, .56), (.297, .575), (.297, .595), (.285, .61), (.285, .85), (.297, .868), (.282, .88), (.270, .862)]
    turned_shaft((0, 0), [q for q in profile if q not in ((.295, .012), (.285, .04))], 18, material, crease=40, start=True)
    turned_shaft((.17, 0), [(.035, .862), (.035, .875), (.02, .877)], 8, 'steel_dark')
    q = np.eye(3) if turn is None else np.asarray(turn)
    for i in range(mark, len(PARTS)):
        p, *rest = PARTS[i]
        if dent:
            p = p * (1 - dent * np.exp(-((p[:, 2] - .45) / .18) ** 2) * np.clip(p[:, 0] / .28, 0, 1))[:, None] ** (1, 1, 0)
        PARTS[i] = (p @ q.T + np.asarray(at, float), *rest)


def wire(a, b, r=.015, sag=.3, material='steel_dark', steps=9, sides=4):
    """A wire that hangs between two places."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    t = np.linspace(0, 1, steps)[:, None]
    tube(a + (b - a) * t - np.array([0, 0, 1.]) * sag * 4 * t * (1 - t), r, material, sides)


def lamp_box(at, way):
    """A dead floodlight."""
    way = np.asarray(way, float)
    turned_part(np.asarray(at, float), way, [(.05, -.28), (.15, -.22), (.24, .0), (.26, .02), (.26, .05), (.23, .05), (.20, .0), (.05, -.05)], 'steel_rusty', 16)


def ships_light(name, at, colour='lamp_glow', tint=(1., .92, .75), size=1.):
    """A brass lantern: foot, thick glass in ribs, guard bars and a hood. Its glass is a node of its own."""
    x, y, z = at
    k = size
    turned_shaft((x, y), [(.15 * k, z - .02), (.15 * k, z + .03 * k), (.12 * k, z + .05 * k), (.12 * k, z + .07 * k)], 16, 'brass_dark', start=True)
    turned_shaft((x, y), [(.12 * k, z + .30 * k), (.15 * k, z + .32 * k), (.15 * k, z + .35 * k), (.09 * k, z + .41 * k), (.03 * k, z + .43 * k), (.03 * k, z + .48 * k)], 16, 'brass_dark', start=True)
    for i in range(6):
        a = 2 * math.pi * i / 6
        c, s = math.cos(a), math.sin(a)
        tube([(x + .14 * k * c, y + .14 * k * s, z + .02 * k), (x + .145 * k * c, y + .145 * k * s, z + .18 * k), (x + .14 * k * c, y + .14 * k * s, z + .33 * k)], .007 * k, 'brass_dark', 5)
    mark = len(PARTS)
    turned_shaft((x, y), [(.108 * k, z + .07 * k)] + [(.105 * k + .012 * k * (i % 2), z + .07 * k + .23 * k * i / 10) for i in range(1, 10)] + [(.108 * k, z + .30 * k)], 18, colour, crease=70)
    glass = PARTS[mark:]
    del PARTS[mark:]
    LIGHTS.append((name, (x, y, z + .185 * k), glass, tint))


def coil_of_rope(at, z, r, material='rope'):
    """A mooring rope laid down in rings."""
    a = np.linspace(0, 2 * np.pi * 5.6, 62)
    lift = .06 + .115 * np.floor(a / (2 * np.pi))
    tube(np.c_[at[0] + (r + .05 * np.sin(a * .37)) * np.cos(a), at[1] + (r + .04 * np.cos(a * .53)) * np.sin(a), z + lift + .02 * np.sin(a * 1.7)], .055, material, 4)
    a = np.linspace(0, 2 * np.pi * 2.2, 22)
    tube(np.c_[at[0] + (r - .13) * np.cos(a + 1), at[1] + (r - .13) * np.sin(a + 1), z + .3 + .15 * a / 6.28], .055, material, 4)


def chain(points, size, material='rust_dark', each=None, sides=4):
    """Links of iron along a line, every second one turned."""
    p = np.asarray(points, float)
    long = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    pitch = size * 1.02
    n = int(long[-1] / pitch)
    for i in range(n + 1):
        c = np.array([np.interp(i * pitch, long, p[:, k]) for k in range(3)])
        d = np.array([np.interp(min(i * pitch + .5 * pitch, long[-1]), long, p[:, k]) - np.interp(max(i * pitch - .5 * pitch, 0), long, p[:, k]) for k in range(3)])
        d /= max(np.linalg.norm(d), 1e-9)
        u = np.cross(d, (0, 0, 1.) if abs(d[2]) < .9 else (1., 0, 0))
        u /= np.linalg.norm(u)
        v = np.cross(d, u)
        side_ = u if i % 2 else v
        a = np.linspace(0, 2 * np.pi, 8, endpoint=False)
        ring = c + np.outer(np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .75 * size * .78, d) + np.outer(np.sin(a) * size * .46, side_)
        tube(ring, size * .155, material, sides, closed=True)
        if size > .15:
            tube([c - side_ * size * .42, c + side_ * size * .42], size * .11, material, 3)


def window(wide=.86, high=.72, base=1.45, glass='glass_dark'):
    """Makes a small window with a rounded frame and a drip over it."""
    def make():
        c = (0, base)
        sheet([rounded(wide + .2, high + .2, .14, 3, c), rounded(wide, high, .09, 3, c)], -.03, .055, RUSTY)
        pick = CHANCE.random()
        g = rounded(wide + .02, high + .02, .09, 3, c)
        put(np.c_[g, np.full(len(g), .012)], [tuple(range(len(g)))], glass if pick < .84 else 'gun_dark' if pick < .92 else 'rust_brown', toward=(0, base, 60))
        put([(-wide / 2 - .12, base + high / 2 + .13, .0), (wide / 2 + .12, base + high / 2 + .13, .0), (wide / 2 + .12, base + high / 2 + .10, .18), (-wide / 2 - .12, base + high / 2 + .10, .18), (-wide / 2 - .12, base + high / 2 + .15, .0), (wide / 2 + .12, base + high / 2 + .15, .0), (wide / 2 + .12, base + high / 2 + .12, .18), (-wide / 2 - .12, base + high / 2 + .12, .18)], [(0, 1, 2, 3), (4, 5, 6, 7), (2, 3, 7, 6), (0, 3, 7, 4), (1, 2, 6, 5)], RUSTY, away=(0, base + high / 2 + .125, .09), crease=20)
    return make


def big_window(wide, high, base):
    """Makes one of the bridge's windows."""
    def make():
        c = (0, base)
        sheet([rounded(wide + .14, high + .16, .07, 2, c), rounded(wide, high, .05, 2, c)], -.03, .07, 'gun_grey')
        g = rounded(wide + .02, high + .02, .05, 2, c)
        put(np.c_[g, np.full(len(g), .010)], [tuple(range(len(g)))], 'glass_dark', toward=(0, base, 60))
        if CHANCE.random() < .35:
            box((0, base + .12, .05), (wide / 2, .02, .01), 'steel_dark', turned(z=float(CHANCE.uniform(-20, 25))), .004)
    return make


def lamp_stand(at):
    """A searchlight that looks to the bow."""
    x, y, z = at
    turned_shaft((x, y), [(.18, z), (.18, z + .04), (.06, z + .08), (.06, z + 1.25)], 10, 'steel_dark')
    for k in (-1, 1):
        tube([(x, y, z + 1.2), (x + k * .3, y, z + 1.3), (x + k * .3, y, z + 1.6)], .025, 'steel_dark', 6)
    turned_part((x, y + .22, z + 1.6), (0, -1, 0), [(.08, -.02), (.2, .02), (.27, .12), (.28, .42), (.3, .43), (.3, .46), (.27, .46), (.25, .36), (.05, .3)], 'steel_rusty', 20)


def radar(y, z):
    """A scanner that no longer turns; a node that could."""
    turned_shaft((0, y - .85), [(.24, z), (.24, z + .3), (.12, z + .36), (.12, z + .55)], 14, 'gun_grey')
    piv = np.array([0, y - .85, z + .55])
    a = np.linspace(-.62, .62, 15)
    r = 2.0
    grid = np.array([[(r * math.sin(q), y - .85 + .9 - r * math.cos(q) + .75 + .5 * (v - .25) ** 2, z + .62 + v) for q in a] for v in (0, .12, .25, .38, .5)])
    skin(grid, 'steel_rusty', toward=(0, y - 60, z), around=False, crease=60)
    skin(grid + (0, .03, 0), 'steel_rusty', toward=(0, y + 60, z), around=False, crease=60)
    for row in (grid[0], grid[-1]):
        tube(row + (0, .015, 0), .03, 'steel_dark', 6)
    tube([(0, y - .85, z + .5), (0, y - .85, z + .85)], .07, 'steel_dark', 10)
    tube([(0, y - .85, z + .8), (0, y - 1.55, z + .8)], .03, 'steel_dark', 6)
    box((0, y - 1.6, z + .82), (.22, .06, .08), 'steel_dark', chamfer=.02)
    return piv
