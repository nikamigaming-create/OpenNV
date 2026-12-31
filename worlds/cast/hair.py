"""Hair as the game draws it: thin bent strips with painted strands, laid over the skin lock by lock."""
from dataclasses import dataclass

import numpy as np

from .piece import Piece, smooth, unit

KINDS = 8                                       # locks side by side in the picture
STEPS = 7                                       # places along a lock
SIDE = 1024


@dataclass
class Lock:
    """How the hair of one region falls. Lengths are metres."""
    length: tuple
    width: tuple
    lift: float                                 # how far the middle of a lock stands off the skin
    ends: float                                 # and how far its tip does
    ragged: float = .25                         # how much neighbours differ in direction
    hangs: bool = False                         # whether it falls freely once it has left the skin


class Ground:
    """The skin that hair grows on."""

    def __init__(self, piece):
        first = np.unique(piece.own, return_index=True)[1]
        self.first, self.points, self.normals = first, piece.points[first], piece.normals[first]
        self.moves = {name: move[first] for name, move in piece.moves.items()}

    def near(self, places, count=6):
        """For each place the closest points of the skin and their shares."""
        chosen, shares = [], []
        for part in np.array_split(places, max(1, len(places) // 400)):
            far = ((part[:, None] - self.points[None]) ** 2).sum(-1)
            some = np.argpartition(far, count, axis=1)[:, :count]
            share = 1 / (np.take_along_axis(far, some, 1) + 1e-6)
            chosen.append(some)
            shares.append(share / share.sum(1, keepdims=True))
        return np.concatenate(chosen), np.concatenate(shares)

    def said(self, values, near):
        some, shares = near
        return np.einsum('nk,nkc->nc', shares, values[some])


def roots(piece, mask, many, chance):
    """Places on the skin where hair grows, evenly strewn. ``mask`` says how thickly, for each point of the piece."""
    a, b, c = (piece.points[piece.faces[:, k]] for k in range(3))
    share = np.linalg.norm(np.cross(b - a, c - a), axis=1) * mask[piece.faces].mean(1)
    face = chance.choice(len(share), many * 5, p=share / share.sum())
    u, v = chance.random((2, len(face)))
    turned = u + v > 1
    u[turned], v[turned] = 1 - u[turned], 1 - v[turned]
    places = a[face] + u[:, None] * (b - a)[face] + v[:, None] * (c - a)[face]
    return apart(places, many)


def apart(places, many):
    """The ``many`` places that keep the greatest distance from each other."""
    kept, far = [0], np.linalg.norm(places - places[0], axis=1)
    for _ in range(many - 1):
        kept.append(int(far.argmax()))
        far = np.minimum(far, np.linalg.norm(places - places[kept[-1]], axis=1))
    return places[kept]


def comb(ground, places, way, lock, chance):
    """Lets a lock grow from each place. ``way``: the direction hair falls in at a place. Answers the middle lines and
    the skin's outward direction beside them."""
    many = len(places)
    stride = (chance.uniform(*lock.length, many) / (STEPS - 1))[:, None]
    turn, loose = chance.normal(0, lock.ragged, many)[:, None], chance.uniform(.7, 1.25, many)
    at, lines, outs = places, [], []
    for t in np.linspace(0, 1, STEPS):
        near = ground.near(at)
        skin, out = ground.said(ground.points, near), unit(ground.said(ground.normals, near))
        far = ((at - skin) * out).sum(1)
        off = .0006 + loose * (lock.lift * np.sin(np.pi * min(t * 1.6, 1) / 2) * (1 - t) + lock.ends * t ** 1.5)
        at = at + ((np.maximum(far, off) if lock.hangs else off) - far)[:, None] * out
        lines.append(at)
        outs.append(out)
        ahead = way(at)
        ahead = ahead + np.cross(out, ahead) * turn * (.4 + t)
        inwards = (ahead * out).sum(1)[:, None]
        ahead = unit(ahead - (np.minimum(inwards, 0) if lock.hangs else inwards) * out)
        at = at + ahead * stride
    return np.stack(lines, 1), np.stack(outs, 1)


def strips(lines, outs, lock, chance):
    """Bent strips along the lines, three points across, narrow at the root and shut at the tip."""
    many = len(lines)
    wide = chance.uniform(*lock.width, many)[:, None, None]
    t = np.linspace(0, 1, STEPS)[None, :, None]
    along = unit(np.gradient(lines, axis=1))
    across = unit(np.cross(along, outs))
    up = unit(np.cross(across, along))
    shape = wide * (.65 + .35 * np.sin(np.pi * np.minimum(t * 1.3, 1) * .5)) * (1 - .35 * smooth((t - .6) / .4))
    points = np.stack([lines + across * shape * side * .5 + up * shape * (.16 * (1 - side * side)) for side in (-1, 0, 1)], 2)
    normals = np.stack([unit(outs * .75 + up * .25 + across * side * .45) for side in (-1, 0, 1)], 2)
    kind = chance.integers(0, KINDS, many)
    mirrored = chance.random(many) < .5
    u = np.array([.03, .5, .97])[None, :]
    u = (kind[:, None] + np.where(mirrored[:, None], 1 - u, u)) / KINDS
    uv = np.stack([np.broadcast_to(u[:, None], (many, STEPS, 3)), np.broadcast_to(1 - t * .98 - .01, (many, STEPS, 3))], -1)
    cell = np.arange(many * STEPS * 3).reshape(many, STEPS, 3)
    a, b, c, d = cell[:, :-1, :-1], cell[:, :-1, 1:], cell[:, 1:, :-1], cell[:, 1:, 1:]
    faces = np.stack([np.stack([a, c, b], -1), np.stack([b, c, d], -1)], -2).reshape(-1, 3)
    piece = Piece(points.reshape(-1, 3), uv.reshape(-1, 2), faces, np.arange(cell.size), normals=normals.reshape(-1, 3))
    one = piece.faces[0]
    turned = np.dot(np.cross(*(piece.points[one[1:]] - piece.points[one[0]])), piece.normals[one[0]]) < 0
    piece.faces = piece.faces[:, ::-1] if turned else piece.faces
    return piece


def carried(piece, ground, count):
    """Hair on a face goes where the skin at its root goes. ``count``: points that share one root."""
    near = ground.near(piece.points[1::count])
    for name, move in ground.moves.items():
        piece.moves[name] = np.repeat(ground.said(move, near), count, 0)
    return piece


def strands(seed, thin=1.):
    """The picture of eight locks: grey as light, and how solid each dot is. The root is on top."""
    chance = np.random.default_rng(seed)
    wide = SIDE // KINDS
    light, solid, high = (np.zeros((SIDE, SIDE)) for _ in range(3))
    down = np.arange(SIDE) / SIDE
    columns = np.arange(SIDE)
    for kind in range(KINDS):
        middle, tone = (kind + .5) * wide, .80 + .2 * chance.random()
        order = np.sort(chance.random(150))                   # the last strands lie on top
        for depth in order:
            start = np.clip(chance.normal(0, .21), -.44, .44) * wide
            gather = chance.uniform(.25, .75)
            bend = chance.normal(0, .06) * wide
            way = middle + start * (1 - gather * down ** 1.6) + bend * np.sin(down * np.pi * chance.uniform(.7, 1.7)) * down
            end = chance.uniform(.45, .99) * (1 - .5 * (abs(start) / wide) ** 1.3)
            thick = chance.uniform(1.0, 2.0) * thin * np.clip((end - down) / .22, 0, 1) ** .6
            own = tone * (.45 + .55 * depth) * chance.uniform(.8, 1.12) * (.72 + .33 * smooth(down / .5))
            low = max(0, int(way.min()) - 4)
            some = columns[low:int(way.max()) + 5]
            cover = np.clip(thick[:, None] * .5 + .5 - np.abs(some[None] - way[:, None]), 0, 1)
            part = slice(low, low + len(some))
            light[:, part] = light[:, part] * (1 - cover) + own[:, None] * cover
            high[:, part] = high[:, part] * (1 - cover) + depth * cover
            solid[:, part] = np.maximum(solid[:, part], cover)
    solid *= smooth(down / .03)[:, None] * .15 + .85
    # Under the gaps lies the shade of the lock, or light seams would show between the strands.
    filled = light + (1 - np.minimum(solid * 1.5, 1)) * .5
    slope = -np.gradient(high, axis=1) * 2.2
    bumps = unit(np.dstack([slope, np.zeros_like(slope), np.ones_like(slope)])) * .5 + .5
    return filled, solid, bumps
