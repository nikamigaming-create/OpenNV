"""Joins the small pieces of a finished land into blocks: ``python -m worlds.classic.blocks <folder> <plugin> <world> ... --into <folder>``.

An old town stands on thousands of small models, and the game draws each picture on each of them for itself. Here the
neighbours become one model, in which every picture is drawn once. Nothing moves and no triangle is lost: each corner lies
where it lay, and what stops people is the same shape in the same place. Only of plants that stand in crowds a block holds lighter
copies, for which see ``crowds``.

A piece stays alone when anybody may ask for it: doors, boxes, switches and lights, whatever a script or a quest names, and
whatever has more to say than where it stands.
"""
import argparse
import re
import shutil
import struct
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

import numpy as np

from ..crosscountry.records import P, rec, ref, sub
from ..crosscountry.strewn import turned
from ..farland import survey
from ..farland.make import home
from ..farland.shelf import Shelf
from ..plugin_records import body, fields, records
from . import crowds, nif

BLOCKS = 'FCWorlds\\blocks'                     # where the blocks of every land lie, as ``survey.BLOCKS`` knows them
HEADER = 30                                     # where a plugin says its version, how many records it has and the next free number
BLOCK = 2304                                    # units along a block at most, so that the game can still leave out what is not in view
SOLID_MOST = 30000                              # corners, and triangles, of one body. The format ends at 65535
POINT_BYTES, TRIANGLE_BYTES = 72, 6              # what the game keeps of a shape
PRICES = range(8192, 131073, 8192)               # bytes that one draw less is worth. A model in many places is held once, but each block holds its own copy
GOAL, AROUND = 2450, 2                          # draws in the squares that are loaded at once, so many to each side: above it a draw is worth the next price
BESIDE = [(a, b) for a in range(-AROUND, AROUND + 1) for b in range(-AROUND, AROUND + 1)]
MEMORY_MOST = 200_000_000                       # bytes of blocks in those squares. The game has four gigabytes for everything
CROWDED = 25                                    # draws in a square from which on joining is worth the trouble
LAMPS_MOST = 12                                 # lamps that may reach a block. The game lights one shape with a few at once, and the larger pieces of the old towns have as many
FLAT = .9                                       # how far up the surface of something flat looks at least
WORLD_GROUP, TEMPORARY = 1, 9                   # kinds of groups
PLAIN = {b'NAME', b'DATA', b'XSCL'}             # all that a piece has to say when nobody asks for it
REPAINTED = b'MODS'                             # a still thing that has other pictures than its model
NUMBER = re.compile(r'(?<![0-9A-Fa-f])[0-9A-Fa-f]{6}(?![0-9A-Fa-f])')
WORKERS = 2


@dataclass(frozen=True)
class Piece:
    """One model where it stands."""
    number: int
    model: str
    spot: tuple
    turn: tuple                                 # radians about the three axes, as the plugin has them
    scale: float

    def put(self, points):
        """Points of the model where they are in the land."""
        return self.along(points) * self.scale + self.spot

    def along(self, ways):
        """Directions of the model as they are in the land."""
        pitch, roll, yaw = np.degrees(self.turn)
        return ways @ turned(yaw, pitch, roll)


@dataclass(frozen=True)
class Weight:
    """What a model adds to a block."""
    corners: np.ndarray                         # of the box round it
    skins: frozenset                            # what may be drawn together with the neighbours'
    shapes: int
    solid: int                                  # corners or triangles of its body, whichever are more
    memory: int                                 # bytes of its shapes


# ---- what may be joined

@dataclass
class Square:
    """One square of a land: its number, what in it may be joined, how many shapes are drawn in it, and the bytes of the blocks it has."""
    number: int
    pieces: list
    draws: int = 0
    memory: int = 0


def squares_of(plugin, key, models, asked_for, shapes):
    """The squares of the land ``key`` by their place. ``shapes`` says how many every base draws."""
    found, squares, draws, here = None, {}, Counter(), None
    for tag, number, flags, at, size, parents in records(plugin, tops=(b'WRLD',)):
        if tag == b'WRLD':
            if dict(fields(body(plugin, flags, at, size)))[b'EDID'].rstrip(b'\0').decode() == key:
                found = WORLD_GROUP, struct.pack('<I', number)
        elif found not in parents:
            continue
        elif tag == b'CELL':
            said = dict(fields(body(plugin, flags, at, size)))
            here = squares.setdefault(struct.unpack_from('<2i', said[b'XCLC']), Square(number, [])) if b'XCLC' in said else None
        elif tag == b'REFR':
            said = dict(fields(body(plugin, flags, at, size)))
            base, = struct.unpack('<I', said[b'NAME'])
            x, y, z, *turn = struct.unpack('<6f', said[b'DATA'])
            draws[int(x // survey.CELL), int(y // survey.CELL)] += shapes.get(base, 0)
            if here and parents[-1][0] == TEMPORARY and not flags and set(said) <= PLAIN and base in models and not asked_for & {number, base}:
                scale, = struct.unpack('<f', said.get(b'XSCL', P('<f', 1)))
                here.pieces.append(Piece(number, models[base], (x, y, z), tuple(turn), scale))
    if found is None:
        raise ValueError(f'No land called {key} in this plugin')
    for at, square in squares.items():
        square.draws = draws[at]
    return squares


def lamps_of(plugin, masters, key):
    """Where the lamps of a land hang, and how far they reach."""
    lights = [(number, dict(said)) for source in masters for number, said in source.named(b'LIGH')]
    lights += [(number, dict(fields(body(plugin, flags, at, size)))) for _, number, flags, at, size, _ in records(plugin, tops=(b'LIGH',))]
    reach = {number: struct.unpack_from('<iI', said[b'DATA'])[1] for number, said in lights}
    found, rows = None, []
    for tag, number, flags, at, size, parents in records(plugin, tops=(b'WRLD',)):
        if tag == b'WRLD' and dict(fields(body(plugin, flags, at, size)))[b'EDID'].rstrip(b'\0').decode() == key:
            found = WORLD_GROUP, struct.pack('<I', number)
        elif tag == b'REFR' and found in parents:
            said = dict(fields(body(plugin, flags, at, size)))
            base, = struct.unpack('<I', said[b'NAME'])
            if base in reach:
                rows.append((*struct.unpack_from('<3f', said[b'DATA']), reach[base]))
    return np.array(rows, 'f8').reshape(-1, 4)


def still_models(plugin, masters=()):
    """The files of all still models by form number, those of the plugin and of its masters."""
    rows = [(number, dict(said)) for source in masters for number, said in source.named(b'STAT')]
    rows += [(number, dict(fields(body(plugin, flags, at, size)))) for _, number, flags, at, size, _ in records(plugin, tops=(b'STAT',))]
    return {number: 'meshes\\' + said[b'MODL'].rstrip(b'\0').decode('cp1252').lower().replace('/', '\\') for number, said in rows if b'MODL' in said and REPAINTED not in said}


def asked_for(plugin, folder):
    """Every number that a record or a script of the land names, other than a piece its own model."""
    said = bytearray()
    for tag, _, flags, at, size, _ in records(plugin):
        if tag not in (b'LAND', b'NAVM', b'STAT'):
            for name, value in fields(body(plugin, flags, at, size)):
                if tag != b'REFR' or name not in PLAIN:
                    said += value + bytes(4)
    found = {int(number) for start in range(4) for number in np.unique(np.frombuffer(said, '<u4', (len(said) - start) // 4, start))}
    own = len([name for name, _ in fields(plugin[24:24 + struct.unpack_from('<I', plugin, 4)[0]]) if name == b'MAST']) << 24
    for path in Path(folder).glob('NVSE/**/*.txt'):
        found |= {own | int(number, 16) for number in NUMBER.findall(path.read_text('cp1252'))}
    return found


# ---- which of them go together

def look(mesh):
    """What two shapes must share to be drawn as one. Nothing when the shape is always drawn for itself.

    The game draws what one can see through from the back to the front, shape by shape, and joined glass would lose that
    order. Litter and dirt that lie flat have only the ground behind them.
    """
    if mesh.skin.blend and mesh.n[:, 2].min() < FLAT:
        return None
    return mesh.skin, mesh.c is None


def weigh(raw):
    """The weight of one model file, or nothing if it cannot be joined."""
    still = raw and nif.read(raw)
    return weight_of(still) if still else None


def weight_of(still):
    """The weight of a model that has been read."""
    low, high = crowds.box(still)
    corners = np.array([(x, y, z) for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])], 'f8')
    alike = [look(mesh) for mesh in still.meshes]
    return Weight(corners, frozenset(alike) - {None}, len(still.meshes),
                  max((max(len(corners), len(triangles)) for corners, triangles, _ in still.bodies.values()), default=0),
                  sum(len(mesh.v) * POINT_BYTES + len(mesh.t) * TRIANGLE_BYTES for mesh in still.meshes))


class Crowd:
    """Blocks in the making: what each one draws, how far it reaches, and which lamps reach it."""

    def __init__(self, placed, weights, lamps):
        place = {}
        for piece in placed:
            for skin in weights[piece.model].skins:
                place.setdefault(skin, len(place))
        corners = np.array([piece.put(weights[piece.model].corners) for piece in placed])
        self.low, self.high = corners.min(1), corners.max(1)
        self.solid = np.array([weights[piece.model].solid for piece in placed])
        self.has = np.zeros((len(placed), len(place)), 'f4')
        for row, piece in enumerate(placed):
            self.has[row, [place[skin] for skin in weights[piece.model].skins]] = 1
        self.lamps = lamps[self._lit(self.low.min(0), self.high.max(0), lamps)]
        self.lit = self._lit(self.low[:, None], self.high[:, None], self.lamps).sum(1)

    @staticmethod
    def _lit(low, high, lamps):
        """Which lamps reach into a box."""
        return ((np.clip(lamps[:, :3], low, high) - lamps[:, :3]) ** 2).sum(-1) < lamps[:, 3] ** 2

    def gain(self, row):
        """How many draws it saves to join one block with each other one, and a little for lying close. Nothing where it may not be."""
        low, high = np.minimum(self.low[row], self.low), np.maximum(self.high[row], self.high)
        wide, alone = (high - low)[:, :2].max(1), (self.high - self.low)[:, :2].max(1)
        saves = self.has @ self.has[row] - np.minimum(wide, BLOCK) / (2 * BLOCK)
        saves[(saves < .5) | (wide > np.maximum(BLOCK, np.maximum(alone, alone[row]))) | (self.solid + self.solid[row] > SOLID_MOST)] = 0
        saves[row] = 0
        maybe = np.flatnonzero(saves)
        lit = self._lit(low[maybe, None], high[maybe, None], self.lamps).sum(1)
        saves[maybe[lit > np.maximum(LAMPS_MOST, np.minimum(self.lit[maybe], self.lit[row]))]] = 0
        return saves

    def join(self, one, other):
        """The second block goes into the first."""
        self.has[one] = np.maximum(self.has[one], self.has[other])
        self.low[one], self.high[one] = np.minimum(self.low[one], self.low[other]), np.maximum(self.high[one], self.high[other])
        self.solid[one] += self.solid[other]
        self.lit[one] = self._lit(self.low[one], self.high[one], self.lamps).sum()
        self.has[other] = 0


def together(placed, weights, lamps):
    """Shares the pieces of one square out between blocks: whichever two save the most draws join first, as long as the block stays small.

    ``lamps`` are rows of a place and a reach.
    """
    crowd = Crowd(placed, weights, lamps)
    gains = np.array([crowd.gain(row) for row in range(len(placed))])
    blocks = {row: [piece] for row, piece in enumerate(placed)}
    while gains.any():
        one, other = divmod(int(gains.argmax()), len(placed))
        blocks[one] += blocks.pop(other)
        crowd.join(one, other)
        gains[other] = gains[:, other] = 0
        gains[one] = gains[:, one] = crowd.gain(one)
    return [block for block in blocks.values() if len(block) > 1]


def worth(block, weights, often, price):
    """A block without the pieces whose copies take more memory than the draws they save are worth, the worst one going first.

    ``often`` says at how many places each model stands. One that stands nowhere else just moves.
    """
    block = list(block)
    drawn = Counter(skin for piece in block for skin in weights[piece.model].skins)

    def costs(piece):
        less = sum(drawn[skin] > 1 for skin in weights[piece.model].skins)
        return (weights[piece.model].memory if often[piece.model] > 1 else 0) / less if less else np.inf
    while block and costs(worst := max(block, key=costs)) > price:
        block.remove(worst)
        drawn.subtract(weights[worst.model].skins)
    return block


def saved(block, weights):
    """How many draws a block saves."""
    return sum(len(weights[piece.model].skins) for piece in block) - len({skin for piece in block for skin in weights[piece.model].skins})


def size(made, weights):
    """How many draws some blocks save, and the bytes they take."""
    return sum(saved(block, weights) for block in made), sum(weights[piece.model].memory for block in made for piece in block)


def crowded(squares, weights, files, lamps):
    """The blocks of the plants that stand in crowds, by square. They are made before all others, and the squares keep the rest.

    A lighter plant is known by the name of its model and how many triangles it may have, and ``weights`` learns what it weighs.
    Where memory ends, the plants stay as they are.
    """
    small = [(at, piece) for at, square in squares.items() for piece in square.pieces
             if not weights[piece.model].solid and np.ptp(weights[piece.model].corners, axis=0).max() * piece.scale <= crowds.LARGE]
    often = Counter(piece.model for _, piece in small)
    plants = {model: still for model in sorted(often) if often[model] >= crowds.CROWD and crowds.plant(still := nif.read(files[model]))}
    stand = defaultdict(Counter)
    for at, piece in small:
        if piece.model in plants:
            stand[at][piece.model] += 1
    most, where = crowds.shares(stand, {model: sum(len(mesh.t) for mesh in still.meshes) for model, still in plants.items()}, BESIDE)
    light = {}
    for model, many in most.items():
        if still := crowds.lighter(plants[model], many):
            light[model] = f'{model}|{many}'
            weights[light[model]] = weight_of(still)
    crowd = defaultdict(list)
    for at, piece in small:
        if piece.model in light and at in where[piece.model]:
            crowd[at].append(replace(piece, model=light[piece.model]))
    memory, blocks = Counter(), defaultdict(list)
    for (x, y), pieces in sorted(crowd.items(), key=lambda item: -len(item[1])):
        square, views = squares[x, y], [(x + a, y + b) for a, b in BESIDE]
        for block in together(pieces, weights, lamps):
            less, held = size([block], weights)
            if max(memory[at] for at in views) + held <= MEMORY_MOST:
                blocks[x, y].append(block)
                memory.update(dict.fromkeys(views, held))
                square.draws -= less
                square.memory += held
        gone = {piece.number for block in blocks[x, y] for piece in block}
        square.pieces = [piece for piece in square.pieces if piece.number not in gone]
    return blocks


def chosen(squares, weights, lamps):
    """The blocks of every square. Memory is short in this game, so that models are copied no more than the goal asks for."""
    often = Counter(piece.model for square in squares.values() for piece in square.pieces)
    whole = {at: together(square.pieces, weights, lamps) for at, square in squares.items() if square.draws >= CROWDED and square.pieces}
    draws, memory, blocks = Counter(), Counter(), dict.fromkeys(whole, ())   # the first two are for all squares round a place together

    def tell(x, y, drawn, held):
        for a, b in BESIDE:
            draws[x + a, y + b] += drawn
            memory[x + a, y + b] += held
    for (x, y), square in squares.items():
        tell(x, y, square.draws, square.memory)
    for price in PRICES:
        for x, y in sorted(whole, key=lambda at: -draws[at]):
            views = [(x + a, y + b) for a, b in BESIDE]
            if price == PRICES[0] or max(draws[at] for at in views) > GOAL and max(memory[at] for at in views) < MEMORY_MOST:
                before, blocks[x, y] = size(blocks[x, y], weights), [block for block in (worth(block, weights, often, price) for block in whole[x, y]) if block]
                after = size(blocks[x, y], weights)
                tell(x, y, before[0] - after[0], after[1] - before[1])
    return blocks


# ---- one model out of many

def joined(parts, origin):
    """The shapes and the bodies of several (piece, model) as one, seen from ``origin``."""
    drawn, bodies = {}, defaultdict(list)
    for piece, still in parts:
        for mesh in still.meshes:
            moved = replace(mesh, v=piece.put(mesh.v) - origin, n=piece.along(mesh.n), ways=tuple(piece.along(way) for way in mesh.ways))
            drawn.setdefault(look(mesh) or len(drawn), []).append(moved)
        for layer, (corners, *rest) in still.bodies.items():
            bodies[layer].append((piece.put(corners) - origin, *rest))
    return [_one(meshes) for meshes in drawn.values()], {layer: nif.one_body(rows) for layer, rows in sorted(bodies.items())}


def middle(corners, at):
    """Where a block stands: in the middle of its box, but inside its own square, for the game keeps things by the square they stand in."""
    low = np.array(at) * survey.CELL
    x, y, z = np.rint((corners.min(0) + corners.max(0)) / 2)
    return (*np.clip((x, y), low + 1, low + survey.CELL - 1), z)


def _one(meshes):
    """Shapes that look alike as one shape."""
    row = lambda name: np.concatenate([getattr(mesh, name) for mesh in meshes])
    first = np.cumsum([0] + [len(mesh.v) for mesh in meshes])
    return nif.Mesh(meshes[0].skin, row('v'), row('n'), row('uv'), None if meshes[0].c is None else row('c'),
                    np.concatenate([mesh.t + start for mesh, start in zip(meshes, first)]), tuple(np.concatenate(ways) for ways in zip(*(mesh.ways for mesh in meshes))))


@lru_cache(1)
def _shelf(folder, plugin):
    return Shelf(folder, home(plugin).games)


@lru_cache(256)
def _still(folder, plugin, model):
    model, _, most = model.partition('|')
    still = nif.read(_shelf(folder, plugin).read(model))
    return crowds.lighter(still, int(most)) if most else still


@dataclass(frozen=True)
class Job:
    """One block to write."""
    folder: Path
    plugin: str
    path: Path
    origin: tuple
    pieces: tuple


def write(job):
    """Runs in a worker: one block. Answers its box, its shapes and its triangles."""
    meshes, bodies = joined([(piece, _still(job.folder, job.plugin, piece.model)) for piece in job.pieces], job.origin)
    first, *more = [nif.body_of(*solid, layer) for layer, solid in bodies.items()] or [None]
    raw = nif.still(job.path.stem, meshes, first, more=more)
    job.path.write_bytes(raw)
    low, high = np.min([mesh.v.min(0) for mesh in meshes], 0), np.max([mesh.v.max(0) for mesh in meshes], 0)
    return tuple(int(n) for n in np.r_[np.floor(low), np.ceil(high)]), nif.drawn(raw), sum(len(mesh.t) for mesh in meshes)


# ---- the plugin

def rewritten(plugin, gone, statics, squares):
    """The plugin without the records ``gone``, with more statics, and with more things in the squares."""
    def walk(at, end):
        out = bytearray()
        while at < end:
            tag, size, label, kind = struct.unpack_from('<4sI4sI', plugin, at)
            if tag != b'GRUP':
                size += 24
                if struct.unpack_from('<I', plugin, at + 12)[0] not in gone:
                    out += plugin[at:at + size]
            else:
                inside = walk(at + 24, at + size) if kind or label in (b'STAT', b'WRLD') else plugin[at + 24:at + size]
                if not kind and label == b'STAT':
                    inside += statics
                elif kind == TEMPORARY:
                    inside += squares.get(struct.unpack('<I', label)[0], b'')
                out += plugin[at:at + 4] + P('<I', len(inside) + 24) + plugin[at + 8:at + 24] + inside
            at += size
        return out
    return bytes(walk(0, len(plugin)))


def standing(plugin, gone):
    """Every base that still stands somewhere once the things ``gone`` have left."""
    return {struct.unpack('<I', dict(fields(body(plugin, flags, at, size)))[b'NAME'])[0]
            for tag, number, flags, at, size, _ in records(plugin, tops=(b'WRLD', b'CELL')) if tag == b'REFR' and number not in gone}


def join(folder, plugin, keys, into=None, workers=WORKERS):
    """Joins the pieces of the worlds ``keys`` and writes the blocks and the plugin into ``into``, or over the plugin itself.

    Answers the model files that no longer stand anywhere.
    """
    folder, into = Path(folder), Path(into or folder)
    raw = (folder / plugin).read_bytes()
    masters, shelf, named = home(plugin).sources, _shelf(folder, plugin), asked_for(raw, folder)
    looks = {base: 'meshes\\' + model for base, (_, model) in survey.bases(raw, masters).items()}
    used = standing(raw, ())
    files = {name: shelf.read(name) for name in {looks[base] for base in used & set(looks)}}
    shapes = {name: nif.drawn(file) for name, file in files.items() if file}
    models = {base: name for base, name in still_models(raw, masters).items() if base in used}
    weights = {name: weight for name in set(models.values()) if (weight := weigh(files.get(name)))}
    models = {base: name for base, name in models.items() if name in weights}
    version, many, free = struct.unpack_from('<fII', raw, HEADER)
    own = len(masters) << 24
    statics, added, gone, blocks = b'', defaultdict(bytes), set(), 0
    for key in keys:
        began = time.time()
        squares = squares_of(raw, key, models, named, {base: shapes.get(name, 0) for base, name in looks.items()})
        jobs, lamps = [], lamps_of(raw, masters, key)
        crowd = crowded(squares, weights, files, lamps)
        # The crowds come last, so that the other blocks keep their names.
        for at, made in (*sorted(chosen(squares, weights, lamps).items()), *sorted(crowd.items())):
            for block in made:
                corners = np.concatenate([piece.put(weights[piece.model].corners) for piece in block])
                jobs.append((at, Job(folder, plugin, into / 'meshes' / BLOCKS / key / f'{key}_block_{len(jobs):04}.nif',
                                     middle(corners, at), tuple(block))))
        shutil.rmtree(into / 'meshes' / BLOCKS / key, ignore_errors=True)
        (into / 'meshes' / BLOCKS / key).mkdir(parents=True)
        told = Counter()
        with ProcessPoolExecutor(workers) as pool:
            for (at, job), (box, drawn, triangles) in zip(jobs, pool.map(write, (job for _, job in jobs), chunksize=4)):
                number, name = own | free + blocks, job.path.stem
                statics += rec('STAT', number, sub('EDID', name) + sub('OBND', P('<6h', *np.clip(box, -32000, 32000))) + sub('MODL', f'{BLOCKS}\\{key}\\{name}.nif'))
                added[squares[at].number] += ref(job.pieces[0].number, number, job.origin)
                gone |= {piece.number for piece in job.pieces}
                blocks += 1
                told.update(pieces=len(job.pieces), before=sum(weights[piece.model].shapes for piece in job.pieces), after=drawn, triangles=triangles, bytes=job.path.stat().st_size)
        for light, copies in sorted(Counter(piece.model for made in crowd.values() for block in made for piece in block).items()):
            model, _, most = light.partition('|')
            print(f'{key}: {copies} copies of {model} stand in crowds, each with {most} triangles and {weights[light].memory / 1e3:.0f} instead of {weights[model].memory / 1e3:.0f} kB', flush=True)
        print(f"{key}: {told['pieces']} pieces in {len(jobs)} blocks, {told['before']} draws are now {told['after']}, {told['triangles']} triangles, "
              f"{told['bytes'] / 1e6:.0f} MB, {time.time() - began:.0f} s", flush=True)
    idle = {base for base in models if base >= own} - standing(raw, gone) - named
    out = bytearray(rewritten(raw, gone | idle, statics, added))
    struct.pack_into('<II', out, HEADER + 4, many - len(gone) - len(idle) + 2 * blocks, free + blocks)
    (into / plugin).write_bytes(out)
    return {models[base] for base in idle} - {name for base, name in looks.items() if base not in idle}


if __name__ == '__main__':
    ask = argparse.ArgumentParser(description=__doc__)
    ask.add_argument('folder')
    ask.add_argument('plugin')
    ask.add_argument('worlds', nargs='+')
    ask.add_argument('--into', required=True)
    asked = ask.parse_args()
    print(len(join(asked.folder, asked.plugin, asked.worlds, asked.into)), 'models no longer stand anywhere')
