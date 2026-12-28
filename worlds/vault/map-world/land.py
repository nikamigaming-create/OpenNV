"""land.py: how high the Mojave lies at a place, read from the player's own game. For what we set down there."""
import struct, zlib
import numpy as np
from shapes import DATA
MOJAVE, SIDE = 0x0DA726, 4096

def _fields(raw):
    at = 0
    while at + 6 <= len(raw): size = struct.unpack_from('<H', raw, at + 4)[0]; yield raw[at:at + 4], raw[at + 6:at + 6 + size]; at += 6 + size

def heights(cells):
    """The 33 by 33 heights of each wanted cell (x, y) of the Mojave."""
    book = (DATA / 'FalloutNV.esm').read_bytes(); got, here = {}, [None]
    def walk(at, end):
        while at < end and len(got) < len(cells):
            tag, size = book[at:at + 4], struct.unpack_from('<I', book, at + 4)[0]
            if tag == b'GRUP':
                kind = struct.unpack_from('<I', book, at + 12)[0]; label = book[at + 8:at + 12]
                if not (kind == 0 and label != b'WRLD' or kind == 1 and struct.unpack('<I', label)[0] != MOJAVE): walk(at + 24, at + size)
                at += size; continue
            if tag in (b'CELL', b'LAND'):
                raw = book[at + 24:at + 24 + size]; said = dict(reversed(list(_fields(zlib.decompress(raw[4:]) if struct.unpack_from('<I', book, at + 8)[0] & 0x40000 else raw))))
                if tag == b'CELL': here[0] = struct.unpack_from('<2i', said[b'XCLC']) if b'XCLC' in said else None
                elif here[0] in cells and b'VHGT' in said:
                    steps = np.frombuffer(said[b'VHGT'][4:1093], 'i1').reshape(33, 33).astype(float); steps[:, 0] = np.cumsum(steps[:, 0]) + struct.unpack_from('<f', said[b'VHGT'])[0]; got[here[0]] = np.cumsum(steps, 1) * 8
            at += 24 + size
    walk(24 + struct.unpack_from('<I', book, 4)[0], len(book)); return got

def height(land, x, y):
    cell = int(x // SIDE), int(y // SIDE); u, v = (x - cell[0] * SIDE) / 128, (y - cell[1] * SIDE) / 128; i, j = int(u), int(v); a, c = u - i, v - j; g = land[cell]
    return g[j, i] * (1 - a) * (1 - c) + g[j, i + 1] * a * (1 - c) + g[j + 1, i] * (1 - a) * c + g[j + 1, i + 1] * a * c
