"""Takes a sculpted head out of its Blender file: points, faces, picture places, bones and every movement of the face.

    blender -b -P worlds/cast/sculpt.py -- <head.blend> <head.npz>

The head and what is inside the mouth come out as separate pieces. Hair, beard and brows stay behind: they are combed anew
for the game in ``hair.py``.
"""
import sys

import bpy
import numpy as np

BONES = 'Bip01 Spine2', 'Bip01 Neck1', 'Bip01 Head'


def islands(mesh):
    """For each point, the number of the closed piece it belongs to."""
    parent = list(range(len(mesh.vertices)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for edge in mesh.edges:
        a, b = (root(v) for v in edge.vertices)
        parent[a] = b
    return np.array([root(i) for i in range(len(parent))])


def corners(mesh):
    """Triangles, and for each point of the game's kind (one place in the picture each) the sculpt's own point."""
    mesh.calc_loop_triangles()
    uv = np.array([corner.uv for corner in mesh.uv_layers[0].data])
    own = np.array([corner.vertex_index for corner in mesh.loops])
    triangles = np.array([t.loops for t in mesh.loop_triangles])
    _, first, back = np.unique(np.c_[own, np.round(uv, 5)], axis=0, return_index=True, return_inverse=True)
    return own[first], uv[first], back.ravel()[triangles]


def keys(mesh):
    """The movements of the face, each as moves of all points."""
    blocks = mesh.shape_keys.key_blocks
    places = {k.name: np.array([p.co for p in k.data]) for k in blocks}
    rest = places.pop('Basis')
    return rest, {name: there - rest for name, there in places.items()}


def weights(thing):
    names = {g.index: g.name for g in thing.vertex_groups}
    out = np.zeros((len(thing.data.vertices), len(BONES)))
    for v in thing.data.vertices:
        for g in v.groups:
            if names[g.group] in BONES:
                out[v.index, BONES.index(names[g.group])] = g.weight
    return out / np.maximum(out.sum(1, keepdims=True), 1e-9)


def piece(thing):
    rest, moves = keys(thing.data)
    own, uv, faces = corners(thing.data)
    out = {'points': rest[own], 'uv': uv, 'faces': faces, 'own': own, 'island': islands(thing.data)[own], 'weights': weights(thing)[own]}
    return {**out, **{f'move {name}': move[own] for name, move in moves.items()}}


def main(source, target):
    bpy.ops.wm.open_mainfile(filepath=source)
    out = {}
    for thing in bpy.data.objects:
        if thing.type == 'MESH' and not thing.name.endswith('_hair'):
            kind = thing.name.rsplit('_', 1)[1]
            out.update({f'{kind}/{name}': value for name, value in piece(thing).items()})
    np.savez_compressed(target, **out)


main(*sys.argv[sys.argv.index('--')+1:])
