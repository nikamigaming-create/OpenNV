"""The player's own Fallout 4: its archives, its shared geometry and its records. Everything here only reads.

The layout of `Geometry.csg` follows the published notes of ByroRedux (MIT, docs/engine/fo4-csg-format.md), checked again here.
"""
import mmap
import os
import struct
import zlib
from collections import namedtuple
from functools import lru_cache
from pathlib import Path

from worlds.plugin_records import body, fields, records

Chunk = namedtuple('Chunk', 'offset packed full first last')
Picture = namedtuple('Picture', 'width height levels format cube chunks')
Plain = namedtuple('Plain', 'offset packed full')
PIECE = 65536                                   # every piece of the shared geometry but the last unpacks to this


def data():
    """Where the player's Fallout 4 lies. Either edition will do."""
    named = os.environ.get('FALLOUT4_DATA')
    places = [Path(named)] if named else [Path(d) / f'steamapps/common/{game}/Data' for d in
             ('D:/SteamLibrary', 'C:/Program Files (x86)/Steam', 'D:/Steam', 'E:/SteamLibrary') for game in ('Fallout 4', 'Fallout 4 VR')]
    for place in places:
        if (place / 'Fallout4.esm').is_file():
            return place
    raise FileNotFoundError('Fallout 4 was not found. Set FALLOUT4_DATA to its Data folder.')


class Mapped:
    def __init__(self, path):
        with open(path, 'rb') as f:
            self.raw = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)


class Archive(Mapped):
    """One BA2: plain files, or pictures cut into chunks by their mip levels."""

    def __init__(self, path):
        super().__init__(path)
        magic, version, kind, count, names = struct.unpack_from('<4sI4sIQ', self.raw)
        if magic != b'BTDX' or kind not in (b'GNRL', b'DX10'):
            raise ValueError(f'{path} is not an archive of Fallout 4')
        rows, at = [], 24
        for _ in range(count):
            if kind == b'GNRL':
                rows.append(Plain(*struct.unpack_from('<QII', self.raw, at + 16)))
                at += 36
                continue
            chunks, _, height, width, levels, form, flags = struct.unpack_from('<BHHHBBH', self.raw, at + 13)
            at += 24
            parts = [Chunk(*struct.unpack_from('<QIIHH', self.raw, at + 24 * i)) for i in range(chunks)]
            rows.append(Picture(width, height, levels, form, bool(flags & 1), sorted(parts, key=lambda c: c.first)))
            at += 24 * chunks
        self.names = {}
        at = names
        for row in rows:
            size, = struct.unpack_from('<H', self.raw, at)
            self.names[self.raw[at + 2:at + 2 + size].decode('cp1252').replace('/', '\\').lower()] = row
            at += 2 + size

    def unpack(self, row):
        raw = self.raw[row.offset:row.offset + (row.packed or row.full)]
        return zlib.decompress(raw) if row.packed else raw


def loose(raw):
    """A picture that lies in an archive as an ordinary DDS file."""
    height, width = struct.unpack_from('<II', raw, 12)
    levels, code = max(1, struct.unpack_from('<I', raw, 28)[0]), raw[84:88]
    if code == b'DX10':
        return Picture(width, height, levels, struct.unpack_from('<I', raw, 128)[0], False, ()), raw[148:]
    form = {b'DXT1': 71, b'DXT3': 74, b'DXT5': 77, b'ATI1': 80, b'BC4U': 80, b'ATI2': 83, b'BC5U': 83}.get(code)
    if form is None and struct.unpack_from('<I', raw, 88)[0] == 32:
        form = 87 if struct.unpack_from('<I', raw, 92)[0] == 0xFF0000 else 28
    if form is None:
        raise ValueError(f'Unknown picture {code}')
    return Picture(width, height, levels, form, False, ()), raw[128:]


class Files:
    """All archives of the game under one roof. Later ones win, as in the game."""

    def __init__(self, folder=None, only=None):
        self.folder = Path(folder or data())
        self.names = {}
        for path in sorted(self.folder.glob('*.ba2')):
            if only is None or only(path.name):
                archive = Archive(path)
                self.names.update((name, (archive, row)) for name, row in archive.names.items())

    def __contains__(self, name):
        return name.replace('/', '\\').lower() in self.names

    def read(self, name):
        archive, row = self.names[name.replace('/', '\\').lower()]
        return archive.unpack(row)

    def picture(self, name):
        """The layout of a picture and its levels, largest first, as they are stored."""
        archive, row = self.names[name.replace('/', '\\').lower()]
        if isinstance(row, Plain):
            return loose(archive.unpack(row))
        return row, b''.join(archive.unpack(c) for c in row.chunks)


class Shared(Mapped):
    """The geometry that Bethesda merged itself. Meshes under `precombined` point into it."""

    def __init__(self, path):
        super().__init__(path)
        magic, self.objects, count = struct.unpack_from('<4sII', self.raw)
        if magic != b'bcsg':
            raise ValueError(f'{path} holds no shared geometry')
        self.pieces = [struct.unpack_from('<II', self.raw, 12 + 8 * i) for i in range(count)]
        self.piece = lru_cache(256)(self._piece)

    def _piece(self, i):
        size, at = self.pieces[i]
        return zlib.decompress(self.raw[at:at + size])

    def read(self, at, size):
        first, last = at // PIECE, (at + size - 1) // PIECE
        return b''.join(self.piece(i) for i in range(first, last + 1))[at - first * PIECE:][:size]


def words(files, language='en'):
    """Every text of the game by its number. Only the first kind of table is without the length of each text."""
    said = {}
    for kind in ('strings', 'dlstrings', 'ilstrings'):
        raw = files.read(f'strings\\fallout4_{language}.{kind}')
        count, _ = struct.unpack_from('<II', raw)
        first = 8 + 8 * count
        for number, at in struct.iter_unpack('<II', raw[8:first]):
            at += first + (0 if kind == 'strings' else 4)
            said[number] = raw[at:raw.index(b'\0', at)].decode('utf-8', 'replace')
    return said


def number(name):
    """The number by which a merged mesh names the file its geometry lies in."""
    table, crc = [], 0
    for i in range(256):
        for _ in range(8):
            i = i >> 1 ^ (0xEDB88320 if i & 1 else 0)
        table.append(i)
    for b in name.lower().encode():
        crc = crc >> 8 ^ table[(crc ^ b) & 255]
    return crc


Record = namedtuple('Record', 'tag form flags parents fields')


class Master(Mapped):
    """The records of Fallout4.esm. Its own numbers only: no other plugin is read with it."""

    def rows(self, tops=(), wanted=None):
        for tag, form, flags, at, size, parents in records(self.raw, tops=tops):
            if wanted is None or tag in wanted:
                yield Record(tag, form, flags, parents, lambda at=at, size=size, flags=flags: list(fields(body(self.raw, flags, at, size))))


def text(raw):
    return raw.split(b'\0')[0].decode('cp1252', 'replace')
