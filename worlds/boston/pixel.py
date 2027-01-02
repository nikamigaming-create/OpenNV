"""Which draws made a pixel, and which baked file each of them came from. pixel.hpp writes the draws down inside the game."""
from collections import defaultdict
import struct
import time

import numpy as np

POINTS, TOUCHES, OUTLINES, CORNERS = 8, 2048, 64, 128
WHAT = 'clear', 'draw', 'draw'
HEAD = struct.Struct('<5I')                                          # asked, answered, failed, many touches, many outlines
TOUCH = np.dtype([(k, '<u4') for k in ('point', 'draw', 'what', 'triangles', 'corners', 'target', 'format', 'shader', 'wide', 'high',
                                       'depth', 'writes', 'compare', 'blend', 'source', 'goal')]
                 + [('before', 'u1', 8), ('after', 'u1', 8)])
OUTLINE = np.dtype([('draw', '<u4'), ('corners', '<u4'), ('matrix', '<f4', (4, 4)), ('at', '<f4', (CORNERS, 3))])
ROWS = HEAD.size + 4 + 8 * POINTS                                    # where the touches begin, after the question's pixels
SIZE = ROWS + TOUCHES * TOUCH.itemsize + OUTLINES * OUTLINE.itemsize
HALVES = 111, 113                                                    # the two Direct3D formats with half a word or a half float for each colour
BGRA = 21, 22


class Question:
    def __init__(self, board, at):
        self.board, self.at = board, at

    def ask(self, points, seconds=20):
        """Every draw that changed one of these pixels (x, y) in one whole frame, in the order of drawing, and the outlines of the small shapes among them."""
        if not 0 < len(points) <= POINTS:
            raise ValueError(f'{len(points)} pixels: one to {POINTS} at a time')
        x, y = (list(v) + [0] * (POINTS - len(points)) for v in zip(*points))
        struct.pack_into(f'<{1 + 2 * POINTS}I', self.board, self.at + HEAD.size, len(points), *x, *y)
        asked = HEAD.unpack_from(self.board, self.at)[0] + 1
        struct.pack_into('<I', self.board, self.at, asked)
        until = time.monotonic() + seconds
        while HEAD.unpack_from(self.board, self.at)[1] != asked:
            if time.monotonic() > until:
                raise RuntimeError('The game did not say what made these pixels')
            time.sleep(.02)
        _, _, failed, many, outlines = HEAD.unpack_from(self.board, self.at)
        if failed or many > TOUCHES or outlines > OUTLINES:
            raise RuntimeError(f'Incomplete: {failed} reads failed, {many} touches for {TOUCHES} places, {outlines} outlines for {OUTLINES}')
        said, at = bytes(self.board), self.at + ROWS
        shapes = np.frombuffer(said, OUTLINE, outlines, at + TOUCHES * TOUCH.itemsize)
        return np.frombuffer(said, TOUCH, many, at), {int(s['draw']): s for s in shapes if s['corners']}


def outline(shape):
    """The corners of a small shape as seen from the camera, in game units along the axes of the world. Right for shapes the game does not turn or scale."""
    across, up, _, ahead = shape['matrix'].astype(float)
    rows = np.array([across, up, ahead])                             # the third row also holds the near plane, and is left out
    if abs(np.linalg.det(rows[:, :3])) < 1e-9:
        return None                                                  # drawn on the screen itself, not in the world
    return shape['at'][:shape['corners']] + np.linalg.solve(rows[:, :3], rows[:, 3])


def colour(raw, kind):
    """Red, green, blue and alpha, 0 to 1 in a picture of whole numbers; more than 1 where the target holds light itself."""
    raw = bytes(raw)
    if kind in HALVES:
        return [round(float(v), 3) for v in np.frombuffer(raw, '<f2' if kind == 113 else '<u2')]
    if kind in BGRA:
        return [round(raw[k] / 255, 3) for k in (2, 1, 0, 3)]
    return raw[:4].hex()


def _blocks(raw):
    """The kind and the place of each block in a New Vegas model."""
    at = raw.index(b'\n') + 10
    many, = struct.unpack_from('<I', raw, at)
    at += 8
    for _ in range(3):
        at += 1 + raw[at]
    kinds = []
    count, = struct.unpack_from('<H', raw, at)
    at += 2
    for _ in range(count):
        long, = struct.unpack_from('<I', raw, at)
        kinds.append(raw[at + 4:at + 4 + long])
        at += 4 + long
    which = struct.unpack_from(f'<{many}H', raw, at)
    sizes = struct.unpack_from(f'<{many}I', raw, at + 2 * many)
    at += 6 * many
    words, = struct.unpack_from('<I', raw, at)
    at += 8
    for _ in range(words):
        at += 4 + struct.unpack_from('<I', raw, at)[0]
    at += 4 + 4 * struct.unpack_from('<I', raw, at)[0]
    for kind, size in zip(which, sizes):
        yield kinds[kind & 0x7fff], at
        at += size


def shapes(raw):
    """(triangles, corners) of each drawn shape in a model."""
    for kind, at in _blocks(raw):
        if kind != b'NiTriShapeData':
            continue
        corners, _, _, points = struct.unpack_from('<HBBB', raw, at + 4)
        at += 9 + 12 * corners * bool(points)
        flags, normals = struct.unpack_from('<HB', raw, at)
        at += 3 + 12 * corners * bool(normals) * (3 if flags & 0x1000 else 1) + 16
        at += 1 + 16 * corners * bool(raw[at]) + 8 * corners * (flags & 1) + 6
        yield struct.unpack_from('<H', raw, at)[0], corners


class Names:
    """Finds the file of a draw by its number of corners and triangles. The game draws a far file square by square: there only the corners agree."""

    def __init__(self, models):
        self.whole, self.corners = defaultdict(set), defaultdict(set)
        for name, raw in models:
            for triangles, corners in shapes(raw):
                self.whole[triangles, corners].add(name)
                self.corners[corners].add(name)

    def of(self, touch):
        whole = self.whole.get((int(touch['triangles']), int(touch['corners'])))
        far = {n for n in self.corners.get(int(touch['corners']), ()) if '\\lod\\' in n}
        return sorted(whole or far)


def told(touches, names):
    """The draws as rows to read, pixel by pixel."""
    return [dict(point=int(t['point']), draw=int(t['draw']), what=WHAT[t['what']], triangles=int(t['triangles']), corners=int(t['corners']),
                 files=names.of(t)[:4], picture=[int(t['wide']), int(t['high'])], shader=f"{t['shader']:08x}", target=f"{t['target']:08x}",
                 depth=[int(t[k]) for k in ('depth', 'writes', 'compare')], blend=[int(t[k]) for k in ('blend', 'source', 'goal')],
                 before=colour(t['before'], t['format']), after=colour(t['after'], t['format']))
            for t in sorted(touches, key=lambda t: (t['point'], t['draw']))]
