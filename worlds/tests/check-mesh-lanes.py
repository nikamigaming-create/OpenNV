"""Check that our meshes keep the two directions of a picture in the game's order: python worlds/tests/check-mesh-lanes.py

Bumps are lit from the wrong side when they are swapped. The points, normals and pictures of the game's own meshes go
through our writer, and what it writes for each point has to look the same way as what the game has there.
"""
import io
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
time.clock = time.perf_counter                          # PyFFI still asks for it
from pyffi.formats.nif import NifFormat

from worlds.cinematic.crossing_assets import BSA
from worlds.classic import nif
from worlds.classic.target import DATA

MESHES = {
    'rock': 'landscape\\rocks\\boulder\\nvboulder01.nif', 'wall': 'dungeons\\vaultruined\\roomu\\vurmwallr02.nif', 'wood': 'architecture\\wasteland\\woodshack01.nif',
    'furniture': 'furniture\\stool01.nif', 'head': 'characters\\head\\headhuman.nif'}
SAME = .8                                               # how alike the two are, on average: 1 is the same way, 0 is across it


def table(rows, names): return np.array([[getattr(row, name) for name in names] for row in rows], 'f4')


def shapes(raw):
    """Every shape of a mesh with the two directions the game wrote for it."""
    data = NifFormat.Data()
    data.read(io.BytesIO(raw))
    for root in data.roots:
        for block in root.tree():
            said = getattr(block, 'data', None) if isinstance(block, NifFormat.NiTriBasedGeom) else None
            if said is None or not len(said.tangents) or not said.uv_sets: continue
            mesh = nif.Mesh(None, table(said.vertices, 'xyz'), table(said.normals, 'xyz'), table(said.uv_sets[0], 'uv'), None, np.array(said.get_triangles()))
            if not np.ptp(mesh.uv, 0).any(): continue        # one spot of a picture has no direction
            yield mesh, table(said.tangents, 'xyz'), table(said.bitangents, 'xyz')


def ours(mesh):
    """The two directions as our writer puts them behind the points and normals."""
    size = 12 * len(mesh.v)
    first = 9 + size + 3 + size
    return np.frombuffer(nif.shape_data(mesh), '<f4', 6 * len(mesh.v), first).reshape(2, -1, 3)


def main():
    archive = BSA(DATA/'Fallout - Meshes.bsa')
    wrong = []
    for kind, path in MESHES.items():
        checked = 0
        for mesh, first, second in shapes(archive.read('meshes\\' + path)):
            checked += 1
            alike = [float((lane * theirs).sum(1).mean()) for lane, theirs in zip(ours(mesh), (first, second))]
            print(f'{kind:10}{len(mesh.v):6} points, the first direction {alike[0]:.2f} alike, the second {alike[1]:.2f}')
            if not np.isfinite(alike).all() or min(alike) < SAME:
                wrong.append(kind)
        if not checked:
            raise SystemExit(f'no directions to compare for {kind}: {path}')
    if wrong: raise SystemExit(f'the directions differ: {wrong}')


if __name__ == '__main__': main()
