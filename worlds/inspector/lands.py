"""The lands and rooms we have made: where each lies, how one gets in, and who built it."""
from dataclasses import dataclass
from pathlib import Path

WORK = Path('D:/code/OpenNV/local')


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
KING_TIDE, THE_SQUAD = WORK / 'king-tide/mod/KingTide.esp', 'King Tide: the squad story'
FLOOD = (WORK.parent / 'mods/king-tide/data',)
LANDS = {
    'stop': Land('The stop on The Long Haul', STOP, 'FCStop', ((1500, -300, 20), (-90 + 130, 210, 24)), 2400, CHIEF),
    'vault': Land('The vault under the stop', STOP, 'FCVault', ((0, -1752, 2), (390, -1760, 4)), 512, CHIEF, day=False),
    'own-room': Land("The player's own room", STOP, 'FCOwnRoom', ((170, 0, 2),), 336, CHIEF, day=False),
    'road': Land('The road out of the stop', STOP, 'FCRoad', ((0, 0, 20),), 2400, CHIEF),
    'miami': Land('Miami', KING_TIDE, 'KTMiami', ((0, -6000, 0), (210, -7000, 0)), 3500, THE_SQUAD, also=FLOOD, within=(-10500, -10500, 10500, 10500), room=False),
    'everglades': Land('The Everglades', KING_TIDE, 'KTGlades', ((0, 0, 0),), 2730, THE_SQUAD, also=FLOOD, within=(-8190, -8190, 8190, 8190), room=False),
    'ring': Land('Conflict Resolution, the fighting ring', WORK / 'ring/mod/FCRing.esp', 'FCRing', ((0, -300, 4),), 370, 'the fighting ring', day=False),
}
