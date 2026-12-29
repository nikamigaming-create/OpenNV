"""The big comic words, as real letters: python letters.py <picture.png> draws them. Every letter is put together from a few cornered pieces, drawn by hand on a
grid 14 high; the pieces hold together while the word stands, and are what it breaks into.
"""
import sys
from pathlib import Path
import numpy as np
import cast                                                              # finds the builder
import build as b

LOW, HIGH = [(0, 0), (3.6, 0), (3.6, 6.6), (0, 7.2)], [(0, 7.2), (3.6, 6.6), (3.6, 14), (0, 14)]
TOP, BOWL, MIDDLE = [(3.6, 10.9), (6.2, 10.9), (9.6, 12), (8, 14), (3.6, 14)], [(6.2, 8.2), (9.6, 7), (9.6, 12), (6.2, 10.9)], [(3.6, 5), (7.6, 5), (9.6, 7), (6.2, 8.2), (3.6, 8.2)]
def mirrored(piece, wide=10): return [(wide - x, y) for x, y in reversed(piece)]
RING = ([(2.6, 0), (7.4, 0), (10, 3), (10, 11), (7.4, 14), (2.6, 14), (0, 11), (0, 3)], [(4, 3.4), (6, 3.4), (6.6, 4.4), (6.6, 9.6), (6, 10.6), (4, 10.6), (3.4, 9.6), (3.4, 4.4)])
LETTERS = {
    'A': [leg := [(0, 0), (3.6, 0), (4.1, 2.8), (4.2, 6.2), (1.4, 6.2)], [(4.1, 2.8), (5.9, 2.8), (5.8, 6.2), (4.2, 6.2)], mirrored(leg), side := [(1.4, 6.2), (4.2, 6.2), (5, 10.4), (5, 14), (3.2, 14)], mirrored(side)],
    'B': [LOW, HIGH, [(3.6, 0), (8, 0), (10, 2), (6.6, 3.2), (3.6, 3.2)], [(6.6, 3.2), (10, 2), (10, 5.6), (8.6, 7.2), (6.6, 5.6)], [(3.6, 5.6), (6.6, 5.6), (8.6, 7.2), (6.4, 8.8), (3.6, 8.8)], [(6.4, 8.8), (8.6, 7.2), (9.6, 9), (9.6, 12), (6.2, 10.9)], TOP],
    'D': [LOW, HIGH, [(3.6, 0), (7, 0), (9, 2.4), (6, 3.3), (3.6, 3.3)], [(6, 3.3), (9, 2.4), (10, 7), (6.4, 7)], [(6.4, 7), (10, 7), (9, 11.6), (6, 10.7)], [(3.6, 10.7), (6, 10.7), (9, 11.6), (7, 14), (3.6, 14)]],
    'K': [LOW, HIGH, [(3.6, 5.6), (6.2, 8), (10, 14), (6, 14), (3.6, 9.8)], [(6.2, 0), (10.4, 0), (6.2, 8), (3.9, 5.9)]],
    'M': [bar := [(0, 0), (3.3, 0), (3.3, 8), (2.8, 14), (0, 14)], slope := [(3.3, 8), (6.3, 3.4), (6.3, 8.6), (3.7, 14), (2.8, 14)], mirrored(slope, 12.6), mirrored(bar, 12.6)],
    'N': [LOW, HIGH, [(3.6, 7.6), (6.8, .2), (6.8, 6.2), (3.6, 13.8)], [(6.8, 0), (10.4, 0), (10.4, 7), (6.8, 6.4)], [(6.8, 6.4), (10.4, 7), (10.4, 14), (6.8, 14)]],
    'O': [[RING[0][k], RING[0][(k + 1) % 8], RING[1][(k + 1) % 8], RING[1][k]] for k in range(8)],
    'P': [LOW, HIGH, TOP, BOWL, MIDDLE],
    'R': [LOW, HIGH, TOP, BOWL, MIDDLE, [(6.4, 0), (10.4, 0), (7.6, 5), (4.2, 5)]],
    'U': [up := [(0, 6.4), (3.5, 5.8), (3.5, 14), (0, 14)], turn := [(0, 2.8), (2.4, 0), (3.5, 3.7), (3.5, 5.8), (0, 6.4)], [(2.4, 0), (7.6, 0), (6.5, 3.7), (3.5, 3.7)], mirrored(turn), mirrored(up)]}
WORDS = ('BAM', 'KRUMP', 'DONK')
THICK, EDGE, GAP = 3.2, .55, .9
HOT, WARM, SIDE, INK = np.array((1, .86, .20)), np.array((.93, .28, .08)), (.42, .08, .05), (.03, .02, .03)

def wider(piece, by):
    """The same cornered piece with every side moved outwards."""
    p = np.array(piece, float); along = np.roll(p, -1, 0) - p; along /= np.linalg.norm(along, axis=1)[:, None]; out = np.c_[along[:, 1], -along[:, 0]]; before = np.roll(out, 1, 0)
    corner = before + out; return p + corner / (1 + (before * out).sum(1))[:, None].clip(.75) * by

def slab(piece, front, back, face, side):
    """A piece cut out of a board. The reader stands at -y."""
    p = np.array(piece, float); n = len(p); v, normal, colour, t = [], [], [], []
    def add(points, way, colours, faces): start = sum(map(len, v)); v.append(points); normal.append(np.tile(way, (len(points), 1))); colour.append(colours); t.extend([[start + k for k in f] for f in faces])
    flat = lambda y: np.c_[p[:, 0], np.full(n, y), p[:, 1]]
    fan = [(0, k, k + 1) for k in range(1, n - 1)]
    add(flat(front), (0, -1, 0), face(p), fan); add(flat(back), (0, 1, 0), np.tile(side, (n, 1)), [(a, c, b_) for a, b_, c in fan])
    for k in range(n):
        a, c = p[k], p[(k + 1) % n]; way = np.array((c[1] - a[1], 0, a[0] - c[0])); add(np.array([(a[0], front, a[1]), (a[0], back, a[1]), (c[0], back, c[1]), (c[0], front, c[1])]), way / np.linalg.norm(way), np.tile(side, (4, 1)), [(0, 1, 2), (0, 2, 3)])
    return np.concatenate(v), np.concatenate(normal), np.concatenate(colour), t

def pieces(word):
    """The pieces of a word, its middle at 0, standing on 0. Letters hop a little, as in the comics."""
    at, out = 0., []; hops = (0, .9, -.4, .7, 0)
    for k, letter in enumerate(word):
        wide = max(x for piece in LETTERS[letter] for x, _ in piece)
        for piece in LETTERS[letter]:
            put = lambda q: np.array(q, float) + (at, hops[k] + .4)
            lit = lambda p: WARM + (HOT - WARM) * ((p[:, 1:] - 1) / 13).clip(0, 1); ink = lambda p: np.tile(INK, (len(p), 1))
            shapes = [slab(put(piece), -THICK / 2, THICK / 2, lit, SIDE), slab(put(wider(piece, EDGE)), THICK * .1, THICK * .7, ink, INK)]
            count = 0; v, n, c, t = [], [], [], []
            for a, b_, d, e in shapes: v.append(a); n.append(b_); c.append(d); t += (np.array(e) + count).tolist(); count += len(a)
            out.append((np.concatenate(v), np.concatenate(n), np.concatenate(c), t))
        at += wide + GAP
    for v, *_ in out: v[:, 0] -= (at - GAP) / 2
    return out

def written(folder):
    from props import older
    for word in WORDS:
        if older(folder / f'Word{word}.nif', Path(__file__)): (folder / f'Word{word}.nif').write_bytes(b.model(f'FCRing{word}', [b.Piece([b.mesh(*piece)], bright=True) for piece in pieces(word)]))

if __name__ == '__main__':
    import cv2; sheet = np.full((900, 1100, 3), 90, np.uint8); size = 16
    for row, word in enumerate(WORDS):
        for ink in (True, False):
            for v, n, c, t in pieces(word):
                for tri in np.array(t):
                    if (n[tri[0]] @ (0, -1, 0)) < .5 or (c[tri[0]].max() < .1) != ink: continue
                    q = np.c_[550 + v[tri, 0] * size, 270 + row * 290 - v[tri, 2] * size].astype(int); cv2.fillConvexPoly(sheet, q, tuple(int(k * 255) for k in c[tri].mean(0)[::-1]), cv2.LINE_AA)
    cv2.imwrite(sys.argv[1], sheet)
