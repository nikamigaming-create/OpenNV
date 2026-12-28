"""Plain shapes for the trial world, drawn with pictures the game already has."""
import numpy as np

from . import nif

CONCRETE = nif.Skin('textures\\architecture\\urban\\concretemetalquad01.dds', 'textures\\architecture\\urban\\concretemetalquad01_n.dds')
TILE = 256.                   # units that one picture covers


def box(low, high, skin=CONCRETE):
    """A block between two corners. Each side has its own points, so that its edges stay sharp."""
    corners, normals, places, faces = [], [], [], []
    for axis in range(3):
        across, along = (k for k in range(3) if k != axis)
        for side, outward in ((low, -1.), (high, 1.)):
            start = len(corners)
            for a, b in ((low, low), (high, low), (high, high), (low, high)):
                corner = [0., 0., 0.]
                corner[axis], corner[across], corner[along] = side[axis], a[across], b[along]
                corners.append(corner)
                places.append((corner[across] / TILE, corner[along] / TILE))
                normals.append(np.eye(3)[axis] * outward)
            counter = (outward > 0) != (axis == 1)
            faces += [(start, start + 1, start + 2), (start, start + 2, start + 3)] if counter else [(start, start + 2, start + 1), (start, start + 3, start + 2)]
    return nif.Mesh(skin, np.array(corners, 'f8'), np.array(normals), np.array(places), np.ones((len(corners), 4)), np.array(faces))


def solid(meshes):
    """The points and triangles of several meshes together, for the collision."""
    starts = np.cumsum([0] + [len(m.v) for m in meshes[:-1]])
    return np.concatenate([m.v for m in meshes]), np.concatenate([m.t + s for m, s in zip(meshes, starts)])
