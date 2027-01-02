"""Checks the far land that was made for real worlds: python worlds/tests/check-farland.py <folder of the plugin> <plugin> <world> ... [--far <folder>]

It reads the finished files back. Every tile has to be there, everything far has to stand on the ground that is drawn
under it as well as it does near by, and every landmark has to have a far look.
"""
import argparse
import io
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worlds import nif_shapes
from worlds.classic import target
from worlds.farland.make import WORKERS, home, shared_things
from worlds.farland import ground, models, survey, things
from worlds.farland.shelf import Shelf
from worlds.farland.survey import CELL, STEP


def drawn(path):
    """The far ground of one tile as it was written: the height at every point of its lattice, and whether all of it is covered."""
    shape = nif_shapes.read_stream(io.BytesIO(path.read_bytes()))[0]
    points, triangles = shape['raw'][0], shape['t']
    side = int(points[:, 0].max()) // STEP
    heights = np.full((side + 1, side + 1), np.nan)
    a, b, c = (points[triangles[:, i]] for i in range(3))
    across = (b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]
    for a, b, c, whole in zip(a[across > 1], b[across > 1], c[across > 1], across[across > 1]):
        low, high = np.minimum(np.minimum(a, b), c)[:2] // STEP, np.maximum(np.maximum(a, b), c)[:2] // STEP
        y, x = np.mgrid[int(low[1]):int(high[1]) + 1, int(low[0]):int(high[0]) + 1]
        v = ((x * STEP - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y * STEP - a[1])) / whole
        w = ((b[0] - a[0]) * (y * STEP - a[1]) - (x * STEP - a[0]) * (b[1] - a[1])) / whole
        inside = (v >= -1e-6) & (w >= -1e-6) & (v + w <= 1 + 1e-6)
        heights[y[inside], x[inside]] = (a[2] + v * (b[2] - a[2]) + w * (c[2] - a[2]))[inside]
    return heights, across.min()


def check(country, looks, far, folder):
    """Every fault of one world in words, and how far its far ground lies off under the things, by size."""
    faults, off, land = [], {}, country.land
    standing = things.standing(land, looks, far)
    at = np.array([(thing[1], thing[2]) for thing in standing])
    for size in ground.SIZES:
        gaps = []
        for kind, column, row in country.tiles():
            if kind is not size:
                continue
            name = f'{land.key}.Level{size.squares}.X{column}.Y{row}'
            path = folder / 'meshes/landscape/lod' / land.key / f'{name}.nif'
            pictures = [folder / 'textures/landscape/lod' / land.key / look / f'{name.replace(".Level", ".n.Level")}.dds' for look in ('Diffuse', 'Normals')]
            if not all(file.is_file() for file in (path, *pictures)):
                faults.append(f'{name} is missing')
                continue
            if not (land.west <= column + size.squares and column < land.east and land.south <= row + size.squares and row < land.north):
                continue
            heights, _ = drawn(path)
            if np.isnan(heights).any():
                faults.append(f'{name} has holes')
            real = country.heights[country.at(column, row, size.squares)]
            here = ((at >= (column * CELL, row * CELL)) & (at < ((column + size.squares) * CELL, (row + size.squares) * CELL))).all(1)
            x, y = np.rint((at[here] - (column * CELL, row * CELL)) / STEP).astype(int).T
            gaps.append(real[y, x] - heights[y, x])
        gaps = np.concatenate(gaps)
        if np.nanmax(np.abs(gaps)) > (4 * size.error + ground.SUNK if size is ground.SIZES[0] else 2 * size.error):
            faults.append(f'size {size.squares}: a thing stands {np.nanmax(np.abs(gaps)):.0f} units off the drawn ground')
        off[size.squares] = f'{np.nanmedian(np.abs(gaps)):.0f} usually, {np.nanpercentile(np.abs(gaps), 99):.0f} at the 99th of 100, {np.nanmax(np.abs(gaps)):.0f} at most'
    blocks = folder / 'meshes/landscape/lod' / land.key / 'blocks'
    for name, x, y, *_, size in standing:
        column, row = (int(np.floor(v / CELL)) // things.SQUARES * things.SQUARES for v in (x, y))
        high = '.High' if size >= things.LANDMARK else ''
        if not (blocks / f'{land.key}.Level4{high}.X{column}.Y{row}.nif').is_file():
            faults.append(f'{name} has no file at {x:.0f}, {y:.0f}')
    bare = sorted({looks[base][1] for base, *_ in land.things if base in looks and looks[base][0] in ('STAT', 'SCOL', 'TREE') and (far[looks[base][1]] is None or not far[looks[base][1]].parts)})
    return faults, off, bare


def main():
    asked = argparse.ArgumentParser()
    asked.add_argument('folder', type=Path)
    asked.add_argument('plugin')
    asked.add_argument('worlds', nargs='+')
    asked.add_argument('--far', type=Path)
    said = asked.parse_args()
    raw = (said.folder / said.plugin).read_bytes()
    leans = home(said.plugin)
    looks, shelf, wrong = survey.bases(raw, leans.sources), Shelf(said.folder, leans.games), 0
    worn = survey.dressed(looks, raw, leans.sources)
    for key in said.worlds:
        land = survey.read(raw, key)
        country = ground.Country(land, leans.beyond.get(key, ground.mountains))
        land.things += [*country.crags(looks), *shared_things(said.plugin, land, worn)]
        far = models.models({worn[base][1] for base, *_ in land.things if base in worn}, shelf, target.CACHE / f'far-{key}.pickle', WORKERS)
        faults, off, bare = check(country, worn, far, said.far or said.folder)
        print(key, 'units between the things and the drawn ground:', off)
        print('   models that do not show from afar:', bare)
        for fault in faults[:20]:
            print('   WRONG:', fault)
        wrong += len(faults)
    raise SystemExit(f'{wrong} faults' if wrong else 0)


if __name__ == '__main__':
    main()
