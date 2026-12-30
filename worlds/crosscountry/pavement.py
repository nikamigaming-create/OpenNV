"""Give wheels one supporting surface on the Long Haul's paved approaches.

New Vegas' placed asphalt normally has its own collision. Supporting the
same vehicle with that and a separate recessed heightfield made even a
stationary truck bounce. The continuous LAND here owns the grade. This
builder makes local noncolliding pavement from the owner's road surfaces.
The bridge deck and the river below it remain physically separate.
"""
import io

import numpy as np

from worlds import nif_shapes
from . import atlas

NAMES = {
    atlas.WHOLE: 'WornAsphalt',
    atlas.PATCHED: 'PatchedAsphalt',
    atlas.ARC: 'CurvedAsphalt',
    atlas.RAMP: 'GradedAsphalt',
}
STATIONS = np.arange(-1536., 1537., atlas.GAP)
GRADE = 8 * np.rint(np.array(atlas.GRADE, dtype=float) / 8)


def on_grade(source):
    """Split faces at changes in grade, interpolating all vertex attributes.

    A long triangle spanning a convex crest can cut into LAND even if each
    of its three corners clears the crest. Intersect in donor space, at the
    same 128-unit stations used to author the terrain in either direction.
    """
    keys = [key for key in ('v', 'n', 'uv', 'col') if source.get(key) is not None]
    attributes = [source[k] for k in keys]
    stream = np.hstack(attributes)
    vertices, indices, faces = [], {}, []

    def index(point):
        token = tuple(point.round(6))
        if token not in indices:
            indices[token] = len(vertices)
            vertices.append(point)
        return indices[token]

    def fan(polygon):
        first = index(polygon[0])
        for j in range(1, len(polygon) - 1):
            tri = first, index(polygon[j]), index(polygon[j + 1])
            if len(set(tri)) == 3:
                faces.append(tri)

    for triangle in source['t']:
        polygon = list(stream[triangle])
        x = stream[triangle, 0]
        for split in STATIONS[(STATIONS > min(x)) & (STATIONS < max(x))]:
            left, right = [], []
            a = polygon[-1]
            for b in polygon:
                if (a[0] - split) * (b[0] - split) < 0:
                    point = a + (b - a) * ((split - a[0]) / (b[0] - a[0]))
                    point[0] = split
                    left.append(point)
                    right.append(point)
                if b[0] <= split:
                    left.append(b)
                if b[0] >= split:
                    right.append(b)
                a = b
            fan(left)
            polygon = right
        fan(polygon)
    data = dict(source)
    boundaries = np.cumsum([item.shape[1] for item in attributes])[:-1]
    data.update(zip(keys, np.split(np.asarray(vertices), boundaries, axis=1), strict=True))
    data['t'] = np.array(faces, dtype=np.uint32)
    data['n'] /= np.maximum(np.linalg.norm(data['n'], axis=1, keepdims=True), 1e-10)
    return data


def grade(base, source):
    """Seat the original crown and edge wear on the same near and far grade."""
    if base not in NAMES or source.get('n') is None or source.get('uv') is None:
        raise ValueError('Unrecognized road material')
    part = on_grade(source) if base == atlas.RAMP else dict(source)
    v = part['v'].copy()
    bed = np.interp(v[:, 0], STATIONS, GRADE) if base == atlas.RAMP else 0.
    cross = abs(np.linalg.norm(v[:, :2], axis=1) - 2048) if base == atlas.ARC else abs(v[:, 1])
    # Keep the wheel lane within a few centimetres of its physical support.
    # The ragged skirt still cuts into the shoulder. The pitting uses an
    # independent cutout surface which must stay clear of its parent.
    crown = np.clip(1.56 + .036 * (v[:, 2] - bed), .82, 2.16)
    if part['name'].lower().startswith('pitteddecal'):
        crown += .38
    v[:, 2] = bed + crown - np.maximum(0., cross - 263.) * .105
    part['v'] = v
    return part


def surfaces(base, archive, path):
    raw = nif_shapes.read_stream(io.BytesIO(archive.read(path)))
    visible = [grade(base, shape) for shape in raw if not shape['hidden']]
    if not visible:
        raise ValueError(f'Missing pavement in {path}')
    return visible


def build(stock, folder, objects):
    from . import native_horizon, route_shop
    models = bytearray()
    for base, path in native_horizon.models(route_shop.GAME, NAMES):
        name = NAMES[base]
        meshes = []
        for part in surfaces(base, stock.meshes, path):
            original = stock.shape(path.removeprefix('meshes/'), part['name'])
            meshes.append(stock.nif.Mesh(original.skin, part['v'], part['n'], part['uv'], part['col'], part['t']))
        v = np.concatenate([m.v for m in meshes])
        bounds = (*np.floor(v.min(0)).astype(int), *np.ceil(v.max(0)).astype(int))
        raw = stock.nif.static('FCHR' + name, meshes)
        if b'bhk' in raw:
            raise ValueError(f'Pavement must not add a second collision surface at {name}')
        (folder / f'{name}.nif').write_bytes(raw)
        models += route_shop.model(objects[name], name, bounds)
    return models


def placed(base, objects):
    return objects[NAMES[base]] if base in NAMES else base
