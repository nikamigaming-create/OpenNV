"""Raiders on wheels: builds nobody else drives, and the gangs that ride them.

A gang is an encounter of New Vegas Drivables like its own: a quest whose script holds a pool of riders, a pool of
vehicles, a head count and a leash. Drivables spawns, drives and fights them, lets the player take what they rode,
and calls the hunt off. The riders are the Mojave's own gangs. The numbers are set by ln_FCWarband whenever a game starts or is loaded.
"""
from pathlib import Path

from .records import P, rec, sub
from .salvage_frames import Cut
from .vehicle_kits import Loadout

FIRST_RIDE = 0x850
FIRST_GANG = 0x880                     # five numbers each: script, quest, rides, riders, and one to spare

WEIGHT = dict(open=1320, loader=2850, armour=2230, cut=1780)

# Sixteen builds that together show the widest mix of parts. Saved games know them by their place: append, never move.
RIDES = {f'raider{i}': (name, kind.parse(build)) for i, (name, kind, build) in enumerate((
    ('Thirsty Shovel', Cut, 'open.block.tank.blade.trail'),
    ('Boiling Grin', Cut, 'loader.plant.boiler.teeth.trail'),
    ('Preaching Choir', Cut, 'armour.twin.aerial.grille.trail'),
    ('Clinging Door', Cut, 'cut.block.winch.shield.trail'),
    ('Preaching Door', Cut, 'open.plant.aerial.shield.trail'),
    ('Clinging Grin', Cut, 'open.twin.winch.teeth.trail'),
    ('Thirsty Door', Cut, 'loader.twin.tank.shield.trail'),
    ('Clinging Shovel', Cut, 'armour.plant.winch.blade.trail'),
    ('Bald Handshake', Loadout, 'crossbar.spare.plates.service.stock.road'),
    ('Sleepy Handshake', Loadout, 'crossbar.bedroll.boards.recovery.bones.trail'),
    ('Bald Detour', Loadout, 'roadblock.spare.stakes.petrol.khans.trail'),
    ('Heavy Detour', Loadout, 'roadblock.sandbags.bags.bike.bones.road'),
    ('Buzzing Boar', Loadout, 'tusks.power.boards.ammunition.khans.road'),
    ('Sleepy Uncle', Loadout, 'cattle.bedroll.bags.ammunition.stock.trail'),
    ('Sleepy Boar', Loadout, 'tusks.bedroll.plates.bike.khans.trail'),
    ('Heavy Boar', Loadout, 'tusks.sandbags.stakes.recovery.stock.road'),
))}
IDS = {name: FIRST_RIDE + i for i, name in enumerate(RIDES)}


# Gang: its name on screen, and its riders as leveled lists of FalloutNV.esm.
GANGS = {
    'Vipers': ('Vipers on wheels', (0x15F93C, 0x15F93D, 0x15F93E, 0x15F93F)),
    'Jackals': ('Jackals on wheels', (0x1689E7, 0x1689E3)),
    'Fiends': ('Fiends on wheels', (0x0F1C83, 0x0F1C89, 0x0F1C85)),
    'Powder': ('Powder Gangers on wheels', (0x154419,)),
}
# What Drivables reads and writes, by name. Kinds: r a form, i a whole number, f a number.
VARIABLES = ('rDrivers:r rVehicles:r rMarkers:r iCount:i iMaxAlive:i fCooldown:f fWeight:f iPlacement:i iPersistent:i fLastSpawn:f iAlive:i '
             'rLastLeader:r rRiders:r rEscorts:r rEscortDrivers:r rBorrow:r iHostile:i fLeash:f iDefeated:i fMountedChance:f iSpan:i iRolledSpan:i '
             'iMounted:i iAdopted:i fBailHull:f rMessage:r iGate:i').split()
# How a gang hunts: five at a time, ahead and behind, until its leader is hurt to a quarter or four roads away.
HUNT = dict(iCount=4, iMaxAlive=4, iPlacement=2, iPersistent=1, iHostile=1, fLeash=10000, fBailHull=.25, fCooldown=2880, fWeight=.5)
STARTS_WITH_THE_GAME = 1
NOTHING = b'\x1d\0\0\0'                # a script of variables alone


def ids(gang):
    return range(FIRST_GANG + 5 * list(GANGS).index(gang), FIRST_GANG + 5 * list(GANGS).index(gang) + 4)


def records(own, rides):
    """FLST, SCPT and QUST for every gang. ``rides``: the form numbers of all they may drive."""
    lists, scripts, quests = bytearray(), bytearray(), bytearray()
    for gang, (title, riders) in GANGS.items():
        script, quest, pool, crew = (own | n for n in ids(gang))
        lists += rec('FLST', pool, sub('EDID', f'FCWarband{gang}Rides') + b''.join(sub('LNAM', own | n) for n in rides))
        lists += rec('FLST', crew, sub('EDID', f'FCWarband{gang}Riders') + b''.join(sub('LNAM', n) for n in riders))
        forms = [n for n, variable in enumerate(VARIABLES, 1) if variable.endswith(':r')]
        body = sub('EDID', f'FCWarband{gang}Script') + sub('SCHR', P('<4IHH', 0, len(forms), len(NOTHING), len(VARIABLES), 1, 1)) + sub('SCDA', NOTHING)
        for n, variable in enumerate(VARIABLES, 1):
            name, kind = variable.split(':')
            body += sub('SLSD', P('<I12xB7x', n, kind == 'i')) + sub('SCVR', name)
        body += b''.join(sub('SCRV', P('<I', n)) for n in forms)
        scripts += rec('SCPT', script, body)
        quests += rec('QUST', quest, sub('EDID', f'FCWarband{gang}') + sub('SCRI', script) + sub('FULL', title) + sub('DATA', P('<BB2xf', STARTS_WITH_THE_GAME, 50, 1)))
    return dict(FLST=bytes(lists), SCPT=bytes(scripts), QUST=bytes(quests))


def scripts(folder):
    """The start-up script that gives every gang its numbers and Drivables its gangs."""
    rows = []
    for gang in GANGS:
        _, quest, rides, riders = ids(gang)
        name = f'FCWarband{gang}'
        rows += [f'let rGang := BuildRef iPkg {quest}', f'let {name}.rVehicles := BuildRef iPkg {rides}', f'let {name}.rDrivers := BuildRef iPkg {riders}']
        rows += [f'let {name}.{key} := {value}' for key, value in HUNT.items()]
        rows += ['if (ListGetFormIndex rAll rGang) < 0', '    ListAddForm rAll rGang', 'endif']
    source = Path(__file__).with_name('gangs') / 'ln_FCWarband.txt'
    target = folder / 'NVSE/plugins/scripts'
    target.mkdir(parents=True, exist_ok=True)
    (target / source.name).write_text(source.read_text(encoding='ascii').replace('@GANGS@', '\n'.join(rows)), encoding='ascii')
