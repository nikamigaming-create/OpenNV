"""Parts from which game.py writes the finished models."""
import struct, sys
from pathlib import Path
import numpy as np
ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'worlds/classic/nif.py').is_file())
sys.path.insert(0, str(ROOT))
from worlds.classic import nif

P = struct.pack
HERE = Path(__file__).resolve().parent
KEY, PLUGIN, FOLDER = 'FCVault', 'OpenNV.esp', 'OpenNV'
OWN = 1 << 24
BRIGHTER = 0x1009                                 # a soft piece that multiplies the light of what lies behind it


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


def art(name): return f'textures\\{FOLDER}\\{name}.dds'


class Piece:
    """A few meshes that hold still, or that drive along a path for ever."""
    def __init__(self, meshes, bright=False, path=None, halo=None, node=None, soft=False): self.meshes, self.bright, self.path, self.halo, self.node, self.soft = meshes, bright, path, halo, node, soft      # node: a name by which a script turns it; soft: seen through at its edges


def model(name, pieces, solid=None):
    f = nif.File(); f.blocks.append(None); top = []
    still = P('<12ff', 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 1)
    for number, piece in enumerate(pieces):
        shapes, mover = [], None
        if piece.path is not None: mover = f.add('NiNode', b'')
        if piece.halo is not None: mover = f.add('NiBillboardNode', b'')
        if piece.node is not None: mover = f.add('NiNode', b'')
        for m in (p for whole in piece.meshes for p in nif.split(whole)):
            if piece.bright or not m.skin.normal:                              # without a relief picture it shines by itself
                file = m.skin.diffuse.encode()
                look = f.add('BSShaderNoLightingProperty', P('<iIi', -1, 0, -1) + P('<HIIIfI', 1, 33, 0x82000000, 0x21, 1., 3) + P('<I', len(file)) + file + P('<4f', 0, 0, 1, 1))
                props = [look] if piece.halo is None and not piece.soft else [f.add('NiAlphaProperty', P('<iIiHB', -1, 0, -1, (piece.soft if piece.soft is not True else 0x10ED) if piece.soft else 0x100D, 0)), look]
            else:
                own = getattr(m.skin, 'own', ''); files = (m.skin.diffuse, m.skin.normal, own, '', '', '')
                cloth = f.add('BSShaderTextureSet', P('<I', 6) + b''.join(P('<I', len(x)) + x.encode() for x in files))
                look = f.add('BSShaderPPLightingProperty', P('<iIi', -1, 0, -1) + P('<HIIIfIififf', 1, 1, 0x82000000 | (1 if m.skin.shine else 0), 0x21, 1., 3, cloth, 0., 0, 4., 1.))
                stuff = f.add('NiMaterialProperty', P('<iIi', -1, 0, -1) + P('<3f3f3f', *[m.skin.shine] * 3, *((m.skin.glow if any(m.skin.glow) else (1., 1., 1.)) if own else (0., 0., 0.)), m.skin.gloss, 1., 1.))
                props = [stuff, look]
            data = f.add('NiTriShapeData', nif.shape_data(m))
            head = P('<iIiHH', f.text(f'{name}:{number}:{len(shapes)}'), 0, -1, 14, 8) + still + P('<I', len(props)) + b''.join(P('<i', p) for p in props) + P('<i', -1)
            shapes.append(f.add('NiTriShape', head + P('<iiIiB', data, -1, 0, -1, 0)))
        if mover is None: top += shapes; continue
        if piece.halo is not None:                                          # always turned to whoever looks
            f.blocks[mover] = ('NiBillboardNode', P('<iIiHH', f.text(f'{name} halo {number}'), 0, -1, 14, 8) + P('<12ff', *piece.halo, 1, 0, 0, 0, 1, 0, 0, 0, 1, 1) + P('<Ii', 0, -1) + P('<I', len(shapes)) + b''.join(P('<i', s) for s in shapes) + P('<IH', 0, 3)); top.append(mover); continue
        if piece.node is not None:
            f.blocks[mover] = ('NiNode', P('<iIiHH', f.text(piece.node), 0, -1, 14, 8) + P('<12ff', 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 1) + P('<Ii', 0, -1) + P('<I', len(shapes)) + b''.join(P('<i', s) for s in shapes) + P('<I', 0)); top.append(mover); continue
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
    full = np.concatenate([way, way[-2:0:-1], way[:1]]) if there_and_back else way
    gone = np.r_[0, np.cumsum(np.linalg.norm(np.diff(full, axis=0), axis=1))]
    times = np.linspace(0, seconds, 700); at = (times / seconds + phase) % 1 * gone[-1]
    points = np.stack([np.interp(at, gone, full[:, k]) for k in range(3)], 1)
    ahead = np.stack([np.interp((at + 1.2) % gone[-1], gone, full[:, k]) for k in range(3)], 1) - points
    half = np.arctan2(ahead[:, 1], ahead[:, 0]) / 2; turns = np.c_[np.cos(half), np.zeros((len(half), 2)), np.sin(half)]
    for k in range(1, len(turns)):
        if turns[k] @ turns[k - 1] < 0: turns[k] = -turns[k]
    return times, points, turns



def merged(m):
    """Joins corners that share place and colour."""
    q = np.c_[m.v.round(3), m.c.round(3)]; _, first, back = np.unique(q, axis=0, return_index=True, return_inverse=True); return nif.Mesh(m.skin, m.v[first], m.n[first], m.uv[first], m.c[first], back.reshape(-1)[m.t])
def one(ms):
    v, t = together(ms); return nif.Mesh(ms[0].skin, v, np.concatenate([m.n for m in ms]), np.zeros((len(v), 2)), np.concatenate([m.c for m in ms]), t)

def rig(colour, load):
    """A small truck with its trailer and lamps, nose along x."""
    body, dark, chrome, tin = seen(colour), (.09, .085, .08), (.75, .72, .66), seen(load); out = [box((.55, -.52, .42), (1.5, .52, 1.72), body), box((.72, -.44, 1.72), (1.42, .44, 1.86), body), box((1.5, -.38, .42), (2.5, .38, 1.12), body), box((1.42, -.46, 1.16), (1.53, .46, 1.58), (.10, .13, .15)), box((2.5, -.34, .45), (2.58, .34, 1.06), chrome), box((2.56, -.56, .26), (2.68, .56, .46), chrome), box((1.5, -.60, .40), (2.45, -.38, .66), body), box((1.5, .38, .40), (2.45, .60, .66), body)]
    out += [box((.40, s * .56 - .05, .5), (.52, s * .56 + .05, 2.25), chrome) for s in (-1, 1)] + [box((-3.5, -.56, .62), (.30, .56, 1.86), tin), box((-3.5, -.34, .42), (1.5, .34, .62), dark), box((-3.42, -.50, 1.86), (.22, .50, 1.92), tin * .8)]
    out += [box((x, -.575, .62), (x + .05, .575, 1.88), tin * .7) for x in np.arange(-3.45, .3, .62)]
    for x in (2.02, .55, .02, -2.55, -3.1):
        for s in (-1, 1): out += [box((x - .22, s * .47 - .10, .0), (x + .22, s * .47 + .10, .44), dark), box((x - .29, s * .47 - .09, .08), (x + .29, s * .47 + .09, .36), dark)]
    lamps = [box((2.58, s * .44 - .1, .62), (2.66, s * .44 + .1, .82), (1, .93, .7)) for s in (-1, 1)] + [box((-3.56, s * .42 - .09, .66), (-3.5, s * .42 + .09, .8), (1, .12, .05)) for s in (-1, 1)] + [box((1.0, y - .04, 1.86), (1.08, y + .04, 1.92), (1, .62, .2)) for y in (-.35, -.12, .12, .35)]
    for m in lamps: m.skin = nif.Skin(art('white'), '')
    return out, lamps

STONE = (.26, .24, .21); M = 70.
def back(path):
    """Shapes of a finished mesh file as another program reads them."""
    root = nif.check(path.read_bytes())[0].roots[0]; out = []
    def walk(node, at):
        at = at + np.array((node.translation.x, node.translation.y, node.translation.z)); kind = type(node).__name__
        if kind == 'NiTriShape':
            d = node.data; tex = [p.file_name.decode() for p in node.bs_properties + list(node.properties) if type(p).__name__ == 'BSShaderNoLightingProperty'][0]; out.append(dict(v=np.array([(q.x, q.y, q.z) for q in d.vertices]), u=np.array([(q.u, q.v) for q in d.uv_sets[0]]), c=np.array([(q.r, q.g, q.b, q.a) for q in d.vertex_colors]), t=np.array([(q.v_1, q.v_2, q.v_3) for q in d.triangles]), at=at, x=tex.split(chr(92))[-1][:-4]))
        else: [walk(q, at) for q in node.children if q]
    walk(root, np.zeros(3)); return out
