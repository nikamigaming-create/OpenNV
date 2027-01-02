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
MODELS = BASE + 0xE0

# The kitchen runs along the south wall: cold things, the stove, and a counter where nobody ever finished the washing-up.
COUNTER, FRIDGE = 0x09D000, 0x01E783
KITCHEN = [(FRIDGE, -178, -296, -9, 0), (r'furniture\cookingstove', -112, -352, 0, 0), (r'clutter\junk\cookingpan01', -124, -296, 80, 40),
           (r'clutter\junk\bigpot01', -96, -300, 78, 0), (COUNTER, 60, -322, 0, 0), (r'clutter\toaster\toaster', -30, -300, 74, 10),
           (0x034178, 24, -300, 97, 0), (0x16B668, 74, -302, 74, 184), (r'clutter\cafeteria\plate02', 118, -296, 74, 0),
           (r'clutter\cafeteria\plate02', 118, -296, 75.5, 40), (r'clutter\cafeteria\plate01', 119, -295, 77, 80), (r'clutter\cafeteria\coffeemug01', 146, -300, 82, 30),
           (0x0A1AB8, 60, -330, 128, 0), (r'clutter\junk\sugarbombs', 36, -318, 144, 12), (r'clutter\junk\sugarbombs', 56, -320, 144, -6),
           (r'clutter\junk\porknbeans', 80, -318, 141, 0), (r'clutter\junk\porknbeans', 92, -320, 141, 50), (0x04061A, 0, -150, 240, 0)]
# One long table, laid for eight. The eighth plate is the player's, and somebody has kept the seat dusted.
TABLE = [(0x015AA0, x, 214, 0, 0) for x in (-78, 78)] + [(0x153553, x, y, 29, turn) for y, turn in ((150, 180), (280, 0)) for x in (-117, -39, 39, 117)]
TABLE += [(r'clutter\cafeteria\plate01', x, y, 56.5, 0) for x in (-117, -39, 39, 117) for y in (190, 240)]
TABLE += [(r'clutter\cafeteria\coffeemug01', x + 17, 200 if x > 0 else 230, 64.5, x) for x in (-117, 39, 117)]
TABLE += [(r'clutter\cafeteria\glasspitcher01', 0, 214, 56, 0), (r'clutter\junk\sslamp01', -78, 214, 56, 0), (r'clutter\chessboard\chessboard', 78, 216, 56, 12)]
# Who sleeps where is easily seen. The fourth bed was made this morning, for whoever comes down the ladder next.
WARDROBE = [(0x107038, 0, 206, 1, 0), (0x107038, 0, -206, 1, 0),
            (r'clutter\acousticguitar\acousticguitar', -118, 250, 42, 200), (r'clutter\junk\sslamp01', -46, -278, 24, 0),
            (r'clutter\teddybear\teddybear01', 172, 262, 58, 20), (r'clutter\junk\suitcase01', 104, 226, 20, 80), (r'clutter\books\bookgeneric03', 176, 170, 42, 30),
            (r'clutter\books\bookgeneric05', 178, 170, 44.5, 60), (0x07479A, -172, -120, 24, 60),
            (r'clutter\junk\lunchbox', -120, -170, 0, 70), (0x09AE95, 0, -304, 190, 0), (r'clutter\food\sweetroll', 172, -190, 43, 0),
            (r'clutter\junk\nvcandlestick', 172, -190, 52, 0)]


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


def files():
    """The models that the game has no plain thing for, each with the number it gets."""
    names = dict.fromkeys(row[0] for row in WARDROBE + KITCHEN + TABLE if isinstance(row[0], str))
    return {name: MODELS + index for index, name in enumerate(names)}


def furnishings(base, rows):
    numbers = files()
    return b''.join(b.ref(base + index, numbers.get(model, model), (x, y, z), turn)
                    for index, (model, x, y, z, turn) in enumerate(rows))


def interior(number, name, title, shell, furniture, doors, paths):
    light = bytes((78, 73, 67, 0)) + bytes(4) + bytes((38, 40, 42, 0))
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
    beds += WARDROBE
    bunks, bunk_index = floor(BUNK_MESH, BUNKS, [(-3, -1, 4, 1), (-2, -4, 2, 4)],
                              [(FROM_BUNKS, ENTRY)])
    bunk_exit = own.leads(FROM_BUNKS, MESS_DOOR, EAST, TO_BUNKS, BACK)
    bunk_exit += b.ref(RADIO_HERE, RADIO, (46, -278, 24), 0, persist=True)
    dorm = interior(BUNKS, 'FCCrewBunks', 'Crew Barracks', own.SHELL, beds, bunk_exit, bunks)

    tables = KITCHEN + TABLE
    shell = [(own.EAST, x, y, z, turn) if model == own.WEST else (model, x, y, z, turn)
             for model, x, y, z, turn in own.SHELL]
    mess, mess_index = floor(MESS_MESH, MESS, [(-4, -2, 4, 2)],
                             [(FROM_HALL, ENTRY), (TO_BUNKS, BACK)])
    exits = own.leads(FROM_HALL, own.DOORS + 1, EAST, TO_MESS, LANDING)
    exits += own.leads(TO_BUNKS, BUNK_DOOR, WEST, FROM_BUNKS, ENTRY)
    dining = interior(MESS, 'FCCrewMess', 'Crew Mess', shell, tables, exits, mess)
    definitions = own.door(MESS_DOOR, 'FCCrewMessDoor', 'Crew Mess', DOOR_MODEL)
    definitions += own.door(BUNK_DOOR, 'FCCrewBunkDoor', 'Crew Barracks', DOOR_MODEL)
    things = b''.join(rec('STAT', number, sub('EDID', f'FCCrewThing{number - MODELS}') + sub('OBND', P('<6h', -40, -40, -40, 40, 40, 40))
                          + sub('MODL', name + '.nif')) for name, number in files().items())
    return group('DOOR', 0, definitions) + group('STAT', 0, things) + night_shift(), dining, dorm, mess_index, bunk_index
