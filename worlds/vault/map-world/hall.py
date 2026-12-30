"""The vault under the stop, put together from New Vegas's own pieces, which the plugin only names.

python hall.py <mod folder>   (our own models come from ``local/vault-model/mod``)
Everything stands on the game's own grid of 256. North is the great door, the hall with the map lies to the south.
"""
import shutil, struct, sys
from math import radians
from pathlib import Path
import numpy as np
import begins
import build as b
sys.path.append(str(Path(__file__).with_name('stage')))
import folk, gear, own as room_of_ones_own, places, road, stand, stop, supplies, twice
import quarters
import funhouse
import license_card
import waybill
import key_envelope
import clinic_chart
import birth_record
import license_machine
import first_light
import hazards, crossing, road_cast, license_dials, dispatch_hood, driver_quests, fleet_truck, ambush, last_hill, live_road, other_lands, birth_road, captions
import walk
from wastes.crosscountry.records import group, rec, sub

P, OWN, TILE = struct.pack, 1 << 24, 256
TABLE = (0, -1408)                                  # the middle of the map
STAND = (0, -1752, 2)                               # where one comes in, looking north

# piece: its number in FalloutNV.esm
WALL, WALL2, WALL3, SIDE, CORNER, MID, OUT, COLUMN = 0x04063E, 0x04063D, 0x057F47, 0x040643, 0x040638, 0x040639, 0x04063B, 0x040641
GEAR, STAIRS, WALK = 0x04064B, 0x040645, 0x040640
END_LEFT, END_LEFT2, END_RIGHT, END_RIGHT2, BOOTH_EXIT, BOOTH_WALL, BOOTH_WINDOW = 0x040649, 0x04064D, 0x040648, 0x04064E, 0x04063C, 0x04064C, 0x040642
SLIDING, CEILING, STRIP, VENT, CONDUIT, SPEAKER, COOLER, KLAXON = 0x0300E2, 0x09AF5F, 0x040636, 0x04062A, 0x040627, 0x0A7B03, 0x040629, 0x0660C8

# The way in, as the game joins it: great door, sunken walk, stairs, the guard's booth on the west.
ENTRANCE = [(GEAR, 0, 0, 0), (WALK, 0, -1, 0), (STAIRS, 0, -2, 0), (COLUMN, 1, -1, 90), (MID, 1, -2, 270), (WALL3, 2, -1, 270), (WALL3, 2, -2, 270),
            (END_RIGHT, -1, 0, 180), (BOOTH_WINDOW, -1, -1, 180), (BOOTH_EXIT, -1, -2, 180), (END_LEFT, -1, -3, 0),
            (END_LEFT2, -2, 0, 180), (BOOTH_WALL, -2, -1, 180), (BOOTH_WALL, -2, -2, 180), (END_RIGHT2, -2, -3, 180)]
# The hall of the map: five by four, open to the way in.
HALL = [(OUT, 0, -3, 90), (MID, 1, -3, 0), (WALL2, 2, -3, 270),
        (CORNER, -2, -4, 90), (WALL2, -1, -4, 180), (OUT, 0, -4, 180), (MID, 1, -4, 90), (WALL3, 2, -4, 270),
        (SIDE, -2, -5, 90), (MID, -1, -5, 0), (MID, 0, -5, 180), (MID, 1, -5, 0), (SIDE, 2, -5, 270),
        (SIDE, -2, -6, 90), (MID, -1, -6, 90), (MID, 0, -6, 0), (MID, 1, -6, 270), (SIDE, 2, -6, 270),
        (CORNER, -2, -7, 0), (WALL, -1, -7, 0), (WALL3, 0, -7, 0), (SIDE, 1, -7, 0), (CORNER, 2, -7, 270)]

def side_doors():
    """The three rooms still to come: the kennel in the west, garage and workshop in the east. Behind the crew's door is the player's own room."""
    return [(SLIDING, x * 640, y * TILE, 0, 90 if x < 0 else 270) for x, y in ((-1, -6), (1, -5), (1, -6))]

def dressing():
    here = [(CEILING, x, y, 279, 0) for x in (-420, 420) for y in (-1100, -1720)] + [(CEILING, x, -1408, 279, 90) for x in (-150, 150)] + [(CEILING, 330, -620, 279, 90), (0x09AF5F, -384, -451, 288, 270)]
    here += [(STRIP, 112, -257, -25, 0), (STRIP, -110, -257, -25, 180)]
    here += [(VENT, -389, -16, 224, 90)]
    # What the guard's booth holds, and the desks by the wall.
    here += [(0x0A6A60, -438, -385, 48, 180), (0x0A6A5C, -288, -80, 60, 0), (0x0A6A5C, -480, -680, 52, 180), (0x0A6A5B, -480, -77, 34, 180), (0x0A6A5A, 253, -330, 0, 274)]
    here += [(0x042653, 458, -381, 0, 74), (0x042651, 499, -683, 0, 314)]
    return here

# Our own lamps: colour, reach, strength, places. They hang clear below the beams, because traced light does not pass through metal.
LAMPS = [('Table', (255, 214, 160), 760, 1.1, [(-150, -1408, 134), (150, -1408, 134)]),                       # the pool of light over the map
         ('Hall', (196, 206, 190), 700, 1.3, [(-420, -1100, 170), (420, -1100, 170), (-470, -1690, 190), (470, -1690, 190), (330, -620, 170)]),
         ('Side', (255, 150, 74), 330, .7, [(x * 560, y * TILE, 150) for x in (-1, 1) for y in (-5, -6)]),      # by the four side doors
         ('Gate', (208, 226, 235), 760, 3.4, [(-110, -150, 215), (110, -150, 215)]), ('Walk', (255, 146, 70), 330, 1.6, [(0, -330, 10)]),
         ('Booth', (255, 200, 130), 340, 1.4, [(-381, -400, 230)]),
         ('Neon', (255, 52, 36), 300, 1.6, [(-290, -1000, 74)]), ('Bulbs', (255, 205, 140), 300, .9, [(-290, -1010, 150)])]                     # the big sign on the wall

class Form:
    """Hands out our own numbers."""
    def __init__(self, first): self.next = first
    def __call__(self): self.next += 1; return OWN | self.next - 1

def put(form, base, x, y, z, turn, more=b'', size=1.):
    scale = sub('XSCL', P('<f', size)) if size != 1 else b''
    return rec('REFR', form(), sub('NAME', P('<I', base)) + more + scale + sub('DATA', P('<6f', x, y, z, 0, 0, radians(turn))))

def foothold(folder, land, step=6.):
    """Unseen ground in the shape of the map's land, for the small people of the opening. Off until somebody needs it."""
    low, high = land[:, :2].min(0), land[:, :2].max(0); across, along = (np.arange(a, z, step) for a, z in zip(low, high)); x, y = (k.ravel() for k in np.meshgrid(across, along))
    near = [((land[:, 0] - a) ** 2 + (land[:, 1] - c) ** 2).argmin() for a, c in zip(x, y)]; n = len(across); i = (np.arange(n - 1) + np.arange(len(along) - 1)[:, None] * n).ravel()
    speck = b.box((0, 0, 0), (.02, .02, .02), (0, 0, 0)); (folder / 'Foothold.nif').write_bytes(b.model('FCFoothold', [b.Piece([speck])], (np.c_[x, y, land[near, 2]], np.r_[np.c_[i, i + 1, i + n + 1], np.c_[i, i + n + 1, i + n]])))

LOCKED = sub('XLOC', P('<B19x', 255))

# What the small people are heard with, in the order of War::Sound: the game's own sounds, quieter, since it is a toy war. File and decibels.
SOUNDS = (('wpn\\riflemarksmancarbine\\fire_3d_dist\\', 5), ('wpn\\rifleantimaterial\\fire_3d\\', 4), ('wpn\\riflelaser\\fire_3d_dist\\', 3), ('wpn\\pistol_9mm\\fire_3d_dist\\', 5),
          ('fx\\explosion\\artillery\\near\\', 3), ('fx\\explosion\\fx_explosion_nukebig_demo.wav', 15), ('qst\\kimble\\sfx_kimblecrowd_crowdaward.wav', 0),
          ('drs\\drs_mechanist_gears_lpm.wav', 6), ('obj\\obj_vaultgearconsole_unlock.wav', 4))      # these two: a place is wound up out of the table, and clicks into its place
# What plays under the opening, in the order of Scenery::Music: the game's own pieces by their names, and decibels. Without a name: silence.
MUSIC = ((r'LOC\Mountain\mus_LOC_Mountain_Night_1Low.mp3', -8), (r'SCR\mus_SCR_Muzak.mp3', -7), (r'BTTL\Evil1\mus_BTTL_Lp_Evil1_City_Perc.mp3', -8), None, (r'OLD\FO1\mus_FO1_MetallicMonks.mp3', -7), (r'OLD\FO1\mus_FO1_DesertWind.mp3', -5))

def sounds():
    """Heard from 6 metres as loud as from near, and nowhere beyond 40."""
    shape = lambda quieter: P('<BBbBIhBB5hhiii', 84, 28, 0, 0, 0, quieter * 100, 0, 0, 100, 50, 20, 5, 0, 60, 128, 0, 0)
    return b''.join(rec('SOUN', OWN | 0x940 + k, sub('EDID', f'FCStageSound{k}') + sub('OBND', bytes(12)) + sub('FNAM', 'fx\\' + file) + sub('RNAM', b'\0') + sub('SNDD', shape(quieter))) for k, (file, quieter) in enumerate(SOUNDS))

def music(): return b''.join(rec('MUSC', OWN | 0x950 + k, sub('EDID', f'FCStageMusic{k}') + (sub('FNAM', piece[0]) + sub('ANAM', P('<f', piece[1])) if piece else b'')) for k, piece in enumerate(MUSIC))

ORDER = 'TXST SOUN SCPT ACTI ARMO CONT DOOR LIGH STAT NPC_ CREA KEYM ALCH NOTE NAVI CELL IDLE DIAL QUST PACK VTYP ECZN MUSC'.split()

def ordered(data):
    """One list of each kind, in the order New Vegas's own editor writes them."""
    lists, at = {}, 0
    while at < len(data): size = struct.unpack_from('<I', data, at + 4)[0]; kind = data[at + 8:at + 12].decode(); lists[kind] = lists.get(kind, b'') + data[at + 24:at + size]; at += size
    return b''.join(group(kind, 0, lists[kind]) for kind in sorted(lists, key=ORDER.index))

def plugin(out, table, letters, land):
    """``table``: our own models, (name, x, y, z, turn, size)."""
    form = Form(0xc00); refs = b''; room = [('name', 0x937)]           # what the stage has to find in the room
    for base, x, y, turn in ENTRANCE + HALL: refs += put(form, base, x * TILE, y * TILE, 0, turn)
    for row in dressing(): refs += put(form, *row)
    for row in side_doors(): refs += put(form, *row, more=LOCKED)
    lights = b''
    for k, (name, colour, reach, strength, places) in enumerate(LAMPS):
        own = OWN | 0xa80 + k
        lights += rec('LIGH', own, sub('EDID', f'{b.KEY}{name}Light') + sub('OBND', bytes(12)) + sub('DATA', P('<iI4BIffIf', -1, reach, *colour, 0, 0, 1., 90., 0, 0.)) + sub('FNAM', P('<f', strength)))
        for at in places: room.append(('lamp', form.next)); refs += put(form, own, *at, 0)
    # The great door and its desk with the game's shapes, but none of the scripts of the vaults they come from.
    great, desk, named = OWN | 0x910, OWN | 0x911, form
    stats = rec('STAT', great, sub('EDID', 'FCVaultGearDoor') + sub('OBND', P('<6h', -177, -729, -121, 156, 167, 330)) + sub('MODL', 'Dungeons\\VaultRuined\\Doors\\VGearDoorR106.NIF'))
    stats += rec('STAT', desk, sub('EDID', 'FCVaultDoorDesk') + sub('OBND', P('<6h', -35, -12, 0, 35, 17, 112)) + sub('MODL', 'Dungeons\\Vault\\Accessories\\ControlPanelVault01.NIF'))
    refs += put(form, great, 63, 207, 1, 0) + put(form, desk, -139, -208, 0, 90)
    for k, (name, x, y, z, turn, size) in enumerate(table):
        own = OWN | 0x900 + k
        stats += rec('STAT', own, sub('EDID', b.KEY + name) + sub('OBND', P('<6h', -520, -520, -90, 520, 520, 410)) + sub('MODL', f'{b.FOLDER}\\{name}.nif')); room += [('map', form.next)] if name == 'Map' else [('traffic', form.next)] if name == 'Trucks' else []; refs += put((lambda: OWN | 0x937) if name == 'Names' else form, own, x, y, z, turn, size=size)
    foothold(out / 'meshes' / b.FOLDER, land); stats += rec('STAT', OWN | 0x930, sub('EDID', 'FCFoothold') + sub('OBND', P('<6h', -240, -140, 20, 240, 140, 90)) + sub('MODL', f'{b.FOLDER}\\Foothold.nif'))
    refs += rec('REFR', OWN | 0x931, sub('NAME', P('<I', OWN | 0x930)) + sub('DATA', P('<6f', *TABLE, 0, 0, 0, 0)), 0x800)
    stats += rec('STAT', OWN | 0x933, sub('EDID', 'FCStage') + sub('OBND', P('<6h', -240, -140, 20, 240, 140, 130)) + sub('MODL', f'{b.FOLDER}\\Stage.nif'))      # where the small people live
    refs += rec('REFR', OWN | 0x932, sub('NAME', P('<I', OWN | 0x933)) + sub('DATA', P('<6f', *TABLE, 0, 0, 0, 0)))
    for lamp, here, name, colour, strength, side in ((0x934, 0x935, 'FCStageLight', (255, 242, 224), 2.0, -1), (0x936, 0x938, 'FCStageRuined', (255, 172, 112), 1.7, 1)):      # they shine while a story plays: the clean world's sun, and what is left of it
        lights += rec('LIGH', OWN | lamp, sub('EDID', name) + sub('OBND', bytes(12)) + sub('DATA', P('<iI4BIffIf', -1, 760, *colour, 0, 0, 1., 90., 0, 0.)) + sub('FNAM', P('<f', strength)))
        refs += rec('REFR', OWN | here, sub('NAME', P('<I', OWN | lamp)) + sub('DATA', P('<6f', TABLE[0] + 130 * side, TABLE[1] - 210, 290, 0, 0, 0)), 0x800)
    # Behind whoever stands at the map, so that the driver is not a black shape to a camera at their back.
    lights += rec('LIGH', OWN | 0x939, sub('EDID', 'FCVaultBackLight') + sub('OBND', bytes(12)) + sub('DATA', P('<iI4BIffIf', -1, 460, 255, 198, 146, 0, 0, 1., 90., 0, 0.)) + sub('FNAM', P('<f', 1.5)))
    refs += rec('REFR', OWN | 0x93A, sub('NAME', P('<I', OWN | 0x939)) + sub('DATA', P('<6f', STAND[0] + 130, STAND[1] - 190, 190, 0, 0, 0))); room.append(('lamp', 0x93A))
    script, acts, names = begins.made(out / 'meshes' / b.FOLDER, TABLE, Path(__file__).parents[1] / 'vault-model/words.py', letters)
    kiosk, fixtures = license_machine.made(out / 'meshes' / b.FOLDER, begins.SCRIPT)
    counter, windows = license_dials.made(out / 'meshes' / b.FOLDER)
    stats += counter
    with (out / 'meshes' / b.FOLDER / 'DispatchHood.nif').open('xb') as stream:
        stream.write(dispatch_hood.finder())
    with (out / 'meshes' / b.FOLDER / 'DispatchShade.nif').open('xb') as stream:
        stream.write(dispatch_hood.shade())
    printed, tray = license_card.physical(out, begins.SCRIPT)
    acts += kiosk + printed
    lights += license_machine.lights()
    for own, *at in names: room.append(('name', form.next)); refs += put(form, own, *at, 0)
    (out / 'nvse/plugins/OpenNVStage/room.txt').write_text(''.join(f'{what} {number:X}\n' for what, number in room))
    cell = OWN | 0x800; number = cell & 0xffffff
    light = bytes((58, 56, 54, 0)) + bytes((0, 0, 0, 0)) + bytes((38, 40, 42, 0)) + P('<2f2i3f', 200, 3600, 0, 0, 1., 3600, 1.)
    said = sub('EDID', b.KEY) + sub('FULL', 'OpenNV') + sub('DATA', b'\1') + sub('XCLL', light) + sub('XCIM', P('<I', 0x099DCF)) + sub('XCAS', P('<I', 0x1445CB)) + sub('XCMO', P('<I', 0x090907))
    doors, hatch, ladder = stop.way_down()
    crew_doors, mess, bunks, mess_index, bunk_index = quarters.made()
    entry = room_of_ones_own.leads(quarters.TO_MESS, quarters.MESS_DOOR, quarters.HALL,
                                   quarters.FROM_HALL, quarters.ENTRY)
    bedroom = room_of_ones_own
    bedroom_path, bedroom_index = quarters.floor(
        quarters.OWN_MESH, bedroom.CELL, [(-2, 0, 4, 2), (-1, 2, 2, 5), (2, -4, 4, 0)],
        [(bedroom.ROOM_DOOR, quarters.ENTRY)])
    own_things, own_door, own_room = bedroom.made(bedroom_path)
    # Around the table on three sides, clear of the desk and the stairwell.
    hall_path, hall_index = quarters.floor(
        quarters.HALL_MESH, cell, [(-11, -38, 10, -35), (-11, -35, -8, -24), (8, -35, 10, -24)],
        [(bedroom.HALL_DOOR, bedroom.HALL_STAND), (stop.LADDER_HERE, (390, -1760, 4)),
         (quarters.TO_MESS, quarters.LANDING)])
    more, bulbs, known, (people, talk, words, days), yard, bag = stop.made(out / 'meshes' / b.FOLDER, hatch); things, errand, waiting = gear.made(gear.LOOKS, bag)
    stand = b.ref(OWN | 0x801, 0x34, STAND, name=b.KEY + 'Stand', persist=True)
    truck, parts = fleet_truck.made(out, begins.SCRIPT)
    stand += fixtures + tray + windows + parts
    inside = rec('CELL', cell, said) + group(cell, 6, group(cell, 8, stand + waiting + ladder + own_door + entry) + group(cell, 9, hall_path + refs))
    cars, lamps, roadside = hazards.made(out)
    bridge, warning, freight = crossing.made(out)
    cast, witnesses = road_cast.made(out)
    traps, burst, cable = ambush.made(out)
    hill_folk, hill_things, hill_held, hill_still = last_hill.made(out, begins.SCRIPT)
    land_uses, land_things, land_lamps, land_held, land_still = other_lands.made(out, begins.SCRIPT)
    hill_folk += land_uses
    hill_things += land_things
    hill_held += land_held
    hill_still += land_still
    cloud, horizon = first_light.made(out, at=(0, 4450, 0))
    lamp_bases, lamp_refs = first_light.illumination()
    roadside += freight + witnesses + cable + horizon + lamp_refs + hill_held
    stats += traps + cloud + hill_things
    cast += hill_folk
    captions.made(out)
    birth_groups, birth_stats, birth_refs = birth_road.made(out, begins.SCRIPT)
    cast += birth_groups
    stats += birth_stats
    roadside += birth_refs
    lights += burst + lamp_bases + last_hill.lamps() + land_lamps
    live_stats, live_acts, live_lights, live_refs = live_road.made(out, begins.SCRIPT)
    roadside += live_refs
    stats += live_stats
    acts += live_acts
    lights += live_lights
    stats += bridge
    lights += warning
    ground, beam, outside = road.made(out / 'meshes' / b.FOLDER,
                                      out / 'nvse/user_defined_functions/FCVault', roadside, hill_still)
    stats += ground + cars
    lights += beam + lamps
    stats += more; lights += bulbs
    def cell_group(key, body):
        return group(key % 10, 2, group(key // 10 % 10, 3, body))

    interiors = cell_group(road.CELL & 0xffffff, outside)
    interiors += cell_group(stop.CELL & 0xffffff, yard)
    interiors += cell_group(number, inside)
    interiors += cell_group(bedroom.CELL & 0xffffff, own_room)
    interiors += cell_group(quarters.MESS & 0xffffff, mess)
    interiors += cell_group(quarters.BUNKS & 0xffffff, bunks)
    arcade, room, floor_index = funhouse.made()
    interiors += cell_group(funhouse.CELL & 0xffffff, room)
    navigation = walk.index([known, hall_index, bedroom_index, mess_index, bunk_index, floor_index])
    data = things + arcade + crew_doors + own_things + group('ALCH', 0, supplies.slip() + license_card.inventory()) + group('SOUN', 0, sounds()) + group('MUSC', 0, music()) + group('SCPT', 0, script) + group('ACTI', 0, acts) + group('DOOR', 0, doors) + group('STAT', 0, stats) + group('LIGH', 0, lights) + group('CELL', 0, interiors) + group('NAVI', 0, navigation) + people + talk + days + truck + cast + b.first_quest(errand + words) + driver_quests.made(out, include_script=False)
    data = ordered(data); count = sum(1 for _ in b.every(data))
    head = sub('HEDR', P('<fII', 1.34, count, 0x2000)) + sub('CNAM', 'Filthy Casuals') + sub('SNAM', 'OpenNV by Filthy Casuals: the vault') + sub('MAST', 'FalloutNV.esm') + sub('DATA', bytes(8))
    if doubled := twice.doubles(data): raise SystemExit(f'numbers used twice, of which the game keeps one: { {f"{n:08X}": r for n, r in doubled.items()} }')
    (out / b.PLUGIN).write_bytes(rec('TES4', 0, head, 1) + data); print('plugin', count, 'records')

PARTS = ('Table', 'Step', 'Map', 'Run1', 'Run2', 'Run3', 'Trucks')     # our own table, all of it made about one point on the floor
# Our own signs: name, x, y, z, turn, size. They face south unturned. The big one hangs on the bare wall beside the great door, the others on their doors.
SIGNS = [('Sign', -290, -950, 70, 0, 1.),
         ('PlateCrew', -594, -1280, 140, 270, 1.), ('PlateKennel', -594, -1536, 140, 270, 1.),
         ('PlateGarage', 594, -1280, 140, 90, 1.), ('PlateWorkshop', 594, -1536, 140, 90, 1.)]

if __name__ == '__main__':
    out, made = Path(sys.argv[1]), Path(__file__).parents[1] / 'vault-model/mod'
    for kind in ('meshes', 'textures'): shutil.rmtree(out / kind, ignore_errors=True); (out / kind / b.FOLDER).mkdir(parents=True)
    for name in (*PARTS, 'Names', *(sign[0] for sign in SIGNS), 'Cab', 'CabWheel', 'RoadSign', 'StageTruck', 'StageRig', 'StageCanyon', 'StageVault'): shutil.copy2(made / 'meshes' / b.FOLDER / f'{name}.nif', out / 'meshes' / b.FOLDER)
    shutil.copytree(made / 'textures' / b.FOLDER, out / 'textures' / b.FOLDER, dirs_exist_ok=True)
    for name in ('gr_FCVault', 'Enter', 'CrewRest', 'MainPower', 'Hold', 'Gifts', 'Choose', 'ChooseBoth', 'Kit', 'Quest', 'Road', 'Driver', 'RideOut', 'RideBack', 'Travel',
                 'License', 'LicenseShow', 'LicensePick', 'LicenseSign', 'LicenseStats', 'LicenseName',
                 'LicenseGate', 'LicenseHold', 'LicenseUsed', 'LicensePaint', 'LicenseMachine',
                 'LicenseDesk', 'LicenseNative', 'LicenseFeed', 'LicenseScreen', 'Family', 'Hazard', 'Crossing', 'Cast', 'DialPaint', 'DialStep', 'TripPages', 'TripPick', 'TripMap', 'TruckBody',
                 'Dispatch', 'DeskVoice', 'TripTick', 'TripRescue', 'Fresh', 'ln_FCVault', 'TripSound', 'TripDrive', 'TripScene',
                 'LastHill', 'HillCross', 'HillStand', 'HillSay', 'HillPin', 'HillUsed', 'HillLamp', 'HillCab', 'HillTruck', 'HillClear',
                 *sorted(p.stem for p in Path(__file__).with_name('begin').glob('Land*.txt')),
                 'BirthRoad', 'BirthClear', 'BirthUsed',
                 'LiveStart', 'LiveRoad', 'LiveEnd', 'LivePut', 'LiveHide', 'LiveWho', 'LiveGone', 'LivePin', 'LiveClear', 'LiveStrike', 'LiveUsed',
                 'LiveHijack', 'LiveBlock', 'LiveSchool',
                 'Recover', 'TruckInspect', 'TruckPick', 'ArrivalWest', 'ArrivalEast', 'Ambush', 'TruckReturn', 'DriverQuests',
                 'Clinic', 'ClinicStage', 'Opening', 'FirstLight', 'Revise', 'RevisePick', 'ClinicPick', 'ClinicPaper', 'ClinicEnvelope', 'ClinicChart', 'CapitalChart', 'CourierCopy'):
        place = 'nvse/plugins/scripts' if name[:3] in ('gr_', 'ln_') else 'nvse/user_defined_functions/FCVault'
        (out / place).mkdir(parents=True, exist_ok=True); shutil.copy2(Path(__file__).with_name('begin') / f'{name}.txt', out / place)
    shutil.rmtree(out / 'sound', ignore_errors=True); shutil.copytree(Path(__file__).with_name('voices'), out / 'sound/voice' / b.PLUGIN, ignore=shutil.ignore_patterns('*.json'))
    (out / 'nvse/plugins/scripts/gr_FCVaultRides.txt').write_text(folk.rides()); (out / 'nvse/user_defined_functions/FCVault/ShopOpen.txt').write_text(folk.shops()); (out / 'nvse/user_defined_functions/FCVault/Places.txt').write_text(places.script()); (out / 'nvse/user_defined_functions/FCVault/OwnRoom.txt').write_text(room_of_ones_own.script())
    supplies.written(out / 'nvse/user_defined_functions/FCVault', out / 'nvse/plugins/scripts/gr_FCVaultRides.txt')
    license_card.make_art(out)
    for key, root in [('waybill', 'Waybill'), ('key_envelope', 'Envelope'),
                      ('clinic_chart', 'Chart'), ('birth_record', 'Record'), ('rewarming', 'Record')]:
        paper = out / f'menus/prefabs/FCVault/{key}.xml'
        if paper.exists():
            marker = f'<rect name="FCVault{root}">'.encode('ascii')
            if paper.resolve() != paper.absolute() or not paper.read_bytes().startswith(marker):
                raise FileExistsError('Unexpected file at the generated paper path')
            paper.unlink()
    waybill.made(out)
    key_envelope.made(out)
    clinic_chart.made(out)
    birth_record.made(out)
    stand.made(out); own, plugins = Path(__file__).with_name('stage'), out / 'nvse/plugins'; shutil.rmtree(plugins / 'OpenNVStage', ignore_errors=True); (plugins / 'OpenNVStage').mkdir(parents=True)
    shutil.copy2(own / 'obj/OpenNVStage.dll', plugins); shutil.copy2(own / 'Ground.bin', plugins / 'OpenNVStage'); shutil.copytree(own / 'plays', plugins / 'OpenNVStage/plays'); shutil.copytree(own / 'tales', plugins / 'OpenNVStage/tales')
    plugin(out, [(name, *TABLE, 0, 0, 1.) for name in PARTS] + SIGNS + [('Names', *TABLE, 0, 0, 1.)], np.load(made.parent / 'out/map.npz')['label plate|v'][:, :3] / begins.M, np.load(made.parent / 'out/map.npz')['land|v'][:, :3].astype(float))
