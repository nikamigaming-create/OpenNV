"""What one sees of Miami past the squares that the game has loaded: far houses, the sea between them and the bottom under it.

The game draws things themselves only in the two squares round the player. Further out it draws tiles: one shape for sixteen squares, out of
which it takes a square as soon as that one loads. So a far house stands where the near one stands, has its outline and wears its pictures.

A far house is made from the near one. Its four walls and its roof are photographed straight on and packed into one picture for the whole
city. A solid house becomes blocks as high as its roof is at each place. A crane or a bridge keeps the shape that the game gives it for the
distance, or its largest faces if it is one of ours.

Tiles hold shapes and pictures of the games. They are made on the player's computer and never leave it.
"""
import io
import math
import os
import struct
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO), str(REPO / 'worlds'), str(REPO / 'worlds/inspector')]
import nif_shapes
from files import Files
from worlds.crosscountry import distance, distant_water, horizon

P, CELL = struct.pack, 4096
GAMES = [Path(folder) for folder in os.environ.get('TTW_FILES', 'D:/TTW/Installed').split(';')]
VIEWS = (('s', (0, 1), (0, 0)), ('n', (0, 1), (1, 0)), ('w', (1, 0), (0, 0)), ('e', (1, 0), (1, 0)))       # sides of a house
SHARP = 11.                               # units of a house in one dot of its picture
SHEET = 4096                              # dots along a side of the picture of the city
STEP, LEVEL = 105., 48.                   # units between two places of a roof, and between two of its heights
MOST = 20000                              # triangles in a tile. The game numbers their corners with 16 bits
HOLE = (19, 21, 23)                       # the dark behind a window


class Shape:
    """The faces of a model with their pictures: corners in units, places on the picture, shade, and which picture."""

    def __init__(self, raw, files, pictures):
        corners, uvs, shades, skins = [], [], [], []
        for shape in nif_shapes.read_stream(io.BytesIO(raw)):
            t, mat = shape['t'], shape['mat']
            if shape['hidden'] or not len(t) or not mat['tex'] or mat.get('additive') or mat['unlit']: continue
            name = nif_shapes.norm(mat['tex'][0])
            if 'decal' in name or 'shadefade' in name: continue
            if name not in pictures: pictures[name] = self._picture(files.read(name))
            uv = shape['uv'] if shape['uv'] is not None else np.zeros((len(shape['v']), 2))
            shade = shape['col'] if shape['col'] is not None else np.ones((len(shape['v']), 4))
            corners.append(shape['v'][t]), uvs.append(uv[t]), shades.append(shade[t])
            skins += [name] * len(t)
        self.corners, self.uv, self.shade = map(np.concatenate, (corners, uvs, shades))
        self.skin, self.pictures = np.array(skins), pictures

    @staticmethod
    def _picture(raw):
        if raw is None: return np.full((1, 1, 4), 128, 'u1')
        picture = Image.open(io.BytesIO(raw)).convert('RGBA')
        picture.thumbnail((512, 512), Image.Resampling.BOX)
        return np.asarray(picture)

    def dots(self, apart):
        """Places all over the faces, no further ``apart`` than that, with their colours. Holes in a picture have none."""
        a, b, c = (self.corners[:, n] for n in range(3))
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
        many = np.ceil(area / apart ** 2 * 1.6).astype(int) + 1
        face = np.repeat(np.arange(len(a)), many)
        u, v = np.random.default_rng(5).random((2, len(face)))
        over = u + v > 1
        u[over], v[over] = 1 - u[over], 1 - v[over]
        parts = np.stack([1 - u - v, u, v], 1)
        spots = np.einsum('nk,nkd->nd', parts, self.corners[face])
        uv, shade = np.einsum('nk,nkd->nd', parts, self.uv[face]), np.einsum('nk,nkd->nd', parts, self.shade[face])
        colours = np.zeros((len(face), 4))
        for name in np.unique(self.skin):
            mine, picture = self.skin[face] == name, self.pictures[name]
            high, wide = picture.shape[:2]
            at = np.nan_to_num(uv[mine] % 1)
            colours[mine] = picture[(at[:, 1] * high).astype(int) % high, (at[:, 0] * wide).astype(int) % wide]
        colours *= np.clip(shade, 0, 1)
        solid = colours[:, 3] > 90
        return spots[solid], colours[solid, :3]


def seen(across, up, near, colours, wide, high):
    """A picture of dots. Of two in one place the nearer one shows. Where there is nothing, the dark of a window does."""
    wide, high = max(4, int(wide)), max(4, int(high))
    big = np.zeros((high * 2, wide * 2, 4))
    x, y = np.clip((across * wide * 2).astype(int), 0, wide * 2 - 1), np.clip(((1 - up) * high * 2).astype(int), 0, high * 2 - 1)
    order = np.argsort(near, kind='stable')
    big[y[order], x[order]] = np.c_[colours, np.ones(len(colours))][order]
    parts = big.reshape(high, 2, wide, 2, 4).sum((1, 3))
    cover = parts[..., 3:]
    return np.uint8(np.where(cover > 0, parts[..., :3] / np.maximum(cover, 1), HOLE))


def photographs(spots, colours, low, high):
    """The four walls and the roof, straight on: {side: picture}."""
    size = np.maximum(high - low, 1)
    along = (spots - low) / size
    taken = {}
    for side, axis, near in (('s', 0, -along[:, 1]), ('n', 0, along[:, 1]), ('w', 1, -along[:, 0]), ('e', 1, along[:, 0])):
        taken[side] = seen(along[:, axis], along[:, 2], near, colours, size[axis] / SHARP, size[2] / SHARP)
    taken['top'] = seen(along[:, 0], along[:, 1], along[:, 2], colours, size[0] / SHARP / 1.6, size[1] / SHARP / 1.6)
    return taken


class House:
    """A far model: corners of its faces by threes, which wall each face shows, and where on that wall."""

    def __init__(self, faces, sides, low, high):
        self.faces, self.sides, self.low, self.high = np.asarray(faces, 'f8'), np.array(sides), low, high

    def places(self):
        """Where each corner lies on the photograph of its side, 0 to 1 from the left and from the top."""
        along = (self.faces - self.low) / np.maximum(self.high - self.low, 1)
        flat = np.where(np.isin(self.sides, ('w', 'e'))[:, None], along[..., 1], along[..., 0])
        up = np.where((self.sides == 'top')[:, None], along[..., 1], along[..., 2])
        return np.clip(np.stack([flat, 1 - up], -1), 0, 1)


def blocks(spots, low, high):
    """A solid house as blocks: what its roof is high at each place, without rails and masts."""
    wide, deep = (np.ceil((high - low)[:2] / STEP).astype(int) + 1)
    roof = np.full((wide, deep), -1e9)
    at = np.minimum(((spots[:, :2] - low[:2]) / STEP).astype(int), (wide - 1, deep - 1))
    np.maximum.at(roof, (at[:, 0], at[:, 1]), spots[:, 2])
    plain = np.pad(roof, 1, constant_values=-1e9)
    around = lambda a, pick: pick([np.roll(a, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)], axis=0)
    plain = around(around(plain, np.min), np.max)[1:-1, 1:-1]
    if (plain > low[2]).sum() < 4: plain = roof
    steps = np.maximum(np.round((plain - low[2]) / LEVEL), 0).astype(int)
    edge = lambda i, j: np.array((min(low[0] + i * STEP, high[0]), min(low[1] + j * STEP, high[1])))
    faces, sides = [], []

    def wall(a, b, top, side):
        (x0, y0), (x1, y1), z0, z1 = a, b, low[2], low[2] + top * LEVEL
        faces.extend([[(x0, y0, z0), (x1, y1, z0), (x1, y1, z1)], [(x0, y0, z0), (x1, y1, z1), (x0, y0, z1)]])
        sides.extend([side] * 2)

    left = steps.copy()
    for i in range(wide):
        for j in range(deep):
            top = left[i, j]
            if not top: continue
            n = m = 1
            while i + n < wide and left[i + n, j] == top: n += 1
            while j + m < deep and (left[i:i + n, j + m] == top).all(): m += 1
            left[i:i + n, j:j + m] = 0
            (x0, y0), (x1, y1), z = edge(i, j), edge(i + n, j + m), low[2] + top * LEVEL
            faces.extend([[(x0, y0, z), (x1, y0, z), (x1, y1, z)], [(x0, y0, z), (x1, y1, z), (x0, y1, z)]])
            sides.extend(['top'] * 2)
    tall = np.pad(steps, 1)
    for side, (dx, dy) in (('s', (0, -1)), ('n', (0, 1)), ('w', (-1, 0)), ('e', (1, 0))):
        bare = np.where(tall > np.roll(tall, (-dx, -dy), (0, 1)), tall, 0)[1:-1, 1:-1]
        lines = bare if dx else bare.T
        for k, line in enumerate(lines):
            begin = 0
            for j in range(1, len(line) + 1):
                if j < len(line) and line[j] == line[begin]: continue
                if line[begin]:
                    a, b = ((edge(k + (dx > 0), begin), edge(k + (dx > 0), j)) if dx else (edge(begin, k + (dy > 0)), edge(j, k + (dy > 0))))
                    wall(*((a, b) if side in 'se' else (b, a)), line[begin], side)
                begin = j
    return faces, sides


def frame(shape, most=420):
    """A crane or a bridge: its largest faces, each showing the side it looks to."""
    a, b, c = (shape.corners[:, n] for n in range(3))
    out = np.cross(b - a, c - a)
    largest = np.sort(np.argsort(-np.linalg.norm(out, axis=1))[:most])
    out = out[largest]
    axis = np.abs(out).argmax(1)
    names = np.array([['w', 'e'], ['s', 'n'], ['top', 'top']])
    return shape.corners[largest], names[axis, (out[np.arange(len(out)), axis] > 0).astype(int)]


def turned(turn):
    """The matrix of a placed thing's turn, in degrees with the clock. The game turns it round z first."""
    a, b, c = -np.radians(np.asarray(turn, float))
    round_x = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    round_y = np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
    round_z = np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]])
    return round_x @ round_y @ round_z


def house(raw, lean, files, shape):
    """The far model of one near one, the photographs it wears, and the corners of the near one. ``lean``: what the game draws in the distance."""
    pictures = {}
    whole = Shape(raw, files, pictures)
    spots, colours = whole.dots(SHARP * .62)
    low, high = spots.min(0), spots.max(0)
    if shape == 'solid': faces, sides = blocks(spots, low, high)
    else: faces, sides = frame(Shape(lean, files, pictures) if lean else whole)
    return House(faces, sides, low, high), photographs(spots, colours, low, high), whole.corners.astype('f4')


class City:
    """Cooks the far tiles of one land."""

    def __init__(self, out, key):
        self.out, self.key, self.files = out, key, Files([out, *GAMES])
        distance.DATA = horizon.DATA = out

    def read(self, model): return self.files.read('meshes\\' + model)

    def sheet(self, albums):
        """Packs all photographs into one picture in rows, the highest first. Gives {(name, side): (left, top, width, height) on it}."""
        every = sorted(((name, side, picture) for name, album in albums.items() for side, picture in album.items()), key=lambda row: -row[2].shape[0])
        whole, places, x, y, row = np.full((SHEET, SHEET, 3), HOLE, 'u1'), {}, 0, 0, 0
        for name, side, picture in every:
            high, wide = picture.shape[:2]
            if x + wide + 4 > SHEET: x, y, row = 0, y + row, 0
            if y + high + 4 > SHEET: raise ValueError('The picture of the far city is full')
            whole[y:y + high + 4, x:x + wide + 4] = np.pad(picture, ((2, 2), (2, 2), (0, 0)), 'edge')
            places[name, side] = (x + 2.5, y + 2.5, wide - 1, high - 1)
            x, row = x + wide + 4, max(row, high + 4)
        used = y + row
        for path, picture in zip(distance.textures(self), (Image.fromarray(whole), Image.new('RGB', (16, 16), (128, 128, 255)))):
            path.parent.mkdir(parents=True, exist_ok=True)
            horizon.dds(picture, path.stem, path.parent)
        return places, used

    def houses(self, models, placed):
        """Writes the tiles of things. ``models``: {name: (model, 'solid' or 'open')}. ``placed``: (name, place in units, its turn as a matrix).
        Gives the corners of every near model, by name."""
        names = sorted({name for name, *_ in placed})
        with ProcessPoolExecutor(4) as hands:
            jobs = {name: hands.submit(house, self.read(models[name][0]), self.read(models[name][0][:-4] + '_lod.nif'), self.files, models[name][1]) for name in names}
            made = {name: job.result() for name, job in jobs.items()}
        places, used = self.sheet({name: album for name, (_, album, _) in made.items()})
        worn = {}
        for name, (far, *_) in made.items():
            spots = np.array([places[name, side] for side in far.sides])
            worn[name] = (spots[:, None, :2] + far.places() * spots[:, None, 2:]) / SHEET
        tiles = defaultdict(lambda: [[] for _ in range(16)])
        for name, at, turn in placed:
            i, j = math.floor(at[0] / CELL), math.floor(at[1] / CELL)
            tiles[i // 4 * 4, j // 4 * 4][i % 4 * 4 + j % 4].append((made[name][0].faces @ turn.T + at, worn[name]))
        fullest = total = 0
        for (i, j), parts in tiles.items():
            faces = [face for part in parts for face, _ in part]
            many = sum(map(len, faces))
            if many > MOST: raise ValueError(f'The far tile {i} {j} has {many} faces')
            corners, uv = np.concatenate(faces).reshape(-1, 3), np.concatenate([uv for part in parts for _, uv in part]).reshape(-1, 2)
            path = distance.destination(self, i, j)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(distance.encode(self, (i * CELL, j * CELL, 0), corners, uv, np.arange(len(corners)).reshape(-1, 3), [sum(len(face) for face, _ in part) for part in parts]))
            fullest, total = max(fullest, many), total + many
        print(f'{self.key}: {len(placed)} far things of {len(made)} kinds in {len(tiles)} tiles, {total} faces, at most {fullest} in one, {100 * used // SHEET}% of their picture used', flush=True)
        return {name: corners for name, (*_, corners) in made.items()}

    def sea(self, depth, level):
        """The tiles of the bottom and of the water over it, out to where the sky begins. ``depth``: gives the bottom in units."""
        settings = horizon.settings(self)
        settings.parent.mkdir(parents=True, exist_ok=True)
        settings.write_bytes(P('<3I4hI', 4, 16, 64, -32, -32, 31, 31, 4))
        ground, flat = Image.new('RGB', (16, 16), (74, 76, 66)), Image.new('RGB', (16, 16), (128, 128, 255))
        for size, x, y in horizon.tiles(self):
            mesh, day, normal = horizon.filenames(self, size, x, y)
            for path in (mesh, day, normal): path.parent.mkdir(parents=True, exist_ok=True)
            mesh.write_bytes(self._water(size, x, y, depth, level, day, normal))
            horizon.dds(ground, day.stem, day.parent), horizon.dds(flat, normal.stem, normal.parent)

    def _water(self, size, x, y, depth, level, *pictures):
        """One tile of bottom and water, put into the frame that horizon.py makes for it."""
        names = [str(path.relative_to(self.out)).replace('/', '\\').encode() for path in pictures]
        uv, raw, addresses, base = horizon.template(len(names[0]), 0, ((level,) * size,) * size, horizon.INTERVALS)
        wide, west, south = size * CELL, x * CELL, y * CELL
        points = np.empty((len(uv), 3), '<f4')
        points[:, :2] = uv * wide
        points[:, 2] = depth(west + points[:, 0], south + points[:, 1]) - 24
        points[base:, 2] -= 1600
        low, high = float(points[:, 2].min()), max(float(points[:, 2].max()), level)
        half, middle, deep = wide / 2, (low + high) / 2, (high - low) / 2
        rim = half + (distant_water.APRON if size == 4 else 0)
        corner = P('<3f', west, south, 0)
        origin, centre, extent, ball, heights, corners, day, normal, *waters = addresses
        tile = bytearray(raw)
        for at, said in ((origin, corner), (centre, P('<3f', west + half, south + half, middle)), (extent, P('<3f', rim, rim, deep + 4)), (ball, P('<4f', half, half, middle, math.hypot(half, half, deep) + 3)),
                         (corners, points.tobytes()), (heights, points[:, 2].tobytes()), (day, names[0]), (normal, names[1]), *((at, corner) for at in waters)): tile[at:at + len(said)] = said
        return bytes(tile)
