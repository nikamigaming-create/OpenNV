"""A distant blast for the highway. Coordinates are relative to ground zero.

made(out, at, yaw) returns raw STAT records and persistent, initially disabled
REFRs in slot order. At yaw zero the driver is south of the blast, looking north.
Use one scale for Column and Crown to keep the hot throat joined as it rises.
Flash and Dust can expand independently. There are no controllers or collisions.
The default distance suits an open view. From the existing highway cab, use
at=(0, 6000, 0) so the crown still fits below the roof at full scale.
"""
from math import cos, pi, sin
from pathlib import Path
import struct

import numpy as np

import build as b
from stage.stand import b as parts
from wastes.classic import nif
from wastes.crosscountry.records import rec, ref, sub


BASE = b.OWN | 0x1B00
FIRST = b.OWN | 0x1B10
NAMES = ('Flash', 'Column', 'Crown', 'Dust')
FOLDER = Path(b.FOLDER) / 'FirstLight'
ADDITIVE = 0x100D                  # source alpha plus the scene
SMOKE, COAL, FIRE, SAND = range(4)
SIDE = 128                         # one tile of the two-by-two smoke atlas


def _tile(seed, level, palette):
    """Light an irregular cluster of lobes from underneath, through its own soot."""
    rng = np.random.default_rng(seed)
    y, x = (np.mgrid[:SIDE, :SIDE] + .5) * (2 / SIDE) - 1
    u = x + .38 * (b.noise(SIDE, seed) - .5)
    v = y + .38 * (b.noise(SIDE, seed + 1) - .5)
    grain = b.noise(SIDE, seed + 2) - .5
    depth = .47 ** 2 - u * u - v * v
    for angle in np.arange(23) * (2 * pi / 23):
        r = rng.uniform(.26, .58)
        width = rng.uniform(.17, .32)
        lobe = width ** 2 - (u - r * cos(angle)) ** 2 - (v - r * sin(angle)) ** 2
        depth = np.maximum(depth, lobe)
    thick = np.sqrt(np.maximum(0, depth + .042 * grain))
    dy, dx = np.gradient(thick + .08 * grain, 2 / SIDE)
    exposed = (-dy - .28 * dx) / np.sqrt(1 + dx * dx + dy * dy)
    heat = level + .24 * exposed + .3 * y + .53 * grain - .60 * thick
    colour = [np.interp(heat, (0., .35, .7, 1.), channel) for channel in zip(*palette)]
    # The transparent margin survives sampling next to the neighbouring tile.
    fade = np.clip((.92 - np.hypot(x, y)) * 8, 0, 1)
    opacity = (1 - np.exp(-10 * thick)) * fade
    return np.dstack([*colour, 255 * opacity])


def textures():
    soot = ((38, 29, 40), (106, 68, 63), (213, 99, 46), (255, 202, 99))
    flame = ((140, 42, 18), (239, 75, 14), (255, 174, 44), (255, 249, 190))
    dirt = ((52, 41, 50), (133, 83, 62), (201, 143, 90), (255, 210, 137))
    top = np.hstack((_tile(41, .42, soot), _tile(48, .70, soot)))
    lower = np.hstack((_tile(55, .77, flame), _tile(62, .51, dirt)))
    yield 'Smoke', b.dds(np.vstack((top, lower)))
    y, x = (np.mgrid[:SIDE, :SIDE] + .5) * (2 / SIDE) - 1
    r = np.hypot(x, y)
    falloff = np.exp(-4.3 * r * r) * np.clip((.92 - r) * 6, 0, 1)
    yield 'Glare', b.dds(np.dstack([np.ones_like(r) * 255] * 3 + [255 * falloff]))


class Cloud:
    """Batch bowed lobes and shafts of light into one draw per blend mode."""
    def __init__(self):
        self.smoke = []
        self.glow = []

    def add(self, at, radii, tile=None, *, tilt=0., tint=(1., 1., 1., 1.)):
        wide, depth, tall = radii
        # Each lobe curves towards the driver. The different depths give parallax
        # as the cab moves. Narrow streaks need only a single fan.
        rings = (1.,) if not depth else (.62, 1.)
        count = 8 if not depth else 10
        angles = np.arange(count) * (2 * pi / count)
        points = [(0., 0.)]
        faces = []
        for r in rings:
            first = len(points)
            points.extend(zip(r * np.cos(angles), r * np.sin(angles)))
            for i in range(count):
                left = first + i
                right = first + (i + 1) % count
                if first == 1:
                    faces.append((0, left, right))
                else:
                    faces.append((left - count, left, right))
                    faces.append((left - count, right, right - count))
        u, v = np.asarray(points).T
        x = u * wide * cos(tilt) - v * tall * sin(tilt)
        z = u * wide * sin(tilt) + v * tall * cos(tilt)
        y = depth * (u * u + v * v - 1)
        vertices = np.c_[x, y, z] + at
        uv = np.c_[1 + u, 1 - v] / 2
        if tile is not None:
            if len(self.smoke) % 3 == 1:
                uv[:, 0] = 1 - uv[:, 0]
            uv = (uv + (tile % 2, tile // 2)) / 2
        batch = self.glow if tile is None else self.smoke
        batch.append((at[1], vertices, uv, np.tile(tint, (len(u), 1)), np.array(faces)))

    def meshes(self):
        for name, batch, mode in (('Smoke', self.smoke, True), ('Glare', self.glow, ADDITIVE)):
            if not batch:
                continue
            batch.sort(key=lambda row: -row[0])
            _, vertices, uv, colours, faces = zip(*batch)
            offsets = np.cumsum([0] + [len(v) for v in vertices[:-1]])
            vertices = np.vstack(vertices)
            faces = np.vstack([row + offset for row, offset in zip(faces, offsets)])
            origin, edge, tip = vertices[faces].transpose(1, 0, 2)
            normals = np.zeros_like(vertices)
            normal = nif.unit(np.cross(edge - origin, tip - origin))
            for corner in faces.T:
                np.add.at(normals, corner, normal)
            skin = nif.Skin(b.art('FirstLight\\' + name))
            mesh = nif.Mesh(skin, vertices, nif.unit(normals), np.vstack(uv), np.vstack(colours), faces)
            yield parts.Piece([mesh], soft=mode)


def flash():
    cloud = Cloud()
    # A hot spherical front behind a thin, almost horizontal sheet of light.
    cloud.add((0, 80, 245), (2110, 180, 1450), tint=(1., .37, .07, .94))
    cloud.add((0, 0, 252), (1120, 235, 980), tint=(1., .82, .39, 1.))
    cloud.add((0, -60, 242), (630, 270, 620))
    cloud.add((0, -350, 205), (2580, 0, 81), tint=(1., .86, .62, 1.))
    rng = np.random.default_rng(197)
    for angle in rng.uniform(.15, pi - .15, 12):
        length = rng.uniform(470, 1000)
        cloud.add((.65 * length * cos(angle), -378, 216 + .65 * length * sin(angle)),
                  (length, 0, rng.uniform(12, 62)), tilt=angle, tint=(1., .65, .28, .2))
    return cloud


def column():
    cloud = Cloud()
    rng = np.random.default_rng(342)
    # Rising, twisting stem with a narrow waist and a flare into the cap.
    for i in range(15):
        t = i / 14
        radius = 142 + 420 * (t - .46) ** 2 + rng.uniform(-24, 27)
        x = 71 * t + 25 * sin(13 * t) + rng.uniform(-14, 14)
        z = 105 + 887 * t
        cloud.add((x, 60, z), (radius, 71, 196), FIRE, tilt=.23 * sin(17 * t))
        side = 1 if i % 2 else -1
        cloud.add((x + side * .58 * radius, -40, z), (.82 * radius, 73, rng.uniform(135, 191)),
                  COAL if i % 3 else SMOKE, tilt=-side * rng.uniform(.18, .57))
    cloud.add((30, -155, 487), (312, 0, 849), tilt=-.08, tint=(1., .32, .04, .49))
    return cloud


def crown():
    cloud = Cloud()
    rng = np.random.default_rng(301)
    # A rolling torus, luminous below, cold and ragged along the outer rim.
    for i in range(18):
        a = 2 * pi * i / 18
        x = 73 + 629 * cos(a)
        y = 266 * sin(a)
        z = 1040 + rng.uniform(-66, 50) + 42 * cos(a)
        size = rng.uniform(171, 270)
        cloud.add((x, y, z), (size * 1.23, 123, size), SMOKE, tilt=.31 * cos(a))
        cloud.add((x * .91, y - 15, z - 95), (size, 96, size * .67), COAL, tilt=-.4 * cos(a))
    for i in range(9):
        t = (i - 4) / 4
        z = 1100 + 206 * (1 - t * t) + rng.uniform(-35, 55)
        cloud.add((90 + 555 * t, 18, z), (302, 193, 271), SMOKE, tilt=-.36 * t)
    for i in range(7):
        cloud.add((-349 + 133 * i, -267, 948 + 34 * sin(i)),
                  (rng.uniform(210, 270), 100, rng.uniform(103, 164)), FIRE, tilt=.25 * sin(i))
    cloud.add((90, 586, 1070), (1450, 0, 812), tint=(1., .24, .07, .23))
    cloud.add((55, -421, 914), (957, 0, 230), tint=(1., .36, .05, .64))
    return cloud


def dust():
    cloud = Cloud()
    rng = np.random.default_rng(171)
    for i in range(28):
        a = 2 * pi * i / 28
        x = rng.uniform(1050, 1180) * cos(a)
        y = 428 * sin(a)
        height = rng.uniform(84, 191)
        cloud.add((x, y, .41 * height), (rng.uniform(207, 292), 113, height),
                  SAND, tilt=rng.uniform(-.17, .17), tint=(1., .95, .9, rng.uniform(.62, .93)))
    for side in (-1, 1):
        for i in range(4):
            x = side * (178 + 122 * i)
            cloud.add((x, -122, 122), (131, 70, 182 - i * 21), COAL,
                      tilt=-side * (.24 + i * .19), tint=(.85, .82, .74, .78))
    cloud.add((0, -570, 61), (1710, 0, 32), tint=(1., .55, .14, .75))
    for i in range(55):
        # A scatter of incandescent flecks, falling back towards the road.
        t = rng.uniform(.1, .96)
        reach = rng.choice((-1, 1)) * rng.uniform(460, 1240)
        height = rng.uniform(150, 514)
        tangent = np.arctan2(4 * height * (1 - 2 * t), reach)
        at = (reach * t, rng.uniform(-440, -215), 50 + height * 4 * t * (1 - t))
        cloud.add(at, (rng.uniform(8, 41), 0, rng.uniform(3, 8)),
                  tilt=tangent, tint=(1., rng.uniform(.31, .84), .21, rng.uniform(.51, .99)))
        if i % 3 == 0:
            # Cool fragments silhouetted against the base of the fire.
            cloud.add((at[0] * .56, at[1] - 115, at[2] * .87), (13, 0, 5), SMOKE,
                      tilt=tangent + i, tint=(.33, .28, .32, .91))
    return cloud


def made(out, at=(0, 4300, 0), yaw=0):
    """Write a fresh, self-contained set of art, returning STAT and REFR contents."""
    if len(at) != 3 or not np.isfinite((*at, yaw)).all():
        raise ValueError('Expected a finite XYZ origin and yaw in degrees')
    out = Path(out)
    files = {out / 'textures' / FOLDER / (name + '.dds'): raw for name, raw in textures()}
    stats, refs = [], []
    for slot, (title, make) in enumerate(zip(NAMES, (flash, column, crown, dust))):
        name = 'FCFirstLight' + title
        pieces = list(make().meshes())
        vertices = np.vstack([mesh.v for part in pieces for mesh in part.meshes])
        bounds = np.floor(vertices.min(0)), np.ceil(vertices.max(0))
        path = FOLDER / (title + '.nif')
        fields = sub('EDID', name) + sub('OBND', struct.pack('<6h', *np.ravel(bounds).astype(int)))
        fields += sub('MODL', str(path).replace('/', '\\'))
        stats.append(rec('STAT', BASE + slot, fields))
        refs.append(ref(FIRST + slot, BASE + slot, at, yaw, name=name + 'Ref', persist=True, flags=0x800))
        files[out / 'meshes' / path] = parts.model(name, pieces)
    if any(path.parent.resolve() != path.parent.absolute() for path in files):
        raise ValueError('Redirected first light output folder')
    if any(path.exists() or path.is_symlink() for path in files):
        raise FileExistsError('The first light art already exists')
    for path, data in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as target:
            target.write(data)
    return b''.join(stats), b''.join(refs)
