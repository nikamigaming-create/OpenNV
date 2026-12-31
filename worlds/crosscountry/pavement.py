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
from . import atlas, road_layers

NAMES = {
    atlas.WHOLE: 'WornAsphalt',
    atlas.PATCHED: 'PatchedAsphalt',
    atlas.ARC: 'CurvedAsphalt',
    atlas.RAMP: 'GradedAsphalt',
}
STATIONS = np.arange(-1536., 1537., atlas.GAP)
# The low side always has a full straight before the 3-tile ramp.
# Extend the transition over it. Both crests and both abutments stay
# at their old height. Values are whole LAND increments per sample.
LEAD = {atlas.WHOLE: -3, atlas.PATCHED: -4}
DONORS = {value: key for key, value in LEAD.items()}
NAMES.update({LEAD[atlas.WHOLE]: 'WornApproach', LEAD[atlas.PATCHED]: 'PatchedApproach'})
HALF = (0, 0, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 3)
CONTOUR = 256. - np.cumsum((0, *HALF, *HALF[::-1])) * 8.
GRADE = CONTOUR[:25]
FOOT = CONTOUR[24:] + 256
FOOT_STATIONS = np.arange(-512., 513., atlas.GAP)


def approaches(surface):
    """Return the paired low approach and ramp for each grade change."""
    for i, ramp in enumerate(surface.parts):
        if ramp.base != atlas.RAMP:
            continue
        sign = 1 if ramp.start < ramp.end else -1
        flat = surface.parts[i-sign]
        if (flat.base not in LEAD or flat.x != ramp.x or flat.z != ramp.z - 256
                or flat.y != ramp.y + 2048 * sign
                or (surface.r.bridge is not None and abs(flat.y - surface.r.bridge) <= 2048)):
            raise ValueError(f'Missing approach to ramp at {ramp.y}')
        yield flat, ramp, sign


def regrade(surface):
    """The road script and the collision surface use the same samples."""
    for _, ramp, sign in approaches(surface):
        local = (surface.axis - ramp.y) * sign
        mask = (local >= -1536) & (local <= 2560)
        stations = np.arange(-1536, 2561, atlas.GAP)
        surface.level[mask] = ramp.z + np.interp(local[mask], stations, CONTOUR)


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
    # Donor seams transformed into tile space can miss the same LAND
    # station by a few float spacings. Join these before slicing the ramp,
    # otherwise they create sub-millimetre overlapping slivers.
    v = source['v'].copy()
    sockets = np.rint(v[:, 0] / atlas.GAP) * atlas.GAP
    close = abs(v[:, 0] - sockets) < .001
    v[close, 0] = sockets[close]
    source = dict(source, v=v)
    graded = base == atlas.RAMP or base in DONORS
    part = on_grade(source) if graded else dict(source)
    v = part['v'].copy()
    old = bed = 0.
    if graded:
        stations, profile = (STATIONS, GRADE) if base == atlas.RAMP else (FOOT_STATIONS, FOOT)
        previous = np.array(atlas.GRADE) if base == atlas.RAMP else np.zeros_like(profile)
        old = np.interp(v[:, 0], stations, previous)
        bed = np.interp(v[:, 0], stations, profile)
        # Rotate the surface normals by the change in slope, preserving
        # the donor's small-scale edge detail and normal map.
        delta = np.interp(v[:, 0], stations, np.gradient(profile - previous, atlas.GAP))
        n = part['n']
        n[:, 0] -= n[:, 2] * delta
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-10)
    cross = abs(np.linalg.norm(v[:, :2], axis=1) - 2048) if base == atlas.ARC else abs(v[:, 1])
    # Keep the wheel lane within a few centimetres of its physical support.
    # The ragged skirt still cuts into the shoulder. The pitting uses an
    # independent cutout surface which must stay clear of its parent.
    crown = np.clip(1.56 + .036 * (v[:, 2] - old), .82, 2.16)
    marking = None
    if part['name'].lower().startswith('pitteddecal'):
        crown += .78
    elif part['name'].lower().startswith('wastelandroad'):
        marking = road_layers.paint(v, part['t'])
        crown[marking] += .38
    v[:, 2] = bed + crown - np.maximum(0., cross - 263.) * .105
    part['v'] = v
    return road_layers.upper(part, marking)


def rendered_positions(vertices, *, distant):
    """Keep the two visible surfaces apart during exterior cell handoff.

    The engine can retain a segmented block over the newly attached
    asphalt. Even a perfect geometric match then competes for depth with
    its own low-resolution paint. Allow for that paint's height as well
    as the asphalt. Use binary fractions before export so every socket
    still agrees, independent of which way the tile was placed.
    """
    positions = np.asarray(vertices, dtype=float).copy()
    positions[:, 2] += -.5 if distant else .25
    return positions.astype('f4').astype(float)


def surfaces(base, archive, path, *, distant=False):
    raw = nif_shapes.read_stream(io.BytesIO(archive.read(path)))
    visible = [grade(base, shape) for shape in raw if not shape['hidden']]
    if not visible:
        raise ValueError(f'Missing pavement in {path}')
    # Share the exact stored horizontal coordinates with the block builder.
    # The heightfield remains the sole source of tire support.
    for part in visible:
        part['v'] = rendered_positions(part['v'], distant=distant)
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
