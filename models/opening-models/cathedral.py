"""Builds the Cathedral of the Children: a square plinth, a tower of bundled ribs with iron arches leaping up to it, and
a stone angel leaning out over the doors.

    blender -b --python cathedral.py                  builds, saves the .blend and exports the .glb
    blender -b --python cathedral.py -- renders       the same, then takes the pictures to judge it by
    blender -b --python cathedral.py -- renders front,eye   only those pictures

Metres, Z up. The front looks along -Y, which the export turns into +Z. The origin lies on the ground in the middle of
the front edge. Everything here is our own geometry.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
import openvdb
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MODEL = os.path.join(ROOT, 'runtime', 'assets', 'classic', 'props', 'cathedral.glb')
SOURCE = os.path.join(ROOT, 'art', 'classic', 'architecture', 'cathedral.blend')
PICTURES = os.path.join(HERE, 'renders')
ARGUMENTS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []

# The names choose the surface in the game; the colours only serve this file and the glowing panes.
MATERIALS = {
    'stone': (.24, .215, .17), 'stone_dark': (.042, .039, .036), 'rust': (.18, .065, .027), 'bronze_worn': (.16, .084, .027),
    'glow_warm': (.95, .33, .045), 'glow_ember': (.42, .085, .012), 'glow_green': (.05, .30, .13)}
CHANCE = np.random.default_rng(1997)


# ---------------------------------------------------------------------------------------------------------------------
# Solids described by their distance: how the angel is sculpted.
# ---------------------------------------------------------------------------------------------------------------------

def blend(a, b, soft):
    """Joins two solids, filling the crease between them over the given width."""
    if soft <= 0:
        return np.minimum(a, b)
    near = np.maximum(soft - np.abs(a - b), 0) / soft
    return np.minimum(a, b) - near * near * soft * .25


def carve(a, b, soft):
    """Takes b away from a."""
    return -blend(-a, b, soft)


def overlap(a, b, soft):
    """What two solids share, with the edge rounded off."""
    return -blend(-a, -b, soft)


def vec(*v):
    return np.array(v, np.float32)


def length(v):
    return np.sqrt(np.einsum('ij,ij->i', v, v))


def ellipsoid(p, centre, radii, turn=None):
    q = p - vec(*centre)
    if turn is not None:
        q = q @ np.asarray(turn, np.float32)
    r = vec(*radii)
    k0, k1 = length(q / r), length(q / (r * r))
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)


def limb(p, a, b, ra, rb=None):
    """A rod with round ends whose thickness may change along it."""
    rb = ra if rb is None else rb
    a, b = vec(*a), vec(*b)
    d = b - a
    t = np.clip((p - a) @ d / max(float(d @ d), 1e-9), 0, 1)
    return length(p - a - t[:, None] * d) - (ra + (rb - ra) * t)


def strand(p, points, radii):
    """A bent rod through several points."""
    d = None
    for i in range(len(points) - 1):
        piece = limb(p, points[i], points[i + 1], radii[i], radii[i + 1])
        d = piece if d is None else np.minimum(d, piece)
    return d


def block(p, centre, half, edge=0., turn=None):
    q = p - vec(*centre)
    if turn is not None:
        q = q @ np.asarray(turn, np.float32)
    q = np.abs(q) - (vec(*half) - edge)
    return length(np.maximum(q, 0)) + np.minimum(q.max(1), 0) - edge


def turned(x=0, y=0, z=0):
    """A rotation in degrees; its columns are the turned axes."""
    m = Matrix.Rotation(math.radians(z), 3, 'Z') @ Matrix.Rotation(math.radians(y), 3, 'Y') @ Matrix.Rotation(math.radians(x), 3, 'X')
    return np.array(m, np.float32)


def mirrored(p):
    q = p.copy()
    q[:, 0] = np.abs(q[:, 0])
    return q


def face(p):
    """A head without hair or neck, in centimetres of a grown person, looking along -Y, the middle of the skull near the origin."""
    q = mirrored(p)
    d = ellipsoid(q, (0, 1., 3.), (7.4, 9.4, 8.6))
    d = blend(d, ellipsoid(q, (0, -2.0, -3.6), (6.0, 6.5, 8.0)), 2.5)
    d = blend(d, limb(q, (6.1, .8, -5.6), (2.3, -7.0, -11.3), 1.6, 1.7), 1.8)
    d = blend(d, ellipsoid(q, (0, -8.4, -11.0), (2.7, 1.8, 1.9)), 2.0)
    d = blend(d, ellipsoid(q, (4.5, -5.5, -2.0), (2.3, 2.0, 1.2), turned(y=22)), 2.2)
    d = blend(d, ellipsoid(q, (0, -7.0, -6.6), (3.4, 2.9, 3.0)), 1.6)
    d = carve(d, ellipsoid(q, (6.3, -6.8, -6.2), (1.7, 2.1, 2.8)), 2.4)
    d = carve(d, ellipsoid(q, (3.25, -9.9, .55), (2.35, 2.6, 1.45), turned(y=-6)), 1.0)
    d = blend(d, limb(q, (1.0, -9.5, 1.35), (5.8, -7.0, 3.0), 1.2, .95), .8)
    d = blend(d, ellipsoid(q, (3.2, -7.05, .45), (1.45, 1.4, 1.35)), .12)
    d = blend(d, strand(q, [(1.75, -8.2, .05), (2.6, -8.6, .85), (3.7, -8.35, .95), (4.9, -7.2, .35)], [.24, .36, .36, .26]), .15)
    d = blend(d, strand(q, [(1.75, -8.2, -.1), (2.9, -8.35, -.75), (4.0, -7.95, -.7), (4.9, -7.2, .1)], [.2, .26, .26, .2]), .25)
    d = carve(d, ellipsoid(q, (3.1, -8.75, .2), (.5, .55, .5)), .1)
    d = blend(d, ellipsoid(q, (0, -9.0, -1.4), (1.75, 1.9, 3.2), turned(x=-18)), 1.3)
    d = blend(d, limb(q, (0, -9.7, 1.5), (0, -11.8, -2.9), .55, .72), .9)
    d = blend(d, ellipsoid(q, (0, -11.75, -3.3), (1.0, .95, .85)), .7)
    d = blend(d, ellipsoid(q, (1.35, -10.2, -3.55), (.8, 1.2, .8)), .6)
    d = carve(d, ellipsoid(q, (.75, -11.0, -4.25), (.42, .8, .4)), .15)
    d = blend(d, strand(q, [(0, -10.25, -6.1), (.6, -10.25, -5.95), (1.8, -9.7, -6.2), (3.0, -8.75, -7.1)], [.34, .38, .32, .15]), .6)
    d = blend(d, strand(q, [(0, -10.0, -7.35), (1.3, -9.7, -7.25), (2.6, -8.8, -7.0)], [.55, .5, .15]), .5)
    d = carve(d, strand(q, [(0, -10.75, -6.6), (1.5, -10.2, -6.6), (3.0, -9.0, -7.3), (3.6, -8.4, -8.2)], [.2, .2, .2, .12]), .25)
    d = carve(d, ellipsoid(q, (0, -10.0, -8.85), (1.9, .9, .6)), .8)
    d = carve(d, limb(q, (2.0, -9.95, -3.4), (4.0, -8.2, -7.6), .42, .3), .8)
    d = carve(d, limb(q, (.55, -10.9, 1.4), (.75, -10.1, 3.6), .25, .15), .5)
    return d


def helmet(p):
    """A ridged cap with a brow band, round ear plates, and a ribbed collar of stone standing over it from ear to ear."""
    q = mirrored(p)
    around = np.arctan2(q[:, 0], q[:, 2] - 3)
    cap = ellipsoid(q, (0, 1.3, 3.4), (8.9, 11., 10.2))
    cap = cap - .3 * np.maximum(0, np.cos(around * 14)) ** 2 * (q[:, 2] > 3.5)
    cap = np.maximum(cap, -block(q, (0, -12, -9.2), (7.0, 10.5, 12.), 1.5))
    band = overlap(ellipsoid(q, (0, .6, 2.9), (9.7, 12.6, 12.)), np.abs(q[:, 2] - 4.3 + .10 * (q[:, 1] + 11)) - 1.1, .5)
    d = blend(cap, band, .15)
    d = blend(d, limb(q, (0, -11.7, 4.2), (0, -11.2, 2.3), .9, .3), .4)                      # the point between the brows
    ear = np.maximum(length(q[:, 1:] - vec(.6, -1.4)) - 3.9, np.abs(q[:, 0] - 7.6) - 1.7) - .25
    ring = np.maximum(np.abs(length(q[:, 1:] - vec(.6, -1.4)) - 2.5) - .4, np.abs(q[:, 0] - 9.2) - .6)
    d = blend(blend(d, ear, .3), ellipsoid(q, (9.2, .6, -1.4), (1.1, 1.3, 1.3)), .2)
    d = carve(d, ring, .2)
    front = -3.4 - 2.7 * np.exp(-((q[:, 2] + 6.6) / 2.4) ** 2)                                  # the guard along the jaw
    guard = overlap(face(p) - .85, np.maximum(front - q[:, 1], q[:, 1] - 3), .4)
    d = blend(d, overlap(guard, np.maximum(q[:, 2] - 3, -9.6 - q[:, 2]), .5), .15)
    height = q[:, 2] - .5
    reach = np.sqrt(q[:, 0] ** 2 + height ** 2)
    angle = np.arctan2(q[:, 0], height)
    edge = 16.2 - 4.4 * (angle / 1.9) ** 2
    lean = q[:, 1] - (1.0 - .32 * (reach - 9) + .05 * np.maximum(reach - 9, 0) ** 2)
    ribs = np.abs(np.sin(angle * 13))
    crest = np.maximum(reach - edge, np.abs(lean) - (.75 + .42 * ribs ** .7))
    crest = np.maximum(crest, -(height + 5.2))
    rim = np.sqrt((reach - edge) ** 2 + lean ** 2) - .95
    rim = np.maximum(rim, -(height + 5.2))
    return blend(d, blend(crest * .8, rim, .2), .5)


def head(p):
    return np.minimum(face(p), helmet(p))


def hand(p, curls, splay=1.):
    """A left or right hand in centimetres: wrist at the origin, fingers along +Z, palm towards -Y, thumb towards +X."""
    d = block(p, (0, .1, 5.0), (3.9, 1.25, 4.6), 1.1)
    d = blend(d, ellipsoid(p, (0, .7, 6.5), (3.9, 1.0, 3.6)), .8)
    d = blend(d, ellipsoid(p, (2.7, -1.0, 3.6), (1.7, 1.5, 3.3), turned(y=18)), .9)
    d = blend(d, ellipsoid(p, (-2.7, -.9, 3.6), (1.5, 1.3, 3.7)), .9)
    d = carve(d, ellipsoid(p, (.1, -2.5, 5.4), (1.9, 1.35, 3.0)), 1.)
    d = blend(d, limb(p, (0, .1, -2.6), (0, .1, 1.5), 2.5, 2.6), 1.6)
    fingers = [  # base across, base along, splay, bones, thickness
        (3.05, 9.2, 17, (4.5, 2.8, 2.1), 1.24), (1.05, 9.8, 5, (5.0, 3.1, 2.2), 1.28),
        (-1.0, 9.4, -8, (4.6, 2.9, 2.1), 1.22), (-2.95, 8.3, -23, (3.6, 2.2, 1.8), 1.06)]
    for (x, z, turn, bones, thick), curl in zip(fingers, curls):
        side = math.radians(turn * splay)
        at = np.array([x, .15, z])
        d = blend(d, limb(p, (x * .45, .95, 1.5), (x, 1.0, z - .2), .3, .42), .7)              # the sinew on the back
        d = blend(d, ellipsoid(p, (x, .6, z - .1), (1.05, 1.0, 1.1)), .6)                      # the knuckle
        bend = 0
        whole = None
        for i, bone in enumerate(bones):
            bend += math.radians(curl[i])
            way = np.array([math.sin(side) * math.cos(bend), -math.sin(bend), math.cos(side) * math.cos(bend)])
            end = at + way * bone
            r0, r1 = thick * (1 - .09 * i), thick * (.93 - .12 * i)
            piece = limb(p, at, end, r0, r1)
            if i < 2:
                piece = blend(piece, ellipsoid(p, end, (r1 * 1.05,) * 3), .4)
            else:
                back = np.array([-way[0] * way[1], 1 - way[1] ** 2, -way[2] * way[1]])
                piece = blend(piece, ellipsoid(p, end + back / np.linalg.norm(back) * r1 * .62, (r1 * .62, r1 * .55, r1 * .85)), .1)
            whole = piece if whole is None else blend(whole, piece, .25)
            at = end
        d = blend(d, whole, .55)
    a, b = np.array([2.3, -.7, 1.9]), np.array([5.2, -1.7, 5.0])
    c = b + 3.3 * np.array([.72, -.22, .66])
    e = c + 2.8 * np.array([.60, -.16, .78])
    d = blend(d, limb(p, a, b, 1.75, 1.45), 1.)
    d = blend(d, blend(limb(p, b, c, 1.4, 1.22), limb(p, c, e, 1.26, .95), .4), .5)
    return d


# Where the angel's joints are. Its right arm, at -X, is held lower than its left.
HEAD_AT, HEAD_SIZE, HEAD_TILT = (0, -.95, 6.50), .088, 20
SHOULDERS = {-1: (-1.72, .55, 5.05), 1: (1.72, .55, 5.10)}
ELBOWS = {-1: (-3.55, -.45, 4.50), 1: (3.50, -.45, 4.75)}
WRISTS = {-1: (-4.75, -1.85, 4.55), 1: (4.72, -1.80, 5.35)}
HANDS = {  # finger direction, palm direction, curls
    -1: ((-.72, -.36, .52), (-.16, -.86, -.46), ((4, 14, 10), (-2, 12, 10), (4, 16, 12), (6, 18, 14))),
    1: ((.42, -.18, .88), (.10, -.95, -.28), ((2, 16, 12), (-4, 10, 10), (3, 18, 14), (10, 22, 16)))}
HAND_SIZE = .086


def arm(p, side):
    s, e, w = (np.array(j[side]) for j in (SHOULDERS, ELBOWS, WRISTS))
    up = np.array([0, 0, 1.])
    upper, fore = e - s, w - e
    front = np.cross(upper, up) * -side
    front /= np.linalg.norm(front)
    d = limb(p, s, e, .52, .40)
    d = blend(d, ellipsoid(p, s + np.array([side * .12, 0, .08]), (.72, .68, .64)), .25)
    d = blend(d, limb(p, s + upper * .38 - front * -.14 + up * .10, s + upper * .74 + front * .12 + up * .08, .33, .30), .22)
    d = blend(d, limb(p, s + upper * .30 - front * .22 - up * .16, s + upper * .80 - front * .14 - up * .10, .32, .24), .2)
    d = blend(d, ellipsoid(p, e - front * .12 - up * .04, (.36, .36, .34)), .15)
    d = blend(d, limb(p, e, w, .40, .27), .2)
    d = blend(d, limb(p, e - upper * .06 + up * .12, e + fore * .48 + up * .10 + front * .06, .27, .20), .18)
    d = blend(d, limb(p, e + fore * .06 - up * .15, e + fore * .55 - up * .10, .26, .16), .18)
    d = blend(d, limb(p, e + fore * .55 + up * .09, w + up * .06, .10, .11), .14)
    return d


def armour_band(p, a, b, start, end, radius, edge=.05):
    """A broad stone cuff around the line from a to b."""
    a, b = np.array(a), np.array(b)
    d = (b - a) / np.linalg.norm(b - a)
    q = p - vec(*a)
    along = q @ d.astype(np.float32)
    across = length(q - along[:, None] * d.astype(np.float32))
    mid, half = (start + end) / 2, (end - start) / 2
    e = np.stack([across - radius + edge, np.abs(along - mid) - half + edge], 1)
    return length(np.maximum(e, 0)) + np.minimum(e.max(1), 0) - edge


def body(p):
    """Chest, arms down to the wrists, and the robe that pours over the front of the plinth and back to the tower."""
    q = mirrored(p)
    lean = turned(x=-24)
    trunk = ellipsoid(q, (0, .66, 4.35), (1.60, 1.0, 1.35), lean)
    away = length(q - vec(0, -.35, 5.45))                                                       # a broad collar in three steps
    steps = sum(.075 * np.clip((edge - away) / .06, 0, 1) for edge in (1.78, 1.42, 1.08))
    ridge = .16 * np.maximum(0, 1 - q[:, 0] / 1.1)
    d = trunk - steps - ridge * .5
    d = blend(d, limb(q, (0, .85, 5.45), (1.5, .60, 5.20), .44, .40), .35)
    d = blend(d, limb(q, (0, .75, 5.0), (0, -.55, 6.0), .56, .50), .3)
    sinew = limb(q, (.44, -.15, 5.95), (.12, -.28, 5.12), .10, .08)
    d = blend(d, sinew, .12)
    for side in (-1, 1):
        d = blend(d, arm(p, side), .18)
    # The robe: pleats that hang over the edge of the plinth in front and trail over the deck to the tower behind.
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    angle = np.arctan2(q[:, 0], -(q[:, 1] - 1.6))
    pleat = 1 - np.abs(np.sin(angle * 9 + .35 * np.sin(angle * 4 + z * 1.3)))
    low = np.clip((4.3 - z) / 1.2, 0, 1)
    robe = limb(q, (0, .95, 4.1), (0, 1.35, 2.1), 1.05, 1.75)
    robe = blend(robe, limb(q, (0, 1.6, 4.3), (0, 4.8, 1.9), .95, 1.6), .5)
    robe = robe + .20 * low * pleat ** 2 - .06 * low
    d = blend(d, robe, .06)
    belt = np.maximum(np.abs(ellipsoid(q, (0, .66, 4.35), (1.60, 1.0, 1.35), lean)) - .16, np.abs(z - 3.62 + .30 * (y - .1)) - .15)
    d = blend(d, belt, .03)
    for start, end, r in ((-.30, .30, 1.02), (.26, .56, .86), (.52, .78, .72)):                 # the collar
        band = armour_band(p, (0, .75, 5.0), (0, -.55, 6.0), start, end, r)
        d = blend(d, carve(band, armour_band(p, (0, .75, 5.0), (0, -.55, 6.0), end - .16, end + 1, r - .13, .02), .02), .03)
    # A plate narrows down the breast into the keystone over the middle door.
    keel = block(q, (0, -.28, 3.55), (.42, .52, 1.35), .06, turned(x=-9))
    keel = np.maximum(keel, (q[:, 0] - .20 - .13 * (z - 2.2)) * .97)
    groove = block(q, (0, -.95, 3.5), (.07, .30, 1.6), .02)
    d = blend(d, carve(keel, groove, .03), .05)
    for side in (-1, 1):
        s, e, w = SHOULDERS[side], ELBOWS[side], WRISTS[side]
        for start, end, r in ((-.30, .40, .86), (.36, .82, .76), (.78, 1.18, .66)):
            d = blend(d, armour_band(p, s, e, start, end, r), .03)
        d = blend(d, armour_band(p, w, e, -.10, .42, .385, .03), .02)
        d = blend(d, armour_band(p, w, e, .38, .52, .43, .03), .02)
    return d


def sculpt(shape, low, high, step, triangles):
    """Turns a described solid into a surface: points, triangles, the direction each point faces, and how much it sticks out."""
    low, high = np.array(low, float), np.array(high, float)
    size = np.ceil((high - low) / step).astype(int) + 1
    axes = [np.float32(low[i] + step * np.arange(size[i])) for i in range(3)]
    field = np.empty(size, np.float32)
    slab = max(1, 1_500_000 // int(size[1] * size[2]))
    yz = np.stack(np.meshgrid(axes[1], axes[2], indexing='ij'), -1).reshape(-1, 2)
    for i in range(0, size[0], slab):
        xs = axes[0][i:i + slab]
        p = np.empty((len(xs) * len(yz), 3), np.float32)
        p[:, 0] = np.repeat(xs, len(yz))
        p[:, 1:] = np.tile(yz, (len(xs), 1))
        field[i:i + slab] = shape(p).reshape(len(xs), size[1], size[2])
    field[0], field[-1], field[:, 0], field[:, -1], field[:, :, 0], field[:, :, -1] = (step,) * 6
    grid = openvdb.FloatGrid(background=3 * step)
    grid.copyFromArray(np.clip(field, -3 * step, 3 * step))
    points, quads = grid.convertToQuads(isovalue=0)
    mesh = bpy.data.meshes.new('sculpt')
    mesh.from_pydata((points * step + low).tolist(), [], quads.tolist())
    thing = bpy.data.objects.new('sculpt', mesh)
    bpy.context.collection.objects.link(thing)
    less = thing.modifiers.new('less', 'DECIMATE')
    less.ratio = triangles / (2 * len(quads))
    less.use_collapse_triangulate = True
    done = thing.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    v = np.empty(len(done.vertices) * 3, np.float32)
    done.vertices.foreach_get('co', v)
    v = v.reshape(-1, 3)
    f = np.array([tuple(q.vertices) for q in done.polygons])
    bpy.data.objects.remove(thing)
    def slope(reach):
        d = [(shape(v + e) , shape(v - e)) for e in np.eye(3, dtype=np.float32) * reach]
        n = np.stack([a - b for a, b in d], 1)
        return n / np.maximum(length(n)[:, None], 1e-9), sum(a + b for a, b in d)
    n, _ = slope(step * .8)
    _, bulge = slope(step * 3.)
    out = np.clip((bulge - 6 * shape(v)) / (step * 3.), -1, 1)
    print('SCULPT', shape.__name__, size, 'to', len(f), flush=True)
    return v, f, n, out


def angel_parts():
    """The four sculpted pieces of the angel; collar and cuffs hide where they meet."""
    tilt = turned(x=HEAD_TILT)
    size = HEAD_SIZE
    def head_here(p):
        return head((p - vec(*HEAD_AT)) @ tilt / np.float32(size)) * size
    x, y, z = HEAD_AT
    yield sculpt(head_here, (-1.62, y - 1.5, z - 1.4), (1.62, y + 1.3, z + 1.7), .0165, 12000)
    yield sculpt(body, (-5.0, -2.35, 2.07), (5.0, 5.4, 6.5), .033, 12500)
    for side in (-1, 1):
        way, palm, curls = HANDS[side]
        way = np.array(way) / np.linalg.norm(way)
        palm = np.array(palm) - way * np.dot(palm, way)
        palm /= np.linalg.norm(palm)
        thumb = np.cross(way, palm)
        thumb *= np.sign(thumb[2] if abs(thumb[2]) > .5 else -side * thumb[0])
        axes = np.stack([thumb, -palm, way], 1).astype(np.float32)
        at = np.array(WRISTS[side])
        def hand_here(p, axes=axes, at=at, curls=curls):
            return hand((p - at.astype(np.float32)) @ axes / np.float32(HAND_SIZE), curls, 1.15) * HAND_SIZE
        middle = at + way * .72
        yield sculpt(hand_here, middle - 1.2, middle + 1.2, .0165, 3200)


# ---------------------------------------------------------------------------------------------------------------------
# Built things: rings joined into walls, ribs and arches. Every part is a closed solid, or is open only where it stands
# inside another one.
# ---------------------------------------------------------------------------------------------------------------------

PARTS = []
GRIME = 1.                                                                    # how clean the part being built is; soot lowers it


def put(points, faces, material, away=None, toward=None, crease=38):
    """Keeps a part. Faces are turned to look away from a point inside it, or toward a point outside it."""
    points = np.asarray(points, float).reshape(-1, 3)
    if away is not None or toward is not None:
        kept = []
        for f in faces:
            c = points[list(f)]
            normal = sum(np.cross(c[i] - c[0], c[i + 1] - c[0]) for i in range(1, len(f) - 1))
            sight = c.mean(0) - np.asarray(away) if away is not None else np.asarray(toward) - c.mean(0)
            kept.append(tuple(f) if normal @ sight >= 0 else tuple(f)[::-1])
        faces = kept
    PARTS.append((points, faces, material, crease, GRIME))


def loft(rings, material, start=True, end=True, around=True, crease=38):
    """Joins rings of points, each with the same count, into one skin with lids at its ends."""
    rings = np.asarray(rings, float)
    n, m = rings.shape[:2]
    faces = []
    for i in range(n - 1):
        for k in range(m if around else m - 1):
            a, b = i * m + k, i * m + (k + 1) % m
            faces.append((a, b, b + m, a + m))
    points = rings.reshape(-1, 3)
    centres = (rings[:-1].mean(1) + rings[1:].mean(1)) / 2
    outward = 0
    for j, f in enumerate(faces):
        c = points[list(f)]
        outward += np.cross(c[2] - c[0], c[3] - c[1]) @ (c.mean(0) - centres[j // (m if around else m - 1)])
    if start:
        faces.append(tuple(range(m))[::-1])
    if end:
        faces.append(tuple((n - 1) * m + k for k in range(m)))
    if outward < 0:
        faces = [f[::-1] for f in faces]
    put(points, faces, material, crease=crease)


def box(centre, half, material, turn=None, chamfer=.03, floor=True):
    """A block with its edges taken off."""
    half = np.asarray(half, float)
    c = min(chamfer, half.min() * .45)
    points, index = [], {}
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                for axis in range(3):
                    p = half - c
                    p[axis] = half[axis]
                    index[sx, sy, sz, axis] = len(points)
                    points.append(p * (sx, sy, sz))
    faces = []
    for axis in range(3):
        a, b = (axis + 1) % 3, (axis + 2) % 3
        for s in (-1, 1):
            if axis == 2 and s < 0 and not floor:
                continue
            loop = []
            for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                key = [0, 0, 0]
                key[axis], key[a], key[b] = s, sa, sb
                loop.append(index[(*key, axis)])
            faces.append(loop)
        for sa in (-1, 1):                                                    # the four edges that run along this axis
            for sb in (-1, 1):
                low, high = [0, 0, 0], [0, 0, 0]
                low[axis], high[axis] = -1, 1
                low[a] = high[a] = sa
                low[b] = high[b] = sb
                faces.append([index[(*low, a)], index[(*high, a)], index[(*high, b)], index[(*low, b)]])
    faces += [[index[sx, sy, sz, i] for i in range(3)] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    points = np.array(points)
    if turn is not None:
        points = points @ np.asarray(turn, float).T
    put(points + np.asarray(centre, float), faces, material, away=centre, crease=20)


def polygon(sides, radius, turn=0.):
    a = turn + 2 * np.pi * np.arange(sides) / sides
    return np.stack([np.cos(a), np.sin(a)], 1) * radius


def turned_shaft(centre, profile, sides, material, turn=None, crease=38, start=False, end=True):
    """Stacks polygons of (radius, height) over a point on the ground plan."""
    turn = math.pi / sides if turn is None else turn
    x, y = centre
    loft([np.c_[polygon(sides, max(r, .004), turn) + (x, y), np.full(sides, z)] for r, z in profile], material, start, end, crease=crease)


def tube(points, radius, material, sides=5, up=(0, 0, 1), closed=False):
    points = np.asarray(points, float)
    n = len(points)
    radius = np.broadcast_to(radius, (n,))
    along = np.roll(points, -1, 0) - np.roll(points, 1, 0) if closed else np.gradient(points, axis=0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    up = min((up, (1., 0, 0), (0, 1., 0), (0, 0, 1.)), key=lambda way: round(np.abs(along @ np.asarray(way, float)).max(), 1))
    side = np.cross(along, up)
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    top = np.cross(side, along)
    ring = polygon(sides, 1, math.pi / sides)
    rings = [points[i] + radius[i] * (ring[:, :1] * side[i] + ring[:, 1:] * top[i]) for i in range(n)]
    loft(rings + rings[:1] if closed else rings, material, not closed, not closed, crease=60)


def spike(base, tip, radius, material='rust', sides=3):
    base, tip = np.asarray(base, float), np.asarray(tip, float)
    way = tip - base
    side = np.cross(way, (0, 0, 1.) if abs(way[2]) < .9 * np.linalg.norm(way) else (0, 1., 0))
    side /= np.linalg.norm(side)
    other = np.cross(way, side) / np.linalg.norm(way)
    ring = [base + radius * (c * side + s * other) for c, s in polygon(sides, 1)]
    put(ring + [tip], [(k, (k + 1) % sides, sides) for k in range(sides)], material, away=(base + tip) / 2, crease=80)


TOWER = np.array([0., 11.])                                                   # where the tower's axis stands


def side(k):
    """Places things against one of the tower's four sides: along it, out from the axis, and up. Side 0 is the front."""
    a = k * math.pi / 2
    turn = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])

    def place(u, v, z):
        return np.array([*(TOWER + turn @ (u, -v)), z])
    return place


def rib(place, u, v, radius, low, high, joints, material='stone', slant=.35, points=5, whole=False):
    """One of the bundled shafts: half round, cut by joints, its top sloped back to the wall. A whole one stands free of the wall."""
    a = np.radians(np.linspace(-105, 105, points))
    outline = np.stack([np.sin(a) * radius, np.cos(a) * radius], 1)

    def ring(z, grow=1.):
        return [place(u + x * grow, v + y * grow, z) for x, y in outline]
    rings = [ring(low)]
    for z in sorted(joints):
        if low + .5 < z < high - .8:
            rings += [ring(z - .06), ring(z, .80), ring(z + .06)]
    rings.append(ring(high))
    rings.append([place(u + x * .72, v + min(y, 0) * .5 + max(y, 0) * .25, high + slant) for x, y in outline])
    loft(rings, material, False, True, around=whole, crease=30)


def storey(half, low, high, material='stone', rows=None, centre=TOWER, top=False):
    """A square wall with rows of points for its shading."""
    global GRIME
    kept, GRIME = GRIME, .34                                                   # the wall behind the ribs is black with soot
    rows = rows or max(2, round((high - low) / 2.5) + 1)
    square = np.array([(-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0)]) * half
    loft([np.c_[square + centre, np.full(8, z)] for z in np.linspace(low, high, rows)], material, False, top)
    GRIME = kept


def cornice(profile, material='stone'):
    """A square moulding of (half width, height), closed by the roof inside it."""
    square = np.array([(-1, -1), (-.33, -1), (.33, -1), (1, -1), (1, -.33), (1, .33), (1, 1), (.33, 1), (-.33, 1), (-1, 1), (-1, .33), (-1, -.33)])
    loft([np.c_[square * h + TOWER, np.full(12, z)] for h, z in profile], material, False, True, crease=25)


def arched_front(place, u0, u1, top, curve, front, back, material):
    """A wall with an opening under a curve, showing its thickness inside the opening. The curve starts and ends at the sill."""
    curve = np.asarray(curve, float)
    n = len(curve)
    widest = [int(np.argmin(curve[:, 0])), n - 1 - int(np.argmax(curve[::-1, 0]))]
    while curve[widest[0] + 1, 0] - curve[widest[0], 0] < 1e-6:
        widest[0] += 1
    while curve[widest[1], 0] - curve[widest[1] - 1, 0] < 1e-6:
        widest[1] -= 1
    points, faces = [], []

    def quad(*corners):
        faces.append(tuple(range(len(points), len(points) + 4)))
        points.extend(place(u, front, z) for u, z in corners)
    for i in range(n - 1):                                                    # beside the opening, then above it
        (a, b), (c, d) = curve[i], curve[i + 1]
        if i < widest[0] or i >= widest[1]:
            edge = u0 if i < widest[0] else u1
            quad((a, b), (c, d), (edge, d), (edge, b))
        else:
            quad((a, b), (c, d), (c, top), (a, top))
    for i, edge in zip(widest, (u0, u1)):
        a, b = curve[i]
        quad((a, b), (edge, b), (edge, top), (a, top))
    ends = [place(u, v, z) for u in (u0, u1) for v, z in ((front, curve[0, 1]), (front, top), (back, top), (back, curve[0, 1]))]
    put(ends, [(0, 1, 2, 3), (4, 5, 6, 7), (1, 2, 6, 5)], material, away=place((u0 + u1) / 2, (front + back) / 2, (curve[0, 1] + top) / 2))
    put(points, faces, material, toward=place((u0 + u1) / 2, front + 500, (curve[0, 1] + top) / 2))
    inside = [place(u, v, z) for v in (front, back) for u, z in curve]
    heart = place(curve[:, 0].mean(), (front + back) / 2, curve[:, 1].min() * .6 + curve[:, 1].max() * .4)
    put(inside, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], material, toward=heart)


def pointed(u, half, sill, spring, apex, steps=6):
    """The outline of a pointed arch."""
    t = np.linspace(0, 1, steps + 1)
    rise = [(half * (1 - s ** 1.7), spring + (apex - spring) * math.sin(s * math.pi / 2) ** .9) for s in t]
    left = [(u - w, z) for w, z in rise]
    right = [(u + w, z) for w, z in rise[::-1][1:]]
    return [(u - half, sill)] + left + right + [(u + half, sill)]


def panes(place, columns, rows, v, tone, inside=lambda u, z: True, gap=.03):
    """Leaded glass: single panes a little apart before a dark sheet. The tone picks the glass, or nothing where it fell out."""
    glass = {}
    for left, right in zip(columns[:-1], columns[1:]):
        z = rows[0] + CHANCE.uniform(0, .4)
        low = rows[0]
        while low < rows[1] - .05:
            z = min(rows[1], z + CHANCE.uniform(.55, 1.15))
            u = (left + right) / 2
            kind = tone(u, (low + z) / 2) if inside(u, (low + z) / 2) else None
            if kind:
                p = glass.setdefault(kind, [])
                p += [place(a, v, b) for a, b in ((left + gap, low + gap), (right - gap, low + gap), (right - gap, z - gap), (left + gap, z - gap))]
            low = z
    for kind, p in glass.items():
        put(p, [(i, i + 1, i + 2, i + 3) for i in range(0, len(p), 4)], kind, toward=place(0, v + 99, 0))
    sheet = [place(a, v - .04, b) for a, b in ((columns[0], rows[0]), (columns[-1], rows[0]), (columns[-1], rows[1]), (columns[0], rows[1]))]
    put(sheet, [(0, 1, 2, 3)], 'stone_dark', toward=place(0, v + 99, 0))


def iron_arch(foot, head, across, wide, deep, steps=16, material='rust', power=1., until=1.):
    """A curved iron rib from its foot, where it stands upright, to its head, where it lies level: a flange over a notched web."""
    foot, head, across = (np.asarray(p, float) for p in (foot, head, across))
    t = np.linspace(0, until, steps + 1) * math.pi / 2
    level = head - foot
    level[2] = 0
    path = foot + np.outer(1 - np.cos(t) ** power, level) + np.outer(np.sin(t), (0, 0, head[2] - foot[2]))
    way = np.gradient(path, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    out = np.cross(across, way)
    if out[steps // 2] @ level > 0:
        out = -out
    w, web = wide / 2, wide * .14
    rings = []
    for i, p in enumerate(path):
        d = deep * (1. if i % 2 else .58)
        section = ((-w, .0), (w, .0), (w, -.12), (web, -.15), (web, -d), (-web, -d), (-web, -.15), (-w, -.12))
        rings.append([p + a * across + b * out[i] for a, b in section])
    loft(rings, material, True, True, crease=30)


# ---------------------------------------------------------------------------------------------------------------------
# The plinth.
# ---------------------------------------------------------------------------------------------------------------------

DECK = 2.4
LEFT, RIGHT, FRONT, BACK = -10.5, 10.5, 0., 22.
ARCHES = (-6.15, 0., 6.15)


def rectangle(step):
    """The outline of the plinth, with points along its sides."""
    out = []
    for a, b in (((LEFT, FRONT), (RIGHT, FRONT)), ((RIGHT, FRONT), (RIGHT, BACK)), ((RIGHT, BACK), (LEFT, BACK)), ((LEFT, BACK), (LEFT, FRONT))):
        n = round(math.dist(a, b) / step)
        out += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    return np.array(out)


def plinth():
    def mould(profile, material='stone', crease=38):
        plan = rectangle(1.3)
        rings = []
        for inset, z in profile:
            p = plan.copy()
            p[:, 0] = np.interp(p[:, 0], (LEFT, RIGHT), (LEFT + inset, RIGHT - inset))
            p[:, 1] = np.interp(p[:, 1], (FRONT, BACK), (FRONT + inset, BACK - inset))
            rings.append(np.c_[p, np.full(len(p), z)])
        loft(rings, material, False, False, crease=crease)
    # The smooth lip that runs all round, and the kerb it carries.
    mould([(.50, 1.98), (.16, 1.98), (.02, 2.04), (-.10, 2.14), (-.14, 2.26), (-.09, 2.39), (.03, 2.47), (.42, 2.52), (.62, 2.50), (.66, 2.36)], crease=50)
    # The deck.
    xs, ys = np.linspace(LEFT + .6, RIGHT - .6, 23), np.linspace(FRONT + .6, BACK - .6, 25)
    points = [(x, y, DECK + .03 * math.sin(x * 2.1 + y) * math.cos(y * 1.7)) for y in ys for x in xs]
    faces = []
    for j in range(24):
        for i in range(22):
            if abs(xs[i]) < 4.6 and abs(xs[i + 1]) < 4.6 and abs(ys[j] - 11) < 4.6 and abs(ys[j + 1] - 11) < 4.6:
                continue
            a = j * 23 + i
            faces.append((a, a + 1, a + 24, a + 23))
    global GRIME
    GRIME = .60
    put(points, faces, 'stone', toward=(0, 11, 1e4))
    GRIME = 1.
    # Sides and back: a base course, then pale slats in a shadowed band between short pilasters.
    for a, b, out in (((RIGHT, FRONT), (RIGHT, BACK), (1, 0)), ((RIGHT, BACK), (LEFT, BACK), (0, 1)), ((LEFT, BACK), (LEFT, FRONT), (-1, 0))):
        a, b, out = (np.array(p, float) for p in (a, b, out))
        way = (b - a) / np.linalg.norm(b - a)
        size = np.linalg.norm(b - a)

        def wall(rows, inset):
            n = round(size / 1.1)
            grid = [[(*(a + way * size * i / n - out * inset), z) for i in range(n + 1)] for z in rows]
            put(grid, [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(len(rows) - 1) for i in range(n)],
                'stone', toward=(*(a + b) / 2 + out * 1e4, 1.))
        wall((.66, 1.3, 2.0), .46)
        base = [(.0, -.3), (.0, .10), (.06, .16), (.06, .58), (.14, .68), (.50, .70)]
        loft([[(*(a + way * d - out * i), z) for i, z in base] for d in np.linspace(0, size, round(size / 1.6))], 'stone', False, False, around=False, crease=30)
        bays = 6
        spacing = (size - 1.7) / bays
        turn = np.array([[way[0], out[0], 0], [way[1], out[1], 0], [0, 0, 1.]])
        for i in range(bays + 1):
            c = a + way * (.85 + spacing * i) - out * .28
            if 0 < i < bays:
                box((*c, 1.36), (.21, .24, .67), 'stone', turn, .05)
                box((*(c + out * .20), 1.36), (.09, .10, .60), 'stone', turn, .03)
            if i < bays:
                slats(a + way * (.85 + spacing * (i + .5)) - out * .36, way, out, spacing / 2 - .15)
    front_wall()
    for x in (LEFT + .55, RIGHT - .55):
        for y in (FRONT + .55, BACK - .55):
            corner_post(x, y)


SLATS = tuple(.86 + .235 * i for i in range(5))


def slats(middle, way, out, half, only=SLATS):
    """Pale rounded slats, one over the other."""
    section = ((-.10, -.085), (.06, -.095), (.135, -.045), (.15, .015), (.10, .070), (-.10, .085))
    for z in only:
        ends = [middle - way * half, middle, middle + way * half]
        loft([[(*(p + out * o), z + h) for o, h in section] for p in ends], 'stone', False, False, crease=50)


def door_curve(half, high, steps=26):
    t = np.linspace(math.pi, 0, steps + 1)
    return np.stack([np.cos(t) * half, np.maximum(np.sin(t), 0) * high], 1)


def front_wall():
    place = lambda x, v, z: np.array([x, -v, z])                              # v counts toward the visitor here
    inner, clear = 2.35, 1.93
    edges = [LEFT, (ARCHES[0] + ARCHES[1]) / 2, (ARCHES[1] + ARCHES[2]) / 2, RIGHT]
    for middle, u0, u1 in zip(ARCHES, edges[:-1], edges[1:]):
        curve = door_curve(inner, clear)
        curve[:, 0] += middle
        arched_front(place, u0, u1, 2.0, curve, -.46, -1.9, 'stone')
        # The eyebrow over the opening: a heavy hood with a rolled front edge.
        section = ((0, -.50), (0, .20), (.10, .34), (.28, .42), (.50, .40), (.74, .26), (.95, .02), (1, -.50))
        inside, outside = door_curve(inner - .02, clear - .02), door_curve(inner + .47, clear + .38)
        flare = np.sin(np.linspace(0, math.pi, len(inside)))
        loft([[(middle + i[0] + (o[0] - i[0]) * s, -v * (.62 + .38 * f), i[1] + (o[1] - i[1]) * s) for s, v in section]
              for i, o, f in zip(inside, outside, flare)], 'stone', True, True, crease=45)
        # Behind it, in the dark: a stone screen, and a closed pair of doors.
        back = [place(middle + x, -1.72, z) for x, z in door_curve(inner + .05, clear + .05)]
        put(back, [tuple(range(len(back)))], 'stone_dark', toward=(middle, -99, 1))
        put([(middle - 2.4, .4, .05), (middle + 2.4, .4, .05), (middle + 2.4, 1.8, .05), (middle - 2.4, 1.8, .05)], [(0, 1, 2, 3)], 'stone', toward=(0, 0, 99))
        box((middle, .55, .02), (2.32, .16, .06), 'stone')
        leaf_top = lambda x: clear * math.sqrt(1 - (x / inner) ** 2) - .10
        for s in (-1, 1):
            widths = np.array([.03, .52, .70, .88, 1.06, 1.26])
            for a, b in zip(widths[:-1], widths[1:]):                         # upright bronze boards, stepped back toward the hinges
                rings = [[(middle + s * u, y, z) for u, y in ((a + .015, 1.72), (a + .015, 1.56), (a + .06, 1.52), (b - .06, 1.52), (b - .015, 1.56), (b - .015, 1.72))]
                         for z in (.05, .9)]
                rings.append([(p[0], p[1], leaf_top(abs(p[0] - middle))) for p in rings[0]])
                loft(rings, 'bronze_worn', False, True, crease=20)
            box((middle + s * .65, 1.51, .24), (.60, .035, .15), 'bronze_worn', chamfer=.02)
            tube([(middle + s * .60, 1.54, .74), (middle + s * .60, 1.43, .78), (middle + s * .60, 1.43, 1.18), (middle + s * .60, 1.54, 1.22)], .022, 'rust', 6)
            for x in (1.45, 1.75, 2.03):                                      # slim shafts of the screen beside the doors
                turned_shaft((middle + s * x, 1.70), [(.11, .05), (.11, leaf_top(x) + .12)], 8, 'stone')
        # The wheel of the great window again, across the seam of the doors.
        seal = [[(middle + r * math.cos(t), y, 1.12 + r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 20, endpoint=False)]
                for r, y in ((.44, 1.55), (.44, 1.45), (.36, 1.43), (.33, 1.49), (.16, 1.49), (.14, 1.44), (.02, 1.40))]
        loft(seal, 'bronze_worn', False, False, crease=30)
        for a in range(-90, 270, 45):
            t = math.radians(a)
            tube([(middle + r * math.cos(t), 1.475, 1.12 + r * math.sin(t)) for r in (.14, .37)], .022, 'rust', 3)
    # Between the arches: slats that die into the hoods, and pilasters.
    for z in SLATS:
        reach = (inner + .30) * math.sqrt(max(0, 1 - (z / (clear + .24)) ** 2))
        stops = [LEFT + .9] + [m + s * reach for m in ARCHES for s in (-1, 1)] + [RIGHT - .9]
        for a, b in zip(stops[::2], stops[1::2]):
            if b - a > .15:
                slats(np.array([(a + b) / 2, .36]), np.array([1., 0]), np.array([0, -1.]), (b - a) / 2, (z,))
    for x in (-3.075, 3.075):
        box((x, .24, 1.0), (.24, .27, 1.02), 'stone', chamfer=.06)
        box((x, .02, 1.05), (.10, .10, .94), 'stone', chamfer=.03)
    for x in (-9.25, 9.25):
        box((x, .24, 1.0), (.20, .25, 1.02), 'stone', chamfer=.05)


def corner_post(x, y):
    """A fluted post that carries a weathered bronze globe in thin hoops."""
    half, flutes = .74, 5
    outline = []
    for a in range(4):
        c, s = round(math.cos(a * math.pi / 2)), round(math.sin(a * math.pi / 2))
        pitch = 2 * (half - .07) / flutes
        for i in range(flutes):
            u = -half + .07 + pitch * i
            for du, v in ((.0, half - .10), (pitch * .22, half), (pitch * .78, half)):
                outline.append((c * (u + du) - s * -v, s * (u + du) + c * -v))
    outline = np.array(outline) + (x, y)
    loft([np.c_[outline, np.full(len(outline), z)] for z in (-.3, 1.0, 2.4, 3.62)], 'stone', False, False, crease=20)
    turned_shaft((x, y), [(1.00, 3.56), (1.13, 3.60), (1.13, 3.76), (.98, 3.82)], 4, 'stone', start=True, crease=20)
    turned_shaft((x, y), [(.62, 3.80), (.46, 3.90), (.36, 3.96), (.40, 4.06), (.46, 4.12)], 12, 'bronze_worn')
    middle, r = np.array([x, y, 4.62]), .65
    a = np.linspace(-math.pi / 2, math.pi / 2, 10)
    loft([np.c_[polygon(16, max(math.cos(t) * r, .004)) + (x, y), np.full(16, middle[2] + math.sin(t) * r)] for t in a], 'bronze_worn', False, False, crease=80)
    t = np.linspace(0, 2 * math.pi, 18, endpoint=False)
    hoop = np.stack([np.cos(t), np.sin(t), 0 * t], 1) * (r + .10)
    for turn in (turned(x=90, z=45), turned(x=90, z=-45), turned(x=14, z=30)):
        tube(hoop @ turn.T + middle, .024, 'rust', 3, up=turn @ (0, 0, 1.), closed=True)
    spike(middle + (0, 0, r), middle + (0, 0, r + .42), .035, sides=4)


# ---------------------------------------------------------------------------------------------------------------------
# The tower.
# ---------------------------------------------------------------------------------------------------------------------

def window_half(z):
    """Half the width of the great window: narrow behind the helmet, wide at the emblem, closing to a point."""
    if z < 13.5:
        s = (z - 7.2) / 6.3
        return 1.15 + 1.45 * math.sin(max(s, 0) * math.pi / 2)
    if z < 18:
        return 2.6
    return 2.6 * max(0, 1 - ((z - 18) / 5.4) ** 1.8)


def great_window(place):
    low, top = 7.2, 23.4
    zs = np.r_[np.linspace(low, 18, 10), np.linspace(18.9, top, 7)]
    curve = [(-window_half(z), z) for z in zs] + [(window_half(z), z) for z in zs[::-1][1:]]
    arched_front(place, -3.05, 3.05, 25.9, curve, 5.55, 4.7, 'stone')
    for grow, v, thick in ((1.06, 5.60, .17), (.97, 5.44, .10)):              # two iron mouldings follow the edge
        tube([place(u * grow, v, z + (grow - 1) * 3 * (z > 18)) for u, z in curve], thick, 'rust', 6, up=place(0, 1, 0) - place(0, 0, 0))
    for i in range(-3, 4):                                                    # shafts that spring from the arch and run up to the roof
        u = i * .80
        foot = 23.75 - .32 * abs(i) if abs(i) < 2 else np.interp(abs(u), (0, 1.6, 2.4), (23.7, 22.4, 20.4)) + .35
        rib(place, u, 5.55, .27, foot, 28.6 - .55 * abs(i), [25.2 + .3 * (i % 2)], slant=.5, whole=True)

    ring, hub = 2.38, 14.9

    def tone(u, z):
        heat = math.exp(-((z - 13) / 6.) ** 2) * (1 - .22 * abs(u))
        pick = CHANCE.random()
        return 'glow_warm' if pick < .08 + .42 * heat else 'glow_ember' if pick < .97 else None
    columns = np.linspace(-2.6, 2.6, 9)
    panes(place, columns, (low, top), 4.86, tone, lambda u, z: abs(u) < window_half(z) + .35 and math.hypot(u, z - hub) > ring - .55)

    # The emblem: a wheel with a hub, two long green eyes under it and rays between them.
    def sector(r0, r1, a0, a1, kind, v=5.0, steps=5):
        a = np.radians(np.linspace(a0, a1, steps + 1))
        p = [place(r * math.cos(t), v, hub + r * math.sin(t)) for r in (r0, r1) for t in a]
        put(p, [(i, i + 1, steps + 2 + i, steps + 1 + i) for i in range(steps)], kind, toward=place(0, 99, hub))
    disc = [place(ring * math.cos(t), 4.96, hub + ring * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 36, endpoint=False)]
    put(disc, [tuple(range(36))], 'stone_dark', toward=place(0, 99, hub))
    marks = [-90, -68, -14, 14, 38, 62, 90, 118, 142, 166, 194, 248, 270]
    for a, b in zip(marks[:-1], marks[1:]):
        eye = (a, b) in ((-68, -14), (194, 248))
        if eye:
            sector(.62, .90, a + 2, b - 2, 'glow_warm')
            sector(.96, 1.78, a + 3, b - 3, 'glow_green')
            sector(1.86, ring - .10, a + 1, b - 1, 'glow_ember')
        else:
            for r0, r1 in ((.62, 1.16), (1.22, 1.72), (1.78, ring - .10)):
                sector(r0, r1, a + 1.6 / r0, b - 1.6 / r0, 'glow_warm' if CHANCE.random() < .45 else 'glow_ember', steps=3)
    up = place(0, 1, 0) - place(0, 0, 0)
    circle = lambda r, v, n: [place(r * math.cos(t), v, hub + r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, n, endpoint=False)]
    tube(circle(ring, 5.10, 36), .13, 'rust', 6, up=up, closed=True)
    tube(circle(.50, 5.14, 16), .12, 'bronze_worn', 6, up=up, closed=True)
    tube(circle(1.75, 5.05, 30), .035, 'rust', 4, up=up, closed=True)
    boss = [[place(r * math.cos(t), v, hub + r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 14, endpoint=False)] for r, v in ((.44, 5.0), (.40, 5.12), (.24, 5.24), (.02, 5.28))]
    loft(boss, 'bronze_worn', False, False, crease=60)
    for a in marks[:-1]:
        t = math.radians(a)
        heavy = a in (-90, -68, -14, 194, 248)
        tube([place(r * math.cos(t), 5.08, hub + r * math.sin(t)) for r in (.5, ring)], .065 if heavy else .035, 'rust', 5, up=up)
    for s in (-1, 1):                                                         # lids over the eyes, and the slit in each
        lid = [(.92, -11), (1.5, -7), (2.05, -13)]
        tube([place(s * r * math.cos(math.radians(a)), 5.12, hub + r * math.sin(math.radians(a))) for r, a in lid], [.05, .10, .05], 'bronze_worn', 5, up=up)
        t = math.radians(-41)
        tube([place(s * r * math.cos(t), 5.06, hub + r * math.sin(t)) for r in (.98, 1.36, 1.76)], [.02, .13, .02], 'stone_dark', 6, up=up)
    # Upright bars above and below the wheel, tied by bands that sag like a chain.
    for u in columns[1:-1:2]:
        wheel = math.sqrt(max(0, ring ** 2 - u ** 2))
        ends = [z for z in zs if window_half(z) > abs(u)]
        for a, b in ((ends[0], hub - wheel), (hub + wheel, ends[-1] + .3)):
            tube([place(u, 4.98, a), place(u, 4.98, b)], .06, 'rust', 5, up=up)
    for z, sag in ((9.0, .35), (10.7, .45), (12.1, .4), (18.4, -.5), (20.0, -.6)):
        w = window_half(z)
        tube([place(w * s, 5.0, z + sag * s * s) for s in np.linspace(-1, 1, 9)], .055, 'rust', 5, up=up)


def lancet(place, u, half, sill, spring, apex, v, glass, top, u0, u1):
    """A tall narrow opening: stained glass, or stone louvres over the dark."""
    curve = pointed(u, half, sill, spring, apex)
    arched_front(place, u0, u1, top, curve, v, v - .5, 'stone')
    if glass:
        def tone(_, z):
            pick = CHANCE.random()
            return 'glow_ember' if pick < .52 else 'glow_warm' if pick < .72 else None
        panes(place, np.linspace(u - half, u + half, 4), (sill, apex), v - .24, tone)
        up = place(0, 1, 0) - place(0, 0, 0)
        for w in (-half / 3, half / 3):
            tube([place(u + w, v - .18, sill), place(u + w, v - .18, apex - .5)], .045, 'rust', 4, up=up)
        for z in np.arange(sill + 1.8, spring + .5, 1.8):
            tube([place(u - half, v - .18, z), place(u + half, v - .18, z)], .045, 'rust', 4, up=up)
        return
    back = [place(u + s * half, v - .46, z) for s, z in ((-1, sill), (1, sill), (1, apex), (-1, apex))]
    put(back, [(0, 1, 2, 3)], 'stone_dark', toward=place(0, 999, 9))
    for z in np.arange(sill + .5, apex - .3, .82):
        section = ((v - .46, .24), (v - .08, -.10), (v - .06, -.20), (v - .46, .06))
        loft([[place(u + s * half, a, z + b) for a, b in section] for s in (-1, 1)], 'stone_dark', False, False, crease=20)


def shaft(place, u, v, radius, low, high, tip, bands=3):
    """The clustered corner of a storey: an eight-sided shaft with bands, that ends in a spiked pinnacle above the roof."""
    x, y, _ = place(u, v, 0)
    profile = [(radius, low)]
    for z in np.linspace(low, high, bands + 2)[1:-1]:
        profile += [(radius, z - .22), (radius * 1.14, z - .14), (radius * 1.14, z + .14), (radius, z + .22)]
    profile += [(radius, high - .5), (radius * 1.28, high - .2), (radius * 1.28, high), (radius * .82, high + .18), (radius * .74, high + .9),
                (radius * .95, high + 1.05), (radius * .60, high + 1.2), (.05, tip)]
    turned_shaft((x, y), profile, 8, 'stone', crease=30)
    crockets((x, y), radius * .60, high + 1.35, tip, 5)


def crockets(centre, radius, low, tip, count):
    """Rows of small iron thorns up a spire."""
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        way = np.array([math.cos(a), math.sin(a)])
        for i in range(count):
            s = (i + .3) / count
            r = radius * (1 - s) * .9
            z = low + (tip - low) * s
            size = .10 + .22 * (1 - s) * min(1, radius * 2.2)
            spike((*(np.array(centre) + way * r), z), (*(np.array(centre) + way * (r + size)), z + size * .75), .035 + .02 * (1 - s))


def parapet(place, u, half, v, top, count, low=DECK):
    """The wall under a window: closely set shafts below a sloped sill."""
    face_ = [place(u - half, v - .10, low), place(u + half, v - .10, low), place(u + half, v - .10, top), place(u - half, v - .10, top)]
    put(face_, [(0, 1, 2, 3)], 'stone', toward=place(u, v + 500, top))
    pitch = 2 * half / count
    for i in range(count):
        rib(place, u - half + pitch * (i + .5), v - .10, pitch * .40, low, top - .5 - .35 * (i % 2), [], slant=.2)
    sill = ((v - .75, .0), (v + .16, .0), (v + .20, .12), (v + .14, .22), (v - .75, .45))
    loft([[place(u + s * half, a, top - .22 + b) for a, b in sill] for s in (-1, 1)], 'stone', True, True, crease=20)


def tower():
    lower, middle, upper = 26.4, 41.0, 51.2
    # First storey: four corner masses round a core, with the bays set back between them.
    storey(4.72, DECK, lower)
    for sx in (-1, 1):
        for sy in (-1, 1):
            storey(1.26, DECK, lower, centre=TOWER + (sx * 4.30, sy * 4.30))
    crowns = (23.6, 25.2, 26.9, 28.4, 27.4)
    for k in range(4):
        place = side(k)
        for s in (-1, 1):
            for i, high in enumerate(crowns):
                if (k, s, i) in ((2, 1, 2), (1, -1, 3)):                      # two shafts have come down
                    high -= 7.3
                rib(place, s * (3.27 + .43 * i), 5.52, .245, DECK, high, [8.2 + 1.1 * (i % 2), 14.6 + .9 * (i % 3), 20.7 - .8 * (i % 2)], whole=high > lower)
            # Stepped blocks lean against the foot of each corner.
            for u, v, w, d, h in ((5.05, 6.05, .42, .55, 7.6), (4.30, 5.98, .40, .46, 5.4), (4.72, 6.42, .34, .40, 4.7), (3.62, 5.92, .33, .36, 4.0), (5.36, 6.50, .30, .30, 3.6)):
                height = h - DECK + (.5 if k % 2 else 0)
                corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
                loft([[place(s * u + a * w * g, v - .1 + b * d * g, DECK + height * t + (.0 if b > 0 else rise)) for a, b in corners]
                      for t, g, rise in ((0, 1.06, 0), (.5, 1, 0), (.93, .97, .12), (1., .80, .34))], 'stone', False, True, crease=20)
        shaft(place, 5.50, 5.50, .60, DECK, 27.6, 33.2)
        if k == 0:
            great_window(place)
            parapet(place, 0, 3.05, 5.45, 6.85, 11)
        else:
            for s in (-1, 1):
                for u in (1.16, 1.56):
                    rib(place, s * u, 5.28, .235, DECK, 27.2 if u < 1.3 else 25.6, [7.1, 13.2 + u, 20.0], whole=u < 1.3)
                storey_pier = [[place(s * a, b, z) for a, b in ((.95, 4.6), (.95, 5.30), (1.78, 5.30), (1.78, 4.6))] for z in np.linspace(DECK, 26.2, 9)]
                loft(storey_pier, 'stone_dark', False, True, around=False)
                lancet(place, s * 2.41, .50, 5.2, 19.4, 21.6, 5.18, False, 26.0, s * 1.76 if s > 0 else -3.06, 3.06 if s > 0 else -1.76)
                parapet(place, s * 2.41, .64, 5.36, 5.05, 3)
            lancet(place, 0, .74, 6.0, 21.0, 23.6, 5.18, True, 26.0, -.97, .97)
            parapet(place, 0, .95, 5.40, 5.85, 5)
    cornice([(4.72, 25.7), (5.42, 25.95), (5.62, 26.15), (5.62, 26.75), (5.48, 26.85), (5.30, 26.85), (5.30, 26.45), (3.4, 26.45)])
    # Second storey.
    storey(3.62, 26.4, 40.72)
    for k in range(4):
        place = side(k)
        for s in (-1, 1):
            for i, high in enumerate((43.4, 42.4, 41.5, 40.3, 38.9, 40.1)):
                rib(place, s * (1.20 + .41 * i), 3.62, .225, 26.4, high - (4.6 if (k, s, i) == (3, 1, 1) else 0), [31.2 + 1.2 * (i % 2), 36.8 - .9 * (i % 3)], whole=high > 40.5)
        shaft(place, 3.66, 3.66, .46, 26.4, 41.6, 46.2, 2)
        lancet(place, 0, .60, 28.2, 36.4, 38.6, 4.02, True, 40.2, -1.0, 1.0)
        parapet(place, 0, 1.0, 4.08, 28.05, 5, 26.4)
    cornice([(3.62, 40.2), (3.84, 40.35), (3.94, 40.55), (3.94, 41.0), (3.80, 41.1), (3.66, 41.1), (3.66, 40.75), (2.2, 40.75)])
    # Third storey.
    storey(2.32, 40.7, 51.0)
    for k in range(4):
        place = side(k)
        for i, u in enumerate((-1.86, -1.46, -1.06, -.66, .66, 1.06, 1.46, 1.86)):
            j = min(i, 7 - i)
            rib(place, u, 2.32, .215, 40.7, (49.0, 50.3, 51.6, 52.8)[j], [45.2 + 1.3 * (j % 2)], whole=j > 0)
        shaft(place, 2.36, 2.36, .34, 40.7, 51.4, 55.0, 2)
        lancet(place, 0, .34, 42.4, 48.6, 50.2, 2.64, True, 51.0, -.48, .48)
        parapet(place, 0, .48, 2.70, 42.25, 3, 40.7)
    cornice([(2.32, 50.6), (2.48, 50.8), (2.48, 51.25), (1.6, 51.3)])
    lantern()


def lantern():
    """The light at the top, under a crown of iron ribs that hold a broken spire."""
    x, y = TOWER
    turned_shaft(TOWER, [(1.95, 51.2), (1.95, 51.9), (1.78, 52.05)], 8, 'stone')
    turned_shaft(TOWER, [(1.36, 51.9), (1.36, 55.3)], 8, 'stone')
    for k in range(8):
        a = math.radians(45 * k)
        place = lambda u, v, z, a=a: np.array([x + math.sin(a) * v + math.cos(a) * u, y - math.cos(a) * v + math.sin(a) * u, z])
        panes(place, np.linspace(-.46, .46, 3), (52.2, 55.0), 1.40, lambda u, z: 'glow_warm' if CHANCE.random() < .7 else 'glow_ember' if CHANCE.random() < .7 else None)
        b = a + math.radians(22.5)
        turned_shaft((x + 1.60 * math.sin(b), y - 1.60 * math.cos(b)), [(.20, 51.9), (.20, 55.3)], 6, 'stone')
    turned_shaft(TOWER, [(1.80, 55.0), (1.98, 55.1), (1.98, 55.4), (1.62, 55.55), (1.62, 55.85), (1.24, 56.0), (1.24, 56.3), (.98, 56.5)], 8, 'stone', start=True, crease=20)
    # The spire, snapped off, with the bars that held it standing out of the break.
    star = np.concatenate([polygon(8, 1, math.pi / 8)[:, None], polygon(8, .80, math.pi / 4)[:, None]], 1).reshape(-1, 2)
    jag = CHANCE.uniform(-.75, .45, 16)
    rings = [np.c_[star * r + TOWER, np.full(16, z)] for r, z in ((.92, 56.3), (.80, 57.6), (.86, 57.7), (.86, 57.9), (.74, 58.0), (.60, 59.4), (.65, 59.5), (.65, 59.66), (.54, 59.8))]
    rings.append(np.c_[star * .45 + TOWER, 60.9 + jag])
    rings.append(np.c_[star * .20 + TOWER, 60.5 + jag * .3])
    loft(rings, 'stone', False, True, crease=25)
    for dx, dy, top, bend in ((.12, .05, 63.4, .10), (-.16, .12, 62.3, -.34), (.02, -.20, 61.9, .26), (.22, -.12, 61.4, .30)):
        tube([(x + dx, y + dy, 60.2), (x + dx, y + dy, 61.0), (x + dx + bend * .4, y + dy + bend * .2, (61 + top) / 2 + .1), (x + dx + bend, y + dy + bend * .6, top)], .035, 'rust', 4)
    for k in range(8):
        a = math.radians(45 * k + 22.5)
        way = np.array([math.sin(a), -math.cos(a), 0])
        across = np.array([math.cos(a), math.sin(a), 0])
        broken = {2: .55, 5: .70}.get(k, 1.)
        foot = np.array([x, y, 51.2]) + way * 2.62
        t = np.linspace(0, broken, 13 if broken == 1 else 9)
        path = [foot + way * (.42 * math.sin(s * math.pi * .55) - 2.42 * max(0, s - .35) ** 1.55 / .65 ** 1.55) + (0, 0, 7.9 * s ** .92) for s in t]
        rings = []
        for i, p in enumerate(path):
            deep = .34 if i % 2 else .22
            slope = np.gradient(np.array(path), axis=0)[i]
            out = np.cross(across, slope) / np.linalg.norm(slope)
            out = out if out @ (way + (0, 0, .6)) > 0 else -out
            rings.append([p + across * a + out * b for a, b in ((-.13, 0), (.13, 0), (.13, -.07), (.04, -.09), (.04, -deep), (-.04, -deep), (-.04, -.09), (-.13, -.07))])
        loft(rings, 'rust', True, True, crease=30)
        if broken > .6:
            i = len(path) // 2
            spike(path[i] + way * .02, path[i] + way * .95 + (0, 0, 1.0), .075, sides=4)


def iron_arches():
    """The great ribs leaping from the edge of the plinth to the tower, and smaller ones on both shoulders."""
    for k in (1, 2, 3):
        place = side(k)
        across = place(1, 0, 0) - place(0, 0, 0)
        for u, high in ((-4.12, 12.4), (-1.36, 14.6), (1.36, 14.6), (4.12, 12.4)):
            foot = place(u, 10.05, DECK + .2)
            iron_arch(foot, place(u, 5.62, high), across, .62, .74, 16)
            turn = np.stack([across, place(0, 1, 0) - place(0, 0, 0), (0, 0, 1)], 1)
            box(foot + (0, 0, .02), (.46, .40, .24), 'stone', turn, .06, False)
            box(foot + (0, 0, .34), (.36, .24, .16), 'rust', turn, .03, False)
            for s in (-1, 1):
                spike(foot + across * s * .37 + turn[:, 1] * .28 + (0, 0, .24), foot + across * s * .37 + turn[:, 1] * .28 + (0, 0, .36), .06, 'rust', 6)
    for k in range(4):
        place = side(k)
        across = place(1, 0, 0) - place(0, 0, 0)
        for u in (-2.45, 2.45):
            iron_arch(place(u, 5.2, 26.5), place(u, 3.72, 34.4), across, .40, .46, 10)
        for u in (-1.26, 1.26):
            iron_arch(place(u, 3.62, 40.8), place(u, 2.42, 47.0), across, .30, .36, 8)


def pinnacles():
    """Thorned spires on eight-sided stone feet at the four corners of the deck."""
    for sx in (-1, 1):
        for y in (3.3, 18.9):
            c = np.array([sx * 8.25, y])
            turned_shaft(c, [(.98, DECK), (.98, 2.75), (.88, 2.85), (.80, 4.0), (.86, 4.12), (.86, 4.3), (.62, 4.42)], 8, 'stone', crease=20)
            turned_shaft(c, [(.58, 4.36), (.50, 5.3), (.53, 5.36), (.53, 5.5), (.46, 5.56), (.02, 12.2)], 8, 'stone_dark', crease=20)
            crockets(c, .46, 5.7, 12.0, 13)
            # Iron petals clasp the spire below its tip.
            for k in range(4):
                a = k * math.pi / 2
                way = np.array([math.cos(a), math.sin(a), 0])
                base = np.array([*c, 0])
                tube([base + way * .22 + (0, 0, 9.0), base + way * .44 + (0, 0, 9.7), base + way * .36 + (0, 0, 10.5), base + way * .05 + (0, 0, 11.7)], [.03, .06, .05, .02], 'rust', 4)


# ---------------------------------------------------------------------------------------------------------------------
# What belongs to the angel but is cut from slabs: the wings and the iron rays behind the helmet.
# ---------------------------------------------------------------------------------------------------------------------

def blade(root, tip, wide, thick, facing, roll):
    """One feather: a stone slab, broader toward its squared end, with a ridge along its face."""
    root, tip, facing = (np.asarray(p, float) for p in (root, tip, facing))
    way = (tip - root) / np.linalg.norm(tip - root)
    flat = np.cross(way, facing)
    flat /= np.linalg.norm(flat)
    front = np.cross(flat, way)
    c, s = math.cos(roll), math.sin(roll)
    flat, front = flat * c + front * s, front * c - flat * s
    w, t = wide / 2, thick / 2
    section = ((-w, -t), (-w, t * .5), (-w * .30, t * 1.9), (w * .88, t * .8), (w, t * .4), (w, -t))
    size = np.linalg.norm(tip - root)
    rings = []
    for along, grow, slim in ((0, .66, .9), (.55, .86, 1.), (1 - .10 / size, 1., 1.), (1, .90, .55)):
        p = root + way * size * along
        rings.append([p + flat * a * grow + front * b * slim for a, b in section])
    loft(rings, 'stone', True, True, crease=20)


def wings():
    """Each wing is an arm that rises beside the window with three rows of blades along it, level at the shoulder, steep at the top."""
    count = 13
    for s in (-1, 1):
        def arm_at(t):
            return np.array([s * (.95 + 2.05 * t ** .8), 1.7 + 2.2 * math.sin(t * math.pi / 2), 4.9 + 8.6 * t ** 1.1])
        for tier, (near, far, lift) in enumerate(((.0, .44, -.30), (.34, .74, -.06), (.64, 1.0, .16))):
            for i in range(count):
                t = (i + (.45 if tier == 1 else 0)) / (count - 1)
                t = min(t, 1.03)
                a = math.radians(-6 + 82 * t ** 1.05)
                size = 5.1 + 1.7 * t + .22 * math.sin(i * 2.4 + tier)
                ray = np.array([s * math.cos(a), .10 * math.cos(a), math.sin(a)])
                root = arm_at(min(t, 1)) + (0, lift, 0)
                wide = (.72 + .62 * far) * (1 + .10 * t)
                blade(root + ray * size * near, root + ray * size * far, wide, .22 + .04 * tier, (0, -1, 0), -s * .24)
        bone = [arm_at(t) + (0, -.42 + .1 * t, 0) for t in np.linspace(-.0, 1, 8)] + [arm_at(1) + np.array([s * .14, -.2, .9])]
        bone[0] = np.array([s * .80, 1.15, 4.7])
        tube(bone, [.66, .62, .56, .50, .45, .41, .38, .36, .14], 'stone', 8)


def rays():
    """Thin iron spikes that stand out behind the crest like a halo."""
    tilt = turned(x=HEAD_TILT).astype(float)
    for i in range(9):
        a = math.radians(-64 + 16 * i)
        way = tilt @ np.array([math.sin(a), .34, math.cos(a)])
        middle = np.array(HEAD_AT) + tilt @ np.array([0, 0, 2.]) * HEAD_SIZE
        spike(middle + way * 1.05, middle + way * (2.05 + (.32 if i % 2 == 0 else 0)), .045, 'rust', 4)


def rubble():
    """What has come down: broken lengths of shaft and slabs lying on the deck."""
    for _ in range(34):
        k = CHANCE.integers(0, 4)
        p = side(k)(CHANCE.uniform(-9, 9), CHANCE.uniform(6.9, 9.4), 0)
        if p[1] < 5.5 and abs(p[0]) < 7 or abs(abs(p[0]) - 8.25) < 1.1 and min(abs(p[1] - 3.3), abs(p[1] - 18.9)) < 1.1 or not .9 < p[1] < 21.1 or abs(p[0]) > 9.6:
            continue
        size = CHANCE.uniform(.10, .34)
        half = (size * CHANCE.uniform(.8, 2.0), size, size * CHANCE.uniform(.4, .8))
        box((p[0], p[1], DECK + half[2] * .7), half, 'stone', turned(*CHANCE.uniform(-16, 16, 2), CHANCE.uniform(0, 360)), .03, False)


# ---------------------------------------------------------------------------------------------------------------------
# Putting it together: one mesh, its dirt and shadow painted on its corners.
# ---------------------------------------------------------------------------------------------------------------------

def noise(x, y):
    """Smooth random numbers from 0 to 1 over a plane."""
    table = np.random.default_rng(5).random((256, 256))
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    f, g = x - i, y - j
    f, g = f * f * (3 - 2 * f), g * g * (3 - 2 * g)
    at = lambda a, b: table[a & 255, b & 255]
    return (at(i, j) * (1 - f) + at(i + 1, j) * f) * (1 - g) + (at(i, j + 1) * (1 - f) + at(i + 1, j + 1) * f) * g


def daylight(points, faces, at, normals, rays=36, reach=7.):
    """How much of the open air each corner sees, from 0 to 1."""
    ground = len(points)
    points = np.concatenate([points, [(-60, -60, 0), (60, -60, 0), (60, 80, 0), (-60, 80, 0)]])
    tree = BVHTree.FromPolygons(points.tolist(), faces.tolist() + [(ground, ground + 1, ground + 2), (ground, ground + 2, ground + 3)])
    k = np.arange(rays) + .5
    z, a = np.sqrt(1 - k / rays), np.pi * (1 + 5 ** .5) * k
    r = np.sqrt(1 - z * z)
    cone = np.stack([r * np.cos(a), r * np.sin(a), z], 1)
    out = np.empty(len(at))
    for i, (p, n) in enumerate(zip(at, normals)):
        side_ = np.cross(n, (0, 0, 1.) if abs(n[2]) < .9 else (1., 0, 0))
        side_ /= np.linalg.norm(side_)
        ways = cone @ np.stack([side_, np.cross(n, side_), n])
        dark = 0.
        for w in ways:
            hit = tree.ray_cast(p, w, reach)[3]
            if hit is not None:
                dark += (1 - hit / reach) ** .6
        out[i] = 1 - dark / rays
    return out


def assemble():
    """One mesh out of all parts, with its own directions, charts in metres and painted corners."""
    names = list(MATERIALS)
    joined = bpy.data.meshes.new('built')
    points, faces, kinds, crease, clean, start = [], [], [], [], [], 0
    for p, f, material, bend, grime in PARTS:
        points.append(p)
        faces += [tuple(i + start for i in q) for q in f]
        kinds += [names.index(material)] * len(f)
        crease += [bend] * len(f)
        clean += [grime * CHANCE.uniform(.90, 1.06)] * len(f)
        start += len(p)
    joined.from_pydata(np.concatenate(points).tolist(), [], faces)
    joined.polygons.foreach_set('material_index', kinds)
    tag = joined.attributes.new('bend', 'FLOAT', 'FACE')
    tag.data.foreach_set('value', np.radians(crease).astype(np.float32))
    joined.attributes.new('clean', 'FLOAT', 'FACE').data.foreach_set('value', np.float32(clean))
    shaped = bmesh.new()
    shaped.from_mesh(joined)
    layer = shaped.faces.layers.float['bend']
    bmesh.ops.dissolve_degenerate(shaped, dist=.002, edges=shaped.edges)
    for edge in shaped.edges:
        edge.smooth = len(edge.link_faces) == 2 and edge.calc_face_angle(0) < min(f[layer] for f in edge.link_faces)
    for f in shaped.faces:
        f.smooth = True
    bmesh.ops.triangulate(shaped, faces=shaped.faces)
    shaped.to_mesh(joined)
    shaped.free()
    count = len(joined.polygons)
    v = np.empty(len(joined.vertices) * 3, np.float32)
    joined.vertices.foreach_get('co', v)
    f = np.empty(count * 3, np.int32)
    joined.polygons.foreach_get('vertices', f)
    n = np.empty(count * 9, np.float32)
    joined.corner_normals.foreach_get('vector', n)
    kind = np.empty(count, np.int32)
    joined.polygons.foreach_get('material_index', kind)
    v, f, n = v.reshape(-1, 3).astype(float), f.reshape(-1, 3), n.reshape(-1, 3, 3).astype(float)
    e = np.stack([np.linalg.norm(v[f[:, (i + 1) % 3]] - v[f[:, i]], axis=1) for i in range(3)], 1)
    area = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1)
    narrow = area / np.maximum(e.max(1), 1e-6)
    worn = np.repeat(np.clip(1.0 - narrow / .16, .12, .95)[:, None], 3, 1)      # small edge faces are rubbed bare
    clean = np.empty(count, np.float32)
    joined.attributes['clean'].data.foreach_get('value', clean)
    print('BUILT', count, flush=True)
    for pv, pf, pn, bulge in angel_parts():
        f = np.concatenate([f, pf + len(v)])
        v = np.concatenate([v, pv])
        n = np.concatenate([n, pn[pf]])
        kind = np.concatenate([kind, np.full(len(pf), names.index('stone'))])
        clean = np.concatenate([clean, np.ones(len(pf))])
        worn = np.concatenate([worn, np.clip(.30 + bulge[pf] * 1.1, 0, 1)])
    seen_from_behind(v, f, kind, names)
    paint(v, f, n, kind, worn, clean, names)


def seen_from_behind(v, f, kind, names):
    """Looks at the building from all round and tells of any face that shows its back: it would be a hole in the game."""
    tree = BVHTree.FromPolygons(v.tolist(), f.tolist())
    chance = np.random.default_rng(3)
    wrong = {}
    for i in range(300000):
        a, h, away = chance.uniform(0, 2 * math.pi), chance.uniform(.5, 75), (60, 22)[i % 2]
        eye = Vector((away * math.cos(a), 11 + away * math.sin(a), h))
        aim = Vector((chance.uniform(-10, 10), chance.uniform(0, 22), chance.uniform(0, 63)))
        way = (aim - eye).normalized()
        at, normal, face_, _ = tree.ray_cast(eye, way)
        if at is not None and normal.dot(way) > .02:
            wrong.setdefault((names[kind[face_]], *(int(round(c / 2) * 2) for c in at)), []).append(face_)
    print('BEHIND', sum(map(len, wrong.values())), sorted(((len(w), k) for k, w in wrong.items()), reverse=True)[:14], flush=True)


def paint(v, f, n, kind, worn, clean, names):
    corners = v[f]
    middle = corners.mean(1, keepdims=True)
    inward = middle - corners
    size = np.linalg.norm(inward, axis=2, keepdims=True)
    at = corners + inward * np.minimum(.12, .10 / np.maximum(size, 1e-6)) + n * .025
    keys = np.concatenate([np.round(corners * 200), np.round(n * 6)], 2).reshape(-1, 6).astype(np.int64)
    _, first, back = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    light = daylight(v, f, at.reshape(-1, 3)[first], n.reshape(-1, 3)[first])[back.ravel()].reshape(-1, 3)
    x, y, z = corners[..., 0], corners[..., 1], corners[..., 2]
    upright = np.clip(1 - np.abs(n[..., 2]) * 1.4, 0, 1)
    along = np.where(np.abs(n[..., 0]) > np.abs(n[..., 1]), y, x)
    streak = noise(along * 2.7 + 40, z * .16 + 9) * .6 + noise(along * 7.1 + 80, z * .33 + 30) * .4
    soot = noise(x * .35 + y * .35 + 100, z * .22 + 50)
    shade = np.clip((light - .10) / .72, 0, 1) ** .9
    shade *= 1 - upright * .42 * np.clip(streak * 1.7 - .45, 0, 1)
    shade *= 1 - .30 * np.clip(soot * 1.8 - .7, 0, 1)
    shade *= 1 - .25 * np.clip(1 - z / 1.1, 0, 1)
    shade *= clean[:, None]
    worn = np.clip(worn * (.35 + .65 * light) + .25 * np.clip(n[..., 2], 0, 1), 0, 1)
    colour = np.stack([shade, worn, light, np.ones_like(shade)], -1)

    mesh = bpy.data.meshes.new('cathedral')
    mesh.from_pydata(v.tolist(), [], f.tolist())
    for name in names:
        mesh.materials.append(plain(name))
    mesh.polygons.foreach_set('material_index', kind)
    mesh.polygons.foreach_set('use_smooth', [True] * len(f))
    main = np.abs(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])).argmax(1)[:, None]
    chart = np.stack([np.where(main == 0, y, x), np.where(main == 2, y, z)], -1)
    mesh.uv_layers.new(name='UVMap').data.foreach_set('uv', chart.astype(np.float32).ravel())
    layer = mesh.color_attributes.new('Color', 'BYTE_COLOR', 'CORNER')
    layer.data.foreach_set('color', colour.astype(np.float32).ravel())
    mesh.normals_split_custom_set(n.reshape(-1, 3).tolist())
    thing = bpy.data.objects.new('cathedral', mesh)
    bpy.context.collection.objects.link(thing)
    print('TRIANGLES', len(f), {name: int((kind == i).sum()) for i, name in enumerate(names)})
    print('BOUNDS', v.min(0).round(2), v.max(0).round(2), flush=True)


def plain(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    surface = m.node_tree.nodes['Principled BSDF']
    surface.inputs['Base Color'].default_value = (*MATERIALS[name], 1)
    surface.inputs['Roughness'].default_value = .85
    if name.startswith('glow'):
        surface.inputs['Emission Color'].default_value = (*MATERIALS[name], 1)
        surface.inputs['Emission Strength'].default_value = 1.1
        surface.inputs['Base Color'].default_value = (*[c * .4 for c in MATERIALS[name]], 1)
    m.use_backface_culling = True
    return m


def export():
    thing = bpy.data.objects['cathedral']
    bpy.ops.object.select_all(action='DESELECT')
    thing.select_set(True)
    bpy.context.view_layer.objects.active = thing
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=SOURCE, compress=True)
    bpy.ops.export_scene.gltf(filepath=MODEL, use_selection=True, export_yup=True, export_vertex_color='ACTIVE', export_all_vertex_colors=True)


# ---------------------------------------------------------------------------------------------------------------------
# Pictures to judge it by. The game's own surfaces are only hinted at: the same colours, dirt and rubbed edges.
# ---------------------------------------------------------------------------------------------------------------------

VIEWS = {  # where to look, from where, lens, size
    'front': ((0, 11, 30), (0, -92, 14), 48, (900, 1300)),
    'three': ((0, 9, 29), (62, -66, 20), 44, (900, 1300)),
    'left': ((0, 11, 30), (-103, 11, 16), 50, (900, 1300)),
    'right': ((0, 11, 30), (103, 11, 16), 50, (900, 1300)),
    'back': ((0, 11, 29), (-40, 100, 26), 47, (900, 1300)),
    'above': ((0, 10, 22), (40, -44, 86), 40, (1100, 1100)),
    'eye': ((.6, 0, 4.9), (3.4, -10.5, 1.7), 24, (1400, 1000)),
    'door': ((-1.2, 0, 1.4), (-3.6, -6.2, 1.7), 24, (1300, 900)),
    'angel': ((0, 1, 7.6), (-5, -21, 7.5), 40, (1400, 1100)),
    'corner': ((-6.5, 6, 5.5), (-19, -9, 5.5), 32, (1300, 1000)),
    'crown': ((0, 11, 50), (26, -30, 44), 60, (900, 1100)),
    'far': ((0, 11, 34), (330, -500, 3), 85, (1300, 800)),
    'night': ((0, 9, 24), (34, -60, 4), 30, (1000, 1200))}


def preview():
    """Stands in for the game's surfaces."""
    for m in bpy.data.objects['cathedral'].data.materials:
        tree = m.node_tree
        surface = tree.nodes['Principled BSDF']
        new, link = tree.nodes.new, tree.links.new
        if not m.name.startswith('glow'):
            paint_, split = new('ShaderNodeVertexColor'), new('ShaderNodeSeparateColor')
            paint_.layer_name = 'Color'
            link(paint_.outputs[0], split.inputs[0])
            place, grain, coarse = new('ShaderNodeNewGeometry'), new('ShaderNodeTexNoise'), new('ShaderNodeTexNoise')
            grain.inputs['Scale'].default_value, grain.inputs['Detail'].default_value = 5., 8
            coarse.inputs['Scale'].default_value, coarse.inputs['Detail'].default_value = 1.1, 6
            link(place.outputs['Position'], grain.inputs['Vector'])
            link(place.outputs['Position'], coarse.inputs['Vector'])

            def sums(kind, a, b):
                node = new('ShaderNodeMath')
                node.operation = kind
                for i, value in enumerate((a, b)):
                    if isinstance(value, (int, float)):
                        node.inputs[i].default_value = value
                    else:
                        link(value, node.inputs[i])
                return node.outputs[0]
            open_ = sums('ADD', .42, sums('MULTIPLY', split.outputs[0], .58))
            broad = sums('ADD', .45, sums('ADD', sums('MULTIPLY', coarse.outputs[0], .6), sums('MULTIPLY', grain.outputs[0], .5)))
            rubbed = sums('ADD', 1, sums('MULTIPLY', split.outputs[1], sums('MULTIPLY', grain.outputs[0], .55)))
            tone, scale = sums('MULTIPLY', sums('MULTIPLY', open_, broad), rubbed), new('ShaderNodeVectorMath')
            scale.operation = 'SCALE'
            scale.inputs[0].default_value = MATERIALS[m.name]
            link(tone, scale.inputs['Scale'])
            link(scale.outputs[0], surface.inputs['Base Color'])
            bump = new('ShaderNodeBump')
            bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = .35, .05
            link(grain.outputs[0], bump.inputs['Height'])
            link(bump.outputs[0], surface.inputs['Normal'])
            if m.name in ('rust', 'bronze_worn'):
                surface.inputs['Metallic'].default_value, surface.inputs['Roughness'].default_value = .3, .6


def pictures(which):
    os.makedirs(PICTURES, exist_ok=True)
    preview()
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.taa_render_samples = 24
    scene.eevee.use_raytracing = True
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 88
    world = bpy.data.worlds.new('sky')
    scene.world = world
    world.use_nodes = True
    sky = world.node_tree.nodes['Background']
    lamp = bpy.data.lights.new('sun', 'SUN')
    sun = bpy.data.objects.new('sun', lamp)
    bpy.context.collection.objects.link(sun)
    lamp.angle = .015
    ground = bpy.data.meshes.new('ground')
    ground.from_pydata([(-900, -900, 0), (900, -900, 0), (900, 900, 0), (-900, 900, 0)], [], [(0, 1, 2, 3)])
    ground.materials.append(bpy.data.materials.new('ground'))
    ground.materials[0].use_nodes = True
    ground.materials[0].node_tree.nodes['Principled BSDF'].inputs[0].default_value = (.17, .135, .10, 1)
    ground.materials[0].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 1
    bpy.context.collection.objects.link(bpy.data.objects.new('ground', ground))
    for name in which:
        look, eye, lens, size = VIEWS[name]
        night = name == 'night'
        sky.inputs[0].default_value, sky.inputs[1].default_value = ((.03, .045, .09, 1), .35) if night else ((.36, .46, .62, 1), .75)
        lamp.energy, lamp.color = (.10, (.6, .7, 1)) if night else (4.2, (1, .92, .80))
        # The back is photographed when the sun has gone round to it.
        sun.rotation_euler = [math.radians(a) for a in ((52, 0, 215) if name in ('back', 'left') else (50, 0, -34))]
        camera = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
        camera.data.lens, camera.data.clip_end = lens, 3000
        camera.location = eye
        camera.rotation_euler = (Vector(look) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
        bpy.context.collection.objects.link(camera)
        scene.camera = camera
        scene.render.resolution_x, scene.render.resolution_y = size
        scene.render.filepath = os.path.join(PICTURES, f'cathedral_{name}.jpg')
        bpy.ops.render.render(write_still=True)


# ==== RUN
bpy.ops.wm.read_factory_settings(use_empty=True)
plinth()
GRIME = .62
tower()
GRIME = 1.
iron_arches()
pinnacles()
GRIME = .80
wings()
GRIME = 1.
rays()
rubble()
assemble()
export()
if 'renders' in ARGUMENTS:
    asked = ARGUMENTS[ARGUMENTS.index('renders') + 1:]
    pictures(asked[0].split(',') if asked else list(VIEWS))
