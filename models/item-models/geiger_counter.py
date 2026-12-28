"""A counter to be carried: a swollen grey case with a blue lid, a lit window at the front, a listening disc at the right, a black grip and a strap."""
from radio_parts import *
import sys
sys.path.insert(1, os.path.join(os.path.dirname(HERE), 'sea-models'))
from nave_kit import blend, carve, overlap, limb, ellipsoid, vec, length

CLEAR.update(window=((1., .80, .36), .26, .06, 0., .10), lamp_orange=((1., .40, .08), .95, .10, 0., 1.5))
LOOK = np.array([-.50, -.80, .30])
LOOK = LOOK / np.linalg.norm(LOOK)
MID = np.array([-3.6, -4.3, 6.7])                                             # the middle of the window, on the skin
AX = np.stack([np.cross((0, 0, 1.), LOOK) / np.linalg.norm(np.cross((0, 0, 1.), LOOK)), np.zeros(3), LOOK], 1)
AX[:, 1] = np.cross(AX[:, 2], AX[:, 0])
EAR = np.array([.90, -.38, .06])
EAR = EAR / np.linalg.norm(EAR)
EAR_AT = np.array([8.6, -1.6, 6.3])


def hull(p):
    d = ellipsoid(p, (-1.5, 0, 6.3), (10.2, 7.4, 5.9))
    d = blend(d, limb(p, (1.0, .2, 6.6), EAR_AT - EAR * 3.6, 6.0, 5.0), 2.6)
    q = (p - vec(*MID)) @ np.float32(AX)
    d = blend(d, np.sqrt((q[:, 0] / 1.35) ** 2 + q[:, 1] ** 2) - 4.1 + np.maximum(np.abs(q[:, 2] + 1.4) - 1.2, 0) * 2.4, 1.8)        # a collar round the window
    d = np.maximum(d, (p - vec(*EAR_AT)) @ np.float32(EAR) + 1.2)              # flat where the disc sits
    return np.maximum(d, .75 - p[:, 2])


def seam(p):
    return p[:, 2] - (8.6 + .10 * p[:, 0] + .10 * p[:, 1])


def lower(p):
    q = (p - vec(*MID)) @ np.float32(AX)
    well = np.maximum(np.sqrt((q[:, 0] / 1.35) ** 2 + q[:, 1] ** 2) - 4.42, -(q[:, 2] + .3))
    d = carve(hull(p), well, .12)
    d = np.maximum(d, -(np.maximum(np.abs(seam(p)) - .10, -.18 - hull(p))))   # the joint
    return d


def cover(p):
    d = hull(p) - .34
    q = (p - vec(*MID)) @ np.float32(AX)
    d = carve(d, np.sqrt((q[:, 0] / 1.35) ** 2 + q[:, 1] ** 2) - 4.95, .3)
    return overlap(np.maximum(d, -(hull(p) + .4)), .12 - seam(p), .22)


solid(lower, (-13, -9.5, .3), (10.5, 8.5, 13.2), .19, 6200, 'case', crease=38)
solid(cover, (-13, -9.5, 6.0), (10.5, 8.5, 13.6), .19, 3000, 'blue', crease=38)

# ----- the window
with At(MID + LOOK * 1.55, AX):
    ell = lambda r, z: np.c_[round_(36) * (r * 1.35, r), np.full(36, z)]
    loft([ell(4.45, -3.4), ell(4.40, -.1), ell(4.32, .30), ell(4.05, .52), ell(3.55, .55), ell(3.35, .40), ell(3.30, -1.2)], 'bezel', False, False, 32)
    loft([ell(3.42, -1.15), ell(.01, -1.12)], 'dial', False, False, 60)
    PARTS[-1]['own'] = np.concatenate([ell(3.42, 0)[[*range(36), 0]], ell(.01, 0)[[*range(36), 0]]])
    PARTS[-1]['weight'] = 1.8
    loft([ell(3.36, .30), ell(2.6, .46), ell(1.4, .56), ell(.01, .60)], 'window', False, False, 80)
    for k in range(6):
        q = k * np.pi / 3 + .3
        screw((3.75 * 1.35 * math.cos(q), 3.75 * math.sin(q), .50), r=.24, high=.13)
    with At((0, -2.3, -.95), turned(z=24)):                                   # the needle
        block((0, 1.9, 0), (.045, 2.2, .03), 'red', .01, 0)
        lathe([(.42, -.15), (.42, .1), (.30, .18), (.01, .2)], 'bakelite', 14, 35, False, False)
# ----- the listening disc
with At(EAR_AT, upon(EAR)):
    lathe([(5.0, -3.4), (5.15, -2.6), (5.15, -1.0), (5.35, -.8), (5.35, .1), (5.15, .35), (4.75, .35), (4.65, .1), (4.6, -.1)], 'rim', 40, 32, False, False)
    lathe([(4.66, -.05), (3.0, .22), (.01, .38)], 'mesh', 40, 60, False, False, weight=1.3)
    PARTS[-1]['own'] = (PARTS[-1]['v'] - FRAME[-1][0]) @ FRAME[-1][1]
    for k in range(4):
        q = k * np.pi / 2 + .6
        screw((4.95 * math.cos(q), 4.95 * math.sin(q), .33), r=.24, high=.13)
    lathe([(.75, .33), (.75, .55), (.55, .66), (.01, .68)], 'rim', 16, 35, False, False)
# ----- lamp, knobs, a switch, on small raised seats
on = lambda x, z: next(np.array([x, y, z]) for y in np.arange(-10, 0, .02) if hull(np.float32([[x, y, z]]))[0] < 0)


def facing(p):
    g = np.array([hull(np.float32([p + e]))[0] - hull(np.float32([p - e]))[0] for e in np.eye(3) * .3])
    return g / np.linalg.norm(g)


for x, z, what in ((4.6, 9.0, 'lamp'), (3.0, 5.6, 'knob'), (1.9, 2.6, 'jack'), (4.6, 3.2, 'switch')):
    p = on(x, z)
    n = facing(p)
    with At(p - n * .12, upon(n)):
        if what == 'lamp':
            lathe([(1.35, 0), (1.35, .4), (1.2, .58), (.95, .62), (.92, .45)], 'rim', 20, 32, False, False)
            lathe([(.93, .45), (.90, .8), (.7, 1.12), (.38, 1.30), (.01, 1.36)], 'lamp_orange', 16, 60, False, False)
        elif what == 'knob':
            lathe([(1.45, 0), (1.45, .25), (1.3, .35)], 'tin', 22, 32, False, True)
            lathe([(1.12, .3), (1.12, .55), (.98, .68), (.94, 1.5), (.82, 1.66), (.01, 1.68)], 'bakelite', 20, 32, False, False)
            for k in range(12):
                q = k * np.pi / 6
                block((.95 * math.cos(q), .95 * math.sin(q), 1.08), (.10, .10, .38), 'bakelite', .05, 0, turned(z=math.degrees(q)))
            block((0, .5, 1.70), (.07, .35, .03), 'ivory', .02, 0)
        elif what == 'jack':
            lathe([(.85, 0), (.85, .35), (.7, .45)], 'tin', 6, 20, False, True)
            lathe([(.52, .4), (.52, .8), (.44, .88), (.28, .88), (.26, .4)], 'brass', 14, 35, False, False)
        else:
            lathe([(.72, 0), (.72, .28), (.6, .36)], 'tin', 6, 20, False, True)
            tube([(0, 0, .3), (.12, .30, .9), (.18, .42, 1.3)], [.16, .17, .24], 'tin', 8)
# ----- the bracket and the grip
top = 12.0
slab([rounded(5.6, 4.2, .8, 3, (3.4, .4))], top - .5, top + .25, 'bracket', .12)
for x in (1.3, 5.5):
    for y in (-1.0, 1.8):
        screw((x, y, top + .25), r=.34, high=.2)
loft([np.c_[rounded(w, d, .6, 3, (c, .4)), np.full(16, z)] for w, d, c, z in ((4.2, 3.0, 3.6, top + .2), (3.4, 2.7, 3.7, top + 1.2), (3.2, 2.7, 3.7, top + 2.2), (3.6, 3.1, 3.5, top + 3.0), (3.7, 3.2, 3.4, top + 4.4), (3.2, 2.7, 3.4, top + 4.8))], 'bracket', False, True, 32)
a, b = np.array([4.2, .4, top + 3.6]), np.array([-9.2, .4, top + 5.6])
way = (b - a) / np.linalg.norm(b - a)
with At(a, upon(way)):
    long = np.linalg.norm(b - a)
    lathe([(1.0, -1.6), (1.15, -1.5), (1.15, 1.9), (1.35, 2.0), (1.35, 2.4), (1.1, 2.5)], 'tin', 18, 32, True, False)
    prof = [(1.18, 2.4)]
    for k in range(9):
        z = 2.6 + k * (long - 3.6) / 9
        s = (long - 3.6) / 9
        prof += [(1.30, z), (1.48, z + s * .2), (1.48, z + s * .72), (1.30, z + s * .92)]
    prof += [(1.52, long - .9), (1.60, long - .6), (1.55, long - .1), (1.2, long + .25), (.5, long + .38), (.01, long + .4)]
    lathe(prof, 'grip', 18, 40, False, False)
with At((4.5, .4, top + 4.7), turned(y=6)):                                   # the stub of the aerial
    lathe([(.75, 0), (.75, .4), (.42, .55), (.42, 1.1), (.22, 1.25), (.20, 2.6), (.44, 2.75), (.52, 3.05), (.40, 3.35), (.01, 3.45)], 'tin', 12, 40, False, False)
# ----- feet and the strap with its rings
for x, y in ((-5.6, -2.3), (-5.6, 2.3), (3.6, -2.5), (3.6, 2.5)):
    with At((x, y, 0)):
        lathe([(.8, 0), (.95, .15), (.9, 1.3), (1.05, 1.5), (1.0, 2.4)], 'rubber', 14, 40, True, False)
for c, u in (((-11.6, .2, 7.0), (0, 1, 0)), ((5.2, 6.4, 7.2), (1, 0, 0))):
    c, u = np.array(c), np.array(u, float)
    q = np.linspace(0, 2 * np.pi, 13)[:-1]
    tube([c + u * 1.1 * math.cos(t) + np.array([0, 0, 1.]) * .9 * math.sin(t) for t in q], .17, 'tin', 6, True)
    block(c * (.95, .93, 1) + (.35 if u[1] else 0, 0, .1), (.35, .55, .5) if u[1] else (.55, .35, .5), 'tin', .1, 1)
line = curve([(-11.7, .2, 6.5), (-13.2, .5, 5.2), (-13.4, 1.6, 2.2), (-12.2, 3.6, .30), (-9.2, 6.6, .22), (-4.2, 9.0, .22), (1.8, 9.8, .24), (5.6, 9.2, .8), (5.9, 7.9, 3.6), (5.3, 6.6, 6.5)], .7)
ups = np.array([(-1, 0, .3), (-1, .1, .1), (-1, .2, .3), (-.5, .2, 1), (0, 0, 1), (0, 0, 1), (0, 0, 1), (.3, .4, 1), (0, 1, .2), (0, 1, .3)], float)
t, s = np.linspace(0, 1, len(ups)), np.linspace(0, 1, len(line))
strap(line, 1.7, .22, 'strap', np.stack([np.interp(s, t, ups[:, k]) for k in range(3)], 1))

dial_label = Label(os.path.join(WORK, 'geiger_dial.npy'))


def dial(d):
    x, y = d.q[:, 0] / 4.62, d.q[:, 1] / 3.42
    r = np.hypot(x, y)
    d.c[:] = rgb('e2b84e') * (1.12 - .45 * r[:, None] ** 2) + rgb('304018') * .18
    d.lay(rgb('b9c25a'), ramp(d.fuzz(2.5, 201, 3), -.2, .9) * .4)
    m = dial_label.at(d.q[:, 0] / 9.0 + .5, d.q[:, 1] / 6.5 + .5)
    red = (d.q[:, 0] > 2.05) * ramp(m, .2, .8)
    d.lay(rgb('241a10'), m * .92)
    d.lay(rgb('8d2414'), red * .8)
    d.lay(rgb('7a4a18'), ramp(d.fuzz(1.6, 203, 4) + r * .5, .85, 1.4) * .6)
    d.r[:] = .55


def mesh(d):
    metal(rgb('3a3b40'), .5, .5, 205, .8)(d)
    x, y = d.q[:, 0], d.q[:, 1]
    s = .42
    i = np.round(y / (s * .866))
    u = x / s - .5 * (i % 2)
    e = np.hypot((u - np.round(u)) * s, y - i * s * .866)
    hole = ramp(e, .15, .10) * (np.hypot(x, y) < 4.3) * (np.hypot(x, y) > .85)
    d.lay(rgb('060607'), hole, .95, 0)
    d.h -= hole * .05


STUFF = dict(RADIO, case=painted(rgb('7b7a70'), rgb('a5a19b'), seed=211, chips=.55, gloss=.36, grime=.8), blue=painted(rgb('2f3f63'), rgb('a5a19b'), seed=213, chips=.60, gloss=.36),
             bezel=metal(rgb('8d877a'), .34, .7, 215, .8), rim=painted(rgb('26272c'), rgb('96938c'), seed=217, chips=.58), mesh=mesh, dial=dial, red=plastic(rgb('9c2015'), .4, 219, .2),
             bracket=metal(rgb('8f7c76'), .48, .8, 221, .8, 1.35, .005), grip=rubber(rgb('1d1c1d'), 223), strap=leather(rgb('4a2d1a'), 225, .7, .12, .004))
finish('geiger_counter', STUFF, 1024, sight=(5., .7, .3))
V = (900, 720)
photograph('geiger_counter', {'a': ((-26, -46, 30), (-1, 0, 8), 32, V), 'b': ((24, -34, 20), (1, 0, 8), 36, V), 'c': ((20, 40, 28), (-1, 1, 8), 34, V), 'n': ((-18, -26, 16), (-2, -3, 7), 40, V)})
