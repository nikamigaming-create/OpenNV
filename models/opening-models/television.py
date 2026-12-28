"""An old television set of our own design: a walnut cabinet on splayed legs, a cream mask round a bulging glass, a brass
grille and two big knobs. The middle of the glass is at x 0, its foremost point at y 0; it looks along -Y."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from setkit import *                                                          # noqa: E402,F403

GLASS_AT, GLASS = .86, (.280, .210)                                           # how high the middle of the glass is, half its size
CABINET = (.105, .855, 1.06, .66)                                              # middle and size of the front of the cabinet


def glass_outline(grow, steps=12, r=.075):
    """The outline of the picture: corners rounded, sides a little bowed, as tubes were made."""
    w, h = GLASS[0] + grow, GLASS[1] + grow
    p = rounded(2 * w, 2 * h, r + max(grow, -.03), steps)
    dense = []
    for a, b in zip(p, np.roll(p, -1, 0)):
        k = max(1, int(np.linalg.norm(b - a) / .05))
        dense += [a + (b - a) * t / k for t in range(k)]
    p = np.array(dense)
    bow = .012
    x, y = p[:, 0] / w, p[:, 1] / h
    return np.c_[p[:, 0] - np.sign(x) * bow * (np.abs(x) > .7) * np.clip(np.abs(x) - .7, 0, .3) / .3 * y ** 2, p[:, 1] - np.sign(y) * bow * np.clip(np.abs(y) - .7, 0, .3) / .3 * x ** 2]


def glass_depth(p):
    """How far the glass lies behind its foremost point."""
    return -(p[:, 0] ** 2 / (2 * .62) + p[:, 1] ** 2 / (2 * .58)) * (1 + .6 * ((p[:, 0] / GLASS[0]) ** 2 + (p[:, 1] / GLASS[1]) ** 2) * .25)


def screen():
    """The glass alone, with the picture laid flat across it from edge to edge."""
    loop = glass_outline(.004)
    v, f = spread_over([loop], .022, 5)
    with On((0, 0, GLASS_AT)):
        put_uv(np.c_[v, glass_depth(v)], [tuple(q) for q in f.tolist()], 'screen', np.clip(np.c_[v[:, 0] / GLASS[0], v[:, 1] / GLASS[1]] * .5 + .5, 0, 1), 80)


def ring(outline, z):
    return np.c_[outline, np.broadcast_to(z, len(outline))]


def cabinet():
    cx, cy, w, h = CABINET
    body = lambda i, z, r=.055: np.c_[rounded(w - 2 * i, h - 2 * i, max(r - i, .006), 9, (cx, cy)), np.full(40, z)]
    with On((0, 0, 0)):
        # the case: a rounded lip in front, sides that run back, a chamfered rear edge
        lip = [body(.030, -.050), body(.030, -.010), body(.0285, .000), body(.024, .0065), body(.017, .009), body(.010, .0075), body(.004, .002), body(.000, -.007), body(.000, -.16), body(.000, -.34), body(.000, -.462), body(.006, -.470), body(.10, -.472)]
        loft(lip, 'wood_red', False, True, crease=32)
        # what the mask sits in
        outer = rounded(w - .058, h - .058, .028, 9, (cx, cy))
        hole = glass_outline(.052, 9, .080) + (0, GLASS_AT)
        cutout([outer, hole], -.060, -.030, 'wood_dark', .05)
        # a brass bead where wood meets wood
        tube(np.c_[rounded(w - .064, h - .064, .026, 7, (cx, cy)), np.full(32, -.0290)], .0028, 'brass', 8, closed=True)
        # the mask: rolls out of the panel, dips to the glass
        steps_ = [(.058, -.0305), (.058, -.020), (.0565, -.0125), (.052, -.0075), (.045, -.0050), (.036, -.0052), (.028, -.0090), (.020, -.0165), (.012, -.028), (.004, -.043), (-.002, -.052)]
        rings = []
        for grow, z in steps_:
            q = glass_outline(grow)
            sag = glass_depth(glass_outline(0.)) - glass_depth(glass_outline(0.)).max()
            blend_ = np.clip((.045 - grow) / .045, 0, 1)
            rings.append(ring(q + (0, GLASS_AT), z + sag * blend_))
        skin(rings, 'ad_cream', toward=(0, GLASS_AT, 3), crease=60)
        tube(ring(glass_outline(.0590) + (0, GLASS_AT), -.0295), .0022, 'brass', 7, closed=True)
        tube(np.c_[glass_outline(.0065) + (0, GLASS_AT), -.0445 + (glass_depth(glass_outline(0.)) - glass_depth(glass_outline(0.)).max())], .0030, 'ad_black', 7, closed=True)
        # behind the glass, so that no light falls through
        back = glass_outline(.03, 9, .080) + (0, GLASS_AT)
        cutout([back], -.14, -.135, 'ad_black', .1)
        controls()
        rear()
    legs()
    antenna()


def controls():
    """The right-hand side: a woven grille behind brass blades, two knobs over an engraved plate, a row of keys, an emblem."""
    x0, x1, z = .366, .586, -.030
    mid, wide = (x0 + x1) / 2, x1 - x0
    pressed((mid, .725), wide, .262, ((.0, z), (.0, z + .007), (.003, z + .010), (.008, z + .010), (.011, z + .004)), 'brass', .012, 5)
    # the cloth, woven: threads over and under
    nx, ny = 58, 74
    gx, gy = np.meshgrid(np.linspace(-wide / 2 + .009, wide / 2 - .009, nx), np.linspace(-.122, .122, ny), indexing='ij')
    i, j = np.meshgrid(np.arange(nx), np.arange(ny), indexing='ij')
    weave = z + .0042 + .0011 * ((i + j) % 2) + .0014 * ruinkit.noise3(np.stack([gx, gy, gx * 0], -1), .05)
    p = np.stack([mid + gx, .725 + gy, weave], -1).reshape(-1, 3)
    put(p, [(a * ny + b, (a + 1) * ny + b, (a + 1) * ny + b + 1, a * ny + b + 1) for a in range(nx - 1) for b in range(ny - 1)], 'cloth_brown', toward=(mid, .725, 5), crease=70)
    for k in range(7):
        x = x0 + wide * (k + 1) / 8
        section = [(x - .0042, z + .004), (x - .0034, z + .0105), (x, z + .0128), (x + .0034, z + .0105), (x + .0042, z + .004)]
        loft([[(a, y, b) for a, b in section] for y in (.601, .849)], 'brass', crease=45)
    for y in (.665, .785):
        box((mid, y, z + .0095), (wide / 2 - .004, .0028, .0030), 'brass', chamfer=.001)
    # the plate with the knobs
    pressed((mid, .985), wide, .218, ((0, z), (0, z + .005), (.002, z + .007), (.006, z + .007), (.0085, z + .0045)), 'gun_dark', .012, 5)
    for (x, y, r, n) in ((mid - .002, 1.030, .036, 13), (mid - .002, .935, .026, 9)):
        disc(x, y, r, n, z + .0045)
    lettering('VOLUME', (mid, .8905), .0066, z + .0046, 'ad_cream', .12, True)
    for i in range(12):                                                       # stations round the large knob
        a = math.radians(210 - i * 24)
        c = np.array([mid - .002 + math.cos(a) * .0505, 1.030 + math.sin(a) * .0505])
        lettering(str(i + 2), (c[0], c[1] - .003), .0062, z + .0046, 'ad_cream', .13, True)
    # keys below the grille
    for i in range(4):
        x = x0 + .035 + i * .0485
        pressed((x, .572), .036, .014, ((0, z), (0, z + .011), (.0014, z + .0128), (.0035, z + .0128)), 'ad_cream' if i != 1 else 'paint_red', .004, 3)
    # the emblem: a brass star of eight points on the grille
    e = (mid, .725)
    outline = [(math.cos(a) * r + e[0], math.sin(a) * r + e[1]) for k in range(16) for a, r in ((math.pi * k / 8 + math.pi / 2, (.034 if k % 4 == 0 else .020) if k % 2 == 0 else .0075),)]
    cutout([np.array(outline)], z + .008, z + .0165, 'brass', None, crease=20)
    turned_shaft(e, [(.0098, z + .016), (.0098, z + .0185), (.0072, z + .0200), (.001, z + .0204)], 24, 'paint_red')


def disc(x, y, r, n, z):
    """A knob with a fluted skirt and a turned brass face."""
    count = 48
    a = 2 * np.pi * np.arange(count) / count
    flute = 1 - .035 * (np.arange(count) % 2)
    profile = [(1.10, .000), (1.10, .0035), (1.04, .0048), (1.0, .0060), (.97, .0170), (.93, .0198), (.86, .0212), (.80, .0210)]
    loft([np.c_[x + np.cos(a) * r * k * (flute if .005 < h < .0199 else 1), y + np.sin(a) * r * k * (flute if .005 < h < .0199 else 1), np.full(count, z + h)] for k, h in profile], 'ad_black', True, False, crease=30)
    turned_shaft((x, y), [(r * .80, z + .0200), (r * .78, z + .0222), (r * .52, z + .0216), (r * .50, z + .0226), (r * .10, z + .0232), (.001, z + .0233)], 40, 'brass', crease=26)
    t = math.radians(n * 9)
    with Moved((x, y, z), turned(z=n * 9)):
        box((0, r * .66, .0231), (.0011, r * .17, .0009), 'paint_red', chamfer=.0003)


def rear():
    """The hood over the neck of the tube, with its slots."""
    cx, cy, w, h = CABINET
    loft([np.c_[rounded(a, b, .04, 5, (cx - .05, cy)), np.full(24, z)] for a, b, z in ((.78, .50, -.470), (.76, .48, -.50), (.46, .34, -.60), (.24, .22, -.64), (.22, .20, -.70), (.20, .18, -.705))], 'ad_black', False, True, crease=30)


def legs():
    cx, cy, w, h = CABINET
    foot = cy - h / 2
    for y in (.07, .40):                                                      # rails under the case
        box((cx, y, foot - .014), (w / 2 - .07, .018, .016), 'wood_dark', chamfer=.004)
    for sx in (-1, 1):
        box((cx + sx * (w / 2 - .11), .235, foot - .016), (.018, .18, .014), 'wood_dark', chamfer=.004)
        for y, sy in ((.07, -1), (.40, 1)):
            top, end = np.array([cx + sx * (w / 2 - .11), y, foot - .012]), np.array([cx + sx * (w / 2 - .035), y + sy * .055, .0])
            path = top + (end - top) * np.array([0, .25, .5, .75, .885])[:, None]
            tube(path, [.0225, .0215, .0190, .0160, .0143], 'wood_dark', 20)
            cap = top + (end - top) * np.array([.875, .895, .97, .995, 1.])[:, None]
            tube(cap, [.0148, .0154, .0136, .0128, .0110], 'brass', 20)


def antenna():
    """Two rods in a domed foot on the case, one of them bent by what fell on it."""
    cx, cy, w, h = CABINET
    top = cy + h / 2
    c = np.array([.30, .22])
    turned_shaft(c, [(.066, top - .001), (.066, top + .006), (.063, top + .011), (.050, top + .024), (.030, top + .034), (.012, top + .038), (.001, top + .0385)], 40, 'ad_black', crease=40)
    turned_shaft(c, [(.0675, top - .001), (.0675, top + .003), (.0655, top + .0045)], 40, 'brass', crease=40)
    for s, bend_ in ((-1, 0), (1, 1)):
        a = np.array([c[0] + s * .020, c[1], top + .030])
        way = np.array([s * .52, .10, .85]) if not bend_ else np.array([.66, -.05, .75])
        way /= np.linalg.norm(way)
        turned_ball(a, .0105, 'brass')
        cut = [(0, .22, .0044), (.21, .43, .0034), (.42, .62, .0025)]
        for k, (t0, t1, r) in enumerate(cut):
            pts = np.array([a + way * t for t in np.linspace(t0, t1, 6)])
            if bend_:
                fall = np.clip((np.linspace(t0, t1, 6) - .30) / .30, 0, 1.2)
                pts += np.array([.16, -.03, -.24]) * (fall ** 1.7)[:, None]
            tube(pts, r, 'steel', 12)
            last = pts[-1]
        turned_ball(last, .0062, 'ad_black')


def turned_ball(at, r, material, sides=16):
    a = np.linspace(-math.pi / 2 + .12, math.pi / 2 - .12, 9)
    with Moved(at):
        turned_shaft((0, 0), [(r * math.cos(t), r * math.sin(t)) for t in a], sides, material, start=True, crease=60)


def television():
    screen()
    keep('screen', (0, 0, GLASS_AT), reach=.2)
    cabinet()


if __name__ == '__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    LARGE[0] = 2.2
    television()
    keep('set', reach=.35, narrow=.006)
    box((0, .2, -.02), (3, 3, .02), 'wood')
    box((0, 1.25, 1), (3, .02, 1.5), 'ad_sky')
    keep('floor', reach=.6)
    finish('television')
    hd = (1600, 900)
    GLOWS['screen'] = ((.8, .9, 1.), 1.2)
    shoot('television', {'front': ((.12, .95, 1.7), (.12, .72, 0), 36, hd), 'close': ((.30, .95, .75), (.33, .82, 0), 36, hd), 'side': ((-1.1, 1.35, 1.2), (.1, .75, -.2), 34, hd), 'knob': ((.42, 1.0, .33), (.46, .92, 0), 34, hd)},
          [((-1.2, 2.2, 1.6), 160, (1, .86, .7), .15), ((1.6, 1.6, 1.0), 60, (.6, .7, 1.), .3), ((0, .86, .5), 1.5, (.8, .9, 1), .2)], power=.5)
