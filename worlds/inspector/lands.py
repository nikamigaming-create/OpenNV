"""The lands and rooms we have made: where each lies, how one gets in, and who built it."""
from contextlib import contextmanager
from dataclasses import dataclass, replace
import os
from pathlib import Path
import subprocess
import sys
import tempfile

WORK = Path('D:/code/OpenNV/local')
FLOODED = Path('D:/code/OpenNV/.claude/worktrees/interesting-albattani-141faa')
ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Land:
    title: str
    plugin: Path
    place: str                                  # its name in the plugin
    start: tuple                                # places from which one walks: x, y, z
    side: int                                   # how wide a square is, in units: 70 are a metre
    builder: str                                # the session that made it
    day: bool = True                            # it has a day and a night
    also: tuple = ()                            # folders of other mods it needs
    plugins: tuple = ()                         # and their plugins
    within: tuple = ()                          # look only at this part: west, south, east, north
    room: bool = True                           # the game keeps it as one room, whatever is over it


STOP = WORK / 'map-world/hall/OpenNV.esp'
CHIEF = 'Resume previous work'
HIGH_WATER, THE_SQUAD = FLOODED / 'local/high-water/mod/HighWater.esp', 'High Water: the squad story'
FLOOD = ROOT / 'mods/high-water/data', ROOT / 'mods/squad/data'
LANDS = {
    'stop': Land('The stop on The Long Haul', STOP, 'FCStop', ((1500, -300, 20), (-90 + 130, 210, 24)), 2400, CHIEF),
    'vault': Land('The vault under the stop', STOP, 'FCVault', ((0, -1752, 2), (390, -1760, 4)), 512, CHIEF, day=False),
    'own-room': Land("The player's own room", STOP, 'FCOwnRoom', ((170, 0, 2),), 336, CHIEF, day=False),
    'road': Land('The road out of the stop', STOP, 'FCRoad', ((0, 0, 20),), 2400, CHIEF),
    'miami': Land('Miami', HIGH_WATER, 'HWMiami', ((0, -6000, 0), (210, -7000, 0)), 3500, THE_SQUAD, also=FLOOD, plugins=('Squad.esp',), within=(-10500, -10500, 10500, 10500), room=False),
    'everglades': Land('The Everglades', HIGH_WATER, 'HWGlades', ((0, 0, 0),), 2730, THE_SQUAD, also=FLOOD, plugins=('Squad.esp',), within=(-8190, -8190, 8190, 8190), room=False),
    'ring': Land('Conflict Resolution, the fighting ring', WORK / 'ring/mod/FCRing.esp', 'FCRing', ((0, -300, 4),), 370, 'the fighting ring', day=False),
}


def _overlay(out):
    """Build against the staged test master, using the original art read-only."""
    shell = Path(os.environ.get('GIT_BASH', Path(os.environ['ProgramFiles']) / 'Git/bin/bash.exe'))
    source = WORK / 'cast-runtime/local/flat-capture/game/Data/FalloutNV.esm'
    builder = ROOT / 'mods/high-water/trials/miami_wire.py'
    subprocess.run([shell, (WORK / 'bench/alone.sh').as_posix(), sys.executable, '-B', '-u',
                    builder.as_posix(), '--inspect', out.as_posix(), source.as_posix(),
                    HIGH_WATER.parent.as_posix()], check=True)


@contextmanager
def game_inputs(wanted):
    """Survey the old geometry in place, but never launch the legacy plugin."""
    if not any(land.plugin == HIGH_WATER for land, *_ in wanted):
        yield wanted
        return
    if any(land.plugin != HIGH_WATER for land, *_ in wanted):
        raise ValueError('Inspect only lands from one plugin in a single run')
    with tempfile.TemporaryDirectory(dir=HIGH_WATER.parent.parent, prefix='inspect-') as scratch:
        mod = Path(scratch) / 'mod'
        _overlay(mod)
        for name in ('HighWater.esp', 'Squad.esp'):
            if not (mod / name).is_file():
                raise FileNotFoundError(name)
        yield [(replace(land, plugin=mod / 'HighWater.esp', also=()), folder, names)
               for land, folder, names in wanted]
