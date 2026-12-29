"""Crew quarters. The mess opens off the vault hall. Its far door leads to the barracks."""
import struct

import numpy as np

import build as b
import own
import walk
from wastes.crosscountry.records import group, rec, sub

P = struct.pack
BASE = 0x01001400
MESS = BASE
BUNKS = BASE + 1
TO_BUNKS = BASE + 2
FROM_BUNKS = BASE + 3
TO_MESS = BASE + 4
FROM_HALL = BASE + 5
HALL = (256, -1920, 0, 0)
LANDING = (256, -1792, 2, 0)
MESS_DOOR = BASE + 6
BUNK_DOOR = BASE + 7
HALL_MESH = BASE + 8
OWN_MESH = BASE + 9
MESS_MESH = BASE + 10
BUNK_MESH = BASE + 11
REST = BASE + 12
RADIO = BASE + 13
RADIO_HERE = BASE + 14
EAST = (256, 0, 0, 90)
WEST = (-256, 0, 0, 270)
ENTRY = (170, 0, 2, 270)
BACK = (-170, 0, 2, 90)
DOOR_MODEL = r'Dungeons\Vault\Doors\VDoorSliding02.NIF'


def floor(number, cell, strips, doors):
    """Join rectangular aisles on a common grid and reject unreachable doorways."""
    x0 = min(row[0] for row in strips)
    y0 = min(row[1] for row in strips)
    x1 = max(row[2] for row in strips)
    y1 = max(row[3] for row in strips)
    tiles = np.full((x1 - x0, y1 - y0), np.nan)
    for left, bottom, right, top in strips:
        tiles[left-x0:right-x0, bottom-y0:top-y0] = 2.
    remaining = set(zip(*np.nonzero(np.isfinite(tiles))))
    frontier = [remaining.pop()]
    while frontier:
        x, y = frontier.pop()
        for neighbor in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if neighbor in remaining:
                remaining.remove(neighbor)
                frontier.append(neighbor)
    if remaining:
        raise ValueError(f'Disconnected floor in {cell:08X}')
    points, faces = walk.net(tiles, (x0 * walk.TILE, y0 * walk.TILE))
    for door, at in doors:
        i = int(at[0] // walk.TILE) - x0
        j = int(at[1] // walk.TILE) - y0
        if not (0 <= i < tiles.shape[0] and 0 <= j < tiles.shape[1] and np.isfinite(tiles[i, j])):
            raise ValueError(f'Door {door:08X} lands off the floor')
    return walk.made(number, cell, points, faces, [(door, at[:3]) for door, at in doors])


def furnishings(base, rows):
    return b''.join(b.ref(base + index, model, (x, y, z), turn)
                    for index, (model, x, y, z, turn) in enumerate(rows))


def interior(number, name, title, shell, furniture, doors, paths):
    light = bytes((62, 58, 54, 0)) + bytes(4) + bytes((38, 40, 42, 0))
    light += P('<2f2i3f', 200, 3600, 0, 0, 1., 3600, 1.)
    data = sub('EDID', name) + sub('FULL', title) + sub('DATA', b'\1')
    data += sub('XCLL', light) + sub('XCIM', 0x099DCF) + sub('XEZN', own.ZONE)
    data += sub('XCAS', 0x1445CB) + sub('XCMO', 0x090907)
    rows = shell + own.CEILING + [(own.LAMP, *at, 0) for at in own.LAMPS] + furniture
    refs = furnishings(BASE + (0x20 if number == MESS else 0x60), rows)
    children = group(number, 8, doors) + group(number, 9, paths + refs)
    return rec('CELL', number, data) + group(number, 6, children)


def night_shift():
    """A sleep package confined to this interior and a radio for calling the crew."""
    package = sub('EDID', 'FCCrewRest')
    package += sub('PKDT', P('<IBBHI', 0, 4, 0, 0, 0))
    package += sub('PLDT', P('<iIi', 1, BUNKS, 0))
    package += sub('PSDT', P('<bbBBi', -1, -1, 0, 255, 0))
    for event in ('POBA', 'POEA', 'POCA'):
        package += sub(event, b'') + sub('INAM', 0)
        package += sub('SCHR', bytes(18) + P('<H', 1)) + sub('TNAM', 0)
    data = sub('EDID', 'FCCrewRadio') + sub('OBND', P('<6h', -14, -8, 0, 14, 8, 20))
    data += sub('FULL', 'Crew radio - Rest or wake up')
    data += sub('MODL', r'Clutter\VintageRadio\VintageRadio01.nif')
    return group('PACK', 0, rec('PACK', REST, package)) + group('ACTI', 0, rec('ACTI', RADIO, data))


def made():
    # Both rooms use the same vault kit as the player's room. Leave the
    # centre clear for passing actors and keep beds away from both arrivals.
    beds = [(0x106A6A, x, y, 30, yaw)
            for x, yaw in ((-172, 0), (172, 180)) for y in (-206, 206)]
    beds += [(own.LOCKER, x, 276, 0, 180) for x in (-46, 46)]
    beds += [(own.CHEST, x, -278, 0, 0) for x in (-46, 46)]
    bunks, bunk_index = floor(BUNK_MESH, BUNKS, [(-3, -1, 4, 1), (-2, -4, 2, 4)],
                              [(FROM_BUNKS, ENTRY)])
    bunk_exit = own.leads(FROM_BUNKS, MESS_DOOR, EAST, TO_BUNKS, BACK)
    bunk_exit += b.ref(RADIO_HERE, RADIO, (46, -278, 24), 0, persist=True)
    dorm = interior(BUNKS, 'FCCrewBunks', 'Crew Barracks', own.SHELL, beds, bunk_exit, bunks)

    tables = [(0x14DA83, 0, y, 0, 0) for y in (-207, 207)]
    tables += [(0x153553, x, y, 29, turn)
               for y in (-207, 207) for x, turn in ((-80, 90), (80, 270))]
    tables += [(0x16B668, 0, 210, 59, 180)]
    shell = [(own.EAST, x, y, z, turn) if model == own.WEST else (model, x, y, z, turn)
             for model, x, y, z, turn in own.SHELL]
    mess, mess_index = floor(MESS_MESH, MESS, [(-4, -2, 4, 2)],
                             [(FROM_HALL, ENTRY), (TO_BUNKS, BACK)])
    exits = own.leads(FROM_HALL, own.DOORS + 1, EAST, TO_MESS, LANDING)
    exits += own.leads(TO_BUNKS, BUNK_DOOR, WEST, FROM_BUNKS, ENTRY)
    dining = interior(MESS, 'FCCrewMess', 'Crew Mess', shell, tables, exits, mess)
    definitions = own.door(MESS_DOOR, 'FCCrewMessDoor', 'Crew Mess', DOOR_MODEL)
    definitions += own.door(BUNK_DOOR, 'FCCrewBunkDoor', 'Crew Barracks', DOOR_MODEL)
    return group('DOOR', 0, definitions) + night_shift(), dining, dorm, mess_index, bunk_index
