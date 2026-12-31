"""How the drive to the Capital ends: a bridge gives way, her door is opened from inside, and somebody down there makes a copy.

Nobody says what happened, here or later. The truck floats in the cell of the road, so that nothing has to load before the birth.
begin/BirthRoad.txt plays it, frame by frame. The bridge is crossing.py, the woman is the third of road_cast.py.
"""
from math import pi, sin
from pathlib import Path
import io
import struct
import wave

import numpy as np
from PIL import Image, ImageFont

import build as b
import road_cast
from hazards import Coachwork
from last_hill import AWAY, NIGHT, solid
from license_card import dds
from waybill import mark
from worlds.classic import nif
from wastes.crosscountry.records import group, rec, ref, sub

P = struct.pack
BASE, FIRST, IDLE, SOUND = (b.OWN | k for k in (0x1F40, 0x1F50, 0x1F60, 0x1F68))
FOLDER = Path(b.FOLDER) / 'BirthRoad'
SEAT = 74, -10, 75                                                      # her feet's place, for the seat on the right. The script has the same numbers
CHROME, LAMP, GREEN = (205, 214, 218), (206, 255, 226), (96, 255, 158)
RATE = 22050


class Poses(road_cast.Poses):
    def seated(self, out, wave):
        """On the right half of the bench, both hands on her door. She looks at the driver, then the door is open and she goes."""
        pose = dict(self.rest)
        turn, place = self.rest[self.rig.BODY]
        pose[self.rig.BODY] = turn, place + (0, 0, -24)
        for side, x in (('L', -8), ('R', 9)):
            pose = self.body.reach(pose, side + ' leg', (x, 34, 13), (.1 * np.sign(x), 1, 1))
        right, left = ((39, 13, 84), (30, 20, 78)) if out else ((25.5, 12, 72 + wave), (22, 22, 66 - wave))
        pose = self.body.reach(pose, 'R arm', right, (.4, -1, -1))
        pose = self.body.reach(pose, 'L arm', left, (-.6, .2, -1))
        return self.look(pose, -62 if out else 52 + 4 * wave, 4)

    def movements(self):
        for name, out, period in (('Sit', 0, 1.5), ('Go', 1, .8)):
            seam = self.motion.SEAM

            def at(t, out=out, period=period):
                pose = self.seated(out, sin(2 * pi * np.clip((t - seam) / period, 0, 1)))
                return {bone: (self.body.held(pose, bone)[0], offset) for bone, (_, offset) in pose.items()}
            yield name, self.motion.drawn(self.like, 'Birth' + name, period + 2 * seam, at, seam)


def shell(reach):
    """Black on all sides, seen from the inside."""
    box = b.box((-reach,) * 3, (reach,) * 3, NIGHT)
    box.t = box.t[:, ::-1]
    box.n = -box.n
    return [box]


def water():
    """The river at night, small waves near the eyes and long ones far out."""
    line = np.sinh(np.linspace(-1, 1, 71) * 4.2) / np.sinh(4.2) * 6500
    x, y = np.meshgrid(line, line)
    near = np.clip(1 - np.hypot(x, y) / 1500, 0, 1)
    z = near * (.9 * np.sin(x * .09 + 1.7 * np.sin(y * .031)) + .7 * np.sin(y * .12 + x * .05)) - .9
    dye = np.array((20, 32, 30.)) + (np.sin(x * .02 + y * .043) * np.sin(y * .017) * 5)[..., None]
    k = np.arange(70 * 71).reshape(70, 71)[:, :-1].ravel()
    t = np.r_[np.c_[k, k + 1, k + 72], np.c_[k, k + 72, k + 71]]
    v = np.c_[x.ravel(), y.ravel(), z.ravel()]
    a, c = np.gradient(z, line, axis=1), np.gradient(z, line, axis=0)
    n = np.c_[-a.ravel(), -c.ravel(), np.ones(a.size)]
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    skin = nif.Skin(b.art('white'), b.art('flat_n'), shine=.55, gloss=46.)
    return [nif.Mesh(skin, v, n, v[:, :2] / 90, np.c_[dye.reshape(-1, 3) / 255, np.ones(len(v))], t)]


def handle():
    """The inside handle of the right door."""
    body = Coachwork()
    body.lathe((0, 0, 0), (-1, 0, 0), [(0, 2.6), (1.2, 2.4), (1.6, 1.2)], CHROME, 'metal', 16)
    body.rod(((-1.4, 0, 0), (-2.6, 0, 0), (-3., 2.5, -.4), (-3., 9.5, -1.6)), (.8, .8, .75, .95), CHROME, 'metal', 8)
    return body.meshes()


def bar():
    """The lamp of a copying machine, on its way across."""
    glow = tuple(c / 255 for c in LAMP)
    core = b.box((-.8, -.2, -30), (.8, .2, 30), LAMP)
    halo = b.box((-2.6, .3, -30), (2.6, .5, 30), LAMP)
    return [solid(halo.v, halo.t, (60, 120, 92), (.16, .34, .25)), solid(core.v, core.t, LAMP, glow)]


def window(name):
    """A lit pane of the machine, upright, facing whoever is in front of it."""
    glow = 1., 1., 1.
    skin = nif.Skin(b.art('FCBirth' + name), b.art('flat_n'), glow=glow)
    v = np.array(((-19, 0, -4.75), (19, 0, -4.75), (19, 0, 4.75), (-19, 0, 4.75)), float)
    return [nif.Mesh(skin, v, np.tile((0., -1., 0.), (4, 1)), np.array(((0, 1), (1, 1), (1, 0), (0, 0)), float),
                     np.ones((4, 4)), np.array(((0, 1, 2), (0, 2, 3))))]


def pane(words):
    """Green letters behind dark glass, as a machine of 2077 says things."""
    sheet = Image.new('RGBA', (1024, 256), (4, 12, 8, 255))
    for k, line in enumerate(words):
        wide = round(ImageFont.truetype('ROCKB.TTF', 76).getlength(line) * 1.24)
        mark(sheet, (70, 38 + 96 * k, wide, 66), line, 'ROCKB.TTF', GREEN, spacing=8)
    rows = np.asarray(sheet).copy()
    rows[::5, :, :3] = rows[::5, :, :3] * .62
    return dds(1024, 256, Image.fromarray(rows).tobytes('raw', 'BGRA'))


PANES = {'Panel': ('PLACE ORIGINAL', 'FACE DOWN'), 'Count': ('COPIES   1', 'READY')}
THINGS = (('Dark', lambda: shell(70)), ('Shut', lambda: shell(16)), ('Water', water), ('Handle', handle), ('Bar', bar),
          ('Panel', lambda: window('Panel')), ('Count', lambda: window('Count')))
HOLD = (-14, -5, -8), (3, 15, 7)


def heart(t, at, loud=1.):
    """One beat: two soft thumps."""
    out = np.zeros_like(t)
    for late, strong, pitch in ((0, 1., 52), (.27, .72, 64)):
        u = t - at - late
        on = u > 0
        out[on] += strong * np.sin(2 * pi * (pitch * u[on] - 26 * u[on] ** 2 * (u[on] < .5))) * np.exp(-u[on] * 17) * np.clip(u[on] * 160, 0, 1)
    return loud * out


def dark():
    """Nine seconds: a heart, a machine that warms up and sweeps twice, and in the end a second heart beside the first."""
    t = np.arange(int(9.4 * RATE)) / RATE
    luck = np.random.default_rng(1077)
    sound = sum(heart(t, .4 + 1.02 * k, .8) for k in range(9))
    sound += sum(heart(t, 6.3 + .47 * k, .2 + .05 * k) for k in range(6))
    air = np.convolve(luck.normal(size=t.size), np.ones(40) / 40, 'same')
    for start in (3., 5.8):
        u = np.clip((t - start) / 1.7, 0, 1)
        on = np.sin(pi * u) ** .5
        sound += on * (.10 * np.sin(2 * pi * (119.5 * t)) + .05 * np.sin(2 * pi * 239 * t) + .05 * np.sin(2 * pi * np.cumsum(410 + 190 * u) / RATE) + .32 * air)
        for click in (start - .05, start + 1.72):
            v = t - click
            sound += (v > 0) * np.exp(-np.clip(v, 0, 9) * 130) * luck.normal(size=t.size) * .4
    return sound


def sink():
    """The cab fills: a rush that closes over one's head."""
    t = np.arange(int(3.6 * RATE)) / RATE
    noise = np.random.default_rng(84).normal(size=t.size)
    wide, deep = np.convolve(noise, np.ones(6) / 6, 'same'), np.convolve(noise, np.ones(90) / 90, 'same')
    under = np.clip((t - 1.9) / .5, 0, 1)
    sound = (1 - under) * wide * .5 * np.clip(t * 4, 0, 1) + under * deep * 2.2 * np.clip((3.6 - t) / 1.2, 0, 1)
    for at, pitch in ((2.2, 210), (2.45, 260), (2.62, 190), (2.95, 300), (3.1, 240)):
        u = np.clip(t - at, 0, .16)
        sound += .22 * np.sin(2 * pi * (pitch * u + 900 * u * u)) * np.sin(pi * u / .16)
    return sound


def wav(sound):
    sound = np.clip(sound / max(1., abs(sound).max() * 1.05), -1, 1)
    out = io.BytesIO()
    with wave.open(out, 'wb') as stream:
        stream.setnchannels(1), stream.setsampwidth(2), stream.setframerate(RATE)
        stream.writeframes((sound * 30000).astype('<i2').tobytes())
    return out.getvalue()


def made(out, script):
    """Gives (records by kind, statics, persistent places)."""
    files, stats, uses, held, idles, sounds = {}, [], [], [], [], []
    for k, (name, make) in enumerate(THINGS):
        meshes = make()
        points = np.vstack([m.v for m in meshes])
        path = FOLDER / (name + '.nif')
        if name == 'Handle':
            box = b.box(*HOLD, NIGHT)
            files[Path('meshes') / path] = nif.static('FCBirth' + name, meshes, (box.v, box.t))
            points = np.vstack((points, HOLD))
        else:
            files[Path('meshes') / path] = nif.static('FCBirth' + name, meshes)
        fields = sub('EDID', 'FCBirth' + name) + sub('OBND', P('<6h', *np.floor(points.min(0)).astype(int), *np.ceil(points.max(0)).astype(int)))
        model = sub('MODL', str(path).replace('/', '\\'))
        if name == 'Handle':
            uses.append(rec('ACTI', BASE + k, fields + sub('FULL', 'Her door') + model + sub('SCRI', script)))
        else:
            stats.append(rec('STAT', BASE + k, fields + model))
        held.append(ref(FIRST + k, BASE + k, AWAY[:3], 0, name='FCBirth' + name + 'Ref', persist=True))
    for name, words in PANES.items():
        files[Path(b.art('FCBirth' + name).replace('\\', '/'))] = pane(words)
    for k, (name, raw) in enumerate(Poses().movements()):
        path = Path('Characters/_Male/IdleAnims/FCRoad') / f'Birth{name}.kf'
        files[Path('meshes') / path] = raw
        idles.append(rec('IDLE', IDLE + k, sub('EDID', 'FCBirth' + name) + sub('MODL', str(path).replace('/', '\\')) + sub('ANAM', bytes(8))
                         + sub('DATA', bytes((0x47, 255, 255, 0, 0, 0, 0, 0)))))
    for k, (name, make) in enumerate((('Dark', dark), ('Sink', sink))):
        files[Path('sound/fx/FCVault') / f'Birth{name}.wav'] = wav(make())
        # In both ears, from no place at all.
        shape = P('<BBbBIhBB5hhiii', 84, 28, 0, 0, 0x40, 0, 0, 0, 100, 50, 20, 5, 0, 60, 128, 0, 0)
        sounds.append(rec('SOUN', SOUND + k, sub('EDID', f'FCBirth{name}Sound') + sub('OBND', bytes(12))
                          + sub('FNAM', f'fx\\FCVault\\Birth{name}.wav') + sub('RNAM', b'\0') + sub('SNDD', shape)))
    for path, raw in files.items():
        target = Path(out) / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(raw)
    groups = b''.join(group(kind, 0, b''.join(rows)) for kind, rows in (('ACTI', uses), ('IDLE', idles), ('SOUN', sounds)))
    return groups, b''.join(stats), b''.join(held)
