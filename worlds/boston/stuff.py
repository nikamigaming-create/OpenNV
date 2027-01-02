"""Fallout 4's materials (BGSM and BGEM) and their pictures, made into what New Vegas can draw.

New Vegas has one normal map with the shine in its alpha channel and no colour ramps, so both are worked out here once.
"""
import io
import struct
from collections import namedtuple

import numpy as np
from PIL import Image

Stuff = namedtuple('Stuff', 'diffuse normal shine ramp row move stretch both cutout threshold blend opacity decal glow effect')
EFFECT = ('diffuse', 'ramp', 'surroundings', 'normal')
FORMS = {71: 'DXT1', 72: 'DXT1', 74: 'DXT3', 75: 'DXT3', 77: 'DXT5', 78: 'DXT5', 80: 'BC4U', 83: 'BC5U'}
BLOCK = {71: 8, 72: 8, 80: 8}


def path(name, folder='materials'):
    """How the archives call a file that a model or a material names. Some still carry the path of its maker's disk."""
    name = name.replace('/', '\\').lower().strip('\0 ')
    at = name.rfind('data\\' + folder + '\\')
    name = name[at + 5:] if at >= 0 else name.removeprefix('data\\')
    return name if not name or name.startswith(folder + '\\') else folder + '\\' + name


def material(raw):
    """One material. Its first 63 bytes are the same for both kinds."""
    kind, version = raw[:4], struct.unpack_from('<I', raw, 4)[0]
    if kind not in (b'BGSM', b'BGEM') or version != 2:
        raise ValueError(f'Unknown material {kind} {version}')
    names, at = [], 63
    for _ in range(9 if kind == b'BGSM' else 5):
        size, = struct.unpack_from('<I', raw, at)
        names.append(raw[at + 4:at + 4 + size].decode('cp1252').rstrip('\0'))
        at += 4 + size
    said = lambda name: path(name, 'textures') if name else ''
    effect = kind == b'BGEM'
    diffuse, normal, shine, ramp, glow = ((names[0], names[3], '', names[1], '') if effect else (*names[:4], names[5]))
    ramped, = struct.unpack_from('<?', raw, 62)
    row = 0. if effect else struct.unpack_from('<f', raw, len(raw) - 5)[0]
    u, v, su, sv, opacity = struct.unpack_from('<5f', raw, 12)
    return Stuff(said(diffuse), said(normal), said(shine), said(ramp) if ramped else '', row, (u, v), (su, sv),
                 bool(raw[48]), bool(raw[42]), raw[41], bool(raw[32]), opacity, bool(raw[47]), said(glow), effect)


def dds(row, raw):
    """The file of a picture as the archive stores it, for a program that reads DDS."""
    head = struct.pack('<4s7I44x', b'DDS ', 124, 0xA1007, row.height, row.width, max(1, (row.width + 3) // 4) * BLOCK.get(row.format, 16)
                       * max(1, (row.height + 3) // 4), 0, row.levels)
    if row.format in FORMS:
        return head + struct.pack('<2I4s5I', 32, 4, FORMS[row.format].encode(), 0, 0, 0, 0, 0) + struct.pack('<5I', 0x401008, 0, 0, 0, 0) + raw
    form = struct.pack('<2I4s5I', 32, 4, b'DX10', 0, 0, 0, 0, 0) + struct.pack('<5I', 0x401008, 0, 0, 0, 0)
    return head + form + struct.pack('<5I', row.format, 3, 0, 1, 0) + raw


def size(row, drop=0):
    """Bytes of a picture with all its levels, without the ``drop`` largest."""
    block = BLOCK.get(row.format, 16 if row.format not in (28, 29, 61, 87, 91) else 0)
    one = lambda w, h: ((w + 3) // 4) * ((h + 3) // 4) * block if block else w * h * (1 if row.format == 61 else 4)
    return sum(one(max(1, row.width >> k), max(1, row.height >> k)) for k in range(min(drop, row.levels - 1), row.levels))


def pixels(row, raw):
    if row.format in (28, 29, 87, 91):          # four plain bytes for each point
        a = np.frombuffer(raw, 'u1', row.width * row.height * 4).reshape(row.height, row.width, 4)
        return Image.fromarray(a[..., [2, 1, 0, 3]] if row.format in (87, 91) else a.copy())
    if row.format == 61:
        return Image.fromarray(np.frombuffer(raw, 'u1', row.width * row.height).reshape(row.height, row.width))
    return Image.open(io.BytesIO(dds(row, raw)))
