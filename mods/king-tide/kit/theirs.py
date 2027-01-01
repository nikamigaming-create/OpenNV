"""What the game already has and our lands use: people, loot, furniture, docks and lamps. The plugin only says their numbers or where their
models lie, so nothing of theirs is copied, and every copy of Tale of Two Wastelands brings them along.
"""
import struct
import zlib

import numpy as np

from .models import said
from .records import CELL, placed

# name: (its number in FalloutNV.esm, units from its foot to its middle)
THINGS = {
    'campfire': (0x13e3fc, 0), 'bedroll': (0x1347c9, 0), 'mattress': (0x15848, 7), 'chair': (0x157f2, 26), 'stool': (0x157e5, 24), 'grill': (0x7c245, 0),
    'nuka machine': (0x20525, 0), 'jukebox': (0x10973f, 67), 'radio': (0x101f43, 0), 'ham radio': (0x2942e, 8), 'till': (0xfec87, 0), 'barrel': (0x14e7e, 0),
    'locker': (0xe7667, 0), 'duffle bag': (0xfea00, 0), 'suitcase': (0xce1cc, 20), 'toolbox': (0x167a01, 15), 'soda crate': (0x103b17, 0), 'wooden crate': (0x166b58, 16),
    'shells': (0xe7666, 20), 'rounds': (0x6b52f, 20), 'first aid': (0xccf91, 13),
    'shotgun': (0xe393b, 2), 'rifle': (0x4333, 2), 'machete': (0xce569, 1),
    'street light': (0x1f970, 0), 'lit street light': (0x109cac, 0), 'leaning light': (0x21362, 0), 'lit leaning light': (0x109cae, 0), 'fallen light': (0xe89ec, 0),
    'deck': (0x45073, -7), 'piles': (0x4525f, -98), 'steps': (0xf1cd8, -46), 'shed': (0xf1cd7, 54),       # placed by what one walks on: boards, highest step, sill of the door
    'counter': (0x7df84, 0), 'counter end': (0x7dfed, 0), 'fuel tank': (0xf21b2, 0), 'storm lantern': (0x10b187, 8), 'lawn chair': (0xf203b, 32),
    'branches': (0x5de9e, 17), 'ribcage': (0x24449, 21), 'bench': (0xe8ec2, 0), 'clock': (0xe8ebf, 0), 'desk lamp': (0x8b5db, 0), 'key': (0x135036, 0), 'bare hook': (0x135037, 0),
    'whiskey': (0x32c75, 0), 'beer': (0x15197, 9), 'nuka-cola': (0x1519e, 11), 'squirrel': (0x31949, 3), 'stimpak': (0x15169, 9), 'cigarettes': (0x34069, 6), 'radaway': (0x15167, 0),
    # The garage. Its layout says the height of each thing's middle itself.
    'end wall': (0x139bac, 0), 'great door': (0xe2a90, 0), 'cage lamp': (0x228a3, 0), 'work lamp': (0x36c01, 0), 'water stain': (0x17699b, 0), 'exit sign': (0x68dc4, 0), 'dividers': (0x69fb6, 0),
    'open gate': (0xbd847, 0), 'ticket machine': (0xbd7b3, 0), 'farm truck': (0xce9a6, 0), 'old sedan': (0x1cccb, 0), 'blue sedan': (0x15608, 0), 'black car': (0xd7c02, 0), 'golf cart': (0x10658b, 0),
    'lift': (0xa9a30, 0), 'lathe': (0xcd52f, 0), 'drill press': (0xcd52e, 0), 'grinder': (0xcd530, 0), 'bench': (0x127b85, 0), 'engine': (0xcbc8e, 0), 'tool cart': (0x10466a, 0), 'tool locker': (0x167af5, 0),
    'metal shelf': (0x1cc27, 0), 'bent shelf': (0x1cc94, 0), 'notices': (0x2555d, 0), 'oil drum': (0x1e009, 0), 'red drum': (0xf217b, 0), 'tyre pile': (0x40c41, 0), 'tyre stack': (0xb834d, 0), 'wheel': (0x14e7b, 0)}
# Things of ours that wear a model of the game, because a script, a door or another record knows them by our number, or because they come from
# a part of it that is not our master: (model, lowest corner, highest corner, in units).
MODELS = {
    'StreetLamps': ('Architecture\\Urban\\StreetDressing\\StreetLight01.NIF', (-26, -26, 2), (26, 191, 551)),
    'Bus': ('Vehicles\\BusInterior03.NIF', (-126, -367, -132), (125, 405, 138)),
    'Wheel': ('DLC04\\Architecture\\boardwalk\\DLC04FerrisWheelStatic01.NIF', (-1280, -1311, 0), (1283, 992, 3073)),
    'WheelStand': ('DLC04\\Architecture\\boardwalk\\DLC04FerrisWheelPlatform01.NIF', (-1281, -1328, 0), (1284, 992, 1949)),
    'Hut': ('DLC04\\Architecture\\BackwoodShacks\\DLC04ShackShed01.NIF', (-197, -147, -119), (201, 131, 127)),
    'Booth': ('NVDLC02\\architecture\\RangerBuildings\\NVDLC02welcomeBooth.NIF', (-150, -119, -40), (150, 166, 250)),
    'Nest': ('DLC03\\Clutter\\BrahminEgg\\DLC03BrahminEggPile01.NIF', (-55, -82, 0), (55, 82, 33)),
    'Eggs': ('DLC03\\Clutter\\BrahminEgg\\DLC03BrahminEggPile02.NIF', (-82, -71, 0), (82, 71, 35)),
    'Log': ('Landscape\\Trees\\TreeWastelandHardwoodLog01.NIF', (-379, -182, -83), (345, 56, 94)),
    'SunkBoat': ('Vehicles\\Boat03a.nif', (-61, -124, -27), (61, 124, 27)),
    'Reception': ('NVDLC01\\dungeons\\casino\\Restaurant\\NVDLC01_SMRestaurant_ReceptionDeskShort.NIF', (-45, -89, 0), (36, 89, 79)),
    'Tunnel': ('Dungeons\\CarTunnel\\CarTunnelStr01.NIF', (-640, -1036, -25), (641, 939, 696)),
    'TunnelNiche': ('Dungeons\\CarTunnel\\CarTunnelStr02.NIF', (-640, -944, -25), (641, 943, 703)),
    'TunnelDoor': ('Dungeons\\CarTunnel\\CarTunnelStr01TransUtility.NIF', (-512, -883, -25), (640, 895, 968)),
    'StrippedCar': ('Vehicles\\CarHulk02.nif', (-314, -113, -57), (201, 107, 75)),
    'PlanBoard': ('DLCAnch\\Clutter\\Corkboards\\DLCAnchCorkboard02.NIF', (-77, -20, -106), (76, 29, 40))}
DEAD = 0xa11f6                            # some traveller, dead
RAIDERS = {'gun': 0x2961f, 'rifle': 0x7f4de, 'blade': 0x2961c}         # lists of people from which the game picks one
WANDERS = 0x1fd89                         # a package: walk about near the place where it began


def worn(key, name, form):
    """The record of a thing that wears a model of the game."""
    model, *bounds = MODELS[name]
    return said(key, name, 'STAT', form, bounds, model=model)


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


def laid(rows, first, unit, reach, worn=None):
    """Records for things that lie about, by the cell they lie in. ``rows``: (name in THINGS, place of its foot in metres, way it looks, and
    its size if that is not 1). ``worn``: our own forms of things out of MODELS, by name."""
    worn = worn or {}
    cells = {}
    for n, (name, at, way, *size) in enumerate(rows):
        base, foot = (worn[name], 0) if name in worn else THINGS[name]
        size = size[0] if size else 1.
        spot = tuple(np.round(np.array(at, float) * unit + (0, 0, foot * size), 2))      # the game keeps no more than that, and the edge of a cell lies there
        cell = tuple(int(np.clip(v // CELL, -reach, reach - 1)) for v in spot[:2])
        cells[cell] = cells.get(cell, b'') + placed(first + n, base, spot, way, size=size)
    return cells
