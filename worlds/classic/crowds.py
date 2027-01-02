"""Lighter plants for where they stand in crowds.

A block holds its own copy of everything in it. Thousands of copies of a rich plant would fill the memory of the game, and left
alone each of them is drawn for itself. So the squares that are loaded at once have a number of triangles for all their crowds
together, and each copy in them gets an equal part of it.

A lighter plant has fewer leaves, and they are flatter and larger. What holds a leaf up stays with it, or it would hang in the air.
"""
from collections import Counter, defaultdict
from dataclasses import replace

import numpy as np

from . import nif
from .thin import thin

CROWD = 400                                     # copies of one model in the loaded squares from which on they are a crowd
BUDGET = 600_000                                # triangles of all crowds in those squares. Even as loose corners they fill two thirds of the memory for blocks
FLOOR = 60                                      # triangles below which no plant is brought: fifteen leaves that show both sides
LARGE = 420                                     # units along the longest side of a plant, six metres. What is larger is looked at for itself
NEAR = .03                                      # how far a surface may move and the box may shrink, as a part of the longest side
TOUCH = .01                                     # how near to each other two blades touch, as a part of the longest side
SPECK = .02                                     # the size below which a blade shows nothing, as a part of the largest blade
GROWN = 1.6                                     # times a leaf may grow at most, to stand for those that left
CUT = 2                                         # the bit, in the second byte of an alpha property, of a picture with holes


def plant(still):
    """Whether a model is made of leaves: cut out of their pictures, or drawn on both sides. Nothing that stops people, and no glass."""
    return not still.bodies and not any(mesh.skin.blend for mesh in still.meshes) and any(_leaves(mesh) for mesh in still.meshes)


def _leaves(mesh):
    if any(kind == 'NiAlphaProperty' and raw[nif.ALPHA + 1] & CUT for kind, _, raw, _ in mesh.skin.props):
        return True
    return len(np.unique(np.sort(_spots(mesh.v)[mesh.t], 1), axis=0)) < .6 * len(mesh.t)


def shares(stand, triangles, beside):
    """How many triangles a copy of each crowded model may have, and the squares where it is a crowd.

    ``stand`` counts the plants of every square, ``triangles`` says what a copy has now, and ``beside`` leads from a square to all
    that are loaded with it. A model that is light enough is left out.
    """
    views, most, where = defaultdict(Counter), {}, defaultdict(set)
    for (x, y), here in stand.items():
        for a, b in beside:
            views[x + a, y + b].update(here)
    for (x, y), here in views.items():
        crowd = {model: many for model, many in here.items() if many >= CROWD}
        for model in crowd:
            share = max(FLOOR, BUDGET // sum(crowd.values()))
            if triangles[model] > share:
                most[model] = min(share, most.get(model, share))
                where[model] |= {(x + a, y + b) for a, b in beside}
    return most, where


def lighter(still, most):
    """A plant with at most ``most`` triangles that is as high and as wide as before. Nothing if its box would not stay.

    All shapes are looked at together, for the leaves of one may hang on the stalks of another.
    """
    many = [len(mesh.t) for mesh in still.meshes]
    first = np.cumsum([0] + [len(mesh.v) for mesh in still.meshes])
    shape = np.repeat(np.arange(len(many)), np.diff(first))
    v = np.concatenate([mesh.v for mesh in still.meshes]).astype('f8')
    t = np.concatenate([mesh.t + start for mesh, start in zip(still.meshes, first)])
    blade = _blades(_spots(np.c_[v, shape]), t)
    blade = np.searchsorted(np.unique(blade[t]), blade)
    chain, holder, at, on = _held(v, t, blade[t[:, 0]])
    whole, t = t, t[~_specks(v, t, blade, chain)[blade[t[:, 0]]]]
    room = [max(1, most * one // sum(many)) for one in many]

    def flatter(t, n, less):
        return _flatter(still.meshes[n], t - first[n], less) + first[n]
    flat = [flatter(t[shape[t[:, 0]] == n], n, less) for n, less in enumerate(room)]
    # A thin stalk may be flattened away. One that holds others comes back, and is made flatter for itself.
    for one in np.setdiff1d(holder[np.unique(blade[t])], [-1, *blade[np.concatenate(flat)[:, 0]]]):
        stalk = whole[blade[whole[:, 0]] == one]
        flat.append(flatter(stalk, shape[stalk[0, 0]], max(1, most * len(stalk) // sum(many))))
    flat = np.concatenate(flat)
    kept = _kept(v, flat, blade, shape, chain, room, most)
    if not kept.any():
        return None
    t = flat[kept[blade[flat[:, 0]]]]
    v = _placed(v, t, blade, chain, holder, at, on, (_area(v, whole).sum() / _area(v, t).sum()) ** .5)
    parts = [(mesh, v[start:end], t[shape[t[:, 0]] == n] - start) for n, (mesh, start, end) in enumerate(zip(still.meshes, first, first[1:]))]
    made = nif.Still([_cut(*part) for part in parts if len(part[2])], {})
    before, after = box(still), box(made)
    return made if np.abs(after - before).max() <= NEAR * np.ptp(before, axis=0).max() else None


def box(still):
    """The lowest and the highest corner of a model."""
    return np.array([np.min([mesh.v.min(0) for mesh in still.meshes], 0), np.max([mesh.v.max(0) for mesh in still.meshes], 0)])


def _spots(v):
    """The same number for all corners at one place, which is as wide as it is for ``thin``."""
    return np.unique(np.round(v * 50.), axis=0, return_inverse=True)[1].reshape(-1)


def _area(v, t):
    return np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1)


def _flatter(mesh, t, most):
    """Some triangles of one shape, with fewer of them where a leaf is nearly flat."""
    colours = np.ones((len(mesh.v), 4)) if mesh.c is None else mesh.c
    return thin([(mesh.v, mesh.n, mesh.uv, colours, t)], most, most=NEAR * float(np.ptp(mesh.v, axis=0).max()), index=True) if len(t) else t


def _cut(mesh, v, t):
    """What is left of one shape. Each corner keeps its picture, its light and its colour."""
    used, again = np.unique(t, return_inverse=True)
    return replace(mesh, v=v[used].astype('f4'), n=mesh.n[used], uv=mesh.uv[used], c=None if mesh.c is None else mesh.c[used],
                   t=again.reshape(-1, 3).astype('i4'), ways=mesh.ways and tuple(way[used] for way in mesh.ways))


def _blades(spots, t):
    """The blade each corner belongs to. A blade is whatever hangs together."""
    corners, blade = spots[t], np.arange(spots.max() + 1)
    while True:
        before, low = blade.copy(), blade[corners].min(1)
        for side in range(3):
            np.minimum.at(blade, corners[:, side], low)
        blade = blade[blade]
        if (blade == before).all():
            return blade[spots]


def _closest(points, corners):
    """The place on each triangle that is nearest to each point."""
    dot = lambda one, other: np.einsum('ij,ij->i', one, other)
    a, b, c = (corners[:, side] for side in range(3))
    normal = np.cross(b - a, c - a)
    size = dot(normal, normal)
    best, least, inside = np.empty_like(points), np.full(len(points), np.inf), size > 1e-12
    for start, end in ((a, b), (b, c), (c, a)):
        way, off = end - start, points - start
        edge = start + way * np.clip(dot(off, way) / np.maximum(dot(way, way), 1e-12), 0, 1)[:, None]
        away = dot(points - edge, points - edge)
        best, least = np.where((away < least)[:, None], edge, best), np.minimum(away, least)
        inside &= dot(np.cross(way, off), normal) >= 0
    return np.where(inside[:, None], points - normal * (dot(points - a, normal) / np.maximum(size, 1e-12))[:, None], best)


def _meet(one, other):
    """Where the triangles of each pair come nearest to each other: a point on both. Going to and fro between them leads there."""
    there = (np.maximum(one.min(1), other.min(1)) + np.minimum(one.max(1), other.max(1))) / 2
    for _ in range(8):
        here = _closest(there, one)
        there = _closest(here, other)
    return here, there


def _held(v, t, blade):
    """What holds each blade: the ground, or the next blade on its way down. That way leads over blades that touch, and over few of
    them. Where a blade floats it is the way with the least air in it, so that the nearest blade holds it.

    ``chain`` has a row for each blade with all that carry it, itself among them. ``holder`` is the next of them, or -1 for the
    ground. The blade is held ``at`` a place of its own, ``on`` a place of its holder.
    """
    low, high, count = v[t].min(1), v[t].max(1), blade.max() + 1
    size = np.ptp(v, axis=0).max()
    touch = TOUCH * size
    foot = np.full(count, np.inf)
    np.minimum.at(foot, blade, low[:, 2])
    new = foot <= foot.min() + NEAR * size
    free, chain, holder = ~new, np.eye(count, dtype=bool), np.full(count, -1)
    way, pair = np.where(new, 0, np.inf), np.zeros((count, 2), int)
    while free.any():
        mine, other = np.flatnonzero(free[blade]), np.flatnonzero(new[blade])
        # Two triangles are as far apart as their boxes, or farther. It is worked out only for those that may touch.
        apart = sum(np.maximum(0, np.maximum(low[mine, side, None] - high[other, side], low[other, side] - high[mine, side, None])) ** 2 for side in range(3)) ** .5
        a, b = np.nonzero(apart <= touch)
        if len(a):
            here, there = _meet(v[t[mine[a]]], v[t[other[b]]])
            apart[a, b] = np.linalg.norm(here - there, axis=1)
        ways = way[blade[other]] + np.where(apart <= touch, (touch + apart) / 100, apart)       # all touches together are less than any air
        best = ways.argmin(1)
        ways = ways.min(1)
        for one in np.flatnonzero(ways < way[blade[mine]]):
            if ways[one] < way[blade[mine[one]]]:
                way[blade[mine[one]]], pair[blade[mine[one]]] = ways[one], (mine[one], other[best[one]])
        new = free & (way < way[free].min() + touch / 100)         # no other way to these can be shorter
        holder[new] = blade[pair[new, 1]]
        chain[new] |= chain[holder[new]]
        free &= ~new
    return chain, holder, *_meet(v[t[pair[:, 0]]], v[t[pair[:, 1]]])


def _specks(v, t, blade, chain):
    """The blades that are too small to be seen and carry nothing larger."""
    low, high = np.full((len(chain), 3), np.inf), np.full((len(chain), 3), -np.inf)
    np.minimum.at(low, blade[t], v[t])
    np.maximum.at(high, blade[t], v[t])
    size = (high - low).max(1)
    return ~chain[size >= SPECK * size.max()].any(0)


def _kept(v, t, blade, shape, chain, room, most):
    """The blades that stay, each with all that carry it: those that reach furthest to each side, the highest first, and then large
    ones far from the others. Each shape has ``room`` for blades of its own, and all together have ``most`` triangles."""
    used, mine, count, size = np.unique(t), blade[t[:, 0]], len(chain), np.ptp(v, axis=0).max()
    middle = np.stack([np.bincount(blade[used], v[used, side], count) for side in range(3)], 1) / np.maximum(np.bincount(blade[used], minlength=count), 1)[:, None]
    many, area = np.bincount(mine, minlength=count), np.bincount(mine, _area(v, t), count)
    shapes, kept = [(n, np.isin(np.arange(count), blade[used[shape[used] == n]])) for n in np.unique(shape[used])], np.zeros(count, bool)
    for own in (many > 0, *(own for _, own in shapes)):
        for side in (2, 1, 0):
            for way in (1, -1):
                reach, more = np.full(count, -np.inf), chain | kept
                np.maximum.at(reach, blade[used], way * v[used, side])
                reach[~own | (more @ many > most)] = -np.inf
                # Of those that reach nearly as far, the one that needs fewest others to carry it.
                reach[reach < reach.max() - NEAR * size] = -np.inf
                if reach.max() > -np.inf:
                    kept |= chain[(reach - size * (more.sum(1) + kept)).argmax()]
    for n, own in shapes:
        while True:
            more = chain | kept
            fits = own & ~kept & (more @ many <= most) & (more @ (many * own) <= room[n])
            apart = np.linalg.norm(middle[:, None] - middle[kept & own], axis=2).min(1, initial=size)
            score = np.where(fits, (apart + 1) * area, 0)          # one unit more, for leaves that cross in one place
            if not score.any():
                break
            kept |= chain[score.argmax()]
    return kept


def _placed(v, t, blade, chain, holder, at, on, times):
    """Each blade goes back to where it is held, for it and its holder became flatter, and grows from there as far as the box has
    room for it. What stands on the ground or carries others keeps its size."""
    low, high, made, mine = v.min(0), v.max(0), v.copy(), blade[t[:, 0]]
    carries = np.isin(np.arange(len(chain)), holder[np.unique(mine)])

    def nearest(point, one):
        found = _closest(np.tile(point, ((mine == one).sum(), 1)), made[t[mine == one]])
        return found[np.linalg.norm(found - point, axis=1).argmin()]
    for one in sorted(np.unique(mine), key=lambda one: chain[one].sum()):
        if (by := holder[one]) < 0:
            continue
        gap = at[one] - on[one]
        gap *= np.linalg.norm(gap) > TOUCH * np.ptp(v, axis=0).max()
        root = nearest(at[one], one)
        place = nearest(root - gap, by) + gap
        used = np.unique(t[mine == one])
        off = v[used] - root
        space = np.where(off > 0, high - place, place - low) / np.maximum(np.abs(off), .01)
        grown = 1 if carries[one] else np.clip(space.min(), 1, min(GROWN, max(1, times)))
        made[used] = np.clip(place + off * grown, low, high)
    return made
