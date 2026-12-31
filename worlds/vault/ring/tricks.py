"""What the special moves need besides bodies: ice, the light a bullet leaves, and a coat of frost. Used by ring.py."""
import struct
import numpy as np
import build as b
from wastes.crosscountry.records import rec, sub

P = struct.pack

def frost(form):
    """A pale blue coat over a whole body, with a white edge, for as long as it is asked for."""
    data = bytearray(308)
    whole, edge = (88, 146, 186, 0), (168, 214, 236, 0)
    def put(at, layout, *values): struct.pack_into('<' + layout, data, at, *values)
    put(0, 'I', 8)                                                       # no particles
    # laid over what is there, as strong as it says
    put(4, '3I', 5, 1, 3)
    put(92, 'I', 6)
    # there at once, and gone by itself
    put(16, '4B3f', *whole, .10, 1.2, .2)
    put(32, '3f', .30, 0, 1)
    put(52, 'f4B3f', 2.6, *edge, .10, 1.2, .2)
    put(72, '3f', .5, 0, 1)
    put(84, '2f', .34, .6)
    put(96, '4I', 5, 1, 4, 6)
    return rec('EFSH', form, sub('EDID', 'FCRingFrost') + sub('ICON', '') + sub('ICO2', '') + sub('NAM7', '') + sub('DATA', bytes(data)))

def flat(faces, colours):
    """Triangles with an edge between all of them, as ice has, and with the light of the room painted on."""
    v = np.array(faces).reshape(-1, 3)
    n = np.cross(v[1::3] - v[::3], v[2::3] - v[::3])
    n /= np.linalg.norm(n, axis=1)[:, None]
    lamp = np.array((-.45, -.65, .61))
    light = .42 + .40 * np.clip(n @ lamp, 0, 1) + .35 * np.clip(n @ lamp, 0, 1) ** 12
    return b.mesh(v, np.repeat(n, 3, 0), np.clip(np.array(colours).reshape(-1, 3) * np.repeat(light, 3)[:, None], 0, 1), np.arange(len(v)).reshape(-1, 3))

def ice():
    """Spikes that have grown out of the floor around somebody's feet, no two alike."""
    chance = np.random.default_rng(451)
    faces, colours = [], []
    deep, pale = np.array((.36, .60, .78)), np.array((.88, .97, 1.))
    for k in range(26):
        near = k % 2
        angle = k * 2.399 + chance.uniform(-.2, .2)
        away = chance.uniform(9, 15) if near else chance.uniform(16, 27)
        tall = chance.uniform(20, 46) if near else chance.uniform(7, 20)
        wide = tall * chance.uniform(.10, .17) + 1.2
        out = np.array((np.cos(angle), np.sin(angle), 0))
        up = np.array((0, 0, 1.)) + out * chance.uniform(.12, .5)
        up /= np.linalg.norm(up)
        side = np.cross(up, out)
        side /= np.linalg.norm(side)
        front = np.cross(side, up)
        foot = out * away * np.array((1, .8, 1)) - np.array((0, 0, 3.))
        turns = np.arange(6) * np.pi / 3 + chance.uniform(0, 1)
        around = lambda high, share: [foot + up * high + (side * np.cos(t) + front * np.sin(t)) * wide * share * chance.uniform(.85, 1.1) for t in turns]
        low, neck = around(0, 1), around(tall * .66, .72)
        tip = foot + up * tall + front * wide * .3
        for j in range(6):
            n = (j + 1) % 6
            tint = chance.uniform(.9, 1.06)
            for corners, shades in (((low[j], low[n], neck[n]), (0, 0, .6)), ((low[j], neck[n], neck[j]), (0, .6, .6)), ((neck[j], neck[n], tip), (.6, .6, 1))):
                faces.append(corners)
                colours.append([np.clip((deep + (pale - deep) * s) * tint, 0, 1) for s in shades])
    return b.model('FCRingIce', [b.Piece([flat(faces, colours)], bright=True)])

def tracer(): return b.model('FCRingTracer', [b.Piece([b.box((-46, -.35, -.35), (0, .35, .35), (1, .86, .45))], bright=True)])
