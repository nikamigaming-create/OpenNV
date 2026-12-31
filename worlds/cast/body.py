"""The measures of the game's own man: where his skin lies and which bones hold it. Clothes are cut to him and never contain him."""
import io
from functools import lru_cache

import numpy as np

from ..classic import likeness

MODELS = 'upperbody', 'lefthand', 'righthand'


@lru_cache(None)
def measured():
    """Points in metres, faces, the names of the bones and their hold on each point."""
    N = likeness.N
    points, faces, holds, names = [], [], [], []
    for model in MODELS:
        data = N.Data()
        data.read(io.BytesIO(bytes(likeness.mesh().read(f'meshes/characters/_male/{model}.nif'))))
        for thing in data.roots[0].tree():
            if not isinstance(thing, (N.NiTriShape, N.NiTriStrips)) or thing.skin_instance is None:
                continue
            place = np.array(thing.get_transform(data.roots[0]).as_list())
            here = np.array([(v.x, v.y, v.z) for v in thing.data.vertices]) @ place[:3, :3] + place[3, :3]
            hold = {}
            for bone, held in zip(thing.skin_instance.bones, thing.skin_instance.data.bone_list):
                row = hold.setdefault(bone.name.decode(), np.zeros(len(here)))
                for v in held.vertex_weights:
                    row[v.index] += v.weight
            names += [n for n in hold if n not in names]
            faces.append(np.array(thing.data.get_triangles()) + sum(map(len, points)))
            points.append(here / 70)
            holds.append(hold)
    weights = np.zeros((sum(map(len, points)), len(names)))
    start = 0
    for hold, here in zip(holds, points):
        for name, row in hold.items():
            weights[start:start + len(here), names.index(name)] = row
        start += len(here)
    return np.concatenate(points), np.concatenate(faces), names, weights / np.maximum(weights.sum(1, keepdims=True), 1e-9)
