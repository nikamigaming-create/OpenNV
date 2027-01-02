"""Writes parts of a person as the game's own kinds of files: a head and body that bend with its bones, and loose parts
that hang on the head. Next to each part of the face lies what moves it (.tri) and what may reshape it (.egm)."""
import io
import struct
from functools import lru_cache

import numpy as np

from ..classic import likeness, nif
from .expressions import LIDS, SPOKEN
from .piece import unit

P = struct.pack
UNIT = 70                                        # game units in a metre
HEAD_BONE = 'Bip01 Head'
Z_BUFFER, TEXTURES = 0x80000000, 0x02000000
SHINES, SKINNED, WINDOW, FACE, HAIR, EYE, MIRROR = 1, 2, 0x100, 0x400, 0x40000, 0x20000, 0x80
SKIN_SHADER, PLAIN_SHADER = 14, 1
CUT = 70                                         # of 255: how solid a dot of hair must be to be drawn
SEEN_THROUGH = 0x12ED                            # blended, and tested as well, or the locks behind would vanish
RESHAPES = 50, 30                                # how many ways the game's own face maker knows: even and uneven
HEAD_ZONE, NECK_ZONE = 1, 1000                   # the parts a body can lose
AT_ONCE = 18                                     # bones that the game takes with one batch of triangles
LIMBS = ((3, 5), ('UpperArm', 'UpArm', 'Forearm', 'ForeTwist', 'Hand', 'Finger', 'Thumb')), ((7, 10), ('Thigh', 'Calf', 'Foot', 'Toe'))     # left and right
STILL = np.eye(3)
# How the game's own parts are turned under the bone of the head. Parts turned otherwise would lie down there.
ON_BONE = np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]], float)
ON_HAIR = np.array([[-1, 0, 0], [0, 0, 1], [0, 1, 0]], float)


@lru_cache(None)
def bones():
    """Where each bone of the game's people is while they stand, as rows: place and turn."""
    N = likeness.N
    data = N.Data()
    data.read(io.BytesIO(bytes(likeness.mesh().read('meshes/characters/_male/skeleton.nif'))))
    top = data.roots[0]
    return {b.name.decode(): np.array(b.get_transform(top).as_list()) for b in data.blocks if isinstance(b, N.NiNode) and b is not top}


def head_place():
    return bones()[HEAD_BONE][3, :3]


def numbers(form, *values):
    return P('<' + form, *values)


def refs(rows):
    return b''.join(P('<i', r) for r in rows)


def placed(name, properties=(), at=(0, 0, 0), turn=STILL):
    """The beginning of every thing that has a place: its name, place, turn and properties."""
    return numbers('iIiHH', name, 0, -1, 14, 8) + P('<13f', *at, *turn.T.ravel(), 1) + P('<I', len(properties)) + refs(properties) + P('<i', -1)


def look(file, pictures, flags, shader=PLAIN_SHADER, gloss=30., cutout=None):
    """What a surface looks like. ``pictures``: colour, bumps and up to four more. ``cutout``: how solid a dot must be to be drawn."""
    pictures = [*pictures, *[''] * (6 - len(pictures))]
    kept = file.add('BSShaderTextureSet', P('<I', 6) + b''.join(P('<I', len(p)) + p.encode('cp1252') for p in pictures))
    out = [file.add('NiMaterialProperty', numbers('iIi9f', -1, 0, -1, *[0] * 6, gloss, 1, 1)),
           file.add('BSShaderPPLightingProperty', numbers('iIiHIIIfIififf', -1, 0, -1, 1, shader, flags | Z_BUFFER | TEXTURES, 1, 1, 3, kept, 0, 0, 4, 1))]
    if cutout is not None:
        out.append(file.add('NiAlphaProperty', numbers('iIiHB', -1, 0, -1, SEEN_THROUGH, cutout)))
    return out


def surface(points, piece):
    """The triangles of a piece."""
    mesh = nif.Mesh(None, points, piece.normals, np.c_[piece.uv[:, 0], 1 - piece.uv[:, 1]], None, piece.faces)
    if len(points) > 65535 or len(piece.faces) > 65535:
        raise ValueError(f'too fine for the game: {len(points)} points, {len(piece.faces)} faces')
    return nif.shape_data(mesh)


def shape(file, name, points, piece, properties, skin=-1, at=(0, 0, 0), turn=STILL):
    data = file.add('NiTriShapeData', surface(points, piece))
    return file.add('NiTriShape', placed(file.text(name), properties, at, turn) + numbers('iiIiB', data, skin, 0, -1, 0))


def bound(points, weights, names, at):
    """What each bone holds, seen from that bone while everybody stands. First of all comes the way back to the shape's own place:
    the game needs it once it moves a face by itself, which it does near the player."""
    out = P('<13fIB', *STILL.ravel(), *(0. - np.asarray(at, float)), 1, len(names), 1)
    for k, name in enumerate(names):
        back = np.linalg.inv(bones()[name])
        held = np.flatnonzero(weights[:, k] > 0)
        there = (points[held] + at) @ back[:3, :3] + back[3, :3]
        middle = (there.min(0) + there.max(0)) / 2
        pairs = np.empty(len(held), [('point', '<u2'), ('share', '<f4')])
        pairs['point'], pairs['share'] = held, weights[held, k]
        # The bones know no shape's place, so the way back from the shape goes into the turn's own shift.
        shift = np.asarray(at) @ back[:3, :3] + back[3, :3]
        out += P('<13f', *back[:3, :3].T.ravel(), *shift, 1) + P('<4fH', *middle, np.linalg.norm(there - middle, axis=1).max() + 2, len(held)) + pairs.tobytes()
    return out


def part(faces, weights):
    """One batch of triangles for the graphics card, with at most four bones to a point."""
    kept, back = np.unique(faces, return_inverse=True)
    own = weights[kept]
    names = np.flatnonzero(own.max(0) > 0)
    own = own[:, names]
    first = np.argsort(-own, 1)[:, :4]
    share = np.take_along_axis(own, first, 1)
    first[share == 0] = 0
    share, first = (np.pad(v, ((0, 0), (0, 4 - v.shape[1]))) for v in (share, first))
    if len(names) > AT_ONCE:
        raise ValueError('more bones than the game takes at once')
    return (numbers('5H', len(kept), len(faces), len(names), 0, 4) + names.astype('<u2').tobytes() + b'\1' + kept.astype('<u2').tobytes()
            + b'\1' + share.astype('<f4').tobytes() + b'\1' + back.astype('<u2').tobytes() + b'\1' + first.astype('u1').tobytes())


def batched(faces, weights):
    """Triangles in batches that the game can take. A triangle joins the first batch with room for its bones."""
    held = weights > 0
    batches = []
    for face in faces:
        bones = set(np.flatnonzero(held[face].any(0)))
        for known, own in batches:
            if len(known | bones) <= AT_ONCE:
                known |= bones
                own.append(face)
                break
        else:
            batches.append((bones, [face]))
    return [np.array(own) for _, own in batches]


def four(weights):
    """At most four bones to a point."""
    weights = np.where(weights < 1e-3, 0, weights)
    if weights.shape[1] > 4:
        least = np.sort(weights, 1)[:, -4][:, None]
        weights = np.where(weights < least, 0, weights)
    return weights / weights.sum(1, keepdims=True)


def skinned(file, points, weights, names, faces, zones, nodes, at=(0, 0, 0)):
    """The hold of the bones. ``zones``: for each triangle the part of the body that it belongs to. ``nodes``: the bones that the file has so far."""
    weights = four(weights)
    held = np.flatnonzero(weights.max(0) > 0)
    names, weights = [names[k] for k in held], weights[:, held]
    for name in names:
        rest = bones()[name]
        if name not in nodes:
            nodes[name] = file.add('NiNode', placed(file.text(name), at=rest[3, :3], turn=rest[:3, :3]) + P('<II', 0, 0))
    data = file.add('NiSkinData', bound(points, weights, names, np.asarray(at, float)))
    parts, drawn = [], []
    for zone in np.unique(zones):
        for own in batched(faces[zones == zone], weights):
            parts.append(zone)
            drawn.append(part(own, weights))
    batches = file.add('NiSkinPartition', P('<I', len(parts)) + b''.join(drawn))
    hold = P('<iiiI', data, batches, 0, len(names)) + refs([nodes[n] for n in names]) + P('<I', len(parts)) + b''.join(P('<HH', 257, z) for z in parts)
    return file.add('BSDismemberSkinInstance', hold)


def root(file, name, children, extra=(), turn=STILL):
    head = numbers('iI', name, len(extra)) + refs(extra) + numbers('iHH', -1, 14, 8) + P('<13f', 0, 0, 0, *turn.T.ravel(), 1)
    file.blocks[0] = 'NiNode', head + P('<Ii', 0, -1) + P('<I', len(children)) + refs(children) + P('<I', 0)
    return file.bytes()


def opened():
    file = nif.File()
    file.blocks.append(None)
    return file


def head(piece, names, pictures):
    """The head: skin that bends at the neck."""
    file, at = opened(), head_place()
    points = piece.points * UNIT - at
    lit = look(file, pictures, SHINES | SKINNED | FACE, SKIN_SHADER, gloss=10.)
    low = piece.points[piece.faces].mean(1)[:, 2] < 1.56
    nodes = {}
    skin = skinned(file, points, piece.weights, names, piece.faces, np.where(low, NECK_ZONE, HEAD_ZONE), nodes, at)
    return root(file, file.text('Scene Root'), [shape(file, 'HeadMale', points, piece, lit, skin, at), *nodes.values()])


def limb(bone):
    """The part of the body that a bone belongs to. The trunk is 0."""
    for zones, said in LIMBS:
        if any(word in bone for word in said):
            return zones[' R' in bone]
    return 0


def clothes(names, parts):
    """What a person wears, on the bones of the body. ``parts``: name, piece and pictures of each."""
    file, shapes, nodes = opened(), [], {}
    zones = np.array([limb(n) for n in names])
    for name, piece, pictures in parts:
        points = piece.points * UNIT
        share = np.stack([piece.weights[:, zones == z].sum(1) for z in np.unique(zones)], 1)
        belongs = np.unique(zones)[share[piece.faces].sum(1).argmax(1)]
        skin = skinned(file, points, piece.weights, names, piece.faces, belongs, nodes)
        shapes.append(shape(file, name, points, piece, look(file, pictures, SHINES | SKINNED, gloss=20.), skin))
    return root(file, file.text('Scene Root'), [*shapes, *nodes.values()])


def loose(name, piece, pictures, kind='flesh'):
    """A part that hangs on the bone of the head: teeth, tongue, eyes, beard, or hair, which also exists for under a hat."""
    file = opened()
    points = piece.points * UNIT - head_place()
    flags, gloss, turn, inner = {'flesh': (SHINES, 60., ON_BONE, STILL), 'eye': (SHINES | EYE | MIRROR, 60., ON_BONE, STILL),
                                 'beard': (SHINES | HAIR | WINDOW, 38., STILL, STILL), 'hair': (SHINES | HAIR | WINDOW, 30., ON_HAIR, ON_HAIR)}[kind]
    hang = file.add('NiStringExtraData', numbers('ii', file.text('Prn'), file.text(HEAD_BONE)))
    shapes = []
    for title in ('Hat', 'NoHat') if kind == 'hair' else (f'{name}:0',):
        lit = look(file, pictures, flags, gloss=gloss, cutout=CUT if kind in ('beard', 'hair') else None)
        shapes.append(shape(file, title, points, piece, lit, turn=inner))
    return root(file, file.text(name), shapes, [hang], turn)


def title(name):
    return P('<I', len(name) + 1) + name.encode() + b'\0'


def small(moves):
    """Moves as the game packs them: whole numbers and the length of one step."""
    step = max(float(np.abs(moves).max()) / 32760, 1e-7)
    return P('<f', step) + np.rint(moves / step).astype('<i2').tobytes()


def movements(piece):
    """The .tri of a part, and how many points it counts. Speech and moods are moves; lids and glances are places.

    A part that speaks names every mood and glance, also those that leave it as it is, as the game's own faces do."""
    points = (piece.points * UNIT - head_place()).astype('<f4')
    seen = {k: v for k, v in piece.moves.items() if np.abs(v).max() > 1e-6}
    if any(k in seen for k in SPOKEN):
        seen = {**dict.fromkeys((*SPOKEN, *LIDS), np.zeros_like(piece.points)), **seen}
    spoken = [k for k in SPOKEN if k in seen]
    lids = {k: np.flatnonzero(np.abs(seen[k]).max(1) > 1e-6) for k in LIDS if k in seen}
    places = np.concatenate([points[rows] + (seen[k][rows] * UNIT).astype('<f4') for k, rows in lids.items()] or [np.zeros((0, 3), '<f4')])
    out = b'FRTRI003' + P('<14I', len(points), len(piece.faces), 0, 0, 0, len(points), 1, len(spoken), len(lids), len(places), 0, 0, 0, 0)
    faces = piece.faces.astype('<u4').tobytes()
    out += points.tobytes() + places.tobytes() + faces + np.c_[piece.uv[:, 0], 1 - piece.uv[:, 1]].astype('<f4').tobytes() + faces
    out += b''.join(title(k) + small(seen[k] * UNIT) for k in spoken)
    out += b''.join(title(k) + P('<I', len(rows)) + rows.astype('<u4').tobytes() for k, rows in lids.items())
    return out, len(points) + len(places)


def unshaped(count):
    """An .egm that leaves a finished face alone, whatever the numbers of its owner say."""
    return b'FREGM002' + P('<14I', count, *RESHAPES, 2001060901, *[0] * 10) + (P('<f', 1e-7) + bytes(6 * count)) * sum(RESHAPES)


def unpainted():
    """An .egt that leaves a finished skin alone."""
    return b'FREGT003' + P('<14I', 256, 256, 50, 0, 81, *[0] * 9) + (P('<f', 1e-7) + bytes(3 * 256 * 256)) * 50
