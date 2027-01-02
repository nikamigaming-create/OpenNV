"""The player's own game files, for the builders that repaint or measure them. Read only."""
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).with_name('inspector')))


@lru_cache(None)
def library():
    from files import Files
    from worlds.crosscountry.records import sources
    # Each game's models lie beside its own plugin; the plugin that loads later wins.
    return Files(dict.fromkeys(source.path.parent for source in reversed(list(sources()))))


def read(path):
    raw = library().read(path)
    if raw is None:
        raise FileNotFoundError(path)
    return raw
