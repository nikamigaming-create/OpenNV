"""Makes the mesh of an animal: blender -b -P cast.py -- <animal> <folder> [size of the cubes in metres] [triangles]"""
import sys
import time
from pathlib import Path

import numpy as np

animal, folder, *more = sys.argv[sys.argv.index('--') + 1:]
here = Path(__file__).parent
sys.path[:0] = [str(here.parent), str(here / animal)]
import shape as body
from kit.casting import cast

size, triangles = (float(more[0]), int(more[1])) if more else body.FINISHED
start = time.time()
points, uv, faces = cast(body.shape(), *body.BOX, size, triangles, body.wanted, body.CUTS, body.LARGER)
Path(folder).mkdir(parents=True, exist_ok=True)
np.savez(Path(folder) / 'mesh.npz', points=points, uv=uv, faces=faces)
print(f'{animal}: {len(points)} points, {len(faces)} triangles, {time.time() - start:.0f} s')
