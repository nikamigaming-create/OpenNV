"""All our lands in one private game, as a player has them who owns every game. FC_LANDS=1 asks for it.

The lands are read where they were built. They are linked into the disposable profile and never copied.
"""
import os
from pathlib import Path

LOCAL = next(up / 'local' for up in Path(__file__).resolve().parents if (up / 'worlds/vault').is_dir())
BUILT = LOCAL / 'worlds/built'
# A build in the making is tried in the game before it takes the place of the finished one.
NEW_CALIFORNIA = Path(os.environ.get('FC_TRY_FALLOUT_2') or BUILT / 'OpenNV by Filthy Casuals - New California')
# Folder and plugin, in the order in which they are loaded. A plugin comes after the ones that it is made for.
LANDS = ((BUILT / 'OpenNV by Filthy Casuals - Southern California', 'FCFallout1.esp'),
         (NEW_CALIFORNIA, 'FCFallout2.esp'),
         (LOCAL / 'worlds/built-tactics/Data', 'FCTactics.esp'),
         (LOCAL / 'king-tide/mod', 'KingTide.esp'),
         (BUILT / 'the-long-haul/Data', 'FCTheLongHaul.esp'),
         (BUILT / 'OpenNV by Filthy Casuals - Southern California to The Long Haul', 'FCFallout1LongHaul.esp'),
         (BUILT / 'OpenNV by Filthy Casuals - New California to The Long Haul', 'FCFallout2LongHaul.esp'))
WANTED = os.environ.get('FC_LANDS') == '1'
PLUGINS = tuple(plugin for _, plugin in LANDS) if WANTED else ()


def provide():
    """The folders by name. All of them have to be there."""
    if not WANTED:
        return {}
    for folder, plugin in LANDS:
        if not (folder / plugin).is_file():
            raise FileNotFoundError(f'Build {plugin} first')
    return {Path(plugin).stem: folder for folder, plugin in LANDS}
