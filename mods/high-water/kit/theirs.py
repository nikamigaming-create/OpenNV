"""What the game already has and our lands use: people, loot and furniture of New Vegas. The plugin only says their numbers, so nothing of
theirs is copied, and every copy of the game brings them along.
"""
import struct
import zlib

import numpy as np

from .records import CELL, P, field, placed, record

# name: (its number in FalloutNV.esm, units from its foot to its middle)
THINGS = {
    'campfire': (0x13e3fc, 0), 'bedroll': (0x1347c9, 0), 'mattress': (0x15848, 7), 'chair': (0x157f2, 26), 'stool': (0x157e5, 24), 'grill': (0x7c245, 0),
    'nuka machine': (0x20525, 0), 'jukebox': (0x10973f, 67), 'radio': (0x101f43, 0), 'ham radio': (0x2942e, 8), 'till': (0xfec87, 0), 'barrel': (0x14e7e, 0),
    'locker': (0xe7667, 0), 'duffle bag': (0xfea00, 0), 'suitcase': (0xce1cc, 20), 'toolbox': (0x167a01, 15), 'soda crate': (0x103b17, 0), 'wooden crate': (0x166b58, 16),
    'shells': (0xe7666, 20), 'rounds': (0x6b52f, 20), 'first aid': (0xccf91, 13),
    'shotgun': (0xe393b, 2), 'rifle': (0x4333, 2), 'machete': (0xce569, 1),
    'whiskey': (0x32c75, 0), 'beer': (0x15197, 9), 'nuka-cola': (0x1519e, 11), 'squirrel': (0x31949, 3), 'stimpak': (0x15169, 9), 'cigarettes': (0x34069, 6), 'radaway': (0x15167, 0)}
DEAD = 0xa11f6                            # some traveller, dead
RAIDERS = {'gun': 0x2961f, 'rifle': 0x7f4de, 'blade': 0x2961c}         # lists of people from which the game picks one
WANDERS = 0x1fd89                         # a package: walk about near the place where it began


def borrowed(kind, number):
    """The fields of one record out of the player's own game: what we add to has to be said again in full."""
    from .people import GAME, fields
    raw = GAME.read_bytes()
    at = 24 + struct.unpack_from('<I', raw, 4)[0]
    while at < len(raw):
        size, k = struct.unpack_from('<I', raw, at + 4)[0], at + 24
        while raw[at + 8:at + 12] == kind.encode() and k < at + size:
            long, flags, form = struct.unpack_from('<3I', raw, k + 4)
            if raw[k:k + 4] == b'GRUP': k += long; continue
            if form == number: return list(fields(zlib.decompress(raw[k + 28:k + 24 + long]) if flags & 0x40000 else raw[k + 24:k + 24 + long]))
            k += 24 + long
        at += size
    raise ValueError(f'{kind} {number:x} is not in the game')


def laid(rows, first, unit, reach):
    """Records for things that lie about, by the cell they lie in. ``rows``: (name in THINGS, place of its foot in metres, way it looks)."""
    cells = {}
    for n, (name, at, way) in enumerate(rows):
        base, foot = THINGS[name]
        spot = tuple(np.array(at, float) * unit + (0, 0, foot))
        cell = tuple(int(np.clip(v // CELL, -reach, reach - 1)) for v in spot[:2])
        cells[cell] = cells.get(cell, b'') + placed(first + n, base, spot, way)
    return cells
