"""A survey grid, then thirds in both dimensions at every closer range.

Columns A, B, C run from west to east and rows 1, 2, 3 from south to north.
For example, B2.a1.c3 is the northeast of the southwest of B2.
"""
import hashlib
import re
from string import ascii_uppercase

import numpy as np

PARTS = 3


class Grid:
    def __init__(self, low, high, side):
        self.low = np.array(low[:2], float)
        extent = np.array(high[:2], float) - self.low
        if not np.isfinite(side) or side <= 0 or not np.isfinite(extent).all() or np.any(extent <= 0):
            raise ValueError('A finite, positive survey area and side are required')
        self.many = np.maximum(1, np.round(extent / side)).astype(int)
        self.wide = extent / self.many

    def names(self):
        """All of them, each beside the last: a long way in one jump leaves the ground undrawn."""
        return [self.name(column, row) for row in range(self.many[1]) for column in (range(self.many[0]) if row % 2 == 0 else reversed(range(self.many[0])))]

    def name(self, column, row):
        if not (0 <= column < self.many[0] and 0 <= row < self.many[1]):
            raise ValueError('Square outside the survey')
        letters = ''
        while column >= 0:
            column, digit = divmod(column, 26)
            letters = ascii_uppercase[digit] + letters
            column -= 1
        return f'{letters}{row + 1}'

    def of(self, place, depth=0):
        """The name of the square a place lies in. What lies outside belongs to the nearest."""
        point = np.array(place[:2], float)
        if not np.isfinite(point).all() or depth < 0:
            raise ValueError('Invalid survey point or depth')
        column, row = np.clip(np.floor((point - self.low) / self.wide), 0, self.many - 1).astype(int)
        name = self.name(column, row)
        for _ in range(depth):
            low, high = self.corners(name)
            i, j = np.clip(np.floor((point - low) * PARTS / (high - low)), 0, PARTS - 1).astype(int)
            name += f'.{"abc"[i]}{j + 1}'
        return name

    def corners(self, name):
        if not re.fullmatch(r'[A-Z]+[1-9][0-9]*(?:\.[abc][123])*', name):
            raise ValueError(f'Invalid square {name!r}')
        root, *path = name.split('.')
        letters = root.rstrip('0123456789')
        column = 0
        for letter in letters:
            column = column * 26 + ascii_uppercase.index(letter) + 1
        row = int(root[len(letters):])
        if column > self.many[0] or row > self.many[1]:
            raise ValueError(f'Square outside the survey: {name}')
        low = self.low + self.wide * (column - 1, row - 1)
        size = self.wide
        for east, north in path:
            size = size / PARTS
            low = low + size * ('abc'.index(east), int(north) - 1)
        return low, low + size

    def parts(self, name):
        """Its nine parts, a to c and 1 to 3 in the same way: name and corners."""
        low, high = self.corners(name)
        size = (high - low) / PARTS
        for row in range(PARTS):
            for column in range(PARTS):
                first = low + size * (column, row)
                yield f'{"abc"[column]}{row + 1}', first, first + size

    def descend(self, name, depth=2):
        """Yield the parent, children and grandchildren without constructing a country-sized list."""
        if depth < 0:
            raise ValueError('Negative survey depth')
        yield name, *self.corners(name)
        if depth:
            for part, _, _ in self.parts(name):
                yield from self.descend(name + '.' + part, depth - 1)


def digest(scene, low, high):
    """Changes when anything in a square does."""
    said = []
    for thing in scene.things:
        if thing.low is None:
            inside = ((thing.place[:2] >= low) & (thing.place[:2] < high)).all()
        else:
            inside = ((thing.high[:2] >= low) & (thing.low[:2] < high)).all()
        if inside:
            said.append((thing.base, *np.round(thing.place, 1).tolist(), *np.round(thing.turn, 3).tolist(), round(thing.size, 3), thing.off, scene.marks.get('meshes\\' + thing.model)))
    ground = scene.rays.corners[scene.rays.things == -1]
    here = ground[((ground.max(1)[:, :2] >= low) & (ground.min(1)[:, :2] < high)).all(1)]
    return hashlib.sha256(repr(sorted(map(repr, said))).encode() + here.tobytes()).hexdigest()[:16]
