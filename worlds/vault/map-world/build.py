"""Build the map world: a plugin for New Vegas that asks for nothing but the base game.

python build.py <pieces.npz> <mod folder>
Our own small vault holds the map of America in a sunken table. All of it is drawn from our own numbers.
"""
import struct, sys
from pathlib import Path
import numpy as np
ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'worlds/classic/nif.py').is_file())
sys.path[:0] = [str(ROOT), str(ROOT.parent / 'ttwvr-seated-controls')]
from worlds.classic import nif
from wastes.crosscountry.records import group, rec, ref, sub

P = struct.pack
KEY, PLUGIN, FOLDER = 'FCVault', 'OpenNV.esp', 'OpenNV'
OWN = 1 << 24
UNIT = 28.                    # game units to one unit of the table
SUNK = -14.                   # how deep the map lies below the floor one stands on


def dds(pixels):
    """An uncompressed texture with all its smaller copies."""
    pixels = np.asarray(pixels, 'f4'); levels = []
    while True:
        levels.append(np.clip(pixels[..., [2, 1, 0, 3]], 0, 255).astype('u1').tobytes())
        if pixels.shape[0] == 1: break
        pixels = pixels.reshape(pixels.shape[0] // 2, 2, pixels.shape[1] // 2, 2, 4).mean((1, 3))
    side = 1 << len(levels) - 1
    head = P('<4s7I44x', b'DDS ', 124, 0x2100F, side, side, side * 4, 0, len(levels)) + P('<2I4s5I', 32, 0x41, b'', 32, 0xff0000, 0xff00, 0xff, 0xff000000) + P('<5I', 0x401008, 0, 0, 0, 0)
    return head + b''.join(levels)


def noise(side, seed, octaves=6):
    """Rough ground that repeats without a seam."""
    g, total, weight = np.random.default_rng(seed), np.zeros((side, side)), 0.
    for k in range(octaves):
        n = 4 << k
        if n > side: break
        field = g.random((n, n)); at = np.arange(side) * n / side; i = at.astype(int); f = at - i; f = f * f * (3 - 2 * f); j = (i + 1) % n
        rows = field[:, i] * (1 - f) + field[:, j] * f
        total += (rows[i] * (1 - f)[:, None] + rows[j] * f[:, None]) * .55 ** k; weight += .55 ** k
    return total / weight


def textures(folder):
    folder.mkdir(parents=True, exist_ok=True)
    grain = noise(256, 5)
    flat = np.dstack([np.full((4, 4), 128.), np.full((4, 4), 128.), np.full((4, 4), 255.), np.full((4, 4), 0.)])
    soil = 150 + 210 * (grain - .5); full = np.full_like(soil, 255.)
    slope = np.stack([np.roll(grain, 1, 1) - np.roll(grain, -1, 1), np.roll(grain, 1, 0) - np.roll(grain, -1, 0)], -1) * 9
    n = np.dstack([slope, np.ones((256, 256))]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    for name, pixels in (('white', np.full((4, 4, 4), 255.)), ('flat_n', flat), ('soil', np.dstack([soil, soil, soil, full])), ('soil_n', np.dstack([127.5 + 127.5 * n, full * .1]))):
        (folder / f'{name}.dds').write_bytes(dds(pixels))


def art(name): return f'textures\\{FOLDER}\\{name}.dds'


class Piece:
    """A few meshes that hold still, or that drive along a path for ever."""
    def __init__(self, meshes, bright=False, path=None): self.meshes, self.bright, self.path = meshes, bright, path


def model(name, pieces, solid=None):
    f = nif.File(); f.blocks.append(None); top = []
    still = P('<12ff', 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 1)
    for number, piece in enumerate(pieces):
        shapes, mover = [], None
        if piece.path is not None: mover = f.add('NiNode', b'')
        for m in (p for whole in piece.meshes for p in nif.split(whole)):
            if piece.bright:
                file = m.skin.diffuse.encode()
                look = f.add('BSShaderNoLightingProperty', P('<iIi', -1, 0, -1) + P('<HIIIfI', 1, 33, 0x82000000, 0x21, 1., 3) + P('<I', len(file)) + file + P('<4f', 0, 0, 1, 1))
                props = [look]
            else:
                files = (m.skin.diffuse, m.skin.normal, '', '', '', '')
                cloth = f.add('BSShaderTextureSet', P('<I', 6) + b''.join(P('<I', len(x)) + x.encode() for x in files))
                look = f.add('BSShaderPPLightingProperty', P('<iIi', -1, 0, -1) + P('<HIIIfIififf', 1, 1, 0x82000000 | (1 if m.skin.shine else 0) | (0x4000008 if m.skin.blend else 0), 0x21, 1., 3, cloth, 0., 0, 4., 1.))
                stuff = f.add('NiMaterialProperty', P('<iIi', -1, 0, -1) + P('<3f3f3f', *[m.skin.shine] * 3, 0, 0, 0, m.skin.gloss, 1., 1.))
                props = [stuff, look]
                # Without this the game draws a thin layer as a thick one, up to a straight edge.
                if m.skin.blend: props.append(f.add('NiAlphaProperty', P('<iIiHB', -1, 0, -1, 4845, 0)))
            data = f.add('NiTriShapeData', nif.shape_data(m))
            head = P('<iIiHH', f.text(f'{name}:{number}:{len(shapes)}'), 0, -1, 14, 8) + still + P('<I', len(props)) + b''.join(P('<i', p) for p in props) + P('<i', -1)
            shapes.append(f.add('NiTriShape', head + P('<iiIiB', data, -1, 0, -1, 0)))
        if mover is None: top += shapes; continue
        times, points, turns = piece.path
        keys = f.add('NiTransformData', P('<II', len(times), 1) + np.c_[times, turns].astype('<f4').tobytes() + P('<II', len(times), 1) + np.c_[times, points].astype('<f4').tobytes() + P('<I', 0))
        between = f.add('NiTransformInterpolator', P('<3f4ff', *points[0], *turns[0], 1.) + P('<i', keys))
        clock = f.add('NiTransformController', P('<iHffffi', -1, 0x48, 1., 0., 0., float(times[-1]), mover) + P('<i', between))
        f.blocks[mover] = ('NiNode', P('<iIiHH', f.text(f'{name} mover {number}'), 0, clock, 14, 8) + P('<12ff', *points[0], 1, 0, 0, 0, 1, 0, 0, 0, 1, 1) + P('<Ii', 0, -1) + P('<I', len(shapes)) + b''.join(P('<i', s) for s in shapes) + P('<I', 0))
        top.append(mover)
    hit = -1
    if solid is not None:
        data, (origin, scale, code, stuff, _) = nif.collision(*solid)
        one = f.add('hkPackedNiTriStripsData', data)
        two = f.add('bhkPackedNiTriStripsShape', P('<IIfI3fff3ffi', 0, 0, .1, 0, 1, 1, 1, 0, .1, 1, 1, 1, 0, one))
        three = f.add('bhkMoppBvTreeShape', P('<iI', two, stuff) + bytes(8) + P('<f', 1.) + P('<I3ff', len(code), *origin, scale) + code)
        fixed = bytearray(nif.body()['bhkRigidBody']); fixed[:4] = P('<i', three)
        hit = f.add('bhkCollisionObject', P('<iHi', 0, 1, f.add('bhkRigidBody', fixed)))
    marks = (1 if any(p.path is not None for p in pieces) else 0) | (2 if hit >= 0 else 0)
    extra = [f.add('BSXFlags', P('<iI', f.text('BSX'), marks))] if marks else []
    root = P('<i', f.text(name)) + P('<I', len(extra)) + b''.join(P('<i', x) for x in extra) + P('<iHH', -1, 14, 8) + still + P('<Ii', 0, hit)
    f.blocks[0] = ('BSFadeNode', root + P('<I', len(top)) + b''.join(P('<i', x) for x in top) + P('<I', 0))
    # Read back by another program, which also puts the blocks into their usual order. Nothing may be lost or change again.
    raw = f.bytes(); tidy = nif.check(raw)[1]; assert len(tidy) == len(raw) and nif.check(tidy)[1] == tidy, name
    return tidy


def mesh(v, n, c, t, diffuse='white', normal='flat_n', shine=0., tile=1.):
    v = np.asarray(v, 'f8'); uv = v[:, :2] / tile
    return nif.Mesh(nif.Skin(art(diffuse), art(normal), shine=shine, gloss=20.), v, np.asarray(n, 'f8'), uv, np.c_[np.clip(c, 0, 1), np.ones(len(v))], np.asarray(t))


def seen(linear): return np.clip(np.asarray(linear, 'f8'), 0, 1) ** (1 / 2.2)     # the film works in light, the game in screen colours


def box(low, high, colour, **more):
    low, high = np.array(low, float), np.array(high, float); v, n, t = [], [], []
    for axis in range(3):
        for side in (0, 1):
            a, b = [k for k in range(3) if k != axis]; start = len(v)
            for p, q in ((0, 0), (1, 0), (1, 1), (0, 1)):
                corner = np.empty(3); corner[axis] = (low, high)[side][axis]; corner[a] = (low, high)[p][a]; corner[b] = (low, high)[q][b]; v.append(corner)
                n.append(np.eye(3)[axis] * (1 if side else -1))
            turn = (0, 1, 2, 0, 2, 3) if (side == 1) != (axis == 1) else (0, 2, 1, 0, 3, 2)
            t += [[start + k for k in turn[:3]], [start + k for k in turn[3:]]]
    return mesh(v, n, np.tile(colour, (len(v), 1)), t, **more)


def together(meshes):
    v, t, at = [], [], 0
    for m in meshes: v.append(m.v); t.append(m.t + at); at += len(m.v)
    return np.concatenate(v), np.concatenate(t)


def drive(way, seconds, phase, there_and_back=True):
    """Keys for a drive along a way: place and heading at each moment."""
    way = way * UNIT; full = np.concatenate([way, way[-2:0:-1], way[:1]]) if there_and_back else way
    gone = np.r_[0, np.cumsum(np.linalg.norm(np.diff(full, axis=0), axis=1))]
    times = np.linspace(0, seconds, 700); at = (times / seconds + phase) % 1 * gone[-1]
    points = np.stack([np.interp(at, gone, full[:, k]) for k in range(3)], 1)
    ahead = np.stack([np.interp((at + 1.2) % gone[-1], gone, full[:, k]) for k in range(3)], 1) - points
    half = np.arctan2(ahead[:, 1], ahead[:, 0]) / 2; turns = np.c_[np.cos(half), np.zeros((len(half), 2)), np.sin(half)]
    for k in range(1, len(turns)):
        if turns[k] @ turns[k - 1] < 0: turns[k] = -turns[k]
    return times, points, turns


def rig(colour):
    """A small truck with its trailer and lamps, nose along x."""
    dark = (.10, .09, .08)
    return [box((-3.4, -.55, .35), (.4, .55, 1.75), seen(colour)), box((.7, -.5, .35), (1.9, .5, 1.6), seen(colour)), box((1.9, -.42, .35), (2.6, .42, 1.0), dark), box((-3.2, -.6, 0), (2.4, .6, .35), dark)], \
           [box((2.6, -.4, .55), (2.72, -.16, .8), (1, .93, .7)), box((2.6, .16, .55), (2.72, .4, .8), (1, .93, .7)), box((-3.5, -.45, .5), (-3.4, -.2, .7), (1, .12, .05)), box((-3.5, .2, .5), (-3.4, .45, .7), (1, .12, .05))]


# ------------------------------------------------------------ the room

WALL, HIGH, TOP = 480., 420., 500.       # from the middle to each of the eight walls, their height, and the ceiling's
PIT = (226., 152.)
STONE, STEEL, DARK, RUST, BRASS = (.26, .24, .21), (.17, .18, .18), (.06, .06, .065), (.30, .13, .05), (.42, .28, .10)
# place, colour, reach: the light that is painted onto everything that holds still
LAMPS = [((0, 0, 430), (1.5, 1.10, .68), 210.), ((-400, 60, 300), (.10, .24, .50), 200.), ((400, 60, 300), (.10, .24, .50), 200.), ((0, 0, 30), (.95, .42, .12), 170.),
         ((0, 400, 345), (2.3, 1.0, .28), 120.), ((-200, 400, 120), (.9, .42, .13), 90.), ((200, 400, 120), (.9, .42, .13), 90.), ((0, -420, 260), (.30, .22, .15), 200.)]


def painted(m, low=.035):
    """The same mesh with the light of the room in its colours."""
    light = np.full((len(m.v), 3), low) * (.9, 1., 1.15)
    for at, colour, reach in LAMPS:
        way = np.array(at) - m.v; far = np.linalg.norm(way, axis=1); facing = np.clip((way / far[:, None] * m.n).sum(1), 0, 1)
        light += (facing * .85 + .15)[:, None] / (1 + (far / reach) ** 2)[:, None] * np.array(colour)
    m.c = np.c_[np.clip(seen(m.c[:, :3] * light), 0, 1), np.ones(len(m.v))]; return m


def sheet(corner, along, up, colour, step=40., diffuse='soil', normal='soil_n', tile=90.):
    """A flat piece, cut fine enough for light to fall off on it."""
    corner, along, up = (np.array(k, float) for k in (corner, along, up)); a, b = (max(1, round(np.linalg.norm(k) / step)) for k in (along, up))
    s, t = np.meshgrid(np.linspace(0, 1, a + 1), np.linspace(0, 1, b + 1)); s, t = s.ravel(), t.ravel(); face = np.cross(along, up); face /= np.linalg.norm(face)
    i = np.arange(a * b) + np.repeat(np.arange(b), a); m = mesh(corner + s[:, None] * along + t[:, None] * up, np.tile(face, (len(s), 1)), np.tile(colour, (len(s), 1)), np.r_[np.c_[i, i + 1, i + a + 2], np.c_[i, i + a + 2, i + a + 1]], diffuse, normal, shine=.05)
    m.uv = np.c_[s * np.linalg.norm(along), t * np.linalg.norm(up)] / tile; return m


def turned(rows, colour, sides=48):
    """Something round that faces -y: rows of radius and how far it stands out."""
    v, n, t = [], [], []; a = np.linspace(0, 2 * np.pi, sides + 1); ring = np.c_[np.cos(a), np.zeros(sides + 1), np.sin(a)]
    for (r0, d0), (r1, d1) in zip(rows[:-1], rows[1:]):
        start = len(v) * (sides + 1); v += [ring * r0 - (0, d0, 0), ring * r1 - (0, d1, 0)]; lean = np.array([d0 - d1, r0 - r1]); lean = lean / max(np.hypot(*lean), 1e-6)
        n += [ring * lean[0] * -1 + (0, -abs(lean[1]), 0)] * 2; k = np.arange(sides) + start; t += [np.c_[k, k + 1, k + sides + 2], np.c_[k, k + sides + 2, k + sides + 1]]
    v, n, t = np.concatenate(v), np.concatenate(n), np.concatenate(t); face = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); wrong = (face * n[t[:, 0]]).sum(1) < 0; t[wrong] = t[wrong][:, ::-1]
    m = mesh(v, nif.unit(n), np.tile(colour, (len(v), 1)), t, 'soil', 'soil_n', shine=.25); m.uv = v[:, [0, 2]] / 70; return m


def moved(m, at=(0, 0, 0), turn=0., roll=0.):
    """Rolled about the axis it faces along, turned about the upright, then set in place."""
    for c, s, a, b in ((np.cos(roll), np.sin(roll), 0, 2), (np.cos(turn), np.sin(turn), 0, 1)):
        for k in (m.v, m.n): k[:, a], k[:, b] = k[:, a] * c - k[:, b] * s, k[:, a] * s + k[:, b] * c
    m.v = m.v + np.array(at, float); return m


def block(low, high, colour):
    m = box(low, high, colour, diffuse='soil', normal='soil_n', shine=.15); axis = np.abs(m.n).argmax(1); m.uv = np.array([p[[k for k in range(3) if k != a]] for p, a in zip(m.v, axis)]) / 70; return m


def round_door():
    """The way out: a steel plug in a heavy ring, twelve bolts, a five-armed wheel."""
    out = [turned([(178, 0), (178, 26), (160, 34), (150, 34), (146, 8)], RUST, 64), turned([(146, 8), (146, 16), (118, 22), (112, 14), (74, 14), (70, 24), (36, 28), (34, 40), (.1, 42)], STEEL, 64)]
    for k in range(12): out.append(moved(block((104, -30, -9), (152, -12, 9), BRASS), roll=k * np.pi / 6))
    for k in range(5): out.append(moved(block((10, -52, -5), (64, -42, 5), RUST), roll=np.pi / 2 + k * 2 * np.pi / 5))
    out.append(turned([(70, 40), (70, 52), (58, 52), (58, 40)], RUST))
    for m in out: m.v = m.v * (.74, 1., .74)
    board = [block((-196, WALL - 16, 284), (196, WALL - 6, 404), DARK), block((-202, WALL - 20, 278), (202, WALL - 4, 285), RUST), block((-202, WALL - 20, 403), (202, WALL - 4, 410), RUST)]
    return [moved(m, (0, WALL, 134)) for m in out] + board


def side_door(turn):
    parts = [block((-74, -16, 0), (-56, 6, 172), RUST), block((56, -16, 0), (74, 6, 172), RUST), block((-74, -16, 154), (74, 6, 176), RUST), block((-56, -5, 0), (56, 6, 154), STEEL)]
    parts += [block((-52, -9, z), (52, -5, z + 9), DARK) for z in (24, 62, 100, 136)] + [block((-6, -12, 70), (6, -5, 92), BRASS)]
    return [moved(m, (0, 0, 0), 0) for m in parts], [box((-12, -20, 180), (12, -8, 190), (1., .10, .04))]


def room(signs):
    """An eight-sided hall. Returns what is lit, what shines by itself, and what stops people."""
    dull, lit, solid = [], [], []; half = WALL * np.tan(np.pi / 8)
    for k in range(8):
        turn = k * np.pi / 4; here = [sheet((half, WALL, 0), (-2 * half, 0, 0), (0, 0, HIGH), STONE)]          # seen from inside, north first
        here[0].t = here[0].t[:, ::-1]; here[0].n = -here[0].n if here[0].n[0, 1] > 0 else here[0].n
        solid.append(moved(sheet((half, WALL, 0), (-2 * half, 0, 0), (0, 0, HIGH), STONE, step=400.), turn=turn))
        here += [block((-half - 9, WALL - 20, 0), (-half + 9, WALL + 8, HIGH), DARK), block((-half, WALL - 9, 0), (half, WALL + 2, 26), DARK), block((-half, WALL - 12, HIGH - 24), (half, WALL + 2, HIGH), DARK), block((-half, WALL - 14, 232), (half, WALL - 6, 238), BRASS)] if k else \
                [block((-half - 9, WALL - 20, 0), (-half + 9, WALL + 8, HIGH), DARK), block((-half, WALL - 12, HIGH - 24), (half, WALL + 2, HIGH), DARK)]
        lamps = [box((-half + 14, WALL - 18, 60), (-half + 18, WALL - 14, 210), (1., .62, .28)), box((half - 18, WALL - 18, 60), (half - 14, WALL - 14, 210), (1., .62, .28))] if k in (0, 4) else []
        name = {1: 'KENNEL', 2: 'CREW', 6: 'WORKSHOP', 7: 'GARAGE'}.get(k)
        if name:
            still, bright = side_door(0); here += [moved(m, (0, WALL - 2, 0)) for m in still]; lamps += [moved(m, (0, WALL - 2, 0)) for m in bright]; s = signs[name]; s.v = s.v + (0, WALL - 18, 200); lamps.append(s)
        roof = 215.; w = roof * np.tan(np.pi / 8); a, b = np.array([(half, WALL, HIGH), (-half, WALL, HIGH)], float), np.array([(w, roof, TOP), (-w, roof, TOP)], float)
        s = sheet(a[0], a[1] - a[0], b[0] - a[0], STONE); s.v[:, 0] *= 1 - (s.v[:, 1] - WALL) / (roof - WALL) * (1 - w / half) if False else 1.
        lean = (WALL - s.v[:, 1]) / (WALL - roof); s.v[:, 0] = s.v[:, 0] - (b[0] - a[0])[0] * lean; s.v[:, 0] *= (half + (w - half) * lean) / half
        if s.n[0, 2] > 0: s.n = -s.n; s.t = s.t[:, ::-1]
        here.append(s); here.append(block((-w, roof - 8, TOP - 12), (w, roof + 8, TOP + 2), DARK))
        dull += [moved(m, turn=turn) for m in here]; lit += [moved(m, turn=turn) for m in lamps]
    lid = sheet((230, -230, TOP), (-460, 0, 0), (0, 460, 0), STONE); lid.n[:] = (0, 0, -1); face = np.cross(lid.v[lid.t[0, 1]] - lid.v[lid.t[0, 0]], lid.v[lid.t[0, 2]] - lid.v[lid.t[0, 0]])
    if face[2] > 0: lid.t = lid.t[:, ::-1]
    dull += [lid, *round_door()]
    # A ring of light over the map.
    for k in range(24):
        a = k * np.pi / 12; lit.append(moved(box((-15, -5, 0), (15, 5, 7), (1., .84, .58)), (140 * np.cos(a), 140 * np.sin(a), 442), a + np.pi / 2)); dull.append(moved(block((-19, -9, 7), (19, 9, 18), DARK), (140 * np.cos(a), 140 * np.sin(a), 442), a + np.pi / 2))
    for x, y in ((-140, 0), (140, 0), (0, -140), (0, 140)): dull.append(block((x - 2, y - 2, 458), (x + 2, y + 2, TOP), DARK))
    # Floor plates with a hole for the table, a raised step at the south for whoever looks.
    wide, deep = PIT; far = 520.
    floor = [((-far, -far, 0), (2 * far, 0, 0), (0, far - deep, 0)), ((-far, deep, 0), (2 * far, 0, 0), (0, far - deep, 0)), ((-far, -deep, 0), (far - wide, 0, 0), (0, 2 * deep, 0)), ((wide, -deep, 0), (far - wide, 0, 0), (0, 2 * deep, 0))]
    for at, along, up in floor: dull.append(sheet(at, along, up, (.15, .14, .13), tile=130.)); solid.append(sheet(at, along, up, STONE, step=2000.))
    rim = [block((-wide - 12, -deep - 12, 0), (wide + 12, -deep, 14), RUST), block((-wide - 12, deep, 0), (wide + 12, deep + 12, 14), RUST), block((-wide - 12, -deep, 0), (-wide, deep, 14), RUST), block((wide, -deep, 0), (wide + 12, deep, 14), RUST)]
    pit = [block((-wide - 4, -deep - 4, SUNK - 12), (wide + 4, deep + 4, SUNK - 4), DARK)] + [block(a, b, DARK) for a, b in (((-wide - 4, -deep - 4, SUNK - 4), (wide + 4, -deep, 1)), ((-wide - 4, deep, SUNK - 4), (wide + 4, deep + 4, 1)), ((-wide - 4, -deep, SUNK - 4), (-wide, deep, 1)), ((wide, -deep, SUNK - 4), (wide + 4, deep, 1)))]
    steps = [block((-120, -400, 0), (120, -232, 40), STEEL), block((-120, -232, 0), (120, -212, 20), STEEL), block((-120, -420, 0), (120, -400, 20), STEEL)]
    edge = [box((-wide - 13, -deep - 13, 5), (wide + 13, -deep - 12, 8), (1., .55, .18)), box((-120, -211.5, 12), (120, -211, 15), (1., .55, .18))]
    fence = [block((-wide - 6, -deep - 6, 0), (wide + 6, -deep, 70), DARK), block((-wide - 6, deep, 0), (wide + 6, deep + 6, 70), DARK), block((-wide - 6, -deep, 0), (-wide, deep, 70), DARK), block((wide, -deep, 0), (wide + 6, deep, 70), DARK)]
    dull += rim + pit + steps; lit += edge; solid += steps + fence
    top, under = signs['OpenNV'], signs['BY FILTHY CASUALS']
    for s, low in ((top, 326), (under, 293)): s.v = s.v + (0, WALL - 26, low - s.v[:, 2].min())
    return [painted(m) for m in dull], lit, solid, (top, under)


# ------------------------------------------------------------ the plugin

def first_quest(more=b''):
    """What the game starts for a new game in place of its own opening. It does nothing itself, so nothing hurries the player out.
    Its number is above 7FF: the game takes no form of a plugin below that."""
    return group('QUST', 0, rec('QUST', 0x01000B00, sub('EDID', 'FCBegin') + sub('FULL', 'The Long Haul') + sub('DATA', b'\x04\0\0\0' + struct.pack('<f', .01))
                 + sub('INDX', b'\0\0') + sub('QSDT', b'\0') + sub('SCHR', bytes(18) + b'\1\0')) + more)

def build(pieces, out):
    d = np.load(pieces); meshes = out / 'meshes' / FOLDER; meshes.mkdir(parents=True, exist_ok=True); textures(out / 'textures' / FOLDER)
    dull, lit, runs, signs = [], [], {}, {}
    for name in sorted({k.split('|')[0] for k in d.files if k.endswith('|t')}):
        rows, t, glow = d[name + '|v'], d[name + '|t'], float(d[name + '|glow']); v, n, c = rows[:, :3], rows[:, 3:6], rows[:, 6:9]
        if name.startswith('Sign '): signs[name[5:]] = mesh(v, n, np.tile((1., .60, .20), (len(v), 1)) * np.where(n[:, 1:2] < -.5, 1., .35), t); continue
        v = v * UNIT
        if name.startswith('Run'): runs[name] = mesh(v, n, seen(c), t); continue
        if glow: lit.append(mesh(v, n, seen(c * min(1.6, .55 + .15 * glow)), t)); continue
        m = mesh(v, n, c * (2.2 if name == 'Soil' else 1.6), t, *(('soil', 'soil_n') if name == 'Soil' else ()), shine=.35 if name == 'Water' else .05, tile=26.)
        # Two low lights from the sides give the mountains their shape. The table lies deeper than the room's zero.
        side = np.clip(m.n @ nif.unit(np.array([[-.75, .35, .55]]))[0], 0, 1)[:, None] * (1.25, .92, .60) + np.clip(m.n @ nif.unit(np.array([[.85, -.25, .45]]))[0], 0, 1)[:, None] * (.18, .28, .50) + .10
        m.c = np.c_[np.clip(seen(m.c[:, :3] * side), 0, 1), np.ones(len(v))]; dull.append(m)
    still, bright, solid, title = room(signs)
    models = {'Room': [Piece(still), Piece(bright, bright=True)], 'Title': [Piece(list(title), bright=True)], 'Map': [Piece(dull), Piece(lit, bright=True)]}
    for k, (name, m) in enumerate(runs.items()): models[f'Run{k + 1}'] = [Piece([m], bright=True)]
    paints = [(.55, .16, .05), (.12, .24, .30), (.42, .34, .12)]; movers = []
    for k, way in enumerate([d['way|' + n] for n in runs] + [d['way|West']]):
        for n in range(3 if k < 3 else 1):
            hull, lamps = rig(paints[(k + n) % 3]); path = drive(way, 150 + 25 * k, n / 3 + .11 * k); movers += [Piece(hull, path=path), Piece(lamps, bright=True, path=path)]
    models['Trucks'] = movers
    stats, refs, form = b'', b'', OWN | 0x900
    for name, parts in models.items():
        raw = model(KEY + name, parts, together(solid) if name == 'Room' else None); (meshes / f'{name}.nif').write_bytes(raw)
        stats += rec('STAT', form, sub('EDID', KEY + name) + sub('OBND', P('<6h', -520, -520, -90, 520, 520, 410)) + sub('MODL', f'{FOLDER}\\{name}.nif'))
        refs += ref(form + 0x100, form, (0, 0, 0 if name in ('Room', 'Title') else SUNK)); form += 1
        print(f'{name}: {len(raw) >> 10} KB, {sum(len(m.t) for p in parts for m in p.meshes)} triangles')
    lights = b''
    for k, (colour, radius, strength, at) in enumerate((((255, 190, 125), 620, 1.2, (0, 0, 300)), ((255, 140, 60), 420, .8, (0, 380, 300)))):
        lights += rec('LIGH', OWN | 0xa80 + k, sub('EDID', f'{KEY}Light{k}') + sub('OBND', bytes(12)) + sub('DATA', P('<iI4BIffIf', -1, radius, *colour, 0, 0, 1., 90., 0, 0.)) + sub('FNAM', P('<f', strength)))
        refs += ref(OWN | 0xac0 + k, OWN | 0xa80 + k, at)
    cell = OWN | 0x800
    said = sub('EDID', KEY) + sub('FULL', 'OpenNV') + sub('DATA', b'\1') + sub('XCLL', bytes((205, 200, 200, 0)) + bytes((70, 60, 50, 0)) + bytes((6, 6, 8, 0)) + P('<2f2i3f', 0, 9000, 40, 60, 1., 9000, 1.))
    # Whoever comes in stands on the step at the south and looks over the country at the door.
    stand = ref(OWN | 0x801, 0x34, (0, -300, 41), name=KEY + 'Stand', persist=True)
    inside = rec('CELL', cell, said) + group(cell, 6, group(cell, 8, stand) + group(cell, 9, refs)); number = cell & 0xffffff
    data = group('STAT', 0, stats) + group('LIGH', 0, lights) + group('CELL', 0, group(number % 10, 2, group(number // 10 % 10, 3, inside))) + first_quest()
    count = sum(1 for _ in every(data))
    head = sub('HEDR', P('<fII', 1.34, count, 0xb00)) + sub('CNAM', 'Filthy Casuals') + sub('SNAM', 'OpenNV by Filthy Casuals: the vault') + sub('MAST', 'FalloutNV.esm') + sub('DATA', bytes(8))
    (out / PLUGIN).write_bytes(rec('TES4', 0, head) + data); print('plugin', count, 'records')


def every(data, at=0, end=None):
    end = len(data) if end is None else end
    while at < end:
        tag, size = struct.unpack_from('<4sI', data, at); yield tag
        if tag == b'GRUP': yield from every(data, at + 24, at + size); at += size
        else: at += 24 + size


if __name__ == '__main__': build(sys.argv[1], Path(sys.argv[2]))
