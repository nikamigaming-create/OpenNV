"""The files that a land is made of: loose ones of the land first, then its archives, then the player's games."""
from pathlib import Path

from .. import nif_shapes
from ..cinematic.crossing_assets import BSA


class Shelf:
    def __init__(self, data, games):
        """``data`` is the folder of the land and ``games`` are the archives of the games, the later one winning."""
        self.data = Path(data)
        self.archives = [BSA(path) for path in (*sorted(self.data.glob('*.bsa'), reverse=True), *reversed(games))]

    def read(self, name):
        """The bytes of a file by its name below the folder of the land, or None if nobody has it."""
        loose = self.data / name.replace('\\', '/')
        if loose.is_file():
            return loose.read_bytes()
        known = nif_shapes.norm(name) if name.lower().startswith('textures') else name
        for archive in self.archives:
            if known.replace('\\', '/').lower() in archive.index:
                return archive.read(known)
        return None
