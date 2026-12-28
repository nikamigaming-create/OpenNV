"""Writes the records of a New Vegas plugin whose only master is FalloutNV.esm."""
import math
import struct
import zlib

P = struct.pack
OWN = 1 << 24                 # the first byte of every form of ours
CELL = 4096                   # units along one side of an outdoor cell
SPACING = 128                 # units between two points of the ground
POINTS = CELL // SPACING + 1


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
    said = (field('EDID', name) if name else b'') + field('NAME', base) + more
    if size != 1: said += field('XSCL', P('<f', size))
    said += field('DATA', P('<6f', *at, 0, 0, math.radians(turn)))
    return record(kind, form, said, flags | (0x400 if persistent else 0))


def flat_ground(height, soil):
    """The LAND of one cell: level ground of one kind."""
    up = b'\0\0\x7f' * POINTS ** 2
    said = field('DATA', 31) + field('VNML', up) + field('VHGT', P('<f', height / 8) + bytes(POINTS ** 2 + 3))
    return said + b''.join(field('BTXT', P('<IBBH', soil, quarter, 0, 0xffff)) for quarter in range(4))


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
    return record('TES4', 0, head + field('MAST', 'FalloutNV.esm') + field('DATA', bytes(8))) + data
