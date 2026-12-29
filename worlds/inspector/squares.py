"""A place cut into squares, and each square into nine parts. Columns A, B, C run from west to east, rows 1, 2, 3 from south to north."""
import hashlib
from string import ascii_uppercase

import numpy as np

PARTS = 3


class Grid:
    def __init__(self, low, high, side):
        self.low = np.array(low[:2], float)
        self.many = np.maximum(1, np.round((np.array(high[:2]) - self.low) / side)).astype(int)
        self.wide = (np.array(high[:2]) - self.low) / self.many

    def names(self):
        """All of them, each beside the last: a long way in one jump leaves the ground undrawn."""
        return [self.name(column, row) for row in range(self.many[1]) for column in (range(self.many[0]) if row % 2 == 0 else reversed(range(self.many[0])))]

    def name(self, column, row):
        first = ascii_uppercase[column // 26 - 1] if column >= 26 else ''
        return f'{first}{ascii_uppercase[column % 26]}{row + 1}'

    def of(self, place):
        """The name of the square a place lies in. What lies outside belongs to the nearest."""
        column, row = np.clip((np.array(place[:2]) - self.low) // self.wide, 0, self.many - 1).astype(int)
        return self.name(column, row)

    def corners(self, name):
        letters = name.rstrip('0123456789')
        column = ascii_uppercase.index(letters[-1]) + (26 * (ascii_uppercase.index(letters[0]) + 1) if len(letters) > 1 else 0)
        low = self.low + self.wide * (column, int(name[len(letters):]) - 1)
        return low, low + self.wide

    def parts(self, name):
        """Its nine parts, a to c and 1 to 3 in the same way: name and corners."""
        low, _ = self.corners(name)
        for row in range(PARTS):
            for column in range(PARTS):
                first = low + self.wide / PARTS * (column, row)
                yield f'{"abc"[column]}{row + 1}', first, first + self.wide / PARTS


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
