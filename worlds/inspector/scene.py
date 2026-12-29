"""A land or room out of its plugin: everything that stands in it, where it stands, and all of it as triangles for the rays."""
import hashlib
import pickle
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import plugin_records
import shapes
from files import DATA, Files, Plugin, clean
from rays import GROUND, WATER, Rays

CELL, POSTS, POST = 4096, 33, 128               # units along a cell, heights along it, and units between two of them
OFF, HAS_WATER, NO_HEIGHT = 0x800, 2, 1e30
MARKERS = 0x40                                  # below it lie the game's own invisible marks
PEOPLE = ('ACHR', 'ACRE')
PARKED = 300                                    # units under the lowest floor
READERS = 8                                     # models are read side by side: one alone can take ten seconds


@dataclass
class Thing:
    number: int
    base: str                                   # whose it is and which: FalloutNV.esm 0BAF4E
    kind: str
    name: str
    model: str
    place: np.ndarray
    turn: np.ndarray
    size: float
    off: bool                                   # not there until a script turns it on
    leads: tuple = ()                           # a door: where one comes out, and which way one looks
    low: np.ndarray = None
    high: np.ndarray = None
    triangles: tuple = (0, 0)

    @property
    def said(self):
        """How a builder knows it."""
        return f'{self.name or Path(self.model.replace(chr(92), "/")).stem or self.kind} ({self.number & 0xFFFFFF:06X})'


@dataclass
class Scene:
    title: str
    outdoors: bool                              # there is a sky over it
    inside_cell: bool                           # the game keeps it as one room, whatever is over it
    things: list
    rays: Rays
    missing: list = field(default_factory=list)  # (thing, what is not there)
    marks: dict = field(default_factory=dict)    # a digest of each model
    water: list = field(default_factory=list)

    lowest: float = -1e9                        # the deepest floor of the place

    @property
    def drawn(self):
        return [thing for thing in self.things if thing.low is not None]

    def parked(self, thing):
        """Whether it waits out of sight, far below the place, until a script fetches it."""
        return thing.place[2] < self.lowest - PARKED

    def bounds(self):
        """The corners of the box round everything that is there."""
        here = [thing for thing in self.drawn if not self.parked(thing)]
        lows, highs = [thing.low for thing in here], [thing.high for thing in here]
        ground = self.rays.corners[self.rays.things == -1]
        if len(ground):
            lows.append(ground.min((0, 1)))
            highs.append(ground.max((0, 1)))
        return np.min(lows, 0), np.max(highs, 0)


def matrix(turn, size):
    """The turn of a placed thing for points in rows. The game's angles go clockwise, first round z."""
    x, y, z = -np.asarray(turn, float)
    rx = np.array([[1, 0, 0], [0, np.cos(x), -np.sin(x)], [0, np.sin(x), np.cos(x)]])
    ry = np.array([[np.cos(y), 0, np.sin(y)], [0, 1, 0], [-np.sin(y), 0, np.cos(y)]])
    rz = np.array([[np.cos(z), -np.sin(z), 0], [np.sin(z), np.cos(z), 0], [0, 0, 1]])
    return (rx @ ry @ rz).T * size


class Book:
    """All plugins a land needs, and their files."""
    def __init__(self, plugin, folders=(), data=DATA):
        self.files = Files([plugin.parent, *folders], data)
        self.main = Plugin(plugin)
        self.known = {self.main.name: self.main}
        for name in self.main.masters:
            path = next((folder / name for folder in (*self.files.folders, data) if (folder / name).is_file()), None)
            if path is None:
                raise FileNotFoundError(f'Missing master {name} for {plugin.name}')
            self.known[name] = Plugin(path)

    def every(self):
        """Every record in the places of the plugin."""
        for start, end in self.main.tops(places=True):
            yield from plugin_records.records(self.main.raw, start, end)

    def twice(self):
        """Numbers that two records share: the game keeps only one of them. Number, and the kinds that want it."""
        known = {}
        for places in (False, True):
            for start, end in self.main.tops(places):
                for tag, number, *_ in plugin_records.records(self.main.raw, start, end):
                    known.setdefault(number, []).append(tag.decode())
        return {number: kinds for number, kinds in known.items() if len(kinds) > 1}

    def rows(self, place):
        """The record of a room or world by its name, and every record in it."""
        main = self.main
        own, found, inside = None, None, []
        for tag, number, flags, at, size, parents in self.every():
            if tag in (b'WRLD', b'CELL') and own is None:
                said = dict(main.fields(flags, at, size))
                if said.get(b'EDID', b'').rstrip(b'\0').decode('latin1').lower() == place.lower():
                    own, found = number, (tag.decode(), said)
                    continue
            if own is not None and any(struct.unpack('<I', label)[0] == own for _, label in parents):
                inside.append((tag.decode(), number, flags, main.fields(flags, at, size), parents))
        if own is None:
            raise SystemExit(f'{main.name} has no place called {place}')
        return found, inside


def load(book, place, folder, title=None, *, switches=None):
    """Reads a place. ``folder``: where the ray library is kept."""
    (kind, said), rows = book.rows(place)
    data = said.get(b'DATA', b'\0')
    room = kind == 'CELL'
    references = [row for row in rows if row[0] in ('REFR', *PEOPLE)]
    things = [_thing(book, *row[:4]) for row in references]
    if switches:
        _switch(things, references, switches)
    _named(book, things)
    things = [thing for thing in things if thing.model or thing.kind in PEOPLE]
    corners, owners, kinds, missing, marks = _built(book, things, folder)
    water = []
    if not room:
        ground, water = _land(book, said, rows)
        for block, mark in [(block, GROUND) for block in ground] + [(quad, WATER) for quad, _ in water]:
            corners.append(block)
            owners.append(np.full(len(block), -1 if mark == GROUND else -2, np.int32))
            kinds.append(np.full(len(block), mark, np.uint8))
    outdoors = not room or bool(data[0] & 0x80)
    rays = Rays(folder, np.concatenate(corners), np.concatenate(owners), np.concatenate(kinds))
    name = title or said.get(b'FULL', place.encode()).rstrip(b'\0').decode('cp1252')
    return Scene(name, outdoors, room, things, rays, missing, marks, water)


def _switch(things, references, switches):
    """Apply requested enable states and follow XESP links within the surveyed cell.

    These states are hypotheses for geometry tests. No game script is run here.
    """
    links = {}
    for _, number, _, fields, _ in references:
        parent = dict(fields).get(b'XESP')
        if parent:
            target, flags = struct.unpack_from('<IB', parent)
            links[number] = target, bool(flags & 1)
    unknown = set(switches) - {thing.number for thing in things}
    if unknown:
        names = ', '.join(f'{number:08X}' for number in sorted(unknown))
        raise ValueError(f'No such reference in the inspected place: {names}')
    for thing in things:
        current = thing.number
        inverted = False
        visited = set()
        while current in links and current not in switches:
            if current in visited:
                raise ValueError(f'Cyclic enable parent at {current:08X}')
            visited.add(current)
            current, opposite = links[current]
            inverted ^= opposite
        if current in switches:
            thing.off = not (switches[current] ^ inverted)


def _thing(book, kind, number, flags, fields):
    said = dict(fields)
    x, y, z, *turn = struct.unpack('<6f', said[b'DATA'][:24])
    size = struct.unpack('<f', said[b'XSCL'])[0] if b'XSCL' in said else 1.
    leads = struct.unpack('<6f', said[b'XTEL'][4:28]) if b'XTEL' in said else ()
    base = book.main.owner(struct.unpack('<I', said[b'NAME'])[0])
    return Thing(number, base, kind, '', '', np.array((x, y, z)), np.array(turn), size, bool(flags & OFF), leads)


def _named(book, things):
    """Fills in what each thing is. Until here ``base`` is a file and a number."""
    wanted = {}
    for thing in things:
        wanted.setdefault(thing.base[0], set()).add(thing.base[1])
    known = {name: book.known[name].things(numbers) for name, numbers in wanted.items()}
    for thing in things:
        file, number = thing.base
        kind, name, model = known[file].get(number, ('????', '', ''))
        thing.base = f'{file} {number:06X}'
        if thing.kind in PEOPLE:
            thing.name = name
            continue
        thing.kind, thing.name = kind, name
        thing.model = '' if number < MARKERS and file == 'FalloutNV.esm' else clean(model)


def _built(book, things, folder):
    """The triangles of all things where they stand."""
    corners, owners, kinds, missing = [], [], [], []
    count = 0
    raws = {path: book.files.read(path) for path in {'meshes\\' + thing.model for thing in things if thing.model}}
    marks = {path: hashlib.sha256(raw or b'').hexdigest()[:16] for path, raw in raws.items()}
    models = _models({path: raw for path, raw in raws.items() if raw and path.endswith('.nif')}, marks, folder / 'models')
    for k, thing in enumerate(things):
        if not thing.model:
            continue
        path = 'meshes\\' + thing.model
        model = models.get(path)
        if model is None:
            missing.append((thing, path))
            continue
        missing += [(thing, name) for name in model.pictures if not book.files.exists(name)]
        if thing.off or not len(model.corners):
            continue
        placed = (model.corners.reshape(-1, 3) @ matrix(thing.turn, thing.size) + thing.place).reshape(-1, 3, 3).astype(np.float32)
        seen = placed[(model.kinds & shapes.SOLID) == 0]
        if len(seen):
            thing.low, thing.high = seen.min((0, 1)), seen.max((0, 1))
        thing.triangles = count, count + len(placed)
        count += len(placed)
        corners.append(placed)
        kinds.append(model.kinds)
        owners.append(np.full(len(placed), k, np.int32))
    return corners, owners, kinds, missing, marks


def _models(raws, marks, folder):
    """The shapes of all models. Reading one takes up to twenty seconds, so each is kept under the digest of its bytes and of its reader."""
    folder.mkdir(parents=True, exist_ok=True)
    reader = hashlib.sha256(Path(shapes.__file__).read_bytes()).hexdigest()[:8]
    kept = {path: folder / f'{marks[path]}-{reader}.pickle' for path in raws}
    fresh = sorted((path for path in raws if not kept[path].exists()), key=lambda path: -len(raws[path]))
    if fresh:
        with ProcessPoolExecutor(READERS) as readers:
            for path, model in zip(fresh, readers.map(shapes.read, [raws[path] for path in fresh])):
                kept[path].write_bytes(pickle.dumps(model))
        for old in set(folder.glob('*.pickle')) - set(folder.glob(f'*-{reader}.pickle')):
            old.unlink()
    return {path: pickle.loads(file.read_bytes()) for path, file in kept.items()}


def _land(book, said, rows):
    """The ground and the water of a world: blocks of triangles, and (triangles, height)."""
    ground, water = [], []
    usual = struct.unpack('<2f', said[b'DNAM'])[1] if b'DNAM' in said else 0.
    here = None
    for kind, _, _, fields, _ in rows:
        told = dict(fields)
        if kind == 'CELL':
            here = struct.unpack_from('<2i', told[b'XCLC']) if b'XCLC' in told else None
            if here and told[b'DATA'][0] & HAS_WATER:
                height = struct.unpack('<f', told[b'XCLW'])[0] if b'XCLW' in told else usual
                height = usual if abs(height) > NO_HEIGHT else height
                x, y = here[0] * CELL, here[1] * CELL
                a, b, c, d = ((x + i * CELL, y + j * CELL, height) for i, j in ((0, 0), (1, 0), (1, 1), (0, 1)))
                water.append((np.array([(a, b, c), (a, c, d)], np.float32), height))
        elif kind == 'LAND' and here and b'VHGT' in told:
            ground.append(_hills(told[b'VHGT'], *here))
    return ground, water


def _hills(raw, column, row):
    """The triangles of one cell's ground."""
    steps = np.frombuffer(raw[4:4 + POSTS * POSTS], 'i1').reshape(POSTS, POSTS).astype(float)
    steps[:, 0] = np.cumsum(steps[:, 0]) + struct.unpack_from('<f', raw)[0]
    height = np.cumsum(steps, 1) * 8
    side = np.arange(POSTS) * POST
    x, y = np.meshgrid(side + column * CELL, side + row * CELL)
    points = np.stack((x, y, height), -1).astype(np.float32)
    a, b, c, d = points[:-1, :-1], points[:-1, 1:], points[1:, 1:], points[1:, :-1]
    return np.concatenate([np.stack(three, -2).reshape(-1, 3, 3) for three in ((a, b, c), (a, c, d))])
