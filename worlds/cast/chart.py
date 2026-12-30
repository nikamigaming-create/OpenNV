"""Paints the picture of a surface in true measures: every dot of it knows where on the body it lies."""
from functools import cached_property

import numpy as np

from .piece import smooth, unit


def grown(values, there, steps):
    """Carries the edge of what is painted outwards, so that no seam shows the empty ground beside it."""
    values, there = values.copy(), there.copy()
    for _ in range(steps):
        total, count = np.zeros_like(values), np.zeros(there.shape)
        for axis in (0, 1):
            for way in (1, -1):
                near = np.roll(there, way, axis)
                total += np.where(near[..., None], np.roll(values, way, axis), 0)
                count += near
        fresh = ~there & (count > 0)
        values[fresh] = total[fresh] / count[fresh][:, None]
        there |= fresh
    return values


class Chart:
    """The picture of one piece. Lists of dots, not squares: only dots that lie on the piece are painted."""

    def __init__(self, piece, side):
        self.piece, self.side = piece, side
        self.there = np.zeros((side, side), bool)
        self._face = np.zeros((side, side), int)
        self._share = np.zeros((side, side, 3))
        spots = np.c_[piece.uv[:, 0], 1 - piece.uv[:, 1]] * side - .5
        for number, face in enumerate(piece.faces):
            self._fill(number, spots[face])
        self.at = np.nonzero(self.there)
        self.place, self.normal = self.spread(piece.points), unit(self.spread(piece.normals))

    def _fill(self, number, corners):
        low = np.maximum(np.floor(corners.min(0)).astype(int), 0)
        high = np.minimum(np.ceil(corners.max(0)).astype(int) + 1, self.side)
        (ax, ay), (bx, by), (cx, cy) = corners
        area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(area) < 1e-9:
            return
        x, y = np.meshgrid(np.arange(low[0], high[0]), np.arange(low[1], high[1]))
        second = ((x - ax) * (cy - ay) - (cx - ax) * (y - ay)) / area
        third = ((bx - ax) * (y - ay) - (x - ax) * (by - ay)) / area
        shares = np.stack([1 - second - third, second, third], -1)
        inside = shares.min(-1) >= -1e-6
        rows, columns = y[inside], x[inside]
        self.there[rows, columns] = True
        self._face[rows, columns] = number
        self._share[rows, columns] = shares[inside]

    def spread(self, values):
        """What each point of the piece says, for every dot between the points."""
        near = values[self.piece.faces[self._face[self.at]]]
        return np.einsum('nk,nk...->n...', self._share[self.at], near)

    def picture(self, values):
        """The dots as a picture, with their edges carried outwards."""
        values = values.reshape(len(values), -1)
        whole = np.zeros((self.side, self.side, values.shape[1]))
        whole[self.at] = values
        return grown(whole, self.there, 12)

    @cached_property
    def _ways(self):
        """How far one dot is, across and down the picture, in metres."""
        place = self.picture(self.place)
        return [np.maximum(np.linalg.norm(np.gradient(place, axis=axis), axis=-1), 1e-6) for axis in (1, 0)]

    def bumps(self, height):
        """The normal picture of a height in metres, the way the game reads it: green points down the picture."""
        whole = self.picture(height)[..., 0]
        across, down = (-np.gradient(whole, axis=axis) / way for axis, way in zip((1, 0), self._ways))
        return grown(unit(np.dstack([across, down, np.ones_like(across)])), self.there, 0) * .5 + .5


def noise(place, step, seed):
    """Smooth chance in space between -1 and 1, one hill to every ``step`` metres."""
    at = place / step + seed * 17.31
    low = np.floor(at).astype(np.int64)
    part = smooth(at - low)
    total = 0
    for corner in np.ndindex(2, 2, 2):
        cell = low + corner
        mixed = (cell[:, 0] * 73856093 ^ cell[:, 1] * 19349663 ^ cell[:, 2] * 83492791 ^ seed * 2654435761) & 0xffffffff
        mixed = (mixed ^ mixed >> 15) * 2246822519 & 0xffffffff
        mixed = (mixed ^ mixed >> 13) * 3266489917 & 0xffffffff
        value = (mixed ^ mixed >> 16) / 0x7fffffff - 1
        total = total + value * np.prod(np.where(np.array(corner), part, 1 - part), 1)
    return total


def dots(place, step, seed, size):
    """1 in the middle of spots strewn by chance, 0 outside them: pores, freckles, stubble. ``size`` is a part of ``step``."""
    at = place / step + seed * 9.7
    low = np.floor(at).astype(np.int64)
    best = np.full(len(place), 9.)
    for corner in np.ndindex(3, 3, 3):
        cell = low + np.array(corner) - 1
        mixed = (cell[:, 0] * 73856093 ^ cell[:, 1] * 19349663 ^ cell[:, 2] * 83492791 ^ seed * 2654435761) & 0xffffffff
        spot = []
        for k in range(3):
            mixed = (mixed ^ mixed >> 15) * 2246822519 + k * 977 & 0xffffffff
            mixed ^= mixed >> 13
            spot.append((mixed & 0xffff) / 0xffff)
        best = np.minimum(best, np.linalg.norm(cell + np.stack(spot, 1) - at, axis=1))
    return smooth(1 - best / size)


def line(flat, corners, width, taper=True):
    """1 on a drawn line and 0 beside it. ``flat``: where the dots lie, seen from the front. The ends run out."""
    corners = np.asarray(corners, float)
    lengths = np.linalg.norm(np.diff(corners, axis=0), axis=1)
    out = np.zeros(len(flat))
    near = ((flat > corners.min(0) - 3 * width) & (flat < corners.max(0) + 3 * width)).all(1)
    some = flat[near]
    best, along = np.full(len(some), 9.), np.zeros(len(some))
    for k, (a, b) in enumerate(zip(corners[:-1], corners[1:])):
        t = np.clip(((some - a) @ (b - a)) / lengths[k] ** 2, 0, 1)
        far = np.linalg.norm(some - a - t[:, None] * (b - a), axis=1)
        closer = far < best
        best[closer] = far[closer]
        along[closer] = (lengths[:k].sum() + t[closer] * lengths[k]) / lengths.sum()
    strength = np.exp(-(best / width) ** 2)
    out[near] = strength * (np.sin(np.pi * np.clip(along, .02, .98)) ** .5 if taper else 1)
    return out


def curved(corners, count=24):
    """A soft line through a few corners."""
    corners = np.asarray(corners, float)
    t = np.linspace(0, len(corners) - 1, count)
    k = np.clip(t.astype(int), 0, len(corners) - 2)
    f = (t - k)[:, None]
    ends = np.vstack([2 * corners[0] - corners[1], corners, 2 * corners[-1] - corners[-2]])
    a, b, c, d = (ends[k + n] for n in range(4))
    return .5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f ** 2 + (3 * b - a - 3 * c + d) * f ** 3)


def hollows(piece, rounds):
    """How deep each point lies between its neighbours, in metres: above 0 in a crease, below on an edge."""
    count = piece.own.max() + 1
    points = np.zeros((count, 3))
    points[piece.own] = piece.points
    normals = np.zeros((count, 3))
    normals[piece.own] = piece.normals
    f = piece.own[piece.faces]
    pairs = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    pairs = np.concatenate([pairs, pairs[:, ::-1]])
    many = np.maximum(np.bincount(pairs[:, 0], minlength=count), 1)[:, None]
    even = points.copy()
    for _ in range(rounds):
        total = np.zeros_like(even)
        np.add.at(total, pairs[:, 0], even[pairs[:, 1]])
        even = total / many
    return ((even - points) * normals).sum(1)[piece.own]
