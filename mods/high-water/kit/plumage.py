"""Feathers: small ones that are drawn on the skin like shingles, and large ones that are sheets of their own.

Metres, as in sculpt.py.
"""
import numpy as np

from .horn import lattice
from .sculpt import ease, chance

ROWS_THAT_REACH = 3                       # a feather is so many rows long


def shingles(along, across, seed=0):
    """Rows of overlapping feathers. ``along`` grows from head to tail, both are measured in feathers.

    Gives how high each place lies (0 to 1, high at the feather's tip), the way to its edge, the place across it (-1 to 1), the place
    along it (0 root, 1 tip) and a number of its own.
    """
    height, edge, side, length, number = (np.zeros(len(along), 'f4') for _ in range(5))
    free = np.ones(len(along), bool)
    row = np.floor(along).astype(int)
    for back in range(ROWS_THAT_REACH - 1, -1, -1):                       # the feather nearest to the head lies on top
        this = row - back
        moved = across + .5 * (this % 2)
        for step in (0, -1, 1):
            column = np.floor(moved).astype(int) + step
            cell = np.stack([this, column], 1)
            luck, more = chance(cell, seed), chance(cell, seed + 1)
            x = (moved - column - .5) + .18 * (luck - .5)
            y = (along - this) / (ROWS_THAT_REACH - .45 - .5 * more)
            half = .74 * np.sqrt(np.clip(1 - np.clip((y - .30) / .70, 0, 1) ** 2.2, 0, 1)) * ease(y, -.35, .4)
            inside = (y >= 0) & (y < 1) & (np.abs(x) < half) & free
            rim = np.minimum((half - np.abs(x)) / .8, 1 - y)
            height[inside] = (.25 + .75 * y)[inside]
            edge[inside], side[inside], length[inside], number[inside] = rim[inside], (x / np.maximum(half, .05))[inside], y[inside], luck[inside]
            free &= ~inside
    return height, edge, side, length, number


def barbs(side, length, fine=26):
    """The fine lines of a feather, running from its shaft outwards and back."""
    return .5 + .5 * np.sin((length * 2.2 - np.abs(side) * .55) * fine * np.pi)


class Quills:
    """Large feathers, each a bent sheet. All share a picture with a strip for every kind of feather, tip at the top."""
    def __init__(self, strips):
        self.strips, self.points, self.uv, self.faces, self.bones, self.many = strips, [], [], [], [], 0

    def add(self, root, way, above, length, width, strip, bone, bend=.06, cup=.12, turn=0., rows=6, lift=0.):
        """root: where it leaves the skin. way: where it points. above: the way its upper face looks.

        ``bend``: how far the tip goes down, as a share of the length; ``cup``: how far its edges hang; ``turn``: sideways bend.
        """
        root, way, above = (np.asarray(v, float) for v in (root, way, above))
        way = way / np.linalg.norm(way)
        above = above - way * (above @ way)
        above /= np.linalg.norm(above)
        aside = np.cross(way, above)
        t = np.linspace(0, 1, rows)[:, None]
        middle = root + way * length * t + above * (lift - bend * length * t ** 2) + aside * turn * length * t ** 2
        shape = np.interp(t, (0, .10, .5, .82, 1), (.28, .62, 1, 1, .86))
        columns = np.array((-1., 0, 1))
        points = middle[:, None] + (aside * columns[:, None] * width / 2 * shape[..., None] - above * np.abs(columns)[:, None] * cup * width / 2)
        uv = np.stack(np.broadcast_arrays((strip + .5 + .48 * columns * shape) / self.strips, .985 - .97 * t), -1)
        self.points.append(points.reshape(-1, 3))
        self.uv.append(uv.reshape(-1, 2))
        self.faces.append(lattice(rows, 3) + self.many)
        self.bones += [bone] * (rows * 3)
        self.many += rows * 3

    def save(self, path):
        faces = np.concatenate(self.faces)
        np.savez(path, points=np.concatenate(self.points).astype('f4'), uv=np.concatenate(self.uv).astype('f4'), faces=faces.astype('i4'), bones=np.array(self.bones))
        return len(faces)


def quill_picture(kinds, size=512, seed=8):
    """The picture of the large feathers: colour with holes in its fourth channel, and relief.

    kinds: for every strip a function (side -1..1, along 0..1) -> colour.
    """
    chances = np.random.default_rng(seed)
    along, across = (np.indices((size, size)) + .5) / size
    along = 1 - along
    strip = np.minimum((across * len(kinds)).astype(int), len(kinds) - 1)
    side = ((across * len(kinds)) % 1 - .5) / .5
    colour, full = np.zeros((size, size, 3), 'f4'), np.zeros((size, size), 'f4')
    height = np.zeros((size, size), 'f4')
    for n, tone in enumerate(kinds):
        on = strip == n
        x, y = side[on], along[on]
        tip = np.sqrt(np.clip(1 - np.clip((y - .80) / .19, 0, 1) ** 2, 0, 1))
        half = .94 * tip * np.interp(y, (0, .04, .10, .16), (.05, .07, .5, 1.))
        # A few barbs have come apart, more towards the tip.
        splits = np.zeros(on.sum(), 'f4')
        for at, which, wide in zip(chances.uniform(.22, .95, 9), chances.choice((-1, 1), 9), chances.uniform(.004, .014, 9)):
            line = y - np.abs(x) * .16 - at
            splits = np.maximum(splits, (np.abs(line) < wide * np.abs(x) ** 1.5) & (np.sign(x) == which) & (np.abs(x) > .35))
        lines = barbs(x, y, 60)
        shaft = np.exp(-(x / (.075 - .05 * y)) ** 2)
        shade = (.86 + .14 * lines) * (1 - .22 * np.exp(-((np.abs(x) - .13) / .07) ** 2))
        colour[on] = np.clip(tone(x, y) * shade[:, None] * (1 - shaft[:, None]) + shaft[:, None] * (tone(x * 0, y) * .5 + np.float32((.42, .37, .30)) * .5), 0, 1)
        full[on] = (np.abs(x) < half) & (splits < .5)
        height[on] = shaft * 2.2 + lines * .22 - np.abs(x) * 1.2
    down, right = np.gradient(height)
    normal = np.stack([-right * 2.2, -down * 2.2, np.ones_like(down)], -1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    relief = np.dstack([normal * .5 + .5, np.full((size, size), .28)])
    return np.uint8(np.dstack([colour, full]) * 255), np.uint8(relief * 255)
