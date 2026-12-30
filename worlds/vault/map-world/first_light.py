"""A distant blast for the highway. Coordinates are relative to ground zero.

made(out, at, yaw) returns raw STAT records and persistent, initially disabled
REFRs in slot order. At yaw zero the driver is south of the blast, looking north.
Use one scale for Column and Crown to keep the hot throat joined as it rises.
Flash and Dust expand independently. There are no controllers or collisions.
Use at=(0, 4450, 0) for the highway. illumination() places two actual lights
at the fixed cab and lane, independent of the distant cloud's scale.
"""
from math import cos, pi, sin
from pathlib import Path
import struct

import numpy as np

import build as b
from stage.stand import b as parts
from worlds.classic import nif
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
    soot = ((34, 29, 37), (96, 49, 41), (234, 94, 27), (255, 207, 95))
    flame = ((164, 36, 10), (255, 88, 9), (255, 191, 37), (255, 254, 206))
    dirt = ((64, 41, 39), (151, 75, 39), (229, 141, 61), (255, 219, 127))
    top = np.hstack((_tile(41, .39, soot), _tile(48, .82, soot)))
    lower = np.hstack((_tile(55, .96, flame), _tile(62, .55, dirt)))
    yield 'Smoke', b.dds(np.vstack((top, lower)))
    y, x = (np.mgrid[:SIDE, :SIDE] + .5) * (2 / SIDE) - 1
    r = np.hypot(x, y)
    falloff = np.exp(-3.1 * r * r) * np.clip((.94 - r) * 8, 0, 1)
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
        count = 8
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

    def ring(self, radius, depth, height, width, tint, ripple):
        """A luminous rim in world space, split at the left and right extremes.

        Each half runs from left to right for forward winding. The outside is
        dimmer than the approaching lip. The texture fades to zero on both hems.
        """
        angle = np.linspace(-pi / 2, pi / 2, 25)
        u, v = np.sin(angle), np.cos(angle)
        n = len(angle)
        i = np.arange(n - 1)
        faces = np.vstack((np.c_[i, i+1, i+n], np.c_[i+n, i+1, i+n+1]))
        for side in (1, -1):
            phase = angle if side < 0 else pi - angle
            wave = .7*np.cos(5*phase) + .3*np.sin(9*phase)
            x, y = radius*u, side*depth*v
            z = height + ripple*wave
            w = width*(1 + .19*wave)
            vertices = np.vstack((np.c_[x, y, z-w], np.c_[x, y, z+w]))
            uv = np.c_[np.tile(.5 + .03*u, 2), np.repeat([.99, .01], n)]
            colours = np.tile(tint, (2*n, 1))
            # The front doubles back in perspective at cos(angle) = depth / distance.
            # Fade before that point, allowing the fastest rim to reach scale 1.35.
            tangent = 1.35*depth/4450 if side < 0 else 0
            fade = np.clip((v - tangent) / .31, 0, 1)
            fade = fade*fade*(3 - 2*fade) * (.82 + .17*wave)
            colours[:, 3] *= np.tile(fade, 2) * (.42 if side > 0 else 1.)
            self.glow.append((side*depth, vertices, uv, colours, faces))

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
    # A white ignition seen through two broader amber shells, never a screen quad.
    cloud.add((0, 240, 318), (2810, 300, 1690), tint=(1., .32, .035, .81))
    cloud.add((0, 30, 361), (1880, 324, 1190), tint=(1., .64, .19, .94))
    cloud.add((0, -120, 343), (1230, 322, 898), tint=(1., .89, .62, 1.))
    cloud.add((0, -292, 320), (870, 256, 639))
    cloud.add((0, -434, 236), (2640, 0, 109), tint=(1., .87, .57, .92))
    cloud.ring(1790, 1430, 135, 95, (1., .68, .22, .92), 8)
    rng = np.random.default_rng(197)
    for angle in rng.uniform(.12, pi - .12, 13):
        length = rng.uniform(700, 1450)
        cloud.add((.65 * length * cos(angle), -378, 216 + .65 * length * sin(angle)),
                  (length, 0, rng.uniform(12, 62)), tilt=angle, tint=(1., .65, .28, .2))
    return cloud


def column():
    cloud = Cloud()
    rng = np.random.default_rng(342)
    # Rising, twisting stem with a narrow waist and a flare into the cap.
    for i in range(13):
        t = i / 12
        radius = 225 + 614 * (t - .46) ** 2 + rng.uniform(-24, 27)
        x = 80 * t + 36 * sin(13 * t) + rng.uniform(-20, 20)
        z = 87 + 625 * t
        cloud.add((x, 110*sin(7*t), z), (radius, 124, 183), FIRE, tilt=.23 * sin(17 * t))
        side = 1 if i % 2 else -1
        cloud.add((x + side * .76 * radius, -95, z), (.84 * radius, 99, rng.uniform(136, 203)),
                  COAL if i % 3 else SMOKE, tilt=-side * rng.uniform(.18, .57))
        if i % 3 == 1:
            cloud.add((x + side*radius*.43, -267, z), (106, 0, 212),
                      tilt=-side*.28, tint=(1., .58, .09, .71))
    cloud.add((60, -227, 417), (499, 122, 650), tilt=-.08, tint=(1., .33, .02, .61))
    cloud.add((7, -334, 143), (949, 88, 287), tint=(1., .58, .12, .98))
    return cloud


def crown():
    cloud = Cloud()
    rng = np.random.default_rng(301)
    # A rolling torus, luminous below, cold and ragged along the outer rim.
    for i in range(20):
        a = 2 * pi * i / 20
        x = 87 + 1040 * cos(a)
        y = 610 * sin(a)
        z = 803 + rng.uniform(-37, 45) + 29 * cos(a)
        size = rng.uniform(178, 247)
        cloud.add((x, y, z), (size * 1.55, 148, size), SMOKE, tilt=.25 * cos(a))
        cloud.add((x * .94, y - 26, z - 101), (size*1.23, 115, size * .7), COAL, tilt=-.4 * cos(a))
    for i in range(11):
        t = (i - 5) / 5
        z = 836 + 157 * (1 - t * t) + rng.uniform(-36, 30)
        cloud.add((102 + 918 * t, 86, z), (321, 166, 215), SMOKE, tilt=-.27 * t)
    for i in range(10):
        t = (i - 4.5) / 4.5
        y = -649 + 236*t*t
        z = 689 + 40 * sin(i * 1.95) + 41*t*t
        cloud.add((77 + 896*t, y, z), (rng.uniform(225, 325), 122, rng.uniform(95, 157)),
                  FIRE if i % 3 != 0 else COAL, tilt=.3 * sin(i))
        cloud.add((77 + 896*t, y-165, z-28), (289, 0, 185),
                  tilt=-.28*t, tint=(1., .39, .04, rng.uniform(.37, .68)))
    cloud.ring(1350, 835, 669, 54, (1., .56, .12, .73), 26)
    cloud.add((90, 752, 812), (2130, 0, 815), tint=(1., .24, .07, .36))
    cloud.add((83, -832, 658), (1340, 0, 341), tint=(1., .32, .03, .52))
    return cloud


def dust():
    cloud = Cloud()
    rng = np.random.default_rng(171)
    for i in range(26):
        a = 2 * pi * i / 26
        x = rng.uniform(994, 1225) * cos(a)
        y = 1020 * sin(a)
        height = rng.uniform(94, 184)
        cloud.add((x, y, .41 * height), (rng.uniform(207, 292), 113, height),
                  SAND, tilt=rng.uniform(-.17, .17), tint=(1., .95, .9, rng.uniform(.62, .93)))
    for side in (-1, 1):
        for i in range(4):
            x = side * (178 + 122 * i)
            cloud.add((x, -122, 122), (131, 70, 182 - i * 21), COAL,
                      tilt=-side * (.24 + i * .19), tint=(.85, .82, .74, .78))
    # The pressure front outruns the dust. At scale 1.35 its leading arc
    # crosses the illuminated road 1426 units from the driver's seat.
    cloud.ring(2240, 2240, 62, 32, (1., .73, .31, .83), 11)
    cloud.ring(1540, 1620, 138, 72, (1., .39, .045, .74), 22)
    cloud.add((0, -1150, 121), (1780, 0, 202), tint=(1., .42, .06, .45))
    for i in range(46):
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


def illumination():
    """Return fixed LIGH and initially disabled REFR bytes for the FCRoad cell."""
    lights, refs = [], []
    # Bounce the flash between the driver and the gauges, above the wheel
    # hub. The other source reaches the road beyond the long bonnet.
    for slot, (title, at, reach, rgb, power) in enumerate((
            ('Cab', (11, 15, 175), 185, (255, 222, 174), 3.4),
            ('Road', (-105, 1340, 330), 1550, (255, 142, 53), 2.55)), 4):
        name = 'FCFirstLight' + title
        data = sub('EDID', name) + sub('OBND', struct.pack('<6h', -3, -3, -3, 3, 3, 3))
        data += sub('DATA', struct.pack('<iI4BIffIf', -1, reach, *rgb, 0, 0, 1., 90., 0, 0.))
        data += sub('FNAM', struct.pack('<f', power))
        lights.append(rec('LIGH', BASE + slot, data))
        refs.append(ref(FIRST + slot, BASE + slot, at, 0, name=name + 'Ref', persist=True, flags=0x800))
    return b''.join(lights), b''.join(refs)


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
