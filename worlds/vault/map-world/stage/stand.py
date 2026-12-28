"""stand.py <mod folder>: the empty places on the map where the plugin hangs its small people, and the pictures of smoke, fire and shade."""
import importlib.util, sys
from math import pi
from pathlib import Path
import cv2
import numpy as np
HERE = Path(__file__).resolve().parent
made_by = importlib.util.spec_from_file_location('model_parts', HERE.parents[1] / 'vault-model/build.py'); b = importlib.util.module_from_spec(made_by); made_by.loader.exec_module(b)      # the map has a build.py of its own
from wastes.classic import nif
PEOPLE, PICTURES = 96, {'Fire': 72, 'Smoke': 260, 'Dust': 110, 'Flash': 24, 'Tracer': 32}          # as in clouds.hpp, scenery.hpp and plugin.cpp
SIDE = 256


def rough(side, seed, first=3, octaves=6):
    """Clouds between nought and one that repeat at their edges."""
    g, y, x = np.random.default_rng(seed), *np.mgrid[0:side, 0:side] / side; total = np.zeros((side, side)); weight = 0.
    for k in range(octaves):
        n = first << k; field = g.random((n, n)); u, v = x * n, y * n; i, j = u.astype(int), v.astype(int); s, t = u - i, v - j; s, t = s * s * (3 - 2 * s), t * t * (3 - 2 * t); at = lambda c, r: field[(j + r) % n, (i + c) % n]
        total += ((at(0, 0) * (1 - s) + at(1, 0) * s) * (1 - t) + (at(0, 1) * (1 - s) + at(1, 1) * s) * t) * .55 ** k; weight += .55 ** k
    return total / weight


def picture(kind):
    y, x = np.mgrid[0:SIDE, 0:SIDE] / (SIDE / 2) - 1 + 1 / SIDE; far = np.hypot(x, y); r = rough(SIDE, 5 + len(kind)); fine = rough(SIDE, 31, 14, 4); up = -y; mix = lambda low, high, t: np.array(low, float) + (np.array(high, float) - np.array(low, float)) * np.clip(t, 0, 1)[..., None]
    if kind == 'Tracer': body = np.exp(-(y / .22) ** 2) * np.clip((1 - np.abs(x)) * 3, 0, 1) * np.clip(.35 + .65 * (x + 1) / 2, 0, 1); return np.dstack([mix((255, 150, 40), (255, 246, 206), body ** 2), 255 * body])
    if kind == 'Flash': turn = np.arctan2(y, x); spikes = np.clip(1 - far / (.34 + .6 * np.abs(np.cos(turn * 2.5)) ** 9), 0, 1); body = np.clip(spikes * 1.8 + np.exp(-(far / .30) ** 2) * .9 + .25 * np.clip(1 - far, 0, 1) ** 2, 0, 1); return np.dstack([mix((255, 140, 40), (255, 250, 225), body * 1.2), 255 * body])
    if kind == 'Shade': return np.dstack([np.zeros((SIDE, SIDE, 3)), 165 * np.clip(1 - far, 0, 1) ** 1.3])
    if kind == 'Fire': body = np.clip((1.02 - far - (r - .42) * 1.25) * 3.2, 0, 1) * np.clip((.98 - far) * 6, 0, 1); heat = np.clip(1.25 - far * 1.25 + (fine - .5) * 1.1, 0, 1); c = np.where(heat[..., None] < .5, mix((170, 28, 6), (250, 122, 22), heat * 2), mix((250, 122, 22), (255, 244, 190), heat * 2 - 1)); return np.dstack([c, 255 * body])
    # Cotton wool: many round tufts, each lit from above, with loose fibres at the rim.
    g = np.random.default_rng(9 if kind == 'Smoke' else 21); high = np.zeros((SIDE, SIDE)); body = np.zeros((SIDE, SIDE))
    for _ in range(46):
        a, o = g.uniform(0, 2 * pi), g.uniform(0, .56) ** .8; s = g.uniform(.20, .36) * (1.15 - .5 * o); q = 1 - ((x - o * np.cos(a)) ** 2 + (y - o * np.sin(a)) ** 2) / s ** 2; high = np.maximum(high, np.sqrt(np.clip(q, 0, 1)) * s + (1 - o) * .22 * (q > 0)); body = np.maximum(body, np.clip(q * 2.4, 0, 1))
    dy, dx = np.gradient(high + .035 * fine, 2 / SIDE); lit = np.clip(.58 + .42 * (-dx * -.35 + dy * .8) / np.sqrt(1 + dx * dx + dy * dy) + .22 * up + (fine - .5) * .5, 0, 1); lit = cv2.GaussianBlur(lit, (0, 0), 3.2); body = np.clip(cv2.GaussianBlur(body, (0, 0), 6) * 1.5 - .25 - (fine - .5) * 1.1 * (1 - cv2.GaussianBlur(body, (0, 0), 12)), 0, 1)
    low, top = ((88, 84, 84), (246, 240, 228)) if kind == 'Smoke' else ((150, 126, 96), (232, 206, 166)); return np.dstack([mix(low, top, lit), (255 if kind == 'Smoke' else 190) * np.clip(body, 0, 1) * np.clip((1 - far) * (6 if kind == 'Smoke' else 1.8), 0, 1)])


def quad(kind, flat=False):
    v = np.array([(-.5, 0, -.5), (.5, 0, -.5), (.5, 0, .5), (-.5, 0, .5)], float); n = np.tile((0, -1., 0), (4, 1))
    if kind == 'Tracer': v[:, 2] *= .07
    if flat: v, n = np.c_[v[:, 0], v[:, 2], v[:, 1]], np.tile((0, 0, 1.), (4, 1))
    return nif.Mesh(nif.Skin(b.art(kind.lower()), ''), v, n, np.array([(0, 1), (1, 1), (1, 0), (0, 0)], float), np.ones((4, 4)), np.array([(0, 1, 2), (0, 2, 3)]))


def bomb():
    """A bomb whittled from wood: a painted body with a band and four tin fins."""
    around = np.linspace(0, 2 * pi, 15)[:-1]; line = [(0, -1.), (.13, -.93), (.25, -.72), (.31, -.40), (.31, .05), (.24, .45), (.12, .78), (.07, .86), (0, .86)]; v, c, t = [], [], []
    for r, z in line: v += [(r * np.cos(a), r * np.sin(a), z) for a in around]; c += [(.80, .62, .12) if -.42 < z < .1 else (.10, .16, .14)] * 14
    for k in range(len(line) - 1): t += [q for i in range(14) for q in ((k * 14 + i, k * 14 + (i + 1) % 14, (k + 1) * 14 + (i + 1) % 14), (k * 14 + i, (k + 1) * 14 + (i + 1) % 14, (k + 1) * 14 + i))]
    v = np.array(v); n = np.c_[v[:, :2], v[:, 2] * .25]; n[np.linalg.norm(n, axis=1) == 0] = (0, 0, 1); n /= np.linalg.norm(n, axis=1, keepdims=True)
    fins = [b.box((.05, -.012, .42), (.36, .012, .92), (.45, .47, .46)), b.box((-.36, -.012, .42), (-.05, .012, .92), (.45, .47, .46)), b.box((-.012, .05, .42), (.012, .36, .92), (.45, .47, .46)), b.box((-.012, -.36, .42), (.012, -.05, .92), (.45, .47, .46))]
    return [b.mesh(v, n, np.array(c), t, shine=.5), *fins]


def made(out):
    art, mesh = out / 'textures' / b.FOLDER, out / 'meshes' / b.FOLDER
    for kind in (*PICTURES, 'Shade'): (art / f'{kind.lower()}.dds').write_bytes(b.dds(picture(kind)))
    corners = [b.box((x, y, z), (x + .02, y + .02, z + .02), (0, 0, 0)) for x, y, z in ((-240, -140, 20), (240, 140, 130))]           # the game must not think it is small and leave it out
    pieces = [b.Piece(corners)] + [b.Piece([], node=f'Person{k:02d}') for k in range(PEOPLE)] + [b.Piece(bomb(), node=f'Bomb{k}') for k in range(8)] + [b.Piece([], node=f'Thing{k:02d}') for k in range(16)]
    pieces += [b.Piece([quad('Shade', True)], node=f'Shade{k:02d}', soft=True) for k in range(PEOPLE)] + [b.Piece([quad(kind)], node=f'{kind}{k:02d}', soft=True) for kind, count in PICTURES.items() for k in range(count)]
    (mesh / 'Stage.nif').write_bytes(b.model('FCStage', pieces)); print('stage', len(pieces), 'places')


if __name__ == '__main__':
    out = Path(sys.argv[1]); [(out / k / b.FOLDER).mkdir(parents=True, exist_ok=True) for k in ('textures', 'meshes')]; made(out)
    from PIL import Image; sheet = Image.new('RGB', (SIDE * 6, SIDE), (96, 104, 84))
    for k, kind in enumerate((*PICTURES, 'Shade')): im = Image.fromarray(picture(kind).clip(0, 255).astype('u1'), 'RGBA'); sheet.paste(im, (k * SIDE, 0), im)
    sheet.save(HERE / 'obj/pictures.png')
