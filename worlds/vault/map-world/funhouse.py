"""The dark room under the stop. Only the machine patch needs FCPinball.esp."""
from pathlib import Path
import struct

import build as b
import folk
import own
import quarters
from wastes.crosscountry.records import group, rec, sub

P = struct.pack
CELL = 0x01001500
HATCH = CELL + 1
EXIT = CELL + 2
DOORS = CELL + 3
PATH = CELL + 5
SWITCH = CELL + 6
CONTROL = CELL + 7
POWER = CELL + 8
OUTSIDE = (800, 780, 4)
ENTRY = (270, 0, 4, 270)
MACHINES = ((0x800, -176, 162), (0x806, 0, 162), (0x807, 176, 162))
GUESTS = (
    folk.Person('Tansy', 1, folk.Face(folk.AFRICAN, 0, 1, 4, 1.2, 0x5DC78,
                (86, 43, 23), 0, 0x4256, 1.01), (-180, -30, 4, 0), 180, ('driver',), 0, None),
    folk.Person('Spoke', 0, folk.Face(folk.HISPANIC, 0, 0, 5, 1.3, 0x44528,
                (66, 60, 53), 0, 0x4253, .97), (160, -40, 4, 0), 160, ('plaid',), 0, None))


def guests(write):
    plain = folk._borrowed(b'NPC_', set(folk.PLAIN.values()))
    actors = b''
    days = b''
    voices = b''
    for index, guest in enumerate(GUESTS):
        base = CELL + 0x20 + index
        routine = CELL + 0x30 + index
        voice = CELL + 0x40 + index
        actors += folk._person(index, guest, plain[folk.PLAIN[guest.woman]],
                               ids=(base, routine, voice))
        days += folk._routine(routine, 'FC' + guest.name + 'Night', guest.roams, False, 0)
        voices += rec('VTYP', voice, sub('EDID', 'FC' + guest.name) + sub('DNAM', bytes([1 | 2 * guest.woman])))
        for path, raw in folk.faces.skins(guest.face, b.PLUGIN, base):
            write(path, raw)
    return group('NPC_', 0, actors) + group('PACK', 0, days) + group('VTYP', 0, voices)


def entrance():
    return own.leads(HATCH, DOORS, (800, 900, 6, 180), EXIT, ENTRY, flags=0xC00)


def made():
    # Vault kit on a three by three grid. Keep the entrance and central walk free.
    corner, wall, opening, middle = 0x040638, 0x04063E, 0x040643, 0x040639
    shell = [(corner, -256, 256, 0, 90), (wall, 0, 256, 0, 180), (corner, 256, 256, 0, 180),
             (wall, -256, 0, 0, 90), (middle, 0, 0, 0, 0), (opening, 256, 0, 0, 270),
             (corner, -256, -256, 0, 0), (wall, 0, -256, 0, 0), (corner, 256, -256, 0, 270)]
    shell += [(0x09AF5F, x, -130, 224, 0) for x in (-185, 185)]
    shell += [(0x07DF90, x, -250, 20, turn) for x, turn in ((-232, 90), (-136, 270))]
    shell += [(0x1083A5, -184, -250, 0, 90), (0x10973F, 240, -236, 68, 180)]
    pieces = quarters.furnishings(CELL + 0x60, shell)
    dark = bytes((17, 16, 23, 0)) + bytes(4) + bytes((12, 16, 24, 0))
    dark += P('<2f2i3f', 200, 3600, 0, 0, 1., 3600, 1.)
    cell = sub('EDID', 'FCFunhouse') + sub('FULL', "Astr0's Funhouse") + sub('DATA', b'\1')
    cell += sub('XCLL', dark) + sub('XCIM', 0x099DCF) + sub('XEZN', own.ZONE)
    doors = own.door(DOORS, 'FCFunhouseHatch', "Astr0's Funhouse",
                     r'architecture\HooverDam\NVHooverDamSecurityCheckpointHatch.NIF')
    doors += own.door(DOORS + 1, 'FCFunhouseBack', 'The Long Haul', quarters.DOOR_MODEL)
    fixed = own.leads(EXIT, DOORS + 1, (384, 0, 0, 90), HATCH, (*OUTSIDE, 180))
    data = sub('EDID', 'FCFunhouseSwitch') + sub('OBND', P('<6h', -35, -12, 0, 35, 17, 112))
    data += sub('FULL', 'Main power') + sub('MODL', r'Dungeons\Vault\Accessories\ControlPanelVault01.NIF')
    fixed += b.ref(CONTROL, SWITCH, (-306, 0, 0), 90, persist=True)
    fixed += b.ref(POWER, 0x3B, (0, 0, -300), persist=True, flags=0x800)
    parent = sub('XESP', P('<IB3x', POWER, 0))
    for k, guest in enumerate(GUESTS):
        fixed += b.ref(CELL + 0x10 + k, CELL + 0x20 + k, guest.at[:3], guest.at[3],
                       kind='ACHR', extra=parent, persist=True, flags=0x800)
    for k, x in enumerate((-185, 185)):
        fixed += b.ref(CELL + 0x50 + k, own.LAMP, (x, -130, 162), 0,
                       persist=True, extra=parent, flags=0x800)
    # A small pilot light is the only light near the controls until all three run.
    pieces += b.ref(CELL + 0x52, own.LAMP + 1, (-260, 0, 124))
    path, index = quarters.floor(PATH, CELL, [(-5, -3, 6, 2), (-1, -5, 3, -3)], [(EXIT, ENTRY)])
    children = group(CELL, 8, fixed) + group(CELL, 9, path + pieces)
    types = group('DOOR', 0, doors) + group('ACTI', 0, rec('ACTI', SWITCH, data))
    return types, rec('CELL', CELL, cell) + group(CELL, 6, children), index
