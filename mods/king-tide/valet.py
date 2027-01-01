"""Valet Parking: the ticket on the second hook of the night desk, the hotel's garage under it, the robot that has looked after the car for two
hundred years, and the King Tide itself. talk.py has the words, things/garage.py says what stands where.

The car is a thing of another plugin (FCRoadCars.esp, for New Vegas Drivables), so this one may not name it in a record. Parking.txt makes it in
its place, once in a game. Without those two mods its place stays empty, and the valet is as surprised as anybody.
"""
import doors
import garage
from kit import nights, theirs
from kit.quests import ENDS, quest as quest_record
from kit.records import OWN, P, field, placed, record
from kit.scripts import CAPS
from kit.walkable import meshes, slopes
from talk import PARKING, SPEAKERS, TIP, VALET, voice

KEY = 'KT'
GARAGE, MESH, PLAN = (OWN | n for n in range(0x2790, 0x2793))
CAR_PLACE, VALET_PLACE, WHINE, WHINE_PLACE, IDLE_PLACE, PLAN_PLACE = (OWN | n for n in range(0x279c, 0x27a2))
WARM, TIRED, SHOWN = (OWN | n for n in range(0x27a2, 0x27a5))
WORN, LIT, STANDING, NEXT = OWN | 0x27a8, OWN | 0x27b0, OWN | 0x2800, 0x2880          # talk.py has the numbers from 0x27c0 to 0x27ff
MARKER, AWAY = 0x3b, 0x800                                                            # an arrow that nobody sees; a thing that is not there until a script says so
MISTER_HANDY = 0x2977a
NEVER_DIES = 2

GOALS = ((10, 'Take the service lift behind the night desk down to the garage, and give the valet the ticket.', VALET_PLACE), (20, 'Drive the King Tide up the ramp and out.', CAR_PLACE))
# The valet's answers bring about 20 and 25, Parking.txt and WayOut.txt the others. Whether there was a tip stays to be seen to the end: 35 or 30.
STAGES = ((10, 0, (('SetObjectiveDisplayed', PARKING, 10, 1), ('ForceActiveQuest', PARKING))),
          (15, 0, (('SetObjectiveDisplayed', PARKING, 10, 1),)),
          (20, 0, (('RemoveItem', doors.TICKET, 1), ('SetObjectiveCompleted', PARKING, 10, 1), ('SetObjectiveDisplayed', PARKING, 20, 1))),
          (25, 0, (('RemoveItem', CAPS, TIP),)),
          (30, ENDS, (('SetObjectiveCompleted', PARKING, 20, 1),)),
          (35, ENDS, (('SetObjectiveCompleted', PARKING, 20, 1),)))

WORK_PLANNED = """HOTEL GARAGE - SPEED SHOP
The King Tide. Work planned, in order.


1. Blower. Done. Do not touch it while it runs. It touches back.

2. Bigger blower. Ordered.

3. Tyres that still hold where the road has stopped.

4. Plate in the doors. The owner says she is not a tank. The owner has not read the paper.

5. A ram on the nose. For parking.

6. Two guns, one on each side, so that she pulls straight.

7. A blower for the blower. Reggie has drawn it. Reggie has been sent home.

8. Reggie is back, and he has brought rockets.


Dynamometer: stopped at 900. The needle, not the car.


In pencil, underneath:

Collected tomorrow, first thing. Leave her with the nose to the ramp."""


def quest(): return quest_record(PARKING, 'KTParking', 'Valet Parking', STAGES, GOALS)


def ticket():
    """An enamelled plate. The hotel found that paper does not last."""
    return record('MISC', doors.TICKET, field('EDID', KEY + 'GarageTicket') + field('OBND', P('<6h', -6, -4, -1, 6, 4, 1)) + field('FULL', 'Garage Ticket No. 2') + field('MODL', 'Clutter\\Holodisk\\PassCardBlue.NIF')
                  + field('ICON', 'Interface\\Icons\\PipboyImages\\Items\\items_ticket.dds') + field('DATA', P('<if', 0, 0.)), 0x400)


def plan():
    return record('NOTE', PLAN, field('EDID', KEY + 'WorkPlanned') + field('OBND', P('<6h', -12, -19, 0, 18, 19, 8)) + field('FULL', 'Work Planned: The King Tide') + field('MODL', 'Clutter\\Junk\\BluePrintPaper01.NIF')
                  + field('DATA', b'\1') + field('TNAM', WORK_PLANNED.replace('\n', '\r\n')))


def robot():
    """A Mister Handy of the game without its errands, its friends and its fuel. It stays where it is, and nothing can happen to it."""
    speaker = next(s for s in SPEAKERS if s.form == VALET)
    ours = {'EDID': KEY + 'Valet', 'FULL': 'Valet', 'VTCK': voice(speaker)}
    said = b''
    for tag, data in theirs.borrowed('CREA', MISTER_HANDY):
        if tag in ('PKID', 'SNAM', 'CNTO', 'INAM'): continue
        if tag == 'ACBS': data = bytes((data[0] | NEVER_DIES,)) + data[1:]
        if tag == 'AIDT': data = b'\0' + data[1:]                      # it attacks nobody
        said += field(tag, ours.get(tag, data))
    return record('CREA', VALET, said)


def lights():
    return (nights.lamp(WARM, KEY + 'GarageLight', garage.WARM, 900, strength=1.2) + nights.lamp(TIRED, KEY + 'GarageLightTired', garage.TIRED, 800, flickers=True, strength=1.1)
            + nights.lamp(SHOWN, KEY + 'GarageLightCar', garage.WHITE, garage.SHOWN_REACH, strength=1.3))


def whine(): return nights.sound(WHINE, KEY + 'Blower', 'fx\\qst\\helios_one\\helios_turbineloop.wav', 420, 3400, loops=True, quiet=7.)


def worn(): return b''.join(theirs.worn(KEY, name, WORN + n) for n, name in enumerate(garage.WORN))


def cell(water, idle):
    """The CELL of the garage with everything in it. ``idle``: the sound of an engine that runs and waits."""
    dim = bytes((42, 43, 46, 0)) + bytes((24, 24, 26, 0)) + bytes((10, 13, 15, 0)) + P('<2f2i3f', 900., 7000., 40, 60, 1., 7000., 1.)
    head = field('EDID', 'KTGarage') + field('FULL', 'The Hotel Garage') + field('DATA', b'\3') + field('XCLL', dim) + field('XCLW', P('<f', garage.WATER)) + field('XCWT', water)
    x, y, z = garage.CAR
    stays = doors.teleport(doors.LIFT_DOWN, doors.LIFT, garage.LIFT, 180, doors.LIFT_UP, doors.units(doors.nightdesk.FROM_LIFT), 180)
    stays += placed(CAR_PLACE, MARKER, garage.CAR, garage.NOSE_EAST, name='KTCarPlace', persistent=True) + placed(VALET_PLACE, VALET, garage.VALET, garage.VALET_LOOKS, kind='ACRE', name='KTValetPlace', persistent=True)
    stays += placed(WHINE_PLACE, WHINE, (x + 120, y, z + 110), name='KTWhinePlace', persistent=True, flags=AWAY) + placed(IDLE_PLACE, idle, (x + 120, y, z + 60), name='KTIdlePlace', persistent=True, flags=AWAY)
    lies = placed(PLAN_PLACE, PLAN, garage.PLAN, garage.PLAN_TURN, size=garage.PLAN_SIZE, flags=doors.STAYS_PUT)
    shining = [(TIRED if flickers else WARM, at) for at, flickers in garage.cage_lights()] + [(SHOWN, at) for at in garage.SHOWN]
    lies += b''.join(placed(LIT + n, base, at) for n, (base, at) in enumerate(shining))
    forms = {name: WORN + n for n, name in enumerate(garage.WORN)}
    lies += b''.join(theirs.laid(garage.rows(), STANDING, 1, 1, forms).values())
    paths, listed = ways()
    return doors.inside(GARAGE, head, stays, paths + lies), listed


def ways():
    """Where people can walk down here. A room has one mesh, however long it is."""
    whole = sum(slopes(garage.floors(), garage.holes()).values(), [])
    made, listed = meshes({(0, 0): whole}, GARAGE, lambda _: GARAGE, lambda _: MESH)
    return made[0, 0], listed
