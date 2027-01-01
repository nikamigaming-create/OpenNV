"""Writes the records of a New Vegas plugin. Its only master is the game."""
import math
import struct
import zlib

import numpy as np

P = struct.pack
MASTERS = 'FalloutNV.esm',
OWN = len(MASTERS) << 24                           # the first byte of every form of ours
IS_MASTER = 1                 # the game looks for the skins of a mod's people only if the mod calls itself a master
CELL = 4096                   # units along one side of an outdoor cell
SPACING = 128                 # units between two points of the ground
POINTS = CELL // SPACING + 1
RIM = 3                       # the game holds two cells to each side of the player's; a third for whoever stands in the last one


def field(tag, data):
    if isinstance(data, str): data = data.encode('cp1252') + b'\0'
    if isinstance(data, int): data = P('<I', data)
    return P('<4sH', tag.encode(), len(data)) + data


def record(tag, form, data, flags=0, packed=False):
    if packed:
        data = P('<I', len(data)) + zlib.compress(data)
        flags |= 0x40000
    return P('<4sIIIIHH', tag.encode(), len(data), flags, form, 0, 15, 0) + data


def group(label, kind, data):
    if isinstance(label, int): label = P('<I', label)
    if isinstance(label, str): label = label.encode()
    return P('<4sI4sI8x', b'GRUP', len(data) + 24, label, kind) + data


def placed(form, base, at, turn=0., *, kind='REFR', name='', persistent=False, size=1., more=b'', flags=0):
    """A thing in its place. ``turn``: the way it looks in degrees, or its turn round all three axes."""
    said = (field('EDID', name) if name else b'') + field('NAME', base) + more
    if size != 1: said += field('XSCL', P('<f', size))
    turns = turn if isinstance(turn, tuple) else (0, 0, turn)
    said += field('DATA', P('<6f', *at, *map(math.radians, turns)))
    return record(kind, form, said, flags | (0x400 if persistent else 0))


def flat_ground(height, soil):
    """The LAND of one cell: level ground of one kind."""
    up = b'\0\0\x7f' * POINTS ** 2
    said = field('DATA', 31) + field('VNML', up) + field('VHGT', P('<f', height / 8) + bytes(POINTS ** 2 + 3))
    return said + b''.join(field('BTXT', P('<IBBH', soil, quarter, 0, 0xffff)) for quarter in range(4))


def hilly_ground(heights, normals, colours, soil, covers):
    """The LAND of one cell. ``heights``: 33 rows from south to north of whole steps of 8 units. ``colours``: how much light each place gives
    back, 0 to 1 for red, green and blue. ``covers``: [(another soil, where it lies on the first, 0 to 1)], the last on top."""
    first, steps = heights[0, 0], heights.copy()
    steps[:, 1:] -= heights[:, :-1]
    steps[1:, 0] -= heights[:-1, 0]
    steps[0, 0] = 0
    said = field('DATA', 31) + field('VNML', normals.astype('i1').tobytes()) + field('VHGT', P('<f', float(first)) + steps.astype('i1').tobytes() + bytes(3))
    said += field('VCLR', np.uint8(np.clip(colours, 0, 1) * 255).tobytes())
    half = POINTS // 2
    for quarter in range(4):
        said += field('BTXT', P('<IBBH', soil, quarter, 0, 0xffff))
        parts = [(cover, shown[quarter // 2 * half:, quarter % 2 * half:][:half + 1, :half + 1].ravel()) for cover, shown in covers]
        for layer, (cover, part) in enumerate((cover, part) for cover, part in parts if part.max() > .01):
            said += field('ATXT', P('<IBBH', cover, quarter, 0, layer)) + field('VTXT', b''.join(P('<HHf', n, 0, float(v)) for n, v in enumerate(part) if v > .01))
    return said


def soil(form, name, texture, picture):
    """A kind of ground: its LTEX record, and the TXST record with its pictures."""
    return record('LTEX', form, field('EDID', name) + field('TNAM', texture) + field('HNAM', bytes((2, 30, 30))) + field('SNAM', b'\x1e')), \
        record('TXST', texture, field('EDID', name + 'Pictures') + field('OBND', bytes(12)) + field('TX00', f'KingTide\\{picture}.dds') + field('TX01', f'KingTide\\{picture}_n.dds') + field('DNAM', bytes(2)))


# Marks of a world. Without the last one the game leaves out all water that is less than 64 units deep, and every shore lies dry.
NO_TRAVEL, NO_FAR_WATER, WATER_TO_THE_SHORE = 0x02, 0x10, 0x80


def world(form, persistent, name, title, looks, levels, reach, cells, stays, far_water=False):
    """A WRLD with its cells. ``looks``: forms of its climate, water and tone. ``levels``: of its ground and of its water.
    ``cells``: {(x, y): (form, records that lie in it)}. ``stays``: records that are always there. ``far_water``: it has tiles of its own for the water far away."""
    climate, water, tone = looks
    seabed, sea = levels
    edge, blocks = (reach + RIM) * CELL, {}                    # past this the game draws no ground, and holes in the water
    for (x, y), (number, inside) in cells.items():
        head = field('DATA', b'\2') + field('XCLC', P('<iiI', x, y, 0)) + field('XCLW', P('<f', sea))
        blocks.setdefault((y // 32, x // 32), {}).setdefault((y // 8, x // 8), []).append(record('CELL', number, head) + group(number, 6, group(number, 9, inside)))
    said = field('EDID', name) + field('FULL', title) + field('CNAM', climate) + field('NAM2', water) + field('NAM3', water) + field('NAM4', P('<f', sea))
    said += field('DNAM', P('<2f', seabed, sea)) + field('INAM', tone) + field('DATA', bytes((NO_TRAVEL | WATER_TO_THE_SHORE | (0 if far_water else NO_FAR_WATER),))) + field('NAM0', P('<2f', -edge, -edge)) + field('NAM9', P('<2f', edge, edge))
    outside = record('CELL', persistent, field('DATA', b'\2'), 0x400) + group(persistent, 6, group(persistent, 8, stays))
    for block, parts in sorted(blocks.items()):
        outside += group(P('<hh', *block), 4, b''.join(group(P('<hh', *part), 5, b''.join(rows)) for part, rows in sorted(parts.items())))
    return record('WRLD', form, said) + group(form, 1, outside)


def rim(reach, first, ground):
    """The empty cells round a land, so that its water goes on past everything one can see. ``first``: form of the first of them.
    ``ground``: gives the LAND of a cell."""
    wide = 2 * (reach + RIM)
    made = {}
    for n in range(wide ** 2):
        cell = n % wide - reach - RIM, n // wide - reach - RIM
        if min(cell) < -reach or max(cell) >= reach: made[cell] = first + n, record('LAND', first + wide ** 2 + n, ground(cell), packed=True)
    return made


def count(data):
    """How many records and groups there are, which the plugin's head has to say."""
    at = total = 0
    while at < len(data):
        tag, size = struct.unpack_from('<4sI', data, at)
        total += 1
        at += 24 if tag == b'GRUP' else 24 + size
    return total


def plugin(data, following, about):
    head = field('HEDR', P('<fII', 1.34, count(data), following)) + field('CNAM', 'Filthy Casuals') + field('SNAM', about)
    return record('TES4', 0, head + b''.join(field('MAST', name) + field('DATA', bytes(8)) for name in MASTERS), IS_MASTER) + data
