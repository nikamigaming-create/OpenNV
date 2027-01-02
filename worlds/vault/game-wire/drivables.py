"""New Vegas Drivables in the private game. It is the one vehicle system: it drives truck 77 and every other car."""
import os
from pathlib import Path

PLUGIN = 'New Vegas Drivables.esm'
FOLDER = Path(__file__).resolve().parents[1] / 'asterisk-build/Drivables'
# Our salvage garage: pickups, stripped frames and gyros, built from the player's own files by worlds/crosscountry/drivable_pickup.py.
GARAGE = FOLDER.with_name('road-stage') / 'road-cars'
CARS = 'FCRoadCars.esp'
# What it puts into the world by itself is off, so that a trial meets the same road every time. The controller, damage and upgrades are as it ships.
QUIET = {'NewVegasDrivables.ini': ('bWorldVehicleSpawning', 'bWorldPlacements', 'bWorldSites', 'bVendorJerryCans', 'bVendorCoolant', 'bCoolantLoot',
                                   'bJerrycanLoot', 'bWildHorses', 'bHorseFeedDrops', 'bRidePopups', 'bStingers'),
         'DrivablesTraffic.ini': ('bTraffic',)}


def provide(root, target='ttw'):
    """The mods to load, and its master among the masters of ``target``. Gives the mods by name."""
    import flat_game as flat
    if PLUGIN not in flat.MASTERS[target]:
        flat.MASTERS[target] = (*flat.MASTERS[target], PLUGIN)       # only in this worker
    settings = root / 'settings'
    (settings / 'config').mkdir(parents=True)
    quiet = {**QUIET, 'DrivablesTraffic.ini': ()} if os.environ.get('FC_ROADS') == '1' else QUIET      # gangs only come in numbers on open roads
    for name, switches in quiet.items():
        raw = (FOLDER / 'config' / name).read_bytes()
        for flag in switches:
            on = f'{flag}=1'.encode('ascii')
            if raw.count(on) != 1:
                raise ValueError(f'Unexpected setting {flag}')
            raw = raw.replace(on, f'{flag}=0'.encode('ascii'))
        if name == 'NewVegasDrivables.ini':
            raw += (GARAGE / 'config/aircraft.ini').read_bytes()         # its add-on packs take no aircraft
        (settings / 'config' / name).write_bytes(raw)
    parts = (FOLDER / 'config/NewVegasDrivablesKits.ini').read_bytes()
    if (GARAGE / 'config/kits.ini').is_file():
        parts += (GARAGE / 'config/kits.ini').read_bytes()           # nor do they take parts to fit
    if os.environ.get('FC_FREE_PARTS') == '1':                   # a show of every part, not a trial of earning them
        show = settings / 'NVSE/user_defined_functions/FCShow'
        show.mkdir(parents=True)
        for eye in ('Orbit.txt', 'Beside.txt', 'Glide.txt', 'Drive.txt'):
            (show / eye).write_bytes(Path(__file__).with_name(eye).read_bytes())
        parts = parts.replace(b'bFreeCustomisation=0', b'bFreeCustomisation=1')
    (settings / 'config/NewVegasDrivablesKits.ini').write_bytes(parts)
    return {'Quiet roads': settings, 'Salvage garage': GARAGE, 'New Vegas Drivables': FOLDER}      # the earlier one wins
