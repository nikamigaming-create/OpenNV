"""Draws the pictures of a sculpted animal: colour, and relief with the gloss in its fourth channel.

For every point of the picture it looks up the place on the mesh, goes from there to the drawn skin, and reads the drawing.
"""
from pathlib import Path

import numpy as np

from .nif import Mesh, tangents

GUTTER = 6                                # points that colour runs over the edge of an island
SEEN_THROUGH_HOLLOWS = ((.01, 1.), (.03, .8), (.08, .5), (.2, .25))      # how far to look for shade, and what it counts


def normals(points, faces):
    """One for each point, as smooth as the points allow. Points in the same place share theirs."""
    a, b, c = (points[faces[:, k]] for k in range(3))
    flat = np.cross(b - a, c - a)
    _, same = np.unique(np.round(points * 1e5).astype('i8'), axis=0, return_inverse=True)
    total = np.zeros((same.max() + 1, 3))
    for k in range(3): np.add.at(total, same.ravel()[faces[:, k]], flat)
    total /= np.maximum(np.linalg.norm(total, axis=1, keepdims=True), 1e-12)
    return total[same.ravel()].astype('f4')


def cover(uv, faces, size):
    """Which triangle lies on each point of the picture, and where in it: row, column, triangle, three shares."""
    found = []
    corner = uv * size - .5
    for n, face in enumerate(faces):
        a, b, c = corner[face]
        low, high = np.floor(np.minimum(np.minimum(a, b), c)).astype(int), np.ceil(np.maximum(np.maximum(a, b), c)).astype(int)
        x, y = np.meshgrid(np.arange(low[0], high[0] + 1), np.arange(low[1], high[1] + 1))
        area = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(area) < 1e-9: continue
        v = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / area
        w = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / area
        on = (v >= -1e-3) & (w >= -1e-3) & (v + w <= 1.002)
        if on.any(): found.append(np.c_[y[on], x[on], np.full(on.sum(), n), 1 - v[on] - w[on], v[on], w[on]])
    found = np.concatenate(found)
    return found[(found[:, :2] >= 0).all(1) & (found[:, :2] < size).all(1)]


STEEPEST = 1.1                            # slope of the relief that is never passed: the game's light turns black beyond it


def paint(shape, points, uv, faces, size):
    """Colour, relief and, for a shape that has a ``glow``, its light, as whole numbers from 0 to 255."""
    up = normals(points, faces)
    # The slope of the drawing is measured over as many metres as one point of the picture covers: finer lines would only flicker.
    side, other, flat, flat_other = points[faces[:, 1]] - points[faces[:, 0]], points[faces[:, 2]] - points[faces[:, 0]], uv[faces[:, 1]] - uv[faces[:, 0]], uv[faces[:, 2]] - uv[faces[:, 0]]
    grain = float(np.sqrt(np.linalg.norm(np.cross(side, other), axis=1).sum() / np.abs(flat[:, 0] * flat_other[:, 1] - flat[:, 1] * flat_other[:, 0]).sum()) / size)
    aside, below = tangents(Mesh(None, points, up, uv, None, faces))
    spots = cover(uv, faces, size)
    corner, share = faces[spots[:, 2].astype(int)], spots[:, 3:, None].astype('f4')
    between = lambda table: (table[corner] * share).sum(1)
    unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
    place, n = between(points), unit(between(up))
    rows = np.c_[place, n].astype('f4')

    def read(rows):
        p, n = rows[:, :3], rows[:, 3:]
        for _ in range(2): p = p - n * np.clip(shape.skin(p)[0], -.012, .012)[:, None]
        d, where, (_, colour, gloss) = shape.skin(p)
        light = shape.glow(where) if hasattr(shape, 'glow') else np.zeros((len(p), 0), 'f4')
        slope = np.stack([shape.skin(p + step)[0] - d for step in np.eye(3, dtype='f4') * grain], 1)
        shade = np.ones(len(p), 'f4')
        for far, counts in SEEN_THROUGH_HOLLOWS: shade -= counts * .55 * np.clip(1 - shape.smooth(p + n * far)[0] / far, 0, 1)
        return unit(slope), colour, gloss, np.clip(shade, .25, 1), light

    skin, colour, gloss, shade, light = shape.in_parts(rows, read)
    relief = np.stack([(skin * unit(between(t))).sum(1) for t in (aside, below)] + [np.maximum((skin * n).sum(1), .05)], 1)
    slope = relief[:, :2] / relief[:, 2:]
    steep = np.linalg.norm(slope, axis=1, keepdims=True)
    slope *= STEEPEST * np.tanh(steep / STEEPEST) / np.maximum(steep, 1e-6)
    relief = np.c_[unit(np.c_[slope, np.ones(len(slope))]) * .5 + .5, gloss]
    y, x = spots[:, 0].astype(int), spots[:, 1].astype(int)
    # In the shade the colour goes down less than the light does: the game adds its own shadows.
    tables = [(colour * (shade[:, None] ** .8), (.2,) * 3), (relief, (.5, .5, 1, 0))] + [(light, (0, 0, 0))] * bool(light.shape[1])
    return [np.uint8(np.clip(spread(t, y, x, size, rest), 0, 1) * 255 + .5) for t, rest in tables]


def spread(values, y, x, size, rest):
    """Puts values into a picture and lets them run over the edges, so that no seam shows from afar."""
    picture, full = np.tile(np.array(rest, 'f4'), (size, size, 1)), np.zeros((size, size), bool)
    picture[y, x], full[y, x] = values, True
    for _ in range(GUTTER):
        for step in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            moved, there = np.roll(picture, step, (0, 1)), np.roll(full, step, (0, 1))
            new = there & ~full
            picture[new] = moved[new]
            full |= new
    return picture


def save(path, picture):
    """A .dds with all its smaller sizes: DXT1 without a fourth channel, DXT5 with one."""
    import io
    from PIL import Image
    image = Image.fromarray(picture)
    kind = 'DXT5' if picture.shape[2] == 4 else 'DXT1'
    levels, width = [], image.width
    while width >= 1:
        level = io.BytesIO()
        image.resize((max(width, 4),) * 2, Image.BOX).save(level, 'DDS', pixel_format=kind)
        levels.append(level.getvalue())
        width //= 2
    head = bytearray(levels[0][:128])
    head[8:12] = (int.from_bytes(head[8:12], 'little') | 0x20000).to_bytes(4, 'little')
    head[28:32] = len(levels).to_bytes(4, 'little')
    head[108:112] = (0x1000 | 0x400000 | 8).to_bytes(4, 'little')
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(bytes(head) + b''.join(l[128:] for l in levels))
