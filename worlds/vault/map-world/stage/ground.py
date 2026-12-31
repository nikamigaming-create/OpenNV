"""ground.py: how high the map stands and what is in the way of its small people, for the plugin. Writes Ground.bin.

Head: four letters, the south-west corner, the size of a square, how many squares across and along. Then the height of every square as a
float and its hardship as a byte: 0 open, 1 slow (trees), 2 a wall, 3 water. The sea counts as ground where nothing else is. All in the game's units from the middle of the map.
"""
import struct, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / 'vault-model')]
SQUARE, OPEN, SLOW, WALL, WATER = 1., 0, 1, 2, 3
SHORE = 33.                                    # below this the land falls off into the sea
SEA = .42 * 70                                 # how high the water lies, as map_.py paints it


def spread(v, t, finest=.45):
    """Points all over the triangles, no further apart than ``finest``."""
    a, b, c = (v[t[:, k]] for k in range(3)); long = np.max([np.linalg.norm(p - q, axis=1) for p, q in ((a, b), (b, c), (c, a))], axis=0); out = [v]
    steps = np.clip(np.ceil(long / finest).astype(int), 1, 80)
    for n in np.unique(steps):
        i, j = (k.ravel() for k in np.mgrid[0:n + 1, 0:n + 1]); inside = i + j <= n; u, w = i[inside] / n, j[inside] / n; use = steps == n
        out.append((a[use][:, None] * (1 - u - w)[None, :, None] + b[use][:, None] * u[None, :, None] + c[use][:, None] * w[None, :, None]).reshape(-1, 3))
    return np.vstack(out)


class Squares:
    def __init__(self, v): self.low = np.floor(v[:, :2].min(0)) - 2; self.shape = tuple(np.ceil((np.ptp(v[:, :2], axis=0) + 5) / SQUARE).astype(int)[::-1])
    def highest(self, points):
        at = ((points[:, :2] - self.low) / SQUARE).astype(int); inside = (at >= 0).all(1) & (at[:, 0] < self.shape[1]) & (at[:, 1] < self.shape[0]); top = np.full(self.shape, -np.inf)
        np.maximum.at(top, (at[inside, 1], at[inside, 0]), points[inside, 2]); return top


def made():
    import game, mini
    d = np.load(HERE.parents[1] / 'vault-model/out/map.npz'); mesh = lambda k: (d[k + '|v'][:, :3].astype(float), d[k + '|t'])
    land = mesh('land'); squares = Squares(land[0]); height = squares.highest(spread(*land))
    for k in d.files:
        if k.startswith('road') and k.endswith('core|v'): height = np.maximum(height, np.where(np.isfinite(height), squares.highest(spread(*mesh(k[:-2]))), -np.inf))
    hard = np.where(np.isfinite(height) & (height > SHORE), OPEN, WATER).astype('u1')
    small, runs, rails = mini.world(d); pieces = [mesh('town Pines')]
    for kit in (small, runs['Steady']):
        for shines in (False, True): v, _, _, _, t = kit.out(shines); pieces.append((np.asarray(v, float), t))
    tall = squares.highest(spread(*pieces[0])) - height; hard[(tall > 1.2) & (hard == OPEN)] = SLOW
    for v, t in pieces[1:]: tall = squares.highest(spread(v, t)) - height; hard[(tall > .8) & (hard <= SLOW)] = WALL
    v, t = mesh('label plate'); low = squares.highest(spread(v, t)) - height; hard[(low > .8) & (hard <= SLOW)] = WALL
    return squares, np.maximum(np.where(np.isfinite(height), height, SEA), SEA).astype('f4'), hard


if __name__ == '__main__':
    squares, height, hard = made(); tall, wide = squares.shape
    (HERE / 'Ground.bin').write_bytes(b'FCG1' + struct.pack('<3f2i', *squares.low, SQUARE, wide, tall) + height.tobytes() + hard.tobytes())
    print(wide, tall, 'open', round(float((hard == OPEN).mean()), 3), 'slow', round(float((hard == SLOW).mean()), 3), 'wall', round(float((hard == WALL).mean()), 3))
    if 'look' in sys.argv:
        from PIL import Image; colours = np.array([(150, 140, 100), (70, 110, 60), (170, 50, 40), (30, 60, 90)], float); shade = np.clip((height - 34) / 20, 0, 1)[..., None] * .6 + .5
        Image.fromarray((colours[hard] * shade).clip(0, 255).astype('u1')[::-1]).resize((wide * 3, tall * 3), 0).save(HERE / 'ground.png')
