"""Models as New Vegas reads them. The bytes of shapes and bodies come from worlds/classic/nif.py. What is added here:
surfaces seen from both sides, decals, and one model that holds a near and a far version, both made beforehand."""
from collections import namedtuple
from struct import pack

import numpy as np

from worlds.classic.nif import STAND, File, Mesh, body, collision, shape_data, split

Finish = namedtuple('Finish', 'diffuse normal alpha blend both decal opacity shiny', defaults=(-1, False, False, False, 1., True))
TEST, MIXED, BOTH_SIDES = 4844, 4845, 0x4D80
SPECULAR, DECAL, USUAL = 1, 0x04000000, 0x82000000
TRIANGLES = 20000                               # in one shape: the count is kept in 16 bits, three to a triangle


def drawn(file, name, meshes):
    children = []
    for i, m in enumerate(p for mesh in meshes if len(mesh.t) for p in split(mesh, TRIANGLES * 3)):
        f = m.skin
        pictures = file.add('BSShaderTextureSet', pack('<I', 6) + b''.join(pack('<I', len(x)) + x.encode('cp1252') for x in (f.diffuse, f.normal, '', '', '', '')))
        flags = USUAL | SPECULAR * f.shiny | DECAL * f.decal
        more = 1 | 0x20 * (m.c is not None) | 8 * (f.blend and m.c is not None)
        look = file.add('BSShaderPPLightingProperty', pack('<iIi', -1, 0, -1) + pack('<HIIIfIififf', 1, 1, flags, more, 1., 3, pictures, 0., 0, 4., 1.))
        stuff = file.add('NiMaterialProperty', pack('<iIi', -1, 0, -1) + pack('<9f', *[.5 * f.shiny] * 3, 0, 0, 0, 25., f.opacity, 1.))
        held = [stuff, look]
        if f.blend or f.alpha >= 0:
            held.append(file.add('NiAlphaProperty', pack('<iIiHB', -1, 0, -1, MIXED if f.blend else TEST, max(0, f.alpha))))
        if f.both:
            held.append(file.add('NiStencilProperty', pack('<iIiHII', -1, 0, -1, BOTH_SIDES, 0, 0xffffffff)))
        data = file.add('NiTriShapeData', shape_data(m))
        head = pack('<iIiHH', file.text(f'{name}:{i}'), 0, -1, 14, 8) + STAND + pack(f'<I{len(held)}i', len(held), *held) + pack('<i', -1)
        children.append(file.add('NiTriShape', head + pack('<iiIiB', data, -1, 0, -1, 0)))
    return children


def node(file, kind, name, children, extra=(), hit=-1, tail=b''):
    head = pack('<iI', file.text(name), len(extra)) + pack(f'<{len(extra)}i', *extra) + pack('<iHH', -1, 14, 8) + STAND + pack('<Ii', 0, hit)
    return kind, head + pack(f'<I{len(children)}i', len(children), *children) + pack('<I', 0) + tail


def model(name, meshes, solid=None, far=None, change=0.):
    """One still model. ``far``: meshes to draw instead of ``meshes`` once the eye is ``change`` units from the middle."""
    file = File()
    file.blocks.append(None)
    children = drawn(file, name, meshes)
    if far is not None:
        near, away = (file.add(*node(file, 'NiNode', f'{name} {word}', kids)) for word, kids in (('near', children), ('far', drawn(file, name + ' far', far))))
        ranges = file.add('NiRangeLODData', pack('<3fI4f', 0, 0, 0, 2, 0, change, change, 1e9))
        children = [file.add(*node(file, 'NiLODNode', f'{name} by distance', [near, away], tail=pack('<HIi', 3, 0, ranges)))]
    hit, extra = -1, []
    made = collision(*solid) if solid is not None and len(solid[1]) else None
    if made is False:
        raise ValueError(f'{name} has too many solid triangles for one body')
    if made:
        data, (origin, scale, code, material) = made
        one = file.add('hkPackedNiTriStripsData', data)
        two = file.add('bhkPackedNiTriStripsShape', pack('<IIfI3fff3ffi', 0, 0, .1, 0, 1, 1, 1, 0, .1, 1, 1, 1, 0, one))
        three = file.add('bhkMoppBvTreeShape', pack('<iI', two, material) + bytes(8) + pack('<f', 1.) + pack('<I3ff', len(code), *origin, scale) + code)
        fixed = bytearray(body()['bhkRigidBody'])
        fixed[:4] = pack('<i', three)
        hit = file.add('bhkCollisionObject', pack('<iHi', 0, 1, file.add('bhkRigidBody', fixed)))
        extra = [file.add('BSXFlags', pack('<iI', file.text('BSX'), 2))]
    file.blocks[0] = node(file, 'BSFadeNode', name, children, extra, hit)
    return file.bytes()


def joined(shapes, middle=(0, 0, 0)):
    """Shapes of one finish as one mesh. Each row is (points, normals, picture, colours, triangles)."""
    base = np.cumsum([0] + [len(s[0]) for s in shapes])
    v, n, uv, c = (np.concatenate([s[i] for s in shapes]).astype('f4') for i in range(4))
    return v - np.asarray(middle, 'f4'), n, uv, c, np.concatenate([s[4] + b for s, b in zip(shapes, base)]).astype('i4')


def mesh(finish, row):
    v, n, uv, c, t = row
    return Mesh(finish, v, n, uv, None if (c > .996).all() else c, t)
