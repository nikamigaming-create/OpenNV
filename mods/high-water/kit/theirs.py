"""What the game already has and our lands use: people, loot and furniture of New Vegas. The plugin only says their numbers, so nothing of
theirs is copied, and every copy of the game brings them along.
"""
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

# What a person takes over from the one that the game picks: all but the name, what they do all day, and scripts.
FROM_THE_PICK = 0x1 | 0x2 | 0x4 | 0x8 | 0x10 | 0x40 | 0x100
NOBODY = 50                               # units of face data in each of the lists that a face is made of


def person(form, name, title, pick, day=(WANDERS,)):
    """Somebody with a name of ours and the face, clothes, weapons and enemies of the people in one of ``RAIDERS``."""
    said = field('EDID', name) + field('OBND', P('<6h', -23, -17, 0, 23, 17, 132)) + field('FULL', title) + field('MODL', 'marker_creature.nif')
    said += field('ACBS', P('<IHHhHHHfhH', 0, 50, 0, 1, 0, 0, 100, 0., 35, FROM_THE_PICK)) + field('VTCK', 0x2d) + field('TPLT', RAIDERS[pick]) + field('RNAM', 0x38e5) + field('EAMT', P('<H', 0xff))
    said += field('AIDT', P('<4B', 1, 3, 50, 50) + bytes(16)) + b''.join(field('PKID', p) for p in day) + field('CNAM', 0x10801)
    said += field('DATA', P('<i7B', 50, *(5,) * 7)) + field('DNAM', bytes((5,)) * 14 + bytes(14)) + field('HCLR', 0x19324b) + field('NAM4', 6)
    said += field('FGGS', bytes(NOBODY * 4)) + field('FGGA', bytes(30 * 4)) + field('FGTS', bytes(NOBODY * 4)) + field('NAM5', P('<H', 0xff)) + field('NAM6', P('<f', 1.)) + field('NAM7', P('<f', 1.))
    return record('NPC_', form, said)


def laid(rows, first, unit, reach):
    """Records for things that lie about, by the cell they lie in. ``rows``: (name in THINGS, place of its foot in metres, way it looks)."""
    cells = {}
    for n, (name, at, way) in enumerate(rows):
        base, foot = THINGS[name]
        spot = tuple(np.array(at, float) * unit + (0, 0, foot))
        cell = tuple(int(np.clip(v // CELL, -reach, reach - 1)) for v in spot[:2])
        cells[cell] = cells.get(cell, b'') + placed(first + n, base, spot, way)
    return cells
