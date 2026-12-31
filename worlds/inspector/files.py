"""Files as the game finds them: loose ones of our mods first, then the player's own archives. Only read, never written."""
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import plugin_records

DATA = Path('D:/SteamLibrary/steamapps/common/Fallout New Vegas/Data')
PACKED_ARCHIVE, NAMED_FILES, OTHERWISE, SIZE = 4, 0x100, 0x40000000, 0x3FFFFFFF


def clean(path):
    return path.lower().replace('/', '\\').strip('\\\0 ')


class Files:
    def __init__(self, folders, data=DATA):
        """``folders``: the mods of ours, the one that wins first."""
        self.folders = [Path(folder) for folder in folders]
        self.archived = {}
        # Archives of a mod win over the game's own, and the folder that wins first comes last.
        for folder in dict.fromkeys((data, *reversed(self.folders))):
            for archive in sorted(folder.glob('*.bsa')):
                self._list(archive)

    def _list(self, archive):
        """Notes where each file of an archive lies."""
        with archive.open('rb') as file:
            _, _, _, flags, folders, count, _, names_long, _ = struct.unpack('<4s8I', file.read(36))
            counts = [struct.unpack('<QII', file.read(16))[1] for _ in range(folders)]
            rows = []
            for many in counts:
                folder = file.read(file.read(1)[0])[:-1].decode('latin1').lower()
                rows += [(folder, *struct.unpack('<QII', file.read(16))[1:]) for _ in range(many)]
            names = file.read(names_long).split(b'\0')
        for (folder, size, at), name in zip(rows, names[:count]):
            self.archived[f'{folder}\\{name.decode("latin1").lower()}'] = (archive, flags, size, at)

    def loose(self, path):
        for folder in self.folders:
            if (folder / path).is_file():
                return folder / path
        return None

    def exists(self, path):
        path = clean(path)
        return path in self.archived or self.loose(path) is not None

    def read(self, path):
        """The bytes of a file, or None."""
        path = clean(path)
        if loose := self.loose(path):
            return loose.read_bytes()
        if path not in self.archived:
            return None
        archive, flags, size, at = self.archived[path]
        with archive.open('rb') as file:
            file.seek(at)
            raw = file.read(size & SIZE)
        if flags & NAMED_FILES:
            raw = raw[raw[0] + 1:]
        if bool(flags & PACKED_ARCHIVE) != bool(size & OTHERWISE):
            raw = zlib.decompress(raw[4:])
        return raw


class Plugin:
    """A plugin or master, and what its numbers mean."""
    PLACES = (b'WRLD', b'CELL', b'DIAL')

    def __init__(self, path):
        self.path = path
        self.name = path.name
        self.raw = path.read_bytes()
        at = struct.unpack_from('<I', self.raw, 4)[0]
        self.masters = [value[:-1].decode('latin1') for tag, value in plugin_records.fields(self.raw[24:24 + at]) if tag == b'MAST']

    def owner(self, number):
        """The file a number belongs to, and its number there."""
        which = number >> 24
        return self.masters[which] if which < len(self.masters) else self.name, number & 0xFFFFFF

    def fields(self, flags, at, size):
        return list(plugin_records.fields(plugin_records.body(self.raw, flags, at, size)))

    def tops(self, places):
        """Where the lists of each kind of thing lie: those with places in them, or all others."""
        at = 24 + struct.unpack_from('<I', self.raw, 4)[0]
        while at < len(self.raw):
            size = struct.unpack_from('<I', self.raw, at + 4)[0]
            if (self.raw[at + 8:at + 12] in self.PLACES) == places:
                yield at, at + size
            at += size

    def things(self, wanted):
        """Kind, name and model of each wanted number of this file's own."""
        found = {}
        for start, end in self.tops(places=False):
            for tag, number, flags, at, size, _ in plugin_records.records(self.raw, start, end):
                if number >> 24 != len(self.masters) or (number & 0xFFFFFF) not in wanted or flags & 0x20:
                    continue
                said = dict(reversed(self.fields(flags, at, size)))
                text = {key: said.get(key, b'').rstrip(b'\0').decode('latin1') for key in (b'EDID', b'MODL')}
                found[number & 0xFFFFFF] = tag.decode(), text[b'EDID'], text[b'MODL']
        return found
