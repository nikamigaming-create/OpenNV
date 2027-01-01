"""What each part of a land asks of the game: pieces to draw, triangles and pictures, counted from its files.

    python -m worlds.qa.weight <plugin> <land> [<land> ...] [--games <Data folder> ...]

The game has the 25 squares around the player in full detail. So every square is weighed together with the 24 around it. That
says where a land is heavy and by what, and allows comparing it with the games' own places. It does not measure speed: what is
hidden, far away or lit by many lamps costs something else. Only the running game says that.
"""
import argparse
import collections
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'worlds/inspector')]
from worlds.classic import nif

CELL, AROUND = 4096, 2


def triangles_of(kind, row):
    """How many triangles the data block of a shape holds, without the empty ones that only join its strips."""
    corners, flags = struct.unpack_from('<H', row, 4)[0], row[8]
    at = 9 + 12 * corners * bool(flags)
    sets, bent = struct.unpack_from('<HB', row, at)
    at += 3
    if bent:
        at += 12 * corners * (3 if sets & 0xF000 else 1)
    at += 16                                                    # the ball round it
    coloured = row[at]
    at += 1 + 16 * corners * bool(coloured) + 8 * corners * (sets & 1) + 6
    if kind == 'NiTriShapeData':
        return struct.unpack_from('<H', row, at)[0]
    a, b, c = np.asarray(nif.unwound(row, at + 2)).reshape(-1, 3).T
    return int(((a != b) & (b != c) & (a != c)).sum())


def taken_apart(raw):
    """(pieces that the game draws one by one, triangles, their pictures) of a model."""
    try:
        blocks, _ = nif.blocks_of(raw)
        pieces = triangles = 0
        for kind, row in blocks:
            if kind in nif.SHAPES and not (node := nif.Node(row)).hidden:
                data, = struct.unpack_from('<i', row, node.end)
                pieces += 1
                triangles += triangles_of(*blocks[data]) if data >= 0 else 0
        pictures = {name.lower().replace('/', '\\') for kind, row in blocks if kind == 'BSShaderTextureSet' for name in written(row)}
    except (ValueError, IndexError, struct.error) as fault:     # a model that our reader does not know is told, not left out
        return str(fault)[:80] or type(fault).__name__
    return pieces, triangles, tuple(sorted(pictures))


def written(row):
    """The names in a set of pictures."""
    many, = struct.unpack_from('<I', row)
    at = 4
    for _ in range(many):
        long, = struct.unpack_from('<I', row, at)
        if long:
            yield row[at + 4:at + 4 + long].decode('cp1252')
        at += 4 + long


def windows(things, costs, weights):
    """{square: (pieces, triangles, bytes of pictures, {model: pieces})} for every square that holds something, with those around it."""
    squares = collections.defaultdict(collections.Counter)
    for model, x, y in things:
        squares[math.floor(x / CELL), math.floor(y / CELL)][model] += 1
    found = {}
    for column, row in squares:
        here = collections.Counter()
        for east in range(-AROUND, AROUND + 1):
            for north in range(-AROUND, AROUND + 1):
                here.update(squares.get((column + east, row + north), {}))
        pieces = {model: many * costs[model][0] for model, many in here.items()}
        pictures = {name for model in here for name in costs[model][2]}
        found[column, row] = (sum(pieces.values()), sum(many * costs[model][1] for model, many in here.items()),
                              sum(weights.get(name, 0) for name in pictures), pieces)
    return found


def weigh(book, land):
    import scene
    _, rows = book.rows(land)
    things = [scene._thing(book, *row[:4]) for row in rows if row[0] == 'REFR']
    scene._named(book, things)
    things = [thing for thing in things if thing.model.endswith('.nif') and not thing.off]
    names = sorted({thing.model for thing in things})
    raws = {name: book.files.read('meshes\\' + name) for name in names}
    known = [name for name in names if raws[name]]
    costs = {name: taken_apart(raws[name]) for name in known}
    strange = {name: fault for name, fault in costs.items() if isinstance(fault, str)}
    costs = {name: cost for name, cost in costs.items() if name not in strange}
    pictures = {name for cost in costs.values() for name in cost[2]}
    weights = {}
    for name in pictures:
        raw = book.files.read(name if name.startswith('textures\\') else 'textures\\' + name)
        weights[name] = len(raw) if raw else 0
    found = windows([(thing.model, *thing.place[:2]) for thing in things if thing.model in costs], costs, weights)
    return found, costs, strange, [name for name in names if not raws[name]] + sorted(name for name, size in weights.items() if not size)


def report(land, found, costs, strange, lost):
    ranked = sorted(found.items(), key=lambda item: -item[1][0])
    square, worst = ranked[0]
    middle = ranked[len(ranked) // 2][1]
    triangles = max(found.values(), key=lambda here: here[1])[1]
    print(f'{land}: heaviest at square {square[0]},{square[1]}: {worst[0]:,} pieces, {worst[1]:,} triangles, {worst[2] / 1e6:,.0f} MB of pictures. '
          f'Most triangles anywhere {triangles:,}. Middle square {middle[0]:,} pieces. Not read: {len(strange)}, not found: {len(lost)}', flush=True)
    for model, pieces in collections.Counter(worst[3]).most_common(8):
        print(f'    {pieces:6,} pieces  {pieces // max(1, costs[model][0]):5,} times {costs[model][0]:3} pieces, {costs[model][1]:6,} triangles  {model}')
    return dict(land=land, square=square, pieces=worst[0], triangles=worst[1], pictures=worst[2], middle=middle[0], most_triangles=triangles,
                strange=strange, lost=lost)


def main():
    asked = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    asked.add_argument('plugin', type=Path)
    asked.add_argument('lands', nargs='+')
    asked.add_argument('--games', type=Path, nargs='*', default=())
    asked.add_argument('--into', type=Path)
    said = asked.parse_args()
    from plugins import Book
    book = Book(said.plugin, (), games=list(said.games))
    rows = [report(land, *weigh(book, land)) for land in said.lands]
    if said.into:
        said.into.write_text(json.dumps(rows, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
