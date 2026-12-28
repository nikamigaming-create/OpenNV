"""How the freighter's plating, walls and masts take their places on her pictures, and what is fastened to her side.

Everything is drawn in the frame of film_tanker.py: x across, s along her (the bow is +), h up.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ship_parts import *                                                      # noqa: E402,F403
from ship_lines import *                                                      # noqa: E402,F403

SIDE_LONG, SIDE_TOP, SIDE_LOW = 51.2, 22., -10.                               # what the pictures span; the painter has the same numbers
DECK_LONG, DECK_WIDE = 54.6133, 27.3067
HOUSE_LONG, HOUSE_HIGH = 40.96, 20.48
GEAR_LONG, GEAR_HIGH = 40.96, 20.48
MAST = (23.3, 40.9, 11.5, 20.4)
PAINTED.update({'plating': 'tanker_side', 'deck_': 'tanker_deck', 'house_': 'tanker_house', 'gear_': 'tanker_gear'})
PICK = np.random.default_rng(41)
_S = np.linspace(-100, 100, 2001)
_ALONG = np.r_[0, np.cumsum(np.hypot(np.diff(_S), np.diff(np.where(_S < CORNER, 13.3, half(np.minimum(_S, 84.), 8.)))))]


def at(x, s, h):
    return np.stack(np.broadcast_arrays(np.asarray(x, float), -np.asarray(s, float), np.asarray(h, float)), -1)


def on_side(s, h, m, shift=0.):
    """Places on the picture of her side: metres along her skin, and the height. Her two sides begin at different plates."""
    u = np.interp(s, _S, _ALONG) + shift
    return np.stack(np.broadcast_arrays((u if m > 0 else 25.6 - u) / SIDE_LONG, (np.asarray(h, float) - SIDE_LOW) / (SIDE_TOP - SIDE_LOW)), -1)


def flat_uv(q, n, material, shift=(0., 0.)):
    """Places on a picture for a flat face, by the way it looks."""
    if material == 'deck_':
        return np.stack([-q[:, 1] / DECK_LONG + shift[0], q[:, 0] / DECK_WIDE + .5 + shift[1]], 1)
    long = -q[:, 1] if abs(n[0]) > abs(n[1]) else q[:, 0]
    if material == 'plating':
        return np.stack([long / SIDE_LONG + shift[0], (q[:, 2] - SIDE_LOW) / (SIDE_TOP - SIDE_LOW)], 1)
    if abs(n[2]) > .7:
        return np.stack([-q[:, 1] / HOUSE_LONG + shift[0], q[:, 0] / HOUSE_HIGH + shift[1]], 1)
    return np.stack([long / HOUSE_LONG + shift[0], q[:, 2] / HOUSE_HIGH + shift[1]], 1)


def chart_rest():
    """Gives every plain face of painted steel that has no place on its picture yet one by its direction."""
    for i, part in enumerate(PARTS):
        if len(part) > 5 or part[2] not in ('plating', 'deck_', 'house_'):
            continue
        p, faces, material, crease, soil = part
        shift, points, uv, kept = PICK.random(2), [], [], []
        for f in faces:
            q = p[list(f)]
            n = sum(np.cross(q[k] - q[0], q[k + 1] - q[0]) for k in range(1, len(f) - 1))
            n = n / max(np.linalg.norm(n), 1e-9)
            kept.append(tuple(range(len(points), len(points) + len(f))))
            points += list(q)
            uv += list(flat_uv(q, n, material, (0, 0) if material == 'deck_' else shift))
        PARTS[i] = (np.array(points), kept, material, crease, soil, np.array(uv))


def on_sheet(p, box_, turned_=False, toward=None, material='gear_', inset_=0.):
    """A four-cornered face (first corner at the lower left) that carries a field of the sheet with funnel, covers and masts."""
    x0, x1, y0, y1 = box_
    uv = np.array([(x0, y1), (x1, y1), (x1, y0), (x0, y0)], float)
    if turned_:
        uv = np.roll(uv, 1, 0)
    textured(np.asarray(p, float), [(0, 1, 2, 3)], material, np.stack([uv[:, 0] / GEAR_LONG, 1 - uv[:, 1] / GEAR_HIGH], 1), 20, toward)


def girder(rings, chamfer=.12):
    """A mast or boom out of plates: rings of four corners, each length on its own piece of the masts' paint. Its edges are cut off."""
    rings = np.asarray(rings, float)
    for a, b in zip(rings[:-1], rings[1:]):
        middle = (a.mean(0) + b.mean(0)) / 2
        cut = lambda r: np.array([r[k] + (r[(k + d) % 4] - r[k]) * chamfer for k in range(4) for d in (-1, 1)])
        lower, upper = cut(a), cut(b)
        parts = max(1, int(np.ceil(np.linalg.norm(b.mean(0) - a.mean(0)) / 8.5)))
        for t0, t1 in zip(np.linspace(0, 1, parts + 1)[:-1], np.linspace(0, 1, parts + 1)[1:]):
            p0, p1 = lower + (upper - lower) * t0, lower + (upper - lower) * t1
            long = np.linalg.norm(p1.mean(0) - p0.mean(0))
            for k in range(8):
                q = np.array([p0[k], p1[k], p1[(k + 1) % 8], p0[(k + 1) % 8]])
                wide = np.linalg.norm(q[3] - q[0])
                x, y = MAST[0] + PICK.uniform(0, MAST[1] - MAST[0] - wide), MAST[2] + PICK.uniform(0, max(MAST[3] - MAST[2] - long, .01))
                uv = np.array([(x, y + long), (x, y), (x + wide, y), (x + wide, y + long)])
                n = np.cross(q[1] - q[0], q[2] - q[0])
                out = q.mean(0) - middle - (b.mean(0) - a.mean(0)) * (((q.mean(0) - middle) @ (b.mean(0) - a.mean(0))) / np.sum((b.mean(0) - a.mean(0)) ** 2))
                textured(q, [(0, 1, 2, 3)] if n @ out > 0 else [(3, 2, 1, 0)], 'gear_', np.stack([uv[:, 0] / GEAR_LONG, 1 - uv[:, 1] / GEAR_HIGH], 1), 50)


def strut(a, b, wide, deep):
    """A square leg or cross beam out of plates between two places."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    way = (b - a) / np.linalg.norm(b - a)
    side_ = np.cross(way, (0, 1., 0) if abs(way[1]) < .9 else (0, 0, 1.))
    side_ /= np.linalg.norm(side_)
    up = np.cross(side_, way)
    girder([[p + side_ * u * wide / 2 + up * v * deep / 2 for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for p in ((a, b) if b[2] >= a[2] else (b, a))])


# ---------------------------------------------------------------------------------------------------------------------
# What is fastened to her side.
# ---------------------------------------------------------------------------------------------------------------------

def side_frame(s, h, m, out=0.):
    """The frame of a place on her side: x to the right as one looks at it, y up her skin, z out of it."""
    e = .05
    p = lambda a, b: at(m * half(a, b), a, b)
    forth, up = p(s + e, h) - p(s - e, h), p(s, h + e) - p(s, h - e)
    n = np.cross(forth, up)
    n = n / np.linalg.norm(n) * (1 if n[0] * m > 0 else -1)
    right = np.cross((0, 0, 1.), n)
    right /= np.linalg.norm(right)
    return On(p(s, h) + n * out, right, np.cross(n, right))


def skin_at(s, h, m, out=0.):
    """Places on her side, pushed out of it."""
    e = .05
    s, h = np.broadcast_arrays(np.asarray(s, float), np.asarray(h, float))
    p = lambda a, b: at(m * half(a, b), a, b)
    n = np.cross(p(s + e, h) - p(s - e, h), p(s, h + e) - p(s, h - e))
    n *= np.sign(n[..., :1] * m) / np.linalg.norm(n, axis=-1, keepdims=True)
    return p(s, h) + n * np.asarray(out)[..., None]


def doubler(s0, s1, h0, h1, m, thick=.035, jag=0.):
    """A plate riveted over her old plating; its rim is bevelled down to her side."""
    n, k = max(2, int((s1 - s0) / 2.2) + 1), max(2, int((h1 - h0) / 1.6) + 1)
    s = np.r_[s0, np.linspace(s0 + .02, s1 - .02, n), s1]
    h = np.r_[h0, np.linspace(h0 + .02, h1 - .02, k), h1]
    out = np.full((len(h), len(s)), thick)
    out[0], out[-1], out[:, 0], out[:, -1] = -.01, -.01, -.01, -.01
    sag = PICK.normal(0, jag, 4)
    gs, gh = np.meshgrid(s, h)
    a, b = (gs - s0) / (s1 - s0), (gh - h0) / (h1 - h0)
    gh = gh + (sag[0] * (1 - a) + sag[1] * a) * (1 - b) + (sag[2] * (1 - a) + sag[3] * a) * b
    net(skin_at(gs, gh, m, out), on_side(gs, gh, m, PICK.uniform(4, 40)), 'plating', toward=(m * 900, 0, 0), crease=16)


def ledge(s0, s1, h, m, out=.16, high=.24, material='plating'):
    """A rubbing strake that runs along her side."""
    s = np.linspace(s0, s1, max(3, int((s1 - s0) / 4)))
    rows = [(h - high / 2, -.02), (h - high * .34, out), (h + high * .34, out), (h + high / 2, -.02)]
    p = np.array([skin_at(s, np.full_like(s, a), m, np.full_like(s, o)) for a, o in rows])
    uv = np.array([on_side(s, np.full_like(s, 10.6 + 2 * (a - h)), m, 7.) for a, o in rows])
    net(p, uv, material, toward=(m * 900, 0, h), crease=25)
    for i in (0, -1):
        put(p[:, i], [(0, 1, 2, 3)], 'rust_dark', toward=(m * 900, 900 if i == 0 else -900, h))


def cast_mouth(s, h, m, wide=.62, high=.42, out=.36, sides=22, sheet_='steel_rusty'):
    """A cast pipe in her side that mooring ropes come out of: a thick rounded lip, black inside."""
    with side_frame(s, h, m):
        a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
        ring = lambda k, z: np.c_[(wide + k) * np.cos(a), (high + k) * np.sin(a), np.full(sides, z)]
        rings = [ring(.36, -.03), ring(.34, out * .30), ring(.27, out * .82), ring(.16, out), ring(.05, out * .86), ring(0, out * .5), ring(0, .02)]
        loft(rings, sheet_, False, False, crease=60)
        put(ring(.01, .03), [tuple(range(sides))], 'char', toward=(0, 0, 50))
        for k in range(10):
            b = 2 * np.pi * (k + .5) / 10
            bolt(((wide + .42) * math.cos(b), (high + .42) * math.sin(b)), .05, .06, 'rust_dark', 6)


def rosette(s, h, m, r=.42):
    """A mooring eye let into her side: a dished ring with a bar across."""
    with side_frame(s, h, m):
        turned_shaft((0, 0), [(r * 1.35, -.02), (r * 1.3, .06), (r * 1.05, .08), (r * .95, .03), (r * .9, .012)], 18, 'steel_rusty', end=False, crease=50)
        put(np.c_[polygon(18, r * .93), np.full(18, .012)], [tuple(range(18))], 'char', toward=(0, 0, 50))
        tube([(0, -r, .03), (0, -r * .5, .10), (0, r * .5, .10), (0, r, .03)], r * .16, 'steel_dark', 8)


def niche(s, h, m, wide=.95, high=3.1):
    """An upright recess with a rounded frame and a ring to moor by."""
    with side_frame(s, h, m):
        frame_ = [rounded(wide + d, high + d, .28 + d / 2, 4) for d in (.44, .36, .06, 0)]
        rings = [np.c_[q, np.full(len(q), z)] for q, z in zip(frame_, (-.02, .09, .11, .02))]
        loft(rings, 'steel_rusty', False, False, crease=40)
        put(np.c_[frame_[3], np.full(len(frame_[3]), .02)], [tuple(range(len(frame_[3])))], 'char', toward=(0, 0, 50))
        tube([(-wide / 2, -high * .18, .05), (wide / 2, -high * .18, .05)], .07, 'steel_dark', 8)
        a = np.linspace(0, 2 * np.pi, 14, endpoint=False)
        tube(np.c_[.24 * np.sin(a), -high * .18 - .22 + .24 * np.cos(a), .10 + 0 * a], .05, 'steel_rusty', 6, closed=True)


def outlet(s, h, m, r=.16):
    """An outlet with a flange, its flap hanging."""
    with side_frame(s, h, m):
        turned_shaft((0, 0), [(r * 1.8, -.02), (r * 1.8, .05), (r * 1.25, .06), (r * 1.2, .24), (r, .24), (r, .06)], 14, 'steel_rusty', end=False, crease=40)
        put(np.c_[polygon(14, r * 1.02), np.full(14, .07)], [tuple(range(14))], 'char', toward=(0, 0, 50))
        box((0, r * 1.35, .22), (r * .5, .04, .05), 'rust_dark', chamfer=.01)


def cut_fine(v, f, each=1.1):
    """Splits letters until they bend with what they are painted on."""
    work = bmesh.new()
    points = [work.verts.new((*q, 0)) for q in v]
    for q in f:
        try:
            work.faces.new([points[i] for i in q])
        except ValueError:
            pass
    bmesh.ops.triangulate(work, faces=work.faces)
    for _ in range(4):
        long = [e for e in work.edges if e.calc_length() > each]
        if not long:
            break
        bmesh.ops.subdivide_edges(work, edges=long, cuts=1)
        bmesh.ops.triangulate(work, faces=work.faces)
    work.verts.index_update()
    v, f = np.array([q.co[:2] for q in work.verts]), [tuple(q.index for q in g.verts) for g in work.faces]
    work.free()
    return v, f


def painted(words, s, h, m, high, material, bold=.03, out=.02, breadth_=None, each=1.1):
    """Words that follow her side and read from left to right on both sides. Breadth gives how far out the plating lies, if it is not her side."""
    v, f = cut_fine(*letters(words, high, bold, 1.12), each)
    e = .05
    wide = breadth_ or (lambda a, b: half(a, b))
    slope = float(np.hypot(1, (wide(s + e, h) - wide(s - e, h)) / (2 * e)))
    ss = s - m * v[:, 0] / slope                                              # seen from outside, right is aft on her port side
    hh = h + v[:, 1]
    x = np.array([float(wide(a, b)) for a, b in zip(ss, hh)])
    n = np.array([m, (wide(s + e, h) - wide(s - e, h)) / (2 * e), -(wide(s, h + e) - wide(s, h - e)) / (2 * e)], float)
    p = at(m * x, ss, hh) + n / np.linalg.norm(n) * out
    put(p, f, material, toward=at(m * x.mean(), s, h) + n * 400, crease=60)


def anchor(name, m, s=77.6, h=14.4, k=1.7, drop=0.):
    """A stockless anchor under its pipe, with the chain it hangs on. Gives the pipe and the anchor as nodes."""
    here = side_frame(s, h, m)
    right, up, out = here.turn.T
    mark = len(PARTS)
    with here:
        a = np.linspace(0, 2 * np.pi, 28, endpoint=False)
        loft([np.c_[r * .9 * k * np.cos(a), r * 1.2 * k * np.sin(a), np.full(28, z * k)] for r, z in ((.98, -.05), (.95, .12), (.84, .26), (.64, .26), (.52, .12), (.48, .01))], 'steel_rusty', False, False, crease=60)
        put(np.c_[.45 * k * np.cos(a), .6 * k * np.sin(a), np.full(28, .02)], [tuple(range(28))], 'char', toward=(0, 0, 50))
    pipe_ = PARTS[mark:]
    del PARTS[mark:]
    hang = np.array([0, 0, -1.])
    top_ = here.origin + out * .32 * k
    foot = top_ + out * .24 * k + hang * drop
    if drop:
        chain([here.origin + out * .04, here.origin + out * .30 * k, top_ + out * .22 * k + hang * .5, foot], .40, 'rust_dark')
    down = hang if drop else -up
    face_ = out - (out @ down) * down
    with On(foot, np.cross(-down, face_), -down):
        mark = len(PARTS)
        a = np.linspace(-.6, np.pi + .6, 12)
        tube(np.c_[.19 * np.cos(a), .19 * np.sin(a) + .06, 0 * a], .055, 'rust_dark', 7)
        rod((-.24, -.05, 0), (.24, -.05, 0), .06, 'steel_dark', 8)
        loft([[(x * w, y_, z * w2) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for y_, w, w2 in ((.06, .10, .08), (-.1, .15, .11), (-1.7, .17, .13), (-1.95, .20, .16))], 'steel_rusty', crease=30)
        loft([[(x, -1.98 + b * .27, c * .30 + .02) for b, c in ((-1, -.55), (-1, .55), (-.4, 1), (.5, 1), (1, .5), (1, -.5), (.5, -1), (-.4, -1))] for x in (-.72, -.62, .62, .72)], 'steel_rusty', crease=30)
        for q in (-1, 1):
            rings = []
            for t in np.linspace(0, 1, 9):
                w, z = .30 * (1 - t) ** .55 + .02, .15 * (1 - t) ** .8 + .015
                c = np.array([q * (.60 + .16 * t), -1.9 + 1.42 * t, .10 + .30 * t ** 1.6])
                rings.append([c + (x * w, 0, v * z) for x, v in ((-1, 0), (-.5, -.8), (.5, -.8), (1, 0), (.5, .8), (-.5, .8))])
            loft(rings, 'steel_rusty', crease=45)
            box((q * .60, -2.02, .0), (.24, .22, .34), 'steel_rusty', chamfer=.08)
        for i in range(mark, len(PARTS)):
            PARTS[i] = (PARTS[i][0] * k, *PARTS[i][1:])
    return pipe_, foot


# ---------------------------------------------------------------------------------------------------------------------
# Walls.
# ---------------------------------------------------------------------------------------------------------------------

def wall(a, b, h0, h1, foot, toward):
    """An upright wall over a line of the ground plan, on the picture of the house."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    long = np.linalg.norm(b - a)
    n = max(1, int(long / 5))
    q = np.linspace(0, 1, n + 1)
    hs = np.linspace(h0, h1, max(2, int((h1 - h0) / 4) + 1))
    p = np.array([at(a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q, h) for h in hs])
    start, rise = PICK.random(), PICK.integers(0, 4) / 4
    uv = np.array([np.stack([start + q * long / HOUSE_LONG, np.full_like(q, rise + (h - foot) / HOUSE_HIGH)], 1) for h in hs])
    net(p, uv, 'house_', toward=toward, crease=20)


def on_wall(a, b, t, h):
    """The frame of a place on a wall: t metres from its beginning a, x along it, z out of it, for walls that run round the plan against the sun."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    way = (b - a) / np.linalg.norm(b - a)
    p = a + way * t
    return On(at(p[0], p[1], h), (way[0], -way[1], 0), (0, 0, 1))


def pane(wide=.62, high=.62, frame_=.09, glass='glass_dark'):
    """A small square window: a proud frame with cut corners, dark glass, and a drip."""
    c = .10
    loop = lambda d: np.array([(-wide / 2 - d + c, -high / 2 - d), (wide / 2 + d - c, -high / 2 - d), (wide / 2 + d, -high / 2 - d + c), (wide / 2 + d, high / 2 + d - c), (wide / 2 + d - c, high / 2 + d), (-wide / 2 - d + c, high / 2 + d), (-wide / 2 - d, high / 2 + d - c), (-wide / 2 - d, -high / 2 - d + c)])
    rings = [np.c_[loop(d), np.full(8, z)] for d, z in ((frame_ + .02, -.01), (frame_, .05), (0, .05), (-.02, .005))]
    loft(rings, RUSTY, False, False, crease=30)
    put(np.c_[loop(-.02), np.full(8, .008)], [tuple(range(8))], glass, toward=(0, 0, 60))
