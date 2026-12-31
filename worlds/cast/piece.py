"""One part of a person on its way from the sculpt into the game: points in metres, the man's front towards +y, up +z."""
from dataclasses import dataclass, field, replace

import numpy as np


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


@dataclass
class Piece:
    points: np.ndarray
    uv: np.ndarray
    faces: np.ndarray
    own: np.ndarray                             # points of one number are one point of the sculpt
    moves: dict = field(default_factory=dict)   # name of a face movement: how far each point goes
    weights: np.ndarray | None = None
    normals: np.ndarray | None = None

    def only(self, points):
        """The part of it whose points are marked."""
        faces = self.faces[points[self.faces].all(1)]
        kept, back = np.unique(faces, return_inverse=True)
        cut = lambda v: None if v is None else v[kept]
        return replace(self, points=self.points[kept], uv=self.uv[kept], faces=back.reshape(-1, 3), own=self.own[kept],
                       moves={k: v[kept] for k, v in self.moves.items()}, weights=cut(self.weights), normals=cut(self.normals))

    def changed(self, change):
        """The same piece bent by a function of the place alone. The face still moves the way it did, bent with it."""
        points = change(self.points)
        return replace(self, points=points, moves={k: change(self.points + v) - points for k, v in self.moves.items()})

    def shaded(self):
        """Smooth normals: a seam in the picture is no seam in the skin."""
        a, b, c = (self.points[self.faces[:, k]] for k in range(3))
        across = np.cross(b - a, c - a)
        total = np.zeros((self.own.max() + 1, 3))
        for k in range(3):
            np.add.at(total, self.own[self.faces[:, k]], across)
        return replace(self, normals=unit(total[self.own]))


def joined(pieces):
    """Several pieces as one. All of them know the same movements."""
    starts = np.cumsum([0] + [len(p.points) for p in pieces])
    owns = np.cumsum([0] + [p.own.max() + 1 for p in pieces])
    stack = lambda name: np.concatenate([getattr(p, name) for p in pieces])
    return Piece(stack('points'), stack('uv'), np.concatenate([p.faces + s for p, s in zip(pieces, starts)]),
                 np.concatenate([p.own + s for p, s in zip(pieces, owns)]),
                 {k: np.concatenate([p.moves[k] for p in pieces]) for k in pieces[0].moves},
                 None if pieces[0].weights is None else stack('weights'), None if pieces[0].normals is None else stack('normals'))


def loaded(path):
    """What ``sculpt.py`` took out of a Blender file: the head, and each loose thing inside it."""
    store = np.load(path)
    out = {}
    for kind in ('head', 'parts'):
        said = lambda name: store[f'{kind}/{name}']
        moves = {n.split(' ', 1)[1]: store[n] for n in store.files if n.startswith(f'{kind}/move ')}
        out[kind] = Piece(said('points'), said('uv'), said('faces'), said('own'), moves, said('weights')), said('island')
    head, (parts, island) = out['head'][0], out['parts']
    used = np.unique(parts.faces)
    return head, [parts.only(island == number) for number in np.unique(island[used])]
