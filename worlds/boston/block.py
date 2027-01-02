"""A few outdoor cells of Fallout 4: what stands in them, in which colours, and which of it Bethesda had merged."""
import struct
from collections import namedtuple

import numpy as np

from worlds.plugin_records import body, fields, records

from .owned import Files, Master, Record, Shared, number, text
from .stuff import path

COMMONWEALTH, CELL = 0x3c, 4096
THINGS = tuple(t.encode() for t in 'STAT SCOL MSTT ACTI DOOR FURN CONT TREE FLOR MISC TERM'.split())
GROUND = (b'LTEX', b'TXST', b'MSWP')
BARE = (b'BNDS', b'LIGH', b'SOUN', b'IDLM')     # nothing here draws these
DELETED, OFF, OPPOSITE = 0x20, 0x800, 1
# In the DATA of a land: "Needs Water Adjustment". Without it New Vegas cuts a cell's water where the ground stands out of the water
# as counted from the middle height of that cell, so that deep or steep cells lose water they should keep.
OVER_ITS_BED = 0x80
WET = 2                                         # the flag of a cell that has water, in both games
UNSEEN = ('markers\\', 'editormarker', 'marker_', 'effects\\fx')

Base = namedtuple('Base', 'tag name model swap row')
Ref = namedtuple('Ref', 'form base place scale swap merged cell')
Cell = namedtuple('Cell', 'at form name meshes merged land water')         # water: how high it stands, None without any


def form(raw):
    return struct.unpack('<I', raw)[0]


def afloat(high):
    """Ground goes up in steps of 8. New Vegas leaves a cell dry where its ground lies exactly on the water line, so no line may be such a step."""
    return high + (high % 8 == 0)


def level(said, sea):
    """How high the water of a cell stands. Most cells say only that they have some, and mean the sea of their world."""
    if not said.get(b'DATA', b'\0')[0] & WET:
        return None
    own = struct.unpack('<f', said[b'XCLW'])[0] if b'XCLW' in said else sea
    return afloat(own if abs(own) < 1e6 else sea)


class Block:
    """``corner`` and ``other`` are the first and last cell, both in it."""

    def __init__(self, corner, other, files=None, world=COMMONWEALTH):
        self.files = files or Files()
        self.shared = {number('fallout4 - geometry'): Shared(self.files.folder / 'Fallout4 - Geometry.csg')}
        self.master = Master(self.files.folder / 'Fallout4.esm')
        self.low, self.high = np.array(corner), np.array(other)
        self.cells, self.refs, self.bases, self.grounds, self.skipped = [], [], {}, {}, {}
        self._read(world)

    def inside(self, at):
        return bool(((np.asarray(at) >= self.low) & (np.asarray(at) <= self.high)).all())

    def _read(self, world):
        states, raw, cell, land = {}, [], None, {}
        said = next(dict(r.fields()) for r in self.master.rows((b'WRLD',), (b'WRLD',)) if r.form == world)
        self.sea = afloat(struct.unpack_from('<f', said[b'DNAM'], 4)[0])
        for r in self.master.rows((b'WRLD',), (b'CELL', b'REFR', b'LAND')):
            if not any(kind == 1 and form(label) == world for kind, label in r.parents):
                continue
            if r.tag == b'REFR':
                said = dict(r.fields())
                parent = said.get(b'XESP')
                states[r.form] = bool(r.flags & OFF), parent and struct.unpack_from('<IB', parent)
                if cell and b'DATA' in said:
                    raw.append((r, said, cell))
                continue
            said = dict(r.fields())
            if r.tag == b'CELL':
                at = struct.unpack_from('<2i', said[b'XCLC']) if b'XCLC' in said and not r.flags & 0x400 else None
                cell = None
                if at is None:
                    cell = 'persistent'
                elif self.inside(at):
                    cell = at
                    many = struct.unpack_from('<II', said[b'XCRI']) if b'XCRI' in said else (0, 0)
                    numbers = struct.unpack_from(f'<{sum(many)}I', said.get(b'XCRI', b''), 8) if many[0] else ()
                    meshes, pairs = numbers[:many[0]], numbers[many[0]:]
                    # A few references name a mesh that the cell does not have. Those stand alone.
                    merged = {f: h for f, h in zip(pairs[::2], pairs[1::2]) if h in set(meshes)}
                    self.cells.append(Cell(at, r.form, text(said.get(b'EDID', b'')), meshes, merged, None, level(said, self.sea)))
            elif cell and cell != 'persistent':
                land[cell] = list(r.fields())
        self.cells = [c._replace(land=land.get(c.at)) for c in self.cells]
        merged = {f: h for c in self.cells for f, h in c.merged.items()}

        def off(number, seen=()):
            own, parent = states.get(number, (False, None))
            if not parent or number in seen:
                return own
            return off(parent[0], (*seen, number)) ^ bool(parent[1] & OPPOSITE)

        for r, said, cell in raw:
            place = struct.unpack_from('<6f', said[b'DATA'])
            if cell == 'persistent':
                cell = int(place[0] // CELL), int(place[1] // CELL)
                if not self.inside(cell):
                    continue
            if r.flags & DELETED or off(r.form):
                self._skip('switched off')
                continue
            scale = struct.unpack('<f', said[b'XSCL'])[0] if b'XSCL' in said else 1.
            self.refs.append(Ref(r.form, form(said[b'NAME']), place, scale, form(said[b'XMSP']) if b'XMSP' in said else 0, merged.get(r.form), cell))
        self._bases({r.base for r in self.refs})

    def _skip(self, why):
        self.skipped[why] = self.skipped.get(why, 0) + 1

    def _bases(self, wanted):
        swaps, kinds = {}, {}
        for r in self._tops():
            if r.tag in GROUND:
                rows = r.fields()
                if r.tag == b'MSWP':
                    swaps[r.form] = self._swap(rows)
                else:
                    self.grounds[r.form] = r.tag, dict(rows)
            elif r.form in wanted:
                said = {}
                for key, value in r.fields():
                    said.setdefault(key, value)
                model = text(said.get(b'MODL', b'')).replace('/', '\\').lower()
                kinds[r.form] = r.tag.decode()
                if r.tag in THINGS and model:
                    self.bases[r.form] = Base(r.tag.decode(), text(said.get(b'EDID', b'')), 'meshes\\' + model.removeprefix('meshes\\'),
                                              form(said[b'MODS']) if len(said.get(b'MODS', b'')) == 4 else 0,
                                              struct.unpack('<f', said[b'MODC'])[0] if b'MODC' in said else None)
        self.swaps = swaps
        kept = []
        for r in self.refs:
            base = self.bases.get(r.base)
            if base is None:
                self._skip('no model: ' + kinds.get(r.base, 'other'))
            elif any(word in base.model for word in UNSEEN) or base.model not in self.files:
                self._skip('marker or effect')
            elif base.model.startswith('meshes\\lod\\'):      # what a whole building looks like from another district
                self._skip('distant stand-in')
            else:
                kept.append(r)
        self.refs = kept

    def _tops(self):
        at, raw = 24 + struct.unpack_from('<I', self.master.raw, 4)[0], self.master.raw
        while at < len(raw):
            size, = struct.unpack_from('<I', raw, at + 4)
            if raw[at + 8:at + 12] in (*THINGS, *GROUND, *BARE):
                for tag, number, flags, start, length, parents in records(raw, at, at + size):
                    yield Record(tag, number, flags, parents, lambda s=start, n=length, f=flags: list(fields(body(raw, f, s, n))))
            at += size

    @staticmethod
    def _swap(rows):
        found, old = {}, None
        for key, value in rows:
            if key == b'BNAM':
                old = path(text(value))
                found[old] = old, None
            elif key == b'SNAM' and old:
                found[old] = path(text(value)), None
            elif key == b'CNAM' and old and len(value) == 4:
                found[old] = found[old][0], struct.unpack('<f', value)[0]
        return found

    def look(self, ref):
        """Which model a reference shows, and in which colours: what makes two of them the same."""
        base = self.bases[ref.base]
        return base.model, ref.swap or base.swap, base.row

    def merged_files(self, cell):
        start = f'meshes\\precombined\\{cell.form:08x}_'
        names = [f'{start}{h:08x}_oc.nif' for h in cell.meshes] + [start + 'physics.nif']
        return sorted(name for name in names if name in self.files)
