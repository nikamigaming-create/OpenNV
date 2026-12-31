"""The player's own room: behind the crew's door in the vault. One bed, one chest and one locker, furnished by where its owner came from.

Everything is New Vegas's own, which the plugin only names. The room lies around its own middle; its door is in the east, north is +y.
What belongs to one origin follows a mark of that origin. OwnRoom.txt turns one mark on and all others off, so the chests are the same in every look.
"""
import struct
from math import radians
import build as b
from wastes.crosscountry.records import group, rec, sub

P, OWN = struct.pack, 1 << 24
CELL, HALL_DOOR, ROOM_DOOR, ZONE, STAND = (OWN | k for k in range(0x1000, 0x1005))
CHEST, LOCKER, DOORS, LAMP, MARKS, MODELS, THINGS = (OWN | k for k in (0x1010, 0x1011, 0x1012, 0x1018, 0x1020, 0x1040, 0x1080))
HALL, HALL_STAND, ROOM_STAND = (-640, -1280, 0, 90), (-520, -1280, 2, 90), (170, 0, 2, 270)      # the crew's door, and where one comes out on either side
OPENS = 0x01CC23

NORTH_WEST, NORTH_EAST, SOUTH_WEST, SOUTH_EAST, WEST, EAST = 0x01EA25, 0x01EE70, 0x01EE70, 0x01EA25, 0x01EA1A, 0x020528
SHELL = [(NORTH_WEST, -128, 256, 0, 90), (NORTH_EAST, 128, 256, 0, 90), (WEST, -128, 0, 0, 90), (EAST, 128, 0, 0, 270), (SOUTH_WEST, -128, -256, 0, 270), (SOUTH_EAST, 128, -256, 0, 270)]
CEILING = [(0x0296D7, 0, y, 246, 0) for y in (-150, 150)]
LAMPS = [(0, -150, 196), (0, 150, 196)]
BEDSIDE = (-100, 268, 78)                                              # the lantern of the one, the lamp of the other
KEPT = [(CHEST, -174, 92, 0, 90), (LOCKER, 188, 276, 0, 180)]          # what is put in here stays, whatever the room looks like

# Every row: a number of the game or the file of a model, x, y, z, turn, and if need be size, tip and roll.
LOOKS = {
    # A courier's: a bed, somebody else's road sign, and over the bed the shovel. Whoever was dug out of a grave once does not leave that to others again.
    1: [(0x106A6A, -172, 206, 30, 0), (r'clutter\junk\nv_gscratetall', -100, 288, 0, 90), (r'clutter\graves\gravelantern', -108, 286, 37, 20), (r'dlc04\weapons\2handmelee\dlc04shovel', -128, 334, 150, 90),
        (0x140FB2, -30, 170, 1, 90), (r'clutter\acousticguitar\acousticguitar', -166, 176, 41, 72), (r'clutter\signnv\nv_signmojave', -214, -110, 62, 90, .5),
        (0x14DA83, -40, -150, 0, 0), (0x153553, -40, -78, 29, 180), (0x153553, 34, -168, 29, 285),
        (r'clutter\cards\nv_carddeck01_static', -58, -146, 58.5, 30), (r'clutter\cards\nv_card_01_static', -44, -122, 58.7, 350), (r'clutter\cards\nv_card_05_static', -36, -121, 58.8, 4), (r'clutter\cards\nv_card_11_static', -28, -123, 58.9, 18), (r'clutter\junk\ssbottle01', -18, -160, 58.5, 0),
        (r'clutter\junk\nv_gscratetall', -40, -308, 0, 90), (r'clutter\junk\nv_gscratetall', 34, -306, 0, 94), (r'clutter\vintageradio\vintageradio01', -44, -308, 37, 176), (r'clutter\snowglobes\snowglobes_goodsprings', 32, -304, 37, 340),
        (0x106C1F, 0, -330, 84, 180, .6), (r'clutter\skeleton\brahminskull', 188, 270, 157, 205),
        # What each land left in the pockets: oranges from the drowned coast, a brahmin's bell, a piece of a dish that heard nothing.
        (r'clutter\reloadingbench\reloadingbench', 176, -262, 0, 180), (r'clutter\junk\suitcase01', 116, -300, 20, 90), (r'clutter\books\bookgeneric05', -60, -188, 58.5, 20), (r'clutter\junk\sslamp01', -10, -166, 58, 0),
        (0x107038, 0, 60, 1, 90), (0x07479A, 120, 296, 0, 160), (r'clutter\junk\lunchbox', 188, 262, 146, 40)],
    # Vault 101's: nineteen years behind one door. Everything has its place, the birthday is still up, and what the career test said lies beside the cake.
    2: [(0x097BC5, -174, 206, 37, 0), (0x097C19, -106, 284, 0, 180), (r'clutter\junk\sslamp01', -106, 284, 35, 0), (r'clutter\junk\bookgrognak', -168, 176, 41, 70),
        (0x015AA0, 0, -288, 0, 0), (0x079A73, 0, -222, 34, 180), (r'clutter\bdayclutter\birthdaybanner01', 0, -304, 180, 0), (r'clutter\food\sweetroll', 4, -280, 57, 0), (r'clutter\junk\nvcandlestick', 4, -280, 59, 0, .13),
        (r'clutter\school\globe01', 56, -296, 58, 30), (r'clutter\rorchachtest\pipboycard01', -52, -290, 56, 12, .5), (r'clutter\rorchachtest\pipboycard03', -34, -300, 56.2, -20, .5),
        (r'clutter\tricycle\tricycleclean01', 150, -236, 7, 150), (r'dungeons\vault\accessories\vchalkboard02', -222.25, -170, 132, 0, .55), (0x02ED7A, -221.5, -22, 134, 0), (0x02ED7B, -221.5, 56, 134, 0),
        (0x0A1AB8, 222, -190, 112, 90), (r'clutter\sportsequipment\baseballglove', 208, -176, 129, 250), (r'clutter\sportsequipment\baseball', 208, -204, 122, 0),
        (0x063987, 220, 176, 128, 90), (r'clutter\signs\vaulttecbanner01', 0, 300, 178, 0)]}
NAMES = {1: 'the Mojave', 2: 'Vault 101'}

def files():
    """Every model of our looks that the game has no thing for that merely stands there, with the number it gets."""
    return {name: MODELS + k for k, name in enumerate(dict.fromkeys(row[0] for rows in LOOKS.values() for row in rows if isinstance(row[0], str)))}

def door(number, name, says, model): return rec('DOOR', number, sub('EDID', name) + sub('OBND', P('<6h', -113, -39, 0, 113, 39, 192)) + sub('FULL', says) + sub('MODL', model) + sub('SNAM', P('<I', OPENS)) + sub('FNAM', b'\0'))

def leads(number, base, at, other, stand, *, flags=0x400):
    """One end of the way between hall and room: where it hangs, the door at its other end, and where one comes out there."""
    return rec('REFR', number, sub('NAME', P('<I', base)) + sub('XTEL', P('<I6fI', other, *stand[:3], 0, 0, radians(stand[3]), 0)) + sub('DATA', P('<6f', *at[:3], 0, 0, radians(at[3]))), flags)

def box(number, name, says, model, *size): return rec('CONT', number, sub('EDID', name) + sub('OBND', P('<6h', *size)) + sub('FULL', says) + sub('MODL', model) + sub('DATA', P('<Bf', 0, 0)))

def script():
    """Turns the room into that of one origin."""
    return '; Written by map-world/own.py: the look of the player\'s own room. 1: the Mojave, 2: Vault 101.\nint iPlace\nref rMark\nbegin function {iPlace}\n' + ''.join(
        f'\tlet rMark := GetFormFromMod "OpenNV.esp" "{MARKS + k & 0xFFFFFF:06X}"\n\tif iPlace == {k}\n\t\trMark.Enable\n\telse\n\t\trMark.Disable\n\tendif\n' for k in LOOKS) + 'end\n'

def made(paths=b''):
    """The records of doors, boxes, models, lamps and the zone; the door in the hall; and the room."""
    own = files(); doors = door(DOORS, 'FCOwnDoor', 'Your room', r'Dungeons\VaultRuined\Doors\VDoorSlidingRR01.NIF') + door(DOORS + 1, 'FCOwnDoorOut', 'The vault', r'Dungeons\Vault\Doors\VDoorSliding02.NIF')
    boxes = box(CHEST, 'FCOwnChest', 'Your footlocker', r'Clutter\Footlocker\Footlocker01.NIF', -12, -33, 0, 12, 33, 24) + box(LOCKER, 'FCOwnLocker', 'Your locker', r'Dungeons\Vault\Accessories\LockerVault01.NIF', -23, -20, 0, 23, 23, 144)
    models = b''.join(rec('STAT', number, sub('EDID', f'FCOwnThing{number - MODELS}') + sub('OBND', P('<6h', -40, -40, -40, 40, 40, 40)) + sub('MODL', name + '.nif')) for name, number in own.items())
    lamp = rec('LIGH', LAMP, sub('EDID', 'FCOwnLight') + sub('OBND', bytes(12)) + sub('DATA', P('<iI4BIffIf', -1, 520, 255, 214, 166, 0, 0, 1., 90., 0, 0.)) + sub('FNAM', P('<f', 1.7)))
    lamp += rec('LIGH', LAMP + 1, sub('EDID', 'FCOwnBedside') + sub('OBND', bytes(12)) + sub('DATA', P('<iI4BIffIf', -1, 230, 255, 176, 96, 0, 0, 1., 90., 0, 0.)) + sub('FNAM', P('<f', .9)))
    zone = rec('ECZN', ZONE, sub('EDID', 'FCOwnZone') + sub('DATA', P('<IBBBB', 0, 0, 0, 1, 0)))      # never set back: what lies here stays
    marks = b''.join(b.ref(MARKS + k, 0x3B, (0, 0, -300), persist=True, flags=0 if k == 1 else 0x800) for k in LOOKS)
    rows = [(row, b'', 0) for row in SHELL + CEILING + KEPT] + [((LAMP, *at, 0), b'', 0) for at in LAMPS] + [((LAMP + 1, *BEDSIDE, 0), b'', 0)] + [(row, sub('XESP', P('<IB3x', MARKS + k, 0)), 0 if k == 1 else 0x800) for k, look in LOOKS.items() for row in look]
    refs = b''
    for k, ((base, x, y, z, turn, *more), extra, flags) in enumerate(rows):
        size, tip, roll = (*more, *(1., 0, 0)[len(more):]); refs += b.ref(THINGS + k, own.get(base, base), (x, y, z), turn, extra=extra, scale=size, flags=flags, pitch=tip, roll=roll)
    light = bytes((62, 58, 54, 0)) + bytes(4) + bytes((38, 40, 42, 0)) + P('<2f2i3f', 200, 3600, 0, 0, 1., 3600, 1.)
    said = sub('EDID', 'FCOwnRoom') + sub('FULL', 'Your Room') + sub('DATA', b'\1') + sub('XCLL', light) + sub('XCIM', P('<I', 0x099DCF)) + sub('XEZN', P('<I', ZONE)) + sub('XCAS', P('<I', 0x1445CB)) + sub('XCMO', P('<I', 0x090907))
    place = rec('CELL', CELL, said) + group(CELL, 6, group(CELL, 8, leads(ROOM_DOOR, DOORS + 1, (256, 0, 0, 90), HALL_DOOR, HALL_STAND) + b.ref(STAND, 0x34, ROOM_STAND[:3], ROOM_STAND[3], name='FCOwnRoomStand', persist=True) + marks) + group(CELL, 9, paths + refs))
    things = group('CONT', 0, boxes) + group('DOOR', 0, doors) + group('LIGH', 0, lamp) + group('STAT', 0, models) + group('ECZN', 0, zone)
    return things, leads(HALL_DOOR, DOORS, HALL, ROOM_DOOR, ROOM_STAND), place
