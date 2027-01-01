"""Reads a finished land out of its plugin: the shape and paint of its ground, its water, and everything that stands in it.

The far land is made from nothing else. What a traveller sees in the distance is then what they find on arrival, whichever
builder wrote the land.
"""
import math
import struct
from dataclasses import dataclass, field

import numpy as np

from ..plugin_records import body, fields, records

CELL, STEP, SIDE = 4096, 128, 32                # units along a square, units between two heights, and steps along a square
OFF, PERSISTENT_CELL, WORLD_GROUP = 0x800, 0x400, 1
WET, UNKNOWN_LEVEL = 2, 1e30
MARKERS = 0x40                                  # below it lie the game's own invisible marks
THINGS = (b'STAT', b'MSTT', b'TREE', b'ACTI', b'FURN', b'DOOR', b'SCOL', b'CONT', b'TACT')


@dataclass
class Survey:
    """One land. Rows of every lattice run north, columns run east, both from ``west`` and ``south``, which count squares."""
    key: str
    west: int
    south: int
    heights: np.ndarray                         # units
    paint: dict                                 # how much of each material lies on each point of the lattice, 0 to 255
    tint: np.ndarray                            # the colour that the builder gave each point
    water: dict                                 # the level of the water by square
    things: list = field(default_factory=list)  # (base, x, y, z, turn in radians, scale)
    switched: list = field(default_factory=list)        # (switch, whether it shows while that is off, thing) for what comes and goes

    @property
    def east(self):
        return self.west + (self.heights.shape[1] - 1) // SIDE

    @property
    def north(self):
        return self.south + (self.heights.shape[0] - 1) // SIDE

    def ground(self, x, y):
        """How high the ground lies at a place, and past the edge as high as at the edge."""
        row, column = round(y / STEP) - self.south * SIDE, round(x / STEP) - self.west * SIDE
        rows, columns = self.heights.shape
        return float(self.heights[min(max(row, 0), rows - 1), min(max(column, 0), columns - 1)])


def text(raw):
    return raw.rstrip(b'\0').decode('cp1252')


def read(plugin, key):
    """The land called ``key`` out of the bytes of a plugin."""
    found = None
    squares, things, switched, here = {}, [], [], None
    for tag, number, flags, at, size, parents in records(plugin, tops=(b'WRLD',)):
        if tag == b'WRLD':
            if text(dict(fields(body(plugin, flags, at, size)))[b'EDID']) == key:
                found = number
                usual = _usual_water(dict(fields(body(plugin, flags, at, size))))
            continue
        if found is None or not any(kind == WORLD_GROUP and label == struct.pack('<I', found) for kind, label in parents):
            continue
        if tag == b'CELL':
            said = dict(fields(body(plugin, flags, at, size)))
            here = struct.unpack_from('<2i', said[b'XCLC']) if b'XCLC' in said else None
            if here is not None:
                squares[here] = [_water(said, usual), None]
        elif tag == b'LAND':
            squares[here][1] = list(fields(body(plugin, flags, at, size)))
        elif tag == b'REFR' and not flags & OFF:
            said = dict(fields(body(plugin, flags, at, size)))
            thing = _thing(said)
            if thing and b'XESP' in said:
                switch, way = struct.unpack_from('<IB', said[b'XESP'])
                switched.append((switch, way & 1, thing))
            elif thing:
                things.append(thing)
    if found is None:
        raise ValueError(f'No land called {key} in this plugin')
    land = _joined(key, squares, things)
    land.switched = switched
    return land


def _usual_water(said):
    return struct.unpack('<2f', said[b'DNAM'])[1] if b'DNAM' in said else 0.


def _water(said, usual):
    """The level of the water in a square, or None on dry land."""
    if not said[b'DATA'][0] & WET:
        return None
    level = struct.unpack('<f', said[b'XCLW'])[0] if b'XCLW' in said else usual
    return usual if abs(level) > UNKNOWN_LEVEL else level


def _thing(said):
    """(base, x, y, z, turn, scale), or None for a mark that nobody sees."""
    base = struct.unpack('<I', said[b'NAME'])[0]
    if base < MARKERS:
        return None
    x, y, z, *turn = struct.unpack_from('<6f', said[b'DATA'])
    scale = struct.unpack('<f', said[b'XSCL'])[0] if b'XSCL' in said else 1.
    return base, x, y, z, tuple(turn), scale


SAME_SPOT = 64                                  # units


def either_way(switched, looks, shared=None):
    """What can be seen from far away of the things that scripts switch: those whose model stands there whichever way the switch is set.

    Two signs with different words can share a board. ``shared`` names the blank one for each of them, and that shows from afar.
    Everything else shows only from near.
    """
    shared = shared or {}
    on, off = {}, []
    for switch, way, thing in switched:
        if thing[0] not in looks:
            continue
        key = switch, shared.get(thing[0], looks[thing[0]][1])
        if way:
            off.append((key, thing))
        else:
            on.setdefault(key, []).append(thing)
    far = []
    for key, thing in off:
        for other in on.get(key, ()):
            if looks[thing[0]][1] == looks[other[0]][1]:
                if math.dist(thing[1:4], other[1:4]) < SAME_SPOT and math.dist(thing[4], other[4]) < .05:
                    far.append(thing)
                    break
            elif thing[1:] == other[1:]:                     # the blank board has to stand exactly where both of them do
                far.append((shared[thing[0]], *thing[1:]))
                break
    return far


def _joined(key, squares, things):
    """All squares as one lattice. A land of ours is a full rectangle, and a gap in it is a fault of its builder."""
    columns, rows = zip(*squares)
    west, south = min(columns), min(rows)
    wide, high = max(columns) - west + 1, max(rows) - south + 1
    empty = [square for square in squares if squares[square][1] is None]
    if empty or len(squares) != wide * high:
        raise ValueError(f'{key} has holes: {len(empty)} squares without ground, {wide * high - len(squares)} missing')
    shape = high * SIDE + 1, wide * SIDE + 1
    heights, tint, paint = np.empty(shape, 'f4'), np.full((*shape, 3), 255, 'u1'), {}
    for (column, row), (_, land) in squares.items():
        part = np.s_[(row - south) * SIDE:(row - south + 1) * SIDE + 1, (column - west) * SIDE:(column - west + 1) * SIDE + 1]
        said = dict(land)
        heights[part] = _heights(said[b'VHGT'])
        if b'VCLR' in said:
            tint[part] = np.frombuffer(said[b'VCLR'], 'u1').reshape(SIDE + 1, SIDE + 1, 3)
        for form, share in _paint(land).items():
            paint.setdefault(form, np.zeros(shape, 'u1'))[part] = np.rint(share * 255)
    return Survey(key, west, south, heights, paint, tint, {square: level for square, (level, _) in squares.items() if level is not None}, things)


def _heights(raw):
    steps = np.frombuffer(raw, 'i1', (SIDE + 1) ** 2, 4).reshape(SIDE + 1, SIDE + 1).astype('f4')
    steps[:, 0] = np.cumsum(steps[:, 0]) + struct.unpack_from('<f', raw)[0]
    return np.cumsum(steps, 1) * 8


def _paint(land):
    """How much of each material shows at each point of a square. Each layer covers what lies under it."""
    shares, half = {}, SIDE // 2
    layer = None
    for name, value in land:
        if name in (b'BTXT', b'ATXT'):
            form, quarter, _, _ = struct.unpack('<IBBH', value)
            layer = form, np.s_[quarter // 2 * half:(quarter // 2 + 1) * half + 1, quarter % 2 * half:(quarter % 2 + 1) * half + 1]
            if name == b'BTXT':
                shares.setdefault(form, np.zeros((SIDE + 1, SIDE + 1), 'f4'))[layer[1]] = 1
        elif name == b'VTXT':
            form, part = layer
            cover = np.zeros((half + 1) ** 2, 'f4')
            points = np.frombuffer(value, np.dtype([('at', '<u2'), ('unused', '<u2'), ('share', '<f4')]))
            cover[points['at']] = points['share']
            cover = np.clip(cover.reshape(half + 1, half + 1), 0, 1)
            for share in shares.values():
                share[part] *= 1 - cover
            shares.setdefault(form, np.zeros((SIDE + 1, SIDE + 1), 'f4'))[part] += cover
    return shares


BLOCKS = 'fcworlds\\blocks\\'                   # pieces that ``classic.blocks`` has joined
EFFECTS = 'effects\\'                           # smoke, fire and birds move, and a still picture of them would hang in the air


def bases(plugin, masters):
    """What every base looks like: (kind, model) by form number. ``masters`` are the sources, in the order of the plugin's own list."""
    found = {}
    for source in masters:
        for kind in THINGS:
            for number, rows in source.named(kind):
                found[number] = _looks(kind, dict(rows))
    for tag, number, flags, at, size, _ in records(plugin, tops=THINGS):
        if tag in THINGS:
            found[number] = _looks(tag, dict(fields(body(plugin, flags, at, size))))
    return {number: looks for number, looks in found.items() if looks[1] and not looks[1].startswith(EFFECTS)}


def _looks(kind, said):
    return kind.decode(), text(said.get(b'MODL', b'')).lower().replace('/', '\\')


def dressed(looks, plugin, masters):
    """``looks`` with other pictures on some models: all billboards are one model, and each has its own poster.

    Such a model is called ``model|shape=picture=relief``, once for each shape that wears something else.
    """
    sets, changes = {}, {}
    as_it_is = lambda raw: struct.unpack('<I', raw)[0]
    rows = [(kind, number, dict(said), source.form) for source in masters for kind in (b'TXST', *THINGS) for number, said in source.named(kind)]
    rows += [(tag, number, dict(fields(body(plugin, flags, at, size))), as_it_is) for tag, number, flags, at, size, _ in records(plugin, tops=(b'TXST', *THINGS))]
    for kind, number, said, form in rows:
        if kind == b'TXST':
            sets[number] = text(said.get(b'TX00', b'')), text(said.get(b'TX01', b''))
        else:
            changes[number] = [(shape, form(other)) for shape, other in _changes(said.get(b'MODS', bytes(4)))]
    return {number: (kind, '|'.join([model, *('='.join((shape, *sets[other])) for shape, other in changes.get(number, ()) if other in sets)]))
            for number, (kind, model) in looks.items()}


def _changes(raw):
    """(name of a shape, number of its set of pictures) of every picture that a record swaps."""
    at = 4
    for _ in range(struct.unpack_from('<I', raw)[0]):
        length, = struct.unpack_from('<I', raw, at)
        at += 4 + length
        yield text(raw[at - length:at]), raw[at:at + 4]
        at += 8


def paints(plugin, masters):
    """The picture and the relief of every material of the ground, by form number."""
    sets, lands = {}, {}
    as_it_is = lambda raw: struct.unpack('<I', raw)[0]
    rows = [(kind, number, dict(said), source.form) for source in masters for kind in (b'TXST', b'LTEX') for number, said in source.named(kind)]
    rows += [(tag, number, dict(fields(body(plugin, flags, at, size))), as_it_is) for tag, number, flags, at, size, _ in records(plugin, tops=(b'TXST', b'LTEX'))]
    for kind, number, said, form in rows:
        if kind == b'TXST':
            sets[number] = text(said.get(b'TX00', b'')), text(said.get(b'TX01', b''))
        elif b'TNAM' in said:
            lands[number] = form(said[b'TNAM'])
    return {number: sets[texture] for number, texture in lands.items() if texture in sets}
