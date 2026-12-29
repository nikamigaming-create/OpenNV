"""Dust, steam, cold, the flash of a blow and of a shot, as little films of our own: every picture of a film is one sheet, and the plugin shows them one after the other.
python puffs.py <picture.png> draws them.
"""
import struct, sys
from pathlib import Path
import cv2, numpy as np
import cast                                                              # finds the builder
import build as b

ACROSS, CELL = 4, 256
PICTURES = ACROSS * ACROSS
MIX, ADD = 0x12ED, 0x100D                                                # over what is behind it, or added to it as light is

def noise(seed, size, side=CELL):
    """Soft spots that go on without a seam wherever they are cut."""
    spots = np.tile(np.random.default_rng(seed).random((max(2, side // size),) * 2).astype('f4'), (3, 3))
    return cv2.resize(spots, (3 * side, 3 * side), interpolation=cv2.INTER_CUBIC)[side:2 * side, side:2 * side]
def rough(seed): return .5 * noise(seed, 48) + .3 * noise(seed + 1, 20) + .2 * noise(seed + 2, 8)
X, Z = np.meshgrid(np.linspace(-1, 1, CELL), np.linspace(1, -1, CELL))

def blown(seed, flat, side=384):
    """Smoke that a push drives apart: air is moved picture by picture, whirls included, and carries the smoke with it. A flat one runs along the floor to both sides."""
    chance = np.random.default_rng(seed)
    x, z = np.meshgrid(np.linspace(-1, 1, side), np.linspace(1, -1, side))
    smoke = np.zeros((side, side), 'f4')
    wind = np.zeros((2, side, side), 'f4')
    rows, columns = np.meshgrid(np.arange(side), np.arange(side), indexing='ij')
    fx, fz = np.meshgrid(np.fft.fftfreq(side), np.fft.fftfreq(side))
    square = fx ** 2 + fz ** 2
    square[0, 0] = 1
    for k in range(26):
        angle = chance.uniform(0, 2 * np.pi)
        size = chance.uniform(.03, .075)
        push = chance.uniform(2.2, 7.5)
        if flat:
            way = (chance.choice((-1, 1)) * chance.uniform(.7, 1), chance.uniform(0, .32))
            at = (chance.uniform(-.14, .14), -.80 + chance.uniform(0, .10))
        else:
            way = (np.cos(angle), np.sin(angle))
            at = (.12 * way[0] * chance.random(), .12 * way[1] * chance.random())
        spot = np.exp(-((x - at[0]) ** 2 + (z - at[1]) ** 2) / size ** 2).astype('f4')
        smoke += spot * .8
        wind[0] += spot * way[0] * push
        wind[1] -= spot * way[1] * push
    smoke *= .55 + .9 * noise(seed + 1, 9, side)
    wind += np.stack([noise(seed + 2, 14, side), noise(seed + 3, 14, side)]) * smoke * 3 - 1.5 * smoke
    pictures = []
    middle, floor = side / 2, side * (.93 if flat else .5)
    move = lambda what: cv2.remap(what, (columns - wind[0] - spreads * (columns - middle)).astype('f4'), (rows - wind[1] - spreads * (.62 if flat else 1) * (rows - floor)).astype('f4'), cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT)
    for step in range(PICTURES * 5):
        spreads = .092 * np.exp(-step / 14)
        flow = np.fft.fft2(wind)
        apart = (fx * flow[0] + fz * flow[1]) / square
        early = max(0., 1 - step / 14)
        # air does not pile up, except in the first push
        flow = np.stack([flow[0] - fx * apart * (1 - early * .55), flow[1] - fz * apart * (1 - early * .55)])
        wind = np.real(np.fft.ifft2(flow)).astype('f4')
        whirl = np.gradient(wind[1], axis=1) - np.gradient(wind[0], axis=0)
        up, along = np.gradient(np.abs(whirl))
        size = np.hypot(up, along) + 1e-5
        wind += np.stack([up / size * whirl, -along / size * whirl]) * .30
        wind[1] -= smoke * .02
        smoke, wind = move(smoke).clip(0), np.stack([move(wind[0]), move(wind[1])]) * .968
        if step % 5 == 0: pictures.append(smoke.copy())
    return pictures

def cloud(t, seed, flat):
    kept = cloud.made.setdefault(seed, blown(seed, flat) if seed not in cloud.made else None)
    smoke = cv2.resize(kept[round(t * (PICTURES - 1))], (CELL, CELL), interpolation=cv2.INTER_AREA)
    above = np.cumsum(cv2.GaussianBlur(smoke, (0, 0), 2), 0) - np.cumsum(cv2.GaussianBlur(smoke, (0, 0), 2), 0).min(0)
    up, along = np.gradient(cv2.GaussianBlur(smoke, (0, 0), 1.6))
    shade = np.clip(1. - .0026 * above + .45 * up - .2 * along, .62, 1.06)
    edge = np.clip((1 - np.maximum(np.abs(X), np.abs(Z))) * 9, 0, 1)
    return np.dstack([shade] * 3 + [(1 - np.exp(-2.2 * smoke)) * edge * min(1, (1 - t) * 2.4)])
cloud.made = {}

def star(t, seed):
    """A blow that lands: uneven spikes of light, a ring that runs away from it, and sparks."""
    chance = np.random.default_rng(seed)
    far, angle = np.hypot(X, Z), np.arctan2(Z, X)
    light = np.zeros((CELL, CELL))
    burst = np.exp(-t * 3.4)
    torn = rough(seed + 40)
    for k in range(17):
        at = 2 * np.pi * (k + chance.uniform(-.3, .3)) / 17
        long = chance.uniform(.34, .98) * (.45 + .75 * min(1, t * 5))
        wide = chance.uniform(.10, .30)
        off = np.abs((angle - at + np.pi) % (2 * np.pi) - np.pi)
        begins = t * .75
        light += np.clip(1.6 - 1.6 * off / (wide * np.clip(1 - far / long, 0, 1) + 1e-4), 0, 1) * (.35 + 1.1 * torn) * np.clip((far - begins) * 9 + 1, 0, 1) * burst * 1.5
    light += np.exp(-(far / .16) ** 2) * burst * 2.2
    light += np.exp(-((far - .12 - .82 * (1 - (1 - t) ** 2.2)) / (.035 + .02 * t)) ** 2) * (1 - t) ** 1.6 * 1.1 * np.clip(2.6 * torn - 1.05, 0, 1)
    for _ in range(40):
        at, pace = chance.uniform(0, 2 * np.pi), chance.uniform(.35, 1.0)
        r = pace * (1 - (1 - t) ** 2) * .95
        x, z = r * np.cos(at), r * np.sin(at) - .16 * t * t
        along = (X - x) * np.cos(at) + (Z - z) * np.sin(at)
        across = -(X - x) * np.sin(at) + (Z - z) * np.cos(at)
        light += np.exp(-(along / (.055 * (1.2 - t))) ** 2 - (across / .013) ** 2) * (1 - t) * 2
    edge = np.clip((1 - far) * 8, 0, 1)
    light = light * edge
    return np.dstack([np.clip(light * k, 0, 1) for k in (1.35, .86, .36)] + [np.clip(light * 1.5, 0, 1)])

def shot(t, seed):
    """Out of a barrel at the left edge, towards the right."""
    chance = np.random.default_rng(seed)
    light = np.zeros((CELL, CELL))
    x = (X + .9) / 1.8
    burst = (1 - t) ** 1.5
    for k in range(9):
        lean, long, wide = chance.uniform(-.5, .5) * (k > 0), chance.uniform(.35, 1.) if k else 1.05, chance.uniform(.04, .09) if k else .17
        light += np.exp(-((Z - lean * x) / (wide * np.sin(np.clip(x / long, 0, 1) * np.pi) ** .6 + 1e-3)) ** 2) * (x > 0) * (x < long) * burst * (1.2 - x / long)
    light *= .6 + .9 * rough(seed + int(t * 15))
    light += np.exp(-((x - .06) ** 2 + (Z / 1.8) ** 2) / .012) * burst * 1.4
    return np.dstack([np.clip(light * k * 1.5, 0, 1) for k in (1.2, .78, .34)] + [np.clip(light * 1.6, 0, 1)])

SHEETS = {'Cloud': lambda t: cloud(t, 3, False), 'Ground': lambda t: cloud(t, 11, True), 'Star': lambda t: star(t, 5), 'Muzzle': lambda t: shot(t, 9)}
# name of the film: its sheet, its colour, how it lies over the picture, and where its quad begins and ends beside its middle, half a side being 1
FILMS = {'Steam': ('Cloud', (.74, .75, .74), MIX), 'Cold': ('Cloud', (.58, .70, .76), MIX), 'Dust': ('Ground', (.72, .62, .46), MIX), 'Puff': ('Cloud', (.72, .62, .46), MIX), 'Star': ('Star', (1, 1, 1), ADD), 'Guarded': ('Star', (.30, .62, 1.), ADD), 'Muzzle': ('Muzzle', (1, 1, 1), ADD)}

def sheet(name):
    whole = np.zeros((ACROSS * CELL, ACROSS * CELL, 4), np.float32)
    for k in range(PICTURES):
        row, column = divmod(k, ACROSS)
        one = SHEETS[name](k / (PICTURES - 1))
        one[[0, -1]] = one[:, [0, -1]] = 0
        whole[row * CELL:(row + 1) * CELL, column * CELL:(column + 1) * CELL] = one * 255
    return whole

def film(name):
    """One quad for each picture, all in the same place, with its light coming from itself."""
    P, f = struct.pack, b.nif.File()
    f.blocks.append(None)
    sheet_, colour, over = FILMS[name]
    shapes = []
    still = P('<12ff', 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 1)
    file = b.art(f'Puff{sheet_}').encode()
    mix = f.add('NiAlphaProperty', P('<iIiHB', -1, 0, -1, over, 0))
    for k in range(PICTURES):
        # the game ties a look to the first shape it draws with it, so each picture has its own
        look = f.add('BSShaderNoLightingProperty', P('<iIi', -1, 0, -1) + P('<HIIIfI', 1, 33, 0x82000000, 0x21, 1., 3) + P('<I', len(file)) + file + P('<4f', 0, 0, 1, 1))
        row, column = divmod(k, ACROSS)
        v = np.array([(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)], float)
        uv = (np.array([(0, 1), (1, 1), (1, 0), (0, 0)]) + (column, row)) / ACROSS
        m = b.nif.Mesh(b.nif.Skin(b.art(f'Puff{sheet_}'), b.art('flat_n')), v, np.tile((0., -1, 0), (4, 1)), uv, np.tile((*colour, .8 if over == MIX else 1.), (4, 1)), np.array([(0, 1, 2), (0, 2, 3)]))
        data = f.add('NiTriShapeData', b.nif.shape_data(m))
        shapes.append(f.add('NiTriShape', P('<iIiHH', f.text(f'{name}:{k}'), 0, -1, 14, 8) + still + P('<I', 2) + P('<ii', mix, look) + P('<i', -1) + P('<iiIiB', data, -1, 0, -1, 0)))
    f.blocks[0] = ('BSFadeNode', P('<i', f.text(f'FCRing{name}')) + P('<I', 0) + P('<iHH', -1, 14, 8) + still + P('<Ii', 0, -1) + P('<I', len(shapes)) + b''.join(P('<i', s) for s in shapes) + P('<I', 0))
    raw = f.bytes()
    return b.nif.check(raw)[1]

def crumb(colour):
    """Something small that flies: longer than wide, bright by itself."""
    round_ = [(np.cos(a) * .32, np.sin(a) * .32) for a in np.arange(4) * np.pi / 2]
    v = np.array([(-1, 0, 0), *((-.1, y, z) for y, z in round_), (1, 0, 0)], float)
    t = [f for k in range(4) for f in ((0, 1 + (k + 1) % 4, 1 + k), (5, 1 + k, 1 + (k + 1) % 4))]
    return b.mesh(v, b.nif.unit(v), np.array(colour) * np.linspace(.55, 1, 6)[:, None], np.array(t))
CRUMBS = {'Sweat': (.80, .90, .94), 'Blood': (.42, .015, .01), 'Spark': (1., .72, .30), 'Chip': (.72, .92, 1.)}

def written(meshes, pictures, older):
    for name, colour in CRUMBS.items():
        if older(meshes / f'{name}.nif', Path(__file__)):
            (meshes / f'{name}.nif').write_bytes(b.model(f'FCRing{name}', [b.Piece([crumb(colour)], bright=True)]))
    for name in SHEETS:
        if older(pictures / f'Puff{name}.dds', Path(__file__)): (pictures / f'Puff{name}.dds').write_bytes(b.dds(sheet(name)))
    for name in FILMS:
        if older(meshes / f'{name}.nif', Path(__file__)): (meshes / f'{name}.nif').write_bytes(film(name))

if __name__ == '__main__':
    rows = []
    for name in SHEETS:
        s = sheet(name) / 255
        row = np.hstack([s[(k // ACROSS) * CELL:(k // ACROSS + 1) * CELL, (k % ACROSS) * CELL:(k % ACROSS + 1) * CELL] for k in (0, 1, 2, 4, 6, 8, 11, 14)])
        rows.append((.30 + row[..., :3] * row[..., 3:]) if name in ('Star', 'Muzzle') else .30 * (1 - row[..., 3:]) + row[..., :3] * row[..., 3:] * (.9, .85, .75))
    cv2.imwrite(sys.argv[1], (np.vstack(rows)[..., ::-1].clip(0, 1) * 255).astype('u1'))
