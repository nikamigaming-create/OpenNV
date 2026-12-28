"""The small cinema of the second opening.

    bash run.sh film_cinema.py [final] [renders [views]]

The origin lies on the floor under the middle of the screen, which looks along -Y (+Z in the game); the hall runs from
there toward the viewer, its floor rising gently from the fourth metre on.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from room_pictures import *                                                   # noqa: E402,F403
from furniture import *                                                       # noqa: E402,F403

TITLE = 'film_cinema'
bpy.ops.wm.read_factory_settings(use_empty=True)
LARGE[0] = 2.2
R = dice(77)
SIDE, REAR, TOP, FRONT = 4.6, -13.8, 5.3, -1.05                               # side walls, back wall, ceiling, wall round the stage
STAGE = .80
LENS = (0., -11.62, 2.16)
PILLARS = (-2.55, -5.35, -8.15, -10.95)
WINDOW = (-4.62, -3.28, 2.15, 3.62)                                            # y0, y1, z0, z1 in the right wall


def floor_z(y):
    return .075 * np.maximum(0, -np.asarray(y, float) - 3.4)


# ---------------------------------------------------------------------------------------------------------------------
# Pictures.
# ---------------------------------------------------------------------------------------------------------------------

def fan_print(x, y, size):
    """Our own fan pattern: how far a place lies from the ribs of rows of opened fans."""
    j = np.floor(y / (size * .5))
    out = np.full(x.shape, 9.)
    for k in (0, -1, -2):                                                     # the fan in front hides those behind it
        row = j + k
        cx = (np.round(x / size - (row % 2) * .5) + (row % 2) * .5) * size
        dx, dy = x - cx, y - row * size * .5
        r = np.hypot(dx, dy)
        inside = (r < size * .5) & (dy >= 0) & (out > 8)
        a = np.arctan2(dy, dx)
        ribs = np.abs(((a / math.pi * 9) % 1) - .5) * r * math.pi / 9
        rim = np.minimum(np.abs(r - size * .485), np.abs(r - size * .20))
        d = np.minimum(np.where(r > size * .20, r * math.pi / 18 - ribs, 9), rim)
        out = np.where(inside, d, out)
    return out


def aged(colour, x, y, w, h, seed, top=1., foot=1.):
    """Years of smoke, damp from above, hands and brooms from below."""
    c = colour * (.86 + .24 * cloud(x, y, 1.3, 5, seed))[..., None]
    c *= (.93 + .13 * cloud(x, y, .02, 3, seed + 1))[..., None]
    c = over(c, rgb('5a4630'), .40 * np.clip((y - h + 1.4) / 1.4, 0, 1) * (.5 + .8 * cloud(x, y, .8, 4, seed + 2)) * top)
    runs_ = cloud(x, y * .05, .06, 4, seed + 3)
    reach = cloud(x, x * 0, .9, 3, seed + 4)
    leak = np.clip((runs_ - .52) * 5, 0, 1) * np.clip((y - h * (1.02 - .62 * np.clip((reach - .42) * 4, 0, 1))) / (h * .35), 0, 1)
    c = over(c, rgb('4c3a26'), .55 * leak * top)
    tide = np.exp(-(((cloud(x, y, .7, 5, seed + 5) - .60) / .012) ** 2)) + .35 * (cloud(x, y, .7, 5, seed + 5) > .60)
    c = over(c, rgb('6b5335'), .34 * np.clip(tide, 0, 1) * np.clip(y / h * 1.6 - .5, 0, 1) * top)
    c = over(c, rgb('2c2219'), .34 * np.clip(1 - y / .6, 0, 1) * (.5 + cloud(x, y, .3, 4, seed + 6)) * foot)
    crack = np.abs(cloud(x, y, .9, 6, seed + 7, .62) - .5) / .5
    return over(c, rgb('2c2219'), .5 * np.clip(1 - crack / .006, 0, 1) * (cloud(x, y, 1.6, 2, seed + 8) > .56))


def painted(name, w, h, dots, paint, quality=86, rough_=.93):
    old = remembered(name)
    if not old:
        old = [picture(name, np.ones((8, 8, 3)) * rgb('8d7f63') if 'plain' in ARGUMENTS else paint(*field(w, h, dots)), quality=quality)]
    PAINTED[name] = dict(colour=old[0], rough=rough_)


def wall_paint(seed, w, h):
    def paint(x, y):
        c = np.ones((*x.shape, 3)) * rgb('8c4a3a')
        d = fan_print(x, y + .1, .62)
        c = over(c, rgb('c39a56'), .72 * fill(d - .0045, 1 / 170))
        c = over(c, rgb('6f3428'), .5 * np.clip((cloud(x, y, .10, 3, seed + 20) - .5) * 3, 0, 1))
        frieze = y - (h - .62)
        c = over(c, rgb('d9c69a'), fill(-frieze, 1 / 170))
        for a in (.03, .07, .50, .54):
            c = over(c, rgb('b98a3c'), fill(np.abs(frieze - a) - .010, 1 / 170))
        k = (x % .48) - .24                                                   # a row of rising suns in the frieze
        r = np.hypot(k, frieze - .13)
        c = over(c, rgb('8c4a3a'), fill(np.maximum(r - .20, .13 - frieze), 1 / 170))
        ray = np.abs(((np.arctan2(frieze - .13, k) / math.pi * 7) % 1) - .5) < .27
        c = over(c, rgb('b98a3c'), fill(np.maximum(r - .28, np.maximum(.225 - r, .13 - frieze)), 1 / 170) * ray)
        c = aged(c, x, y, w, h, seed)
        worn = np.clip((cloud(x, y, .35, 5, seed + 9, .62) - .66) * 14, 0, 1)
        c = over(c, rgb('b7a98a'), .8 * worn)
        near = np.min([np.abs(x + REAR - p) for p in PILLARS] if seed < 50 else [np.full(x.shape, 9.)], axis=0)
        c *= (1 - .42 * np.exp(-np.maximum(near - .20, 0) / .10))[..., None]
        return c * (1 - .45 * np.exp(-np.maximum(h - y, 0) / .16) - .40 * np.exp(-np.maximum(y, 0) / .10))[..., None]
    return paint


def ceiling_paint(x, y):
    w, h = 2 * SIDE, 13.
    c = np.ones((*x.shape, 3)) * rgb('b9aa85')
    c = aged(c, x, y, w, h, 61, 0., 0.)
    for cx, cy, r in ((1.2, 3.1, .9), (7.4, 6.0, 1.15), (3.0, 10.6, .7), (8.3, 11.5, .8), (.6, 7.7, .7)):
        q = np.hypot(x - cx, y - cy) / r + (cloud(x, y, .6, 5, cx) - .5) * 1.1
        c = over(c, rgb('7d613a'), .42 * np.clip(1 - q, 0, 1) ** .5)
        c = over(c, rgb('4f3a22'), .75 * np.exp(-((q - .97) / .035) ** 2) + .4 * np.exp(-((q - .74) / .03) ** 2))
    c = over(c, rgb('6b5a40'), .5 * np.exp(-(np.hypot(x - SIDE, y - (13. - 5.6)) / .8) ** 2))
    return c * (1 - .45 * np.exp(-np.minimum(x, w - x) / .22))[..., None]


def carpet_paint(x, y):
    c = np.ones((*x.shape, 3)) * rgb('5f1f1c')
    X, Y = (x % .5) - .25, ((y + np.floor(x / .5) % 2 * .25) % .5) - .25
    c = over(c, rgb('b98a3c'), fill(np.abs(np.abs(X) * 1.1 + np.abs(Y) - .20) - .010, .006))
    c = over(c, rgb('2f5350'), fill(np.abs(X) + np.abs(Y) - .11, .006))
    c = over(c, rgb('d6c391'), fill(np.minimum(np.maximum(np.abs(X) - .006, np.abs(Y) - .07), np.maximum(np.abs(Y) - .006, np.abs(X) - .07)), .006))
    rim = np.minimum(x, 1.24 - x)
    c = over(c, rgb('2a1512'), fill(rim - .10, .006))
    c = over(c, rgb('b98a3c'), fill(np.abs(rim - .075) - .008, .006))
    pile = cloud(x, y, .006, 2, 41)
    c *= (.72 + .5 * pile)[..., None]
    worn = np.exp(-((x - .62) / .27) ** 2) * np.clip(.35 + 1.1 * (cloud(x, y, .5, 4, 42) - .3), 0, 1)
    c = over(c, rgb('7d6a52') * (.7 + .5 * pile[..., None]), .62 * worn)
    spot = np.clip((cloud(x, y, .22, 4, 43) - .68) * 14, 0, 1)
    c = over(c, rgb('20120e'), .6 * spot)
    crumbs = np.clip((cloud(x, y, .012, 2, 44) - .80) * 14, 0, 1)
    return over(c, rgb('c0b08e'), .7 * crumbs)


def pictures():
    painted('wall_left', -REAR + FRONT, 4.25, 170, wall_paint(11, -REAR + FRONT, 4.25))
    painted('wall_right', -REAR + FRONT, 4.25, 170, wall_paint(31, -REAR + FRONT, 4.25))
    painted('wall_back', 2 * SIDE, 4.25, 120, wall_paint(71, 2 * SIDE, 4.25))
    painted('ceiling', 2 * SIDE, 13., 130, ceiling_paint, 84)
    painted('carpet', 1.24, 12.8, 230, carpet_paint, 84, .98)
    for n in ('rocket', 'ants', 'boat', 'mountain'):
        image = bpy.data.images.load(os.path.join(WORK, f'poster_{n}.jpg'))
        image.name = f'poster_{n}'
        image.pack()
        PAINTED[f'poster_{n}'] = dict(colour=image, rough=.42, spec=.5)


# ---------------------------------------------------------------------------------------------------------------------
# The hall.
# ---------------------------------------------------------------------------------------------------------------------

def flat(points, material, uv=None):
    """One four-cornered face, counter-clockwise from where it is seen."""
    put_uv(np.array(points, float), [(0, 1, 2, 3)], material, uv, 20)


def shell():
    n = 40
    ys = np.r_[0, np.linspace(-3.4, REAR, n)]
    for a, b, m in ((-SIDE, -.62, 'stone_dark'), (.62, SIDE, 'stone_dark'), (-.62, .62, 'carpet')):
        p = np.array([(x, y, floor_z(y) + (.007 if m == 'carpet' else 0)) for y in ys for x in np.linspace(a, b, 6)])
        f = [((i + 1) * 6 + k, (i + 1) * 6 + k + 1, i * 6 + k + 1, i * 6 + k) for i in range(len(ys) - 1) for k in range(5)]
        put_uv(p, f, m, np.stack([(p[:, 0] + .62) / 1.24, (-p[:, 1] - 1.) / 12.8], -1) if m == 'carpet' else None, 30)
    for s in (-1, 1):                                                         # brass strips that hold the carpet
        tube([(s * .625, y, floor_z(y) + .004) for y in (-1.3, -3.4, REAR + .02)], .010, 'brass', 6)
    # side walls: painted plaster over a panelled dado
    for s, name in ((-1, 'wall_left'), (1, 'wall_right')):
        frame = On((s * SIDE, REAR if s > 0 else FRONT, 0), (0, s, 0), (0, 0, 1))
        frame = On((-SIDE, REAR, 0), (0, 1, 0), (0, 0, 1)) if s < 0 else On((SIDE, FRONT, 0), (0, -1, 0), (0, 0, 1))
        long = -REAR + FRONT
        with frame:
            loops = [np.array([(0, 1.0), (long, 1.0), (long, TOP - .05), (0, TOP - .05)], float)]
            if s > 0:
                a, b = FRONT - WINDOW[1], FRONT - WINDOW[0]
                loops.append(np.array([(a, WINDOW[2]), (a, WINDOW[3]), (b, WINDOW[3]), (b, WINDOW[2])], float))
            cutout(loops, -.02, 0, name, .5, 'ad_cream', lambda q: np.stack([(q[:, 0] if s < 0 else long - q[:, 0]) / long, (q[:, 1] - 1.05) / 4.25], -1), back=False)
            if s > 0:                                                         # so thick that no light creeps in round it
                cutout([np.array([(-1.9, -.3), (long + .4, -.3), (long + .4, TOP + .4), (-1.9, TOP + .4)], float), loops[1] + ((-.02, -.02), (-.02, .02), (.02, .02), (.02, -.02))], -.32, -.021, 'stone_dark', 2.)
            dado(long, s)
            box((long / 2, .06, .018), (long / 2, .10, .018), 'wood_dark', chamfer=.008)
    with On((SIDE, REAR, 0), (-1, 0, 0), (0, 0, 1)):                            # the back wall with its two ports
        w = 2 * SIDE
        port = [np.array([(w / 2 + x - .17, 3.35), (w / 2 + x - .17, 3.65), (w / 2 + x + .17, 3.65), (w / 2 + x + .17, 3.35)], float) for x in (-.55, .55)]
        cutout([np.array([(0, .7), (w, .7), (w, TOP), (0, TOP)], float)] + port, -.02, 0, 'wall_back', .5, 'ad_cream', lambda q: np.stack([q[:, 0] / w, (q[:, 1] - 1.05) / 4.25], -1), back=False)
        for x in (-.55, .55):
            with Moved((w / 2 + x, 3.5, 0)):
                pressed((0, 0), .46, .42, ((0, -.01), (0, .022), (.008, .030), (.052, .030), (.058, .018), (.060, -.10)), 'steel_dark', .02)
                flat([(-.2, -.18, -.09), (.2, -.18, -.09), (.2, .18, -.09), (-.2, .18, -.09)], 'ad_black')
        dado(w, 0)
    # wall round the stage
    with On((-SIDE, FRONT, 0), (1, 0, 0), (0, 0, 1)):
        c = SIDE
        sheet([np.array([(0, 0), (2 * SIDE, 0), (2 * SIDE, TOP), (0, TOP)], float), np.array([(c - 2.95, STAGE - .05), (c - 2.95, 4.62), (c + 2.95, 4.62), (c + 2.95, STAGE - .05)], float)], -.12, 0, 'ad_cream', 20)
        for s in (-1, 1):                                                     # upright flutes beside the opening
            for i in range(5):
                x = c + s * (3.42 + i * .20)
                tube([(x, .95, .0), (x, 4.45 - i * .16, .0)], [.072, .072], 'ad_cream', 14)
                turned_ball_((x, 4.45 - i * .16, 0), .078, 'brass')
            box((c + s * 3.86, .47, .03), (.70, .47, .03), 'wood_dark', chamfer=.012)
            box((c + s * 3.86, .945, .045), (.72, .02, .05), 'brass', chamfer=.008)
    arch()
    # ceiling, its beams and coves
    p = np.array([(x, y, TOP) for y in np.linspace(FRONT, REAR, 14) for x in np.linspace(-SIDE, SIDE, 8)])
    put_uv(p, [(i * 8 + k, i * 8 + k + 1, (i + 1) * 8 + k + 1, (i + 1) * 8 + k) for i in range(13) for k in range(7)], 'ceiling', np.stack([(p[:, 0] + SIDE) / (2 * SIDE), (p[:, 1] - REAR) / 13.], -1), 20)
    cove = ((0, -.30), (.02, -.30), (.02, -.27), (.05, -.25), (.10, -.20), (.15, -.12), (.17, -.05), (.20, -.04), (.20, 0), (0, 0))
    for s in (-1, 1):
        loft([[(s * (SIDE - a), y, TOP + b) for a, b in cove] for y in (FRONT, REAR)], 'ad_cream', crease=30)
    loft([[(x, REAR + a, TOP + b) for a, b in cove] for x in (-SIDE, SIDE)], 'ad_cream', crease=30)
    for y in PILLARS:
        beam = ((-.20, 0), (-.20, -.10), (-.15, -.13), (-.15, -.20), (-.10, -.24), (.10, -.24), (.15, -.20), (.15, -.13), (.20, -.10), (.20, 0))
        loft([[(x, y + a, TOP + b) for a, b in beam] for x in np.linspace(-SIDE, SIDE, 7)], 'ad_cream', crease=20)
        for s in (-1, 1):
            pillar(s, y)
    # a rod and a rose for the fan
    with Moved((0, -6.75, TOP), turned(x=180)):
        turned_shaft((0, 0), [(.15, 0), (.15, .012), (.12, .030), (.06, .050), (.028, .06), (.017, .07), (.017, .92)], 32, 'brass', crease=40)


def turned_ball_(at, r, material='brass'):
    with Moved(at):
        a = np.radians(np.linspace(-88, 88, 9))
        turned_shaft((0, 0), [(r * math.cos(t), r * math.sin(t)) for t in a], 16, material, crease=80, start=True)


def dado(long, s):
    n = int(long / .62)
    with Moved((0, 0, 0)):
        box((long / 2, .54, .006), (long / 2, .56, .012), 'wood_dark', chamfer=.002)
        rail = ((1.02, 0), (1.02, .035), (1.035, .050), (1.065, .050), (1.075, .036), (1.10, .030), (1.11, .016), (1.11, 0))
        loft([[(x, a, b) for a, b in rail] for x in np.linspace(0, long, 12)], 'wood_red', crease=30)
        for i in range(n):
            w = long / n
            if s < 0 and -REAR + FRONT - 1.0 > 0 and .55 < (i + .5) * w < 2.35:    # the way out
                continue
            pressed(((i + .5) * w, .60), w - .10, .74, ((0, .016), (.0, .030), (.012, .034), (.030, .034), (.042, .022), (.07, .022), (.085, .032), (.09, .032)), 'wood_red', .012, 2)


def pillar(s, y):
    """A half-round fluted pilaster with a shell of light on it."""
    z0 = float(floor_z(y))
    t = np.linspace(-90, 90, 57)
    r = .175 - .012 * np.abs(np.sin(np.radians(t) * 7))
    ring = np.c_[s * (SIDE - r * np.cos(np.radians(t))), y + s * r * np.sin(np.radians(t))]
    loft([[(a, b, z) for a, b in ring] for z in (z0 + .30, 2.4, TOP - .52)], 'ad_cream', False, False, around=False, crease=22)
    for z, h, g in ((z0 + .15, .16, .03), (TOP - .47, .06, .02), (TOP - .40, .05, .045), (TOP - .30, .07, .07)):
        q = np.radians(np.linspace(-90, 90, 25))
        rr = .175 + g
        out = lambda k, zz: [(s * (SIDE - (rr - k) * math.cos(a)), y + s * (rr - k) * math.sin(a), zz) for a in q]
        loft([out(.01, z - h), out(0, z - h + .01), out(0, z + h - .01), out(.01, z + h)], 'wood_dark' if z < 2 else 'brass' if h < .055 else 'ad_cream', around=False, crease=30)


def sconces():
    for y in PILLARS:
        for s in (-1, 1):
            with On((s * (SIDE - .175), y, 3.05), (0, -s, 0), (0, 0, 1)):
                pressed((0, -.02), .16, .30, ((0, -.02), (0, .010), (.012, .018)), 'brass', .05, 5)
                for i in range(7):                                            # brass ribs of a half shell
                    a = math.radians(-66 + i * 22)
                    pts = [(math.sin(a) * .20 * k, .02 + math.cos(a) * .24 * k, .035 + .13 * k ** .8) for k in np.linspace(0, 1, 6)]
                    tube(pts, .0045, 'brass', 6)
                turned_ball_((0, .0, .045), .036)


def shades():
    """The glowing glass of the wall lamps: a part of its own, so that they can be lit or put out."""
    for y in PILLARS:
        for s in (-1, 1):
            with On((s * (SIDE - .175), y, 3.05), (0, -s, 0), (0, 0, 1)):
                us, ks = np.radians(np.linspace(-66, 66, 25)), np.linspace(.08, 1, 8)
                p = [(math.sin(a) * .20 * k, .02 + math.cos(a) * .24 * k, .028 + .13 * k ** .8 + .006 * math.cos(a * 16.4)) for k in ks for a in us]
                f = [(i * 25 + j, i * 25 + j + 1, (i + 1) * 25 + j + 1, (i + 1) * 25 + j) for i in range(7) for j in range(24)]
                put(p + [(a, b, c - .002) for a, b, c in p], [q[::-1] for q in f] + [tuple(a + 200 for a in q) for q in f], 'lamp_glow', crease=60)


def arch():
    """The stepped frame round the stage, and the stage itself."""
    w, z0, z1 = 2.95, STAGE - .02, 4.62
    section = ((0, -.14), (-.0, .02), (.03, .05), (.09, .05), (.10, .09), (.17, .10), (.18, .14), (.25, .14), (.27, .09), (.33, .07), (.36, .02), (.36, -.02))
    for a, b, m in ((0, 12, 'ad_cream'),):
        path = [((-1, 0), (-w, z0)), ((-1, 1), (-w, z1)), ((1, 1), (w, z1)), ((1, 0), (w, z0))]
        loft([[(c[0] + o[0] * d, FRONT - h, c[1] + o[1] * d) for d, h in section[a:b]] for o, c in path], m, crease=22)
    for d, h, r in ((.065, .055, .012), (.215, .145, .016)):
        tube([(-w - d, FRONT - h, z0), (-w - d, FRONT - h, z1 + d), (w + d, FRONT - h, z1 + d), (w + d, FRONT - h, z0)], r, 'brass', 8)
    with Moved((0, FRONT - .16, z1 + .30)):                                     # a sun over the middle
        with On((0, 0, 0), (1, 0, 0), (0, 0, 1)):
            for i in range(9):
                a = math.radians(-72 + i * 18)
                q = np.array([(math.sin(a - .10) * .13, math.cos(a - .10) * .13), (math.sin(a + .10) * .13, math.cos(a + .10) * .13), (math.sin(a + .06) * (.33 if i % 2 else .40), math.cos(a + .06) * (.33 if i % 2 else .40)), (math.sin(a - .06) * (.33 if i % 2 else .40), math.cos(a - .06) * (.33 if i % 2 else .40))])
                sheet([q[::-1] if np.cross(np.r_[q[1] - q[0], 0], np.r_[q[2] - q[1], 0])[2] < 0 else q], -.02, .012 + .012 * (i % 2), 'brass')
            turned_shaft((0, 0), [(.125, -.02), (.125, .03), (.10, .045), (.05, .055)], 40, 'brass')
    # the stage: boards, a bowed lip, a panelled front
    lip = lambda x: FRONT - .55 - .32 * np.sqrt(np.maximum(0, 1 - (x / 3.7) ** 2))
    xs = np.linspace(-3.65, 3.65, 45)
    rows = np.linspace(0, 1, 2)
    for i in range(44):
        x0, x1 = xs[i] + .001, xs[i + 1] - .001
        q = [(x0, lip(x0), STAGE), (x1, lip(x1), STAGE), (x1, .78, STAGE), (x0, .78, STAGE)]
        put(q + [(a, b, c - .03) for a, b, c in q], [(0, 1, 2, 3), (0, 4, 5, 1)], 'wood_dark', crease=20)
    flat([(-3.65, -1.6, STAGE - .012), (3.65, -1.6, STAGE - .012), (3.65, .78, STAGE - .012), (-3.65, .78, STAGE - .012)], 'ad_black')
    nose = ((.0, .0), (.02, .012), (.045, .012), (.06, -.01), (.06, -.05), (.045, -.07), (.0, -.075))
    loft([[(x, lip(x) - a, STAGE + b) for a, b in nose] for x in np.linspace(-3.69, 3.69, 61)], 'wood_red', crease=30)
    put([(x, lip(x), z) for z in (0, STAGE - .05) for x in np.linspace(-3.69, 3.69, 61)], [(i, i + 1, 62 + i, 61 + i) for i in range(60)], 'wood_dark', crease=40)
    for x in np.linspace(-3.4, 3.4, 26):
        with Moved((x, lip(x), 0)):
            box((0, -.012, .37), (.030, .016, .35), 'wood_red', chamfer=.006)
    for x in np.linspace(-2.6, 2.6, 9):                                         # footlights
        with Moved((x, lip(x) + .13, STAGE)):
            a = np.radians(np.linspace(0, 180, 17))
            for k in (0,):
                front = [(math.cos(t) * .085, -.055 - .0, math.sin(t) * .085) for t in a]
                back = [(math.cos(t) * .055, .045, math.sin(t) * .055) for t in a]
                put(front + back, [(i, i + 17, i + 18, i + 1) for i in range(16)] + [tuple(range(17, 34))[::-1]], 'brass', crease=50)
                put([(p[0] * 1.03, p[1], p[2] * 1.03) for p in front + back], [(i + 1, i + 18, i + 17, i) for i in range(16)] + [tuple(range(17, 34))], 'steel_dark', crease=50)
            turned_ball_((0, -.005, .04), .026, 'porcelain')
    for s in (-1, 1):                                                         # black cloth beside and behind the picture
        q = [(s * 2.955, FRONT, STAGE - .1), (s * 2.955, .70, STAGE - .1), (s * 2.955, .70, 4.7), (s * 2.955, FRONT, 4.7)]
        flat(q, 'cloth_dark')
        flat([(a - s * .004, b, c) for a, b, c in q[::-1]], 'cloth_dark')
    flat([(-2.95, .32, STAGE), (2.95, .32, STAGE), (2.95, .32, 4.7), (-2.95, .32, 4.7)], 'cloth_dark')
    flat([(-2.95, FRONT, 4.66), (2.95, FRONT, 4.66), (2.95, .7, 4.66), (-2.95, .7, 4.66)][::-1], 'cloth_dark')


SCREEN = (2.08, 1.56, 2.72)                                                    # half width, half height, the height of its middle


def picture_screen():
    hw, hh, zc = SCREEN
    nx, ny = 33, 25
    bow = lambda x: -(x * x) / 34.
    p, uv = [], []
    for j in range(ny):
        for i in range(nx):
            u, v = i / (nx - 1), j / (ny - 1)
            x = (u * 2 - 1) * hw
            p.append((x, bow(x), zc + (v * 2 - 1) * hh))
            uv.append((u, v))
    put_uv(np.array(p), [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)], 'screen', np.array(uv), 80)
    keep('screen', (0, 0, zc), reach=.5)
    section = ((-.02, .004), (-.012, .03), (.12, .04), (.14, .02), (.14, -.05), (-.02, -.05))   # its black border
    for a, b, f in (((-1, -1), (1, -1), 0), ((1, -1), (1, 1), 1), ((1, 1), (-1, 1), 0), ((-1, 1), (-1, -1), 1)):
        rings = []
        for t in np.linspace(0, 1, 13):
            c = np.array(a) * (1 - t) + np.array(b) * t
            x, z = c[0] * hw, zc + c[1] * hh
            mitre = np.array([c[0] if f or t in (0, 1) else c[0], c[1]])
            rings.append([(x + (mitre[0] * d if (f or t in (0., 1.)) else 0), bow(x) - h, z + (mitre[1] * d if (not f or t in (0., 1.)) else 0)) for d, h in section])
        loft(rings, 'cloth_dark', crease=30)


# ---------------------------------------------------------------------------------------------------------------------
# Cloth.
# ---------------------------------------------------------------------------------------------------------------------

def drape(wide, z0, z1, folds, deep, seed, nx=110, ny=26, material='cloth_red', lean=0.):
    """Heavy velvet on rings: from x = 0 to wide, hanging before y = 0."""
    t, s = np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 1, ny), indexing='ij')
    q = np.stack([t * wide / .8, s * 1.2, t * 0 + seed], -1)
    wander = ruinkit.noise3(q, .7)
    phase = 2 * np.pi * (folds * t + .22 * wander * (.3 + s))
    wave = np.sin(phase) + .28 * np.sin(2 * phase + 1.)
    pinch = .45 + .55 * ease(0, .12, s)
    y = -deep * (.6 + wave * pinch * (1 + .35 * ruinkit.noise3(q * (1, .3, 1) + 9, .5))) - .05 * s ** 6
    x = wide * t + deep * .35 * np.cos(phase) * pinch + lean * s ** 2
    z = z1 + (z0 - z1) * s + .012 * np.sin(phase) * (s > .98)
    p = np.stack([x, y, z], -1).reshape(-1, 3)
    f = [(i * ny + j, i * ny + j + 1, (i + 1) * ny + j + 1, (i + 1) * ny + j) for i in range(nx - 1) for j in range(ny - 1)]
    put_uv(p, f, material, None, 80)
    put_uv(p + (0, .004, 0), [a[::-1] for a in f], material, None, 80)
    k = [i * ny + ny - 1 for i in range(nx)]                                   # a hem of gold cord
    tube(p[k] - (0, .003, -.10), .007, 'brass', 5)


def swags():
    """The pelmet: a row of scallops with a fringe."""
    n, wide = 5, 5.94
    for k in range(n):
        x0, w = -wide / 2 + wide * k / n, wide / n
        nx, ny = 27, 30
        u, v = np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 1, ny), indexing='ij')
        sag = (1 - (2 * u - 1) ** 2)
        drop = v * (.20 + .50 * sag) + .02 * ruinkit.noise3(np.stack([u * 3, v * 4, u * 0 + k], -1), .6)
        z = 4.70 - drop
        y = FRONT + .02 - .10 * v ** .5 * (.35 + sag) - .026 * np.sin(v * 2 * np.pi * 5.5 + .5) * (.25 + sag) * np.clip(v * 6, 0, 1)
        x = x0 + w * u + .03 * np.sin(v * 12 + k) * sag * (u - .5)
        p = np.stack([x, y, z], -1).reshape(-1, 3)
        put_uv(p, [(i * ny + j, i * ny + j + 1, (i + 1) * ny + j + 1, (i + 1) * ny + j) for i in range(nx - 1) for j in range(ny - 1)], 'cloth_red', None, 80)
        rim = p.reshape(nx, ny, 3)[:, -1]
        tube(rim, .010, 'brass', 6)
        for a in np.linspace(0, nx - 1.01, 44):
            q = rim[int(a)] * (1 - a % 1) + rim[int(a) + 1] * (a % 1)
            tube([q, q - (R.normal(0, .004), R.normal(0, .004), .075)], [.0065, .004], 'cloth_yellow', 4)
    for k in range(n + 1):                                                    # tails between them
        x = -wide / 2 + wide * k / n
        for i in range(3):
            s = np.linspace(0, 1, 8)
            pts = np.c_[x + (i - 1) * .035 * (1 + s), np.full(8, FRONT - .10 - .02 * (i == 1)), 4.70 - s * (.62 - .10 * abs(i - 1))]
            tube(pts, .010 + .022 * s ** .7, 'cloth_red', 9)
        turned_ball_((x, FRONT - .13, 4.66), .03)


# ---------------------------------------------------------------------------------------------------------------------
# Seats.
# ---------------------------------------------------------------------------------------------------------------------

def seats():
    """Tip-up seats, eight rows of ten: some stay down, some are torn."""
    def back_(p):
        u, v = p[:, 0] / .235, p[:, 2] / .27
        plan_ = np.hypot(np.maximum(np.abs(p[:, 0]) - .235 + .09, 0), np.maximum(np.abs(p[:, 2]) - .27 + .09, 0)) - .09
        t = .032 * (1 + .55 * np.clip(1 - u * u, 0, 1) * np.clip(1 - v * v, 0, 1)) + .0035 * np.cos(p[:, 0] * 2 * np.pi / .094) * np.clip(1 - v ** 4, 0, 1) + cloud3(p, .11, 3) * .004
        t = np.where(p[:, 1] > .4 * p[:, 0] ** 2, t, .032)
        a, b = plan_ + .02, np.abs(p[:, 1] - .10 * p[:, 0] ** 2 * 4) - t + .02
        return (np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - .02).astype(np.float32)

    def base_(p):
        u, v = p[:, 0] / .225, p[:, 1] / .205
        plan_ = np.hypot(np.maximum(np.abs(p[:, 0]) - .225 + .07, 0), np.maximum(np.abs(p[:, 1]) - .205 + .07, 0)) - .07
        t = .040 * (1 + .45 * np.clip(1 - u * u, 0, 1) * np.clip(1 - v * v, 0, 1) - .25 * np.exp(-(u * u + v * v) / .3) * (p[:, 2] > 0)) * 1. + cloud3(p, .09, 5) * .005
        t = np.where(p[:, 2] > 0, t, .040)
        a, b = plan_ + .022, np.abs(p[:, 2]) - t + .022
        return (np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - .022).astype(np.float32)

    def torn_(p):
        return np.maximum(base_(p), np.minimum(.055 + cloud3(p, .04, 8) * .03 - np.hypot(p[:, 0] - .05, (p[:, 1] - .02) * 1.8), p[:, 2] - .012)).astype(np.float32)
    back_piece = solid(back_, (-.26, -.09, -.30), (.26, .11, .30), .0085, 620, 'cloth_red')
    base_piece = solid(base_, (-.25, -.23, -.08), (.25, .23, .08), .0085, 460, 'cloth_red')
    hurt_piece = solid(torn_, (-.25, -.23, -.08), (.25, .23, .08), .0070, 900, 'cloth_red')
    stuffing = solid(lambda p: (slab_((.17, .15, .022), .015, 2)(p) + cloud3(p, .025, 4) * .010).astype(np.float32), (-.2, -.18, -.04), (.2, .18, .04), .007, 260, 'cloth_white')
    out = []

    def place(piece, at, m, material=None):
        v, f, n, o, was = piece
        out.append((v @ m.T + at, f, n @ m.T, o, material or was))
    lean = turned(x=14)
    for row in range(8):
        y = -3.75 - row * .92
        z = float(floor_z(y))
        for s in (-1, 1):
            for k in range(6):                                                # standards of cast iron
                x = s * (.70 + k * .56)
                with Moved((x, y, z)):
                    with On((0, 0, 0), (0, 1, 0), (0, 0, 1)):
                        profile = spline_([(-.22, .0), (-.10, .035), (-.06, .16), (-.13, .36), (-.17, .60), (-.10, .64), (.0, .56), (.22, .57), (.26, .60), (.27, .545), (.12, .45), (.05, .30), (.05, .12), (.16, .035), (.22, .0)], 3)
                        sheet([profile], -.012, .012, 'iron', 35)
                    box((0, .035, .615), (.027, .19, .012), 'wood_dark', chamfer=.008)
                if row < 1 or k in (0, 5):
                    with On((x + (-s if k == 0 else s) * .013, y, z), (0, s if k == 0 else -s, 0), (0, 0, 1)):
                        pressed((.02 * (s if k == 0 else -s), .40), .10, .22, ((0, 0), (0, .004), (.006, .008), (.016, .008), (.02, .004)), 'brass', .02, 3)
            for k in range(5):
                x = s * (.98 + k * .56)
                a = turned(x=14 + R.normal(0, .8), z=R.normal(0, .7))
                c = np.array([x, y - .185, z + .73])
                place(back_piece, c, a)
                with Moved(c, a):                                             # a bent wooden shell behind
                    q = rounded(.50, .575, .10, 5)
                    shell_ = lambda d, i: [(u * i, -d + .4 * u * u * .9 - .0, v * i) for u, v in q]
                    loft([shell_(.034, 1.), shell_(.056, 1.), shell_(.062, .97)][::1], 'wood_red', crease=40)
                down = R.random() < .20 or (row, s, k) in ((2, 1, 0), (4, -1, 1))
                tip = 3 if down else 74 + R.normal(0, 3)
                m = turned(x=tip)
                hinge = np.array([x, y - .10, z + .43])
                c = hinge + m @ np.array([0, .205, .03])
                hurt = R.random() < .09 or (row, s, k) == (4, -1, 1)
                place(hurt_piece if hurt else base_piece, c, m)
                if hurt:
                    place(stuffing, c, m)
                with Moved(c, m):
                    with On((0, 0, -.034), (1, 0, 0), (0, -1, 0)):
                        pressed((0, 0), .43, .39, ((0, -.01), (0, .012), (.012, .020), (.05, .022)), 'steel_dark', .06, 4)
                tube([(x - .27, y - .10, z + .43), (x + .27, y - .10, z + .43)], .010, 'iron', 8)
    return out


def spline_(points, each):
    p = np.asarray(points, float)
    n = len(p)
    out = []
    for i in range(n - 1):
        a, b, c, d = p[max(i - 1, 0)], p[i], p[i + 1], p[min(i + 2, n - 1)]
        for t in np.arange(each) / each:
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out + [p[-1]])[::-1]


# ---------------------------------------------------------------------------------------------------------------------
# What hangs on the walls.
# ---------------------------------------------------------------------------------------------------------------------

def on_wall(s, y, z):
    return On((s * SIDE, y, z), (0, -s, 0), (0, 0, 1))


def poster(s, y, z, name, tilt=0.):
    with on_wall(s, y, z):
        with Moved((0, 0, .010), turned(z=tilt)):
            w, h = .42, .60
            bar = ((0, 0), (0, .022), (.012, .030), (.022, .030), (.028, .022), (.040, .018), (.046, .010), (.046, .002))
            ring = lambda d: np.array([(-w - .046 + d, -h - .046 + d), (w + .046 - d, -h - .046 + d), (w + .046 - d, h + .046 - d), (-w - .046 + d, h + .046 - d)])
            loft([np.c_[ring(d), np.full(4, b)] for d, b in bar], 'brass', False, False, crease=25)
            flat([(-w, -h, .004), (w, -h, .004), (w, h, .004), (-w, h, .004)], name, np.array([(0, 0), (1, 0), (1, 1), (0, 1)], float))
            pressed((0, h + .046 + .05), .26, .05, ((0, -.01), (0, .012), (.006, .018)), 'brass', .02, 4)


def loudspeaker(s, y, z):
    """A wooden box with a round shoulder, brass fins before brown cloth, tipped toward the seats."""
    with on_wall(s, y, z):
        with Moved((0, 0, 0)):
            box((0, .05, .05), (.10, .16, .05), 'iron', chamfer=.01)
            tube([(-.07, .12, .08), (-.07, .20, .22)], .010, 'iron', 8)
            tube([(.07, .12, .08), (.07, .20, .22)], .010, 'iron', 8)
        with Moved((0, 0, .24), turned(x=13) @ turned(y=-s * 14)):
            w, h, d = .30, .39, .13
            a = np.radians(np.linspace(0, 180, 25))
            outline = np.r_[[(-w, -h), (w, -h)], np.c_[w * np.cos(a), .12 + (h - .12) * np.sin(a)]]
            ring = lambda i, zz: np.c_[inset_(outline, i), np.full(len(outline), zz)]
            loft([ring(.012, -d), ring(0, -d + .012), ring(0, d - .018), ring(.006, d - .005), ring(.018, d), ring(.040, d), ring(.046, d - .006), ring(.048, d - .045)], 'wood_red', True, False, crease=28)
            q = ring(.046, d - .040)
            put(q, [tuple(range(len(q)))], 'cloth_brown', toward=(0, 0, 9))
            for x in np.linspace(-.21, .21, 9):
                top = .12 + (h - .12 - .05) * math.sqrt(max(0, 1 - (x / .262) ** 2))
                box((x, (top - h + .05) / 2, d - .016), (.0055, (top + h - .05) / 2, .015), 'brass', chamfer=.002)
            box((0, -.13, d - .004), (.255, .011, .010), 'brass', chamfer=.003)
            turned_shaft((0, .10), [(.085, d - .03), (.085, d + .004), (.074, d + .012), (.066, d + .006), (.064, d - .004)], 36, 'brass')
            for i in range(7):
                a_ = math.pi * 2 * i / 7
                q = np.array([(math.cos(a_ - .25) * .018, math.sin(a_ - .25) * .018), (math.cos(a_ + .25) * .018, math.sin(a_ + .25) * .018), (math.cos(a_) * .060, math.sin(a_) * .060)])
                sheet([q + (0, .10)], d - .01, d + .006, 'ad_red')
        pipe([(.0, .20, .03), (.0, .62, .03), (.0, TOP - z - .3, .03)], .012, 'iron', 10)
        for v in (.5, .95, 1.35):
            if v < TOP - z - .3:
                box((0, v, .02), (.03, .012, .018), 'iron', chamfer=.004)


def inset_(loop, d):
    """Draws an outline in by a distance."""
    p = np.asarray(loop, float)
    a, b = np.roll(p, 1, 0) - p, np.roll(p, -1, 0) - p
    a, b = a / np.linalg.norm(a, axis=1, keepdims=True), b / np.linalg.norm(b, axis=1, keepdims=True)
    n1, n2 = np.c_[a[:, 1], -a[:, 0]], np.c_[-b[:, 1], b[:, 0]]
    n = n1 + n2
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    return p + n * d / np.maximum((n * n1).sum(1), .4)[:, None]


def window():
    """The window in the right wall and its casing; the slats of its blind are a part of their own."""
    y0, y1, z0, z1 = WINDOW
    c, w, h = (y0 + y1) / 2, (y1 - y0) / 2, (z1 - z0) / 2
    with on_wall(1, c, (z0 + z1) / 2):
        for s in (-1, 1):
            box((s * (w + .004), 0, -.14), (.012, h, .15), 'ad_cream', chamfer=.003)
            box((0, s * (h + .004), -.14), (w, .012, .15), 'ad_cream', chamfer=.003)
        ring = lambda d: np.array([(-w - d, -h - d), (w + d, -h - d), (w + d, h + d), (-w - d, h + d)])
        loft([np.c_[ring(d), np.full(4, b)] for d, b in ((.11, 0), (.11, .020), (.095, .030), (.03, .034), (.012, .026), (0, .022), (0, -.02))], 'ad_cream', False, False, crease=25)
        box((0, -h - .05, .05), (w + .14, .022, .065), 'ad_cream', chamfer=.010)
        for x in (-w / 3, w / 3):
            box((x, 0, -.20), (.014, h, .014), 'iron', chamfer=.003)
        box((0, .1, -.20), (w, .014, .013), 'iron', chamfer=.003)


def blind():
    y0, y1, z0, z1 = WINDOW
    c, w, h = (y0 + y1) / 2, (y1 - y0) / 2, (z1 - z0) / 2
    with on_wall(1, c, (z0 + z1) / 2):
        box((0, h - .03, -.045), (w - .02, .024, .026), 'ad_cream', chamfer=.005)
        n = 25
        for i in range(n):
            v = h - .085 - i * (2 * h - .16) / n
            fallen = max(0, (i - 15) / 10.)
            tilt = 32 + R.normal(0, 3) + (28 if i in (6, 13) else 0)
            with Moved((R.normal(0, .002), v - .10 * fallen, -.045), turned(z=-9 * fallen + R.normal(0, .3) + (4 if i == 13 else 0)) @ turned(x=tilt)):
                t = np.linspace(-1, 1, 6)
                rows = [[(x, .0045 * (1 - a * a), a * .024) for a in t] for x in np.linspace(-w + .03, w - .03, 7)]
                q = np.array(rows).reshape(-1, 3)
                f = [(a * 6 + b, a * 6 + b + 1, (a + 1) * 6 + b + 1, (a + 1) * 6 + b) for a in range(6) for b in range(5)]
                put(np.r_[q, q - (0, .0012, 0)], [tuple(j + 42 for j in k) for k in f] + [k[::-1] for k in f], 'ad_cream', crease=50)
        for x in (-w * .6, w * .6):
            tube([(x, h - .05, -.018), (x + .003, 0, -.018), (x + .01, -h + .12, -.016)], .0022, 'cloth', 4)
        tube(curve([(w - .1, h - .05, .0), (w - .1, 0, .002), (w - .11, -h * .6, .004)], .2), .003, 'cloth', 5)


def way_out():
    """Double doors with round windows, and a lit sign over them."""
    y = REAR + 1.45
    z = float(floor_z(y)) - .02
    with on_wall(-1, y, z):
        for d, b in ((0, 0),):
            section = ((.0, .0), (.0, .05), (.02, .062), (.08, .062), (.10, .045), (.12, .0))
            path = [((-1, 0), (-.80, 0)), ((-1, 1), (-.80, 2.12)), ((1, 1), (.80, 2.12)), ((1, 0), (.80, 0))]
            loft([[(c[0] + o[0] * k, c[1] + o[1] * k, h) for k, h in section] for o, c in path], 'wood_dark', crease=25)
        for s in (-1, 1):
            c = s * .40
            a = np.linspace(0, 2 * math.pi, 40, endpoint=False)
            hole = np.c_[c + .15 * np.cos(a), 1.52 + .15 * np.sin(a)]
            sheet([np.array([(c - .397, .01), (c + .397, .01), (c + .397, 2.115), (c - .397, 2.115)]), hole], .0, .042, 'wood_red', 30)
            with Moved((c, 1.52, 0)):
                turned_shaft((0, 0), [(.185, .04), (.185, .050), (.172, .058), (.150, .058), (.146, .040), (.146, .012)], 40, 'brass', end=False)
                put(np.c_[hole - (c, 1.52), np.full(40, .012)], [tuple(range(40))], 'glass_dark', toward=(0, 0, 9))
            pressed((c, .27), .74, .44, ((0, .04), (0, .044), (.004, .046)), 'brass', .008, 2)
            pressed((c - s * .30, 1.08), .075, .34, ((0, .04), (0, .045), (.004, .047)), 'brass', .012, 3)
            for v in (.98, 1.18):
                turned_shaft((c - s * .30, v), [(.010, .045), (.010, .085)], 10, 'brass')
            tube([(c - s * .30, .94, .085), (c - s * .30, 1.22, .085)], .012, 'brass', 12)
        with Moved((0, 2.47, .07)):
            box((0, 0, 0), (.26, .105, .06), 'steel_dark', chamfer=.012)
            pressed((0, 0), .47, .17, ((0, .058), (0, .066), (.012, .066), (.014, .062)), 'steel_dark', .01, 2)


def sign_light():
    """The letters of the sign: they glow."""
    y = REAR + 1.45
    with on_wall(-1, y, float(floor_z(y)) - .02 + 2.47):
        lettering('EXIT', (0, -.045), .09, .1335, 'lamp_glow', .20, True)


# ---------------------------------------------------------------------------------------------------------------------
# The projector on its stand at the back of the aisle; it throws along +Y.
# ---------------------------------------------------------------------------------------------------------------------

REEL_1, REEL_2 = (.088, .245, .335), (.088, -.335, .215)                      # from the lens axis, where the body sits


def projector():
    x, y, z = LENS
    f = float(floor_z(y))
    with Moved((x, y, z)):
        with Moved((0, -.10, 0)):
            for s, w, y0, y1, z0, z1, m, c in ((0, .072, -.12, .13, -.165, .165, 'lorry_grey', .022), (0, .088, -.42, -.135, -.12, .12, 'lorry_grey', .03)):
                with On((s, (y0 + y1) / 2, (z0 + z1) / 2), (0, 1, 0), (0, 0, 1)):
                    pressed((0, 0), y1 - y0, z1 - z0, ((c * .5, -w), (c * .15, -w + c * .15), (0, -w + c * .5), (0, w - c * .5), (c * .15, w - c * .15), (c * .5, w)), m, c * 1.5, 7, back=True)
            for i in range(7):                                                # vents in the lamp house, its chimney
                for s in (-1, 1):
                    box((s * .089, -.375 + i * .034, .0), (.0035, .008, .075), 'gun_dark', chamfer=.002)
            for r, h0, h1 in ((.052, .115, .20), (.066, .19, .205), (.044, .205, .222), (.066, .222, .236)):
                with Moved((0, -.275, 0)):
                    turned_shaft((0, 0), [(r - .004, h0), (r, h0 + .003), (r, h1 - .003), (r - .004, h1)], 28, 'steel_dark', crease=30)
            with Moved((0, -.14, -.185)):
                pressed((0, 0), .21, .60, ((.006, -.022), (0, -.016), (0, .014), (.003, .020), (.010, .022)), 'gun_dark', .03, 6, back=True)
            for a in (-.40, .11):
                for s in (-1, 1):
                    with Moved((s * .08, a, -.235)):
                        turned_shaft((0, 0), [(.020, 0), (.022, .006), (.015, .03)], 14, 'rubber')
            # drive side: film gate, sprockets, knobs
            with On((.072, 0, 0), (0, 1, 0), (0, 0, 1)):
                pressed((.0, 0), .20, .27, ((0, -.002), (0, .006), (.006, .010)), 'steel', .02, 4)
                box((.075, .0, .018), (.016, .060, .014), 'brass', chamfer=.004)
                for a, b in ((.035, .095), (.035, -.095)):
                    turned_shaft((a, b), [(.024, .008), (.024, .012), (.019, .014), (.019, .030), (.024, .032), (.024, .036), (.010, .040)], 24, 'steel')
                for a, b in ((.082, .078), (.082, -.078), (-.045, -.045)):
                    turned_shaft((a, b), [(.011, .008), (.011, .012), (.007, .014), (.007, .030), (.011, .032), (.011, .036)], 16, 'brass')
                turned_shaft((-.055, .055), [(.026, .008), (.026, .020), (.020, .024), (.012, .030)], 9, 'ad_black')
            with On((-.072, 0, 0), (0, -1, 0), (0, 0, 1)):
                pressed((0, 0), .20, .27, ((0, -.002), (0, .006), (.010, .012)), 'lorry_grey', .03, 4)
                turned_shaft((0, .02), [(.075, .010), (.075, .034), (.066, .044), (.030, .048)], 32, 'gun_dark')
                for i in range(3):
                    turned_shaft((-.055 + i * .055, -.105), [(.012, .010), (.012, .026), (.009, .030)], 14, ('ad_red', 'ad_black', 'ad_cream')[i])
        with On((0, .03, 0), (1, 0, 0), (0, 0, 1)):                              # the lens looks along +Y
            pass
        with Moved((0, .02, 0), turned(x=-90)):
            turned_shaft((0, 0), [(.040, .0), (.040, .045), (.034, .048), (.034, .055), (.046, .058), (.046, .092), (.041, .096), (.041, .135), (.047, .139), (.047, .155), (.043, .160), (.036, .160), (.032, .142)], 40, 'brass', end=False, crease=30)
            for k in range(28):
                a = 2 * math.pi * k / 28
                box((.0465 * math.cos(a), .0465 * math.sin(a), .075), (.0018, .0018, .014), 'brass', turned(z=math.degrees(a)), .0006)
            turned_shaft((0, 0), [(.0335, .138), (.030, .144), (.020, .149), (.005, .151)], 32, 'glass_dark', crease=80)
        for (rx, ry, rz), root in ((REEL_1, (.0, -.03, .15)), (REEL_2, (.0, -.38, -.02))):   # arms
            a, b = np.array(root), np.array([.045, ry, rz])
            way = (b - a) / np.linalg.norm(b - a)
            loft([[p + (u * k, v * k * -way[2], v * k * way[1]) for u, v in ((-.011, -.019), (.011, -.019), (.011, .019), (-.011, .019))] for p, k in ((a, 1.25), (b, .85))], 'lorry_grey', crease=20)
            with On(b - (.02, 0, 0), (0, 1, 0), (0, 0, 1)):
                turned_shaft((0, 0), [(.022, 0), (.022, .028), (.012, .032), (.007, .034), (.007, .070), (.010, .072), (.010, .078), (.004, .082)], 20, 'steel')
        pipe([(-.05, -.50, -.10), (-.05, -.62, -.10), (-.04, -.66, -.5), (-.03, -.60, f - z + .012), (.4, -.75, f - z + .012), (1.4, -1.1, f - z + .02)], .006, 'rubber', 8, .1)
    # the stand
    top = z - .262
    box((x, y - .22, top + .010), (.26, .42, .014), 'wood_dark', chamfer=.006)
    for s in (-1, 1):
        for t in (-1, 1):
            a, b = np.array([s * .20, y - .22 + t * .34, top]), np.array([s * .27, y - .22 + t * .40, f])
            tube([a, b], .013, 'steel_dark', 12)
            with Moved(b):
                turned_shaft((0, 0), [(.020, 0), (.022, .004), (.022, .03), (.016, .036)], 14, 'rubber')
    box((x, y - .22, f + .32), (.235, .36, .009), 'steel_dark', chamfer=.004)
    for s in (-1, 1):
        tube([(s * .205, y - .57, top - .06), (s * .265, y + .16, f + .08)], .006, 'steel_dark', 8)
    for i, (a, b, c) in enumerate(((-.09, -.36, 12), (-.085, -.365, -8), (.10, -.10, 30))):     # tins of film on the shelf
        with Moved((a, y + b + .1, f + .329 + (.036 if i == 1 else 0)), turned(z=c)):
            turned_shaft((0, 0), [(.128, 0), (.130, .002), (.130, .022), (.133, .022), (.133, .032), (.130, .034), (.10, .034), (.095, .031)], 40, ('tin', 'steel', 'tin')[i], start=True)


def reel(full, seed):
    """A reel round the x axis: two pierced plates and the film wound between them."""
    with On((0, 0, 0), (0, 1, 0), (0, 0, 1)):
        a = np.linspace(0, 2 * math.pi, 56, endpoint=False)
        outer = np.c_[np.cos(a), np.sin(a)] * .178
        holes = []
        for k in range(5):
            c = 2 * math.pi * k / 5 + seed
            t0, t1 = c - .44, c + .44
            q = [(math.cos(t) * .150, math.sin(t) * .150) for t in np.linspace(t0, t1, 12)] + [(math.cos(t) * .066, math.sin(t) * .066) for t in np.linspace(t1 - .10, t0 + .10, 7)]
            holes.append(np.array(q)[::-1])
        for z in (-.0115, .0100):
            sheet([outer] + holes, z, z + .0015, 'steel', 25)
        tube(np.c_[outer, np.full(56, -.0108)], .0022, 'steel', 6, closed=True)
        tube(np.c_[outer, np.full(56, .0108)], .0022, 'steel', 6, closed=True)
        turned_shaft((0, 0), [(full, -.0085), (full, .0085)], 56, 'gun_dark', start=True)
        turned_shaft((0, 0), [(.024, .010), (.024, .0145), (.012, .0155)], 24, 'steel')


def strip(points, seed=0.):
    """A band of film, sixteen millimetres wide, seen from both sides."""
    p = curve(points, .012)
    n = len(p)
    q = np.r_[p - (.008, 0, 0), p + (.008, 0, 0)]
    f = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]
    put(np.r_[q, q + (0, .0004, -.0004)], [k[::-1] for k in f] + [tuple(a + 2 * n for a in k) for k in f], 'gun_dark', crease=80)


def projection():
    base = np.array(LENS)
    projector()
    keep('projector', LENS, reach=.6, narrow=.005)
    for name, at, full, seed in (('reel_1', REEL_1, .135, .2), ('reel_2', REEL_2, .100, .9)):
        with Moved(base + at):
            reel(full, seed)
        keep(name, base + at, reach=.25, narrow=.004)
    a, b = np.array(REEL_1), np.array(REEL_2)
    x = .088
    g = -.10                                                                  # the gate's place along the axis
    with Moved(base):
        strip([(x, a[1] + .02, a[2] - .134), (x, a[1] - .05, a[2] - .125), (x, .02, .150), (x, g + .055, .117), (x, g + .012, .095), (x, g + .035, .070), (x, g + .073, .055), (x, g + .088, .0), (x, g + .073, -.055), (x, g + .035, -.070), (x, g + .012, -.095), (x, g + .02, -.118), (x, g - .035, -.075), (x, g - .10, -.03), (x, b[1] + .097, b[2] - .07)])
    keep('film', LENS, reach=.25, narrow=.004)
    with Moved(base + b):
        strip([(0, .02, .099), (0, .075, .105), (0, .14, .125), (0, .20, .105), (0, .225, .05), (0, .205, .01)])
    keep('film_tail', base + b, reach=.25, narrow=.004)


def fan():
    c = (0, -6.75, TOP - .98)
    with Moved(c):
        turned_shaft((0, 0), [(.03, -.105), (.075, -.098), (.105, -.075), (.115, -.05), (.115, .03), (.100, .05), (.06, .066), (.035, .075), (.030, .10)], 40, 'brass', start=True, crease=35)
        for i in range(12):
            a = 2 * math.pi * i / 12
            box((.1155 * math.cos(a), .1155 * math.sin(a), -.01), (.003, .006, .028), 'gun_dark', turned(z=math.degrees(a)), .002)
        for k in range(4):
            m = turned(z=k * 90 + 20)
            with Moved((0, 0, 0), m):
                tube([(.10, 0, -.03), (.17, 0, -.045), (.25, 0, -.03)], [.013, .010, .009], 'brass', 10)
                with Moved((.23, 0, -.028), turned(x=13)):
                    box((.03, 0, .0), (.055, .045, .004), 'brass', chamfer=.002)
                    q = [(0, -.058), (.10, -.070), (.35, -.085), (.62, -.092), (.70, -.080), (.725, -.03), (.725, .03), (.70, .080), (.62, .092), (.35, .085), (.10, .070), (0, .058)]
                    outline = spline_(q, 3)[::-1]
                    sheet([outline if np.sum(outline[:, 0] * np.roll(outline[:, 1], -1) - np.roll(outline[:, 0], -1) * outline[:, 1]) > 0 else outline[::-1]], .004, .012, 'wood_red', 30)
                    for u, v in ((.03, -.03), (.03, .03), (.065, 0)):
                        turned_shaft((u, v), [(.006, -.006), (.006, -.003)], 8, 'steel', start=True)
    keep('fan', c, reach=.35, narrow=.008)


def litter():
    def carton(at, turn, spill=False):
        with Moved(at, turn):
            n = 4
            for k, (a, b) in enumerate((((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1)))):
                a, b = np.array(a, float), np.array(b, float)
                for i in range(6):
                    q = [np.r_[(a + (b - a) * u) * (.036 + .014 * v), v * .155 + (.006 * math.sin(math.pi * (u * 6 % 1)) if v else 0)] for u, v in ((i / 6, 0), ((i + 1) / 6, 0), ((i + 1) / 6, 1), (i / 6, 1))]
                    put(q + [p * (.97, .97, 1) for p in q], [(0, 1, 2, 3), (7, 6, 5, 4)], 'ad_red' if i % 2 else 'ad_white', crease=20)
            flat([(-.036, -.036, .001), (.036, -.036, .001), (.036, .036, .001), (-.036, .036, .001)], 'ad_white')
            if not spill:
                for _ in range(26):
                    corn(np.r_[R.uniform(-.036, .036, 2), .140 + R.uniform(0, .022)])

    def corn(at):
        v, f = shard((.008, .007, .007), int(R.integers(40)) + 900, 4, 0)
        put(v + at, f, 'cloth_white' if R.random() < .75 else 'ad_cream', crease=80)
    for x, y, s in ((-1.9, -4.55, 0), (2.4, -6.35, 1), (-.45, -8.3, 1), (3.95, -7.4, 0), (-3.9, -5.6, 1)):
        z = float(floor_z(y)) + .008
        carton((x, y, z + (.045 if s else 0)), turned(z=R.uniform(0, 360)) @ (turned(x=90) if s else np.eye(3)), bool(s))
        for _ in range(22 if s else 7):
            c = np.array([x, y]) + R.normal(0, .16, 2)
            corn(np.r_[c, floor_z(c[1]) + .013])
    for _ in range(26):                                                       # tickets, torn in half
        x, y = R.uniform(-4.2, 4.2), R.uniform(-11, -2.6)
        with Moved((x, y, floor_z(y) + .010), turned(x=-4.3, z=R.uniform(0, 360))):
            w, h = .028, .015
            flat([(-w, -h, .001), (w, -h, .0), (w * R.uniform(.7, 1.1), h, .0), (-w, h, .004)], ('ad_yellow', 'ad_red', 'card')[R.integers(3)])
    for x, y, m in ((-2.62, -6.42, 'ad_white'), (1.25, -9.7, 'ad_blue'), (4.2, -3.2, 'ad_white')):      # paper cups
        with Moved((x, y, floor_z(y) + .036), turned(z=R.uniform(0, 360)) @ turned(x=86)):
            turned_shaft((0, 0), [(.025, -.05), (.036, .05), (.038, .052), (.034, .05), (.024, -.045)], 24, m, start=True)
    y = -3.75 - 2 * .92                                                       # a hat that somebody forgot
    with Moved((.98, y + .10, float(floor_z(y)) + .505), turned(x=4, z=30)):
        turned_shaft((0, 0), [(.150, .006), (.152, .012), (.120, .012), (.094, .020), (.090, .07), (.082, .105), (.06, .112), (.02, .100)], 40, 'cloth_brown', start=True, crease=70)
        turned_shaft((0, 0), [(.0955, .019), (.0945, .044)], 40, 'cloth_dark', end=False)


def weather(corners, n, kind, shade, worn, light, node):
    mottled = ruinkit.noise3(corners + 40, .8) * .6 + ruinkit.noise3(corners + 90, .23) * .4
    shade = shade * (1 - .28 * np.clip(mottled * 1.6, 0, 1))
    velvet = (kind == 'cloth_red')[:, None] & np.isin(node, ('curtain_left', 'curtain_right', 'pelmet'))[:, None]
    shade = np.where(velvet, shade * np.clip(.62 + .5 * ruinkit.noise3(corners * (1, 1, .12) + 5, .11), .3, 1), shade)
    return shade, worn


def main():
    pictures()
    picture_screen()
    shell()
    sconces()
    window()
    way_out()
    keep('hall', reach=1.4, narrow=.02)
    shades()
    keep('lamps', reach=.3, tint=lambda p: np.ones(p.shape) * (1., .74, .42))
    sign_light()
    keep('sign', reach=.3, tint=lambda p: np.ones(p.shape) * (1., .12, .07))
    for s, name, x in ((-1, 'curtain_left', -3.02), (1, 'curtain_right', 2.10)):
        with Moved((x, -.42, 0)):
            drape(.92, STAGE + .03, 4.68, 6.5, .075, 3. if s < 0 else 8., lean=0)
        keep(name, (s * 3.02, -.42, 4.68), reach=.5, narrow=.02)
    swags()
    keep('pelmet', reach=.5, narrow=.01)
    soft = seats()
    keep('seats', sculpted=soft, reach=.6, narrow=.008)
    loudspeaker(-1, -3.95, 3.62)
    keep('loudspeaker', (-SIDE, -3.95, 3.62), reach=.4, narrow=.006)
    for s, y, z, n, t in ((-1, -3.42, 2.12, 'rocket', -1.2), (-1, -4.50, 2.12, 'ants', .6), (-1, -6.75, 2.2, 'boat', .4), (1, -6.75, 2.2, 'mountain', -.5), (1, -9.55, 2.35, 'ants', .8), (-1, -9.55, 2.35, 'mountain', 0)):
        poster(s, y, z, 'poster_' + n, t)
    keep('posters', reach=.4, narrow=.01)
    blind()
    keep('blind', reach=.25, narrow=.01)
    fan()
    projection()
    litter()
    keep('litter', reach=.35, narrow=.01)
    finish(TITLE, [(0, -12.5, 2.3), (0, -7, 1.6), (0, -2.5, 1.9)], ((-4.6, 4.6), (-13.8, .8), (-.1, 5.3)), weather, .1, 24)
    hd = (1920, 1080)
    x, y, z = LENS
    card = next((q for q in (os.path.join(os.path.dirname(FILMS), 'x'), os.path.join(REELS, 'leaving_title-1.jpg')) if os.path.exists(q)), None)
    lamps = [((s * (SIDE - .34), 3.2, -p), 22, (1., .70, .40), .10) for p in PILLARS for s in (-1, 1)] + [((1.6, 3.6, 10.2), 60, (1., .86, .7), .7)] * ('bright' in ARGUMENTS) + [((0, 2.7, 1.6), 46, (.86, .92, 1.), 1.4), ((0, 4.4, 6), 24, (1., .85, .7), 1.5), ((SIDE + 1.2, 3.9, 3.7), 900, (.62, .78, 1.), .06)]
    shoot(TITLE, {'wide': ((0, 2.2, 10.9), (0, 2.5, 0), 50, hd), 'fan': ((.3, 2.0, 9.4), (0, 3.7, 3.2), 58, hd), 'speaker': ((-1.2, 2.3, 5.0), (-4.6, 2.75, 3.75), 48, hd), 'projector': ((1.05, 2.45, 10.95), (0, 2.15, 11.75), 48, hd), 'rows': ((-2.9, 1.9, 11.2), (.9, 1.2, 4), 48, hd),
                  'back': ((2.4, 1.9, 1.9), (-1.2, 2., 13), 62, hd), 'seat': ((.1, 1.35, 7.9), (1.4, .75, 5.8), 45, hd), 'corner': ((-1.4, 1.7, 2.6), (-3.1, 2.2, .6), 50, hd), 'lamp': ((-3.0, 2.9, 4.4), (-4.5, 3.1, 5.35), 40, hd), 'stage': ((1.6, 1.6, 4.6), (-.8, 2.6, 0), 55, hd)}, lamps, (.10, .11, .14), .35, .5, 48, show=card)


REELS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'runtime', 'assets', 'classic', 'films', 'reels')
main()
