"""A right hand in a glove, closed or half open, sculpted: forward +x, thumb up (+z), palm +y; and what is strapped round it."""
from prop_kit import *
sys.path.insert(1, os.path.join(os.path.dirname(HERE), 'sea-models'))
from nave_kit import blend, carve, limb, ellipsoid                            # noqa: E402
from ruinkit import noise3                                                    # noqa: E402
FINGERS = [(3.25, 4.0, 1.12), (1.15, 4.4, 1.18), (-1.0, 4.1, 1.12), (-3.0, 3.3, 1.0)]


def cuffed(cuff=-13.4, fingers='fist', long=1., tips=None):
    """The shape of the glove; tips collects where each finger ends and where it points."""
    joints = []
    for z, x, r in FINGERS:
        if fingers == 'fist':
            joints.append(((x, -2.3, z), (x + 1.5, 1.5, z * .98), (x - 1.7, 3.5, z * .96), (x - 3.4, 2.0, z * .95)))
        else:                                                                 # spread and bent like a claw
            z2 = z * 1.18
            joints.append(((x - .4, -2.0, z), (x + 3.9, -1.7, z2), (x + 6.6, .3, z2 * 1.05), (x + 7.4, 2.5, z2 * 1.07)))
    thumb = ((-3.0, .8, 3.6), (1.0, 3.4, 5.1), (4.0, 4.7, 3.0), (4.3, 4.8, .7)) if fingers == 'fist' else ((-3.0, .8, 3.4), (.2, 3.2, 5.6), (3.4, 5.0, 6.0), (5.4, 6.0, 5.2))
    if tips is not None:
        for j in joints + [thumb]:
            tips.append((np.array(j[3]), (np.array(j[3]) - j[2]) / np.linalg.norm(np.array(j[3]) - j[2])))

    def shape(p):
        d = blend(ellipsoid(p, (.4, -1.2, .1), (5.0, 2.4, 4.7)), ellipsoid(p, (-1.0, 1.0, .4), (3.6, 2.4 if fingers == 'fist' else 1.6, 4.2)), 1.2)
        d = blend(d, limb(p, (-3.4, -.4, 0), (-7.0, -.2, 0), 3.4, 2.95), 1.5)
        q = p * (1, 1.12, 1)
        d = blend(d, limb(q, (-6.4, -.2, 0), (cuff - .2, 0, 0), 3.0, 3.9), .9)
        d = d + .15 * np.sin(p[:, 0] * 2.6 + .8 * noise3(p, 2.6) + .35 * p[:, 2]) * np.clip((-p[:, 0] - 4.2) / 1.5, 0, 1) * np.clip((p[:, 0] - cuff) / 3, 0, 1)
        for (a, b, c, e), (z, x, r) in zip(joints, FINGERS):
            f = blend(limb(p, a, b, r * 1.05, r), limb(p, b, c, r, r * .92), .32)
            d = blend(d, blend(f, limb(p, c, e, r * .92, r * .8), .28), .22)
        a, b, c, e = thumb
        t = blend(limb(p, a, b, 1.7, 1.3), limb(p, b, c, 1.3, 1.2), .5)
        d = blend(d, blend(t, limb(p, c, e, 1.2, 1.0), .4), .35)
        d = carve(d, limb(q, (cuff + 2.6, 0, 0), (cuff - 3, 0, 0), 2.95, 3.75), .15)
        d = np.maximum(d, cuff - p[:, 0])
        return d - .09 * noise3(p, 1.6) - .04 * noise3(p, .6)
    return shape


def hoop(x, r, wide, thick, material, y=0, squash=1.12, n=40):
    """A band round the wrist or the hand."""
    a = np.linspace(0, 2 * np.pi, n + 1)[:-1]
    w = np.c_[0 * a, np.cos(a) / squash, np.sin(a)]
    strap(w * r + (x, y, 0), wide, thick, material, w, closed=True)


def claw(points, wide, thick, material, side=(0, 0, 1)):
    """A curved blade along a line: wide in the plane of its bend, thin across; sharp inside."""
    q = np.asarray(points, float)
    d = np.gradient(q, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    s = np.asarray(side, float)
    rows = []
    for c, t, w, h in zip(q, d, wide, thick):
        n = np.cross(s, t)
        n /= np.linalg.norm(n)
        rows.append([c + n * w, c + n * w * .5 + s * h, c - n * w * .55 + s * h, c - n * w, c - n * w * .55 - s * h, c + n * w * .5 - s * h])
    loft(rows, material, True, True, 24)


def worn_leather(colour, seed, worn='5c5650'):
    base = leather(rgb(colour), seed, .8, worn=rgb(worn))

    def go(d):
        base(d)
        d.lay(rgb(worn), ramp(d.edge + .4 * d.fuzz(.9, seed + 30, 4) + .4 * (d.p[:, 0] > 4), .75, 1.35) * .5, .55)
    return go
