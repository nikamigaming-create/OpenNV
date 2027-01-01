"""What leads from one place into another: the boat of the younger sister between the swamp and Miami, the rusty door on the roof of the
hotel, behind which the night clerk has his desk, and his service lift, which still goes down to the garage (valet.py)."""
import math

import garage
import nightdesk
import station
import street
from company import CLERK
from kit import nights, theirs
from kit.models import said, write
from kit.records import OWN, P, field, group, placed, record

KEY, UNIT = 'KT', 70
BOAT, RUSTY = OWN | 0x2602, OWN | 0x2603                                              # the two kinds of door
AT_DOCK, AT_RAFT, ON_ROOF, IN_ROOM = (OWN | n for n in range(0x2604, 0x2608))         # and where they are
ROOM, DESK, DESK_LIGHT, WELL_LIGHT = (OWN | n for n in range(0x2608, 0x260c))
INSIDE = OWN | 0x2610                                                                 # what stands in the room; talk.py and row.py have the numbers from 0x2620, the squad's orders those from 0x2720
RECEPTION, FITTINGS = OWN | 0x2740, OWN | 0x2741                                       # its desk, and what the game lends it
LIFT, LIFT_UP, LIFT_DOWN, TICKET, TICKET_HERE = (OWN | n for n in range(0x2797, 0x279c)) # the way to the garage; valet.py has the other numbers from 0x2790
STAYS_PUT = 0x20000000                                                                # a small thing with this mark hangs where it was hung until somebody takes it
CREAKS, LIFT_OPENS, LIFT_CLOSES = 0x1cc23, 0x6c090, 0x6c091                            # the game's sounds of a metal door and of a lift

RAFT = (-6.6, 18.5, .02)                                                              # Nell's boat, south of the hotel's raft
STAIRS = (-28.28, 39.55, street.TOP)                                                  # before the door that street.stairhouse draws


def units(metres): return tuple(float(v) * UNIT for v in metres)


def teleport(form, base, at, way, other, stand, look):
    """A door in its place, and where one stands after going through it. Units and degrees."""
    return placed(form, base, at, way, persistent=True, more=field('XTEL', P('<I6fI', other, *stand, 0, 0, math.radians(look), 0)))


def leads(form, base, at, way, other, stand, look): return teleport(form, base, units(at), way, other, units(stand), look)


def at_the_dock():
    east, north = station.MIDDLE
    return leads(AT_DOCK, BOAT, (east - 2.6, north + station.DOCK_SOUTH - 1.75, .02), -90, AT_RAFT, (-6.6, 23., .3), 0)


def at_the_hotel():
    east, north = station.MIDDLE
    return leads(AT_RAFT, BOAT, RAFT, 90, AT_DOCK, (east - .4, north - 8.6, station.DOCK + .05), 0) + leads(ON_ROOF, RUSTY, STAIRS, 0, IN_ROOM, nightdesk.ARRIVAL, 270)


def lights(): return nights.lamp(DESK_LIGHT, KEY + 'DeskLight', (255, 186, 104), 520, strength=.8) + nights.lamp(WELL_LIGHT, KEY + 'WellLight', (70, 150, 150), 380, flickers=True)


def records():
    def door(form, name, title, model, sound=b''): return record('DOOR', form, field('EDID', KEY + name) + field('OBND', bytes(12)) + field('FULL', title) + field('MODL', model) + sound + field('FNAM', b'\0'))
    return door(BOAT, 'NellsBoat', "Nell's Airboat", 'KingTide\\Boat.nif') + door(RUSTY, 'RustyDoor', 'Night Desk', 'Architecture\\Megaton\\MetalScrapDoor01.NIF', field('SNAM', CREAKS)) + door(LIFT, 'ServiceLift', 'Service Lift', 'Architecture\\Urban\\HotelRoof\\HotelElevatorDoor02.NIF', field('SNAM', LIFT_OPENS) + field('ANAM', LIFT_CLOSES))


def inside(form, head, stays, lies):
    """A CELL of its own, in the groups by the last digits of its number in which the game looks for it."""
    number = form & 0xffffff
    return group(number % 10, 2, group(number // 10 % 10, 3, record('CELL', form, head) + group(form, 6, group(form, 8, stays) + group(form, 9, lies))))


def room(out, still, water):
    """The CELL of the night desk with everything in it."""
    still['STAT'] += said(KEY, 'NightDesk', 'STAT', DESK, write(out, KEY, 'NightDesk', nightdesk.room())) + theirs.worn(KEY, 'Reception', RECEPTION)
    dim = bytes((46, 42, 38, 0)) + bytes((34, 30, 26, 0)) + bytes((8, 12, 14, 0)) + P('<2f2i3f', 60., 3200., 40, 60, 1., 3200., 1.)
    head = field('EDID', 'KTNightDesk') + field('FULL', 'The Night Desk') + field('DATA', b'\3') + field('XCLL', dim) + field('XCLW', P('<f', nightdesk.WATER * UNIT)) + field('XCWT', water)
    here = leads(IN_ROOM, RUSTY, nightdesk.WAY_OUT, 180, ON_ROOF, (STAIRS[0] + 1.3, STAIRS[1], STAIRS[2] + .05), 90)
    here += placed(INSIDE, CLERK, tuple(v * UNIT for v in nightdesk.CLERK_AT), 90, kind='ACHR', name='KTClerkPlace', persistent=True)
    here += teleport(LIFT_UP, LIFT, units(nightdesk.LIFT), 0, LIFT_DOWN, garage.ARRIVAL, 0)
    here += placed(TICKET_HERE, TICKET, units(nightdesk.SECOND_HOOK), nightdesk.TICKET_TURN, persistent=True, flags=STAYS_PUT)
    rows = placed(INSIDE + 1, DESK, (0, 0, 0)) + placed(INSIDE + 2, DESK_LIGHT, tuple(v * UNIT for v in nightdesk.LAMP)) + placed(INSIDE + 3, WELL_LIGHT, tuple(v * UNIT for v in nightdesk.WELL))
    rows += placed(INSIDE + 4, RECEPTION, tuple(v * UNIT for v in nightdesk.RECEPTION)) + b''.join(theirs.laid(nightdesk.belongings(), FITTINGS, UNIT, 1).values())
    return inside(ROOM, head, here, rows)
