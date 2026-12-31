"""Geometric inspection of the two road surfaces against the matching LAND."""
from collections import defaultdict
import math

import numpy as np

from worlds import nif_shapes
from worlds.cinematic.crossing_assets import norm
from worlds.crosscountry import atlas, highway, horizon, pavement, route_shop
from worlds.crosscountry.native_horizon import PAVING
from worlds.crosscountry.records import DATA


def bridge_faces(raw):
    """Expand only the packed, unrotated rigid bodies used by this kit."""
    from worlds.crosscountry.measure import N, read_nif
    data = read_nif(raw)
    body, = (b for b in data.blocks if isinstance(b, N.bhkRigidBody))
    if (body.havok_col_filter.layer != 1
            or any(abs(a) > .00001 for a in (body.rotation.x, body.rotation.y, body.rotation.z))
            or not isinstance(body.shape, N.bhkMoppBvTreeShape)
            or not isinstance(body.shape.shape, N.bhkPackedNiTriStripsShape)):
        raise ValueError('Unverified bridge collision transform or shape')
    packed = body.shape.shape.data
    offset = np.array(body.translation.as_list()[:3])
    vertices = 7. * (np.asarray([v.as_list() for v in packed.vertices]) + offset)
    faces = [(t.triangle.v_1, t.triangle.v_2, t.triangle.v_3) for t in packed.triangles]
    return vertices[np.asarray(faces)]


def deck_height(faces, xy):
    """Highest triangle under a vertical probe, in the deck's local space."""
    a, b, c = faces.transpose(1, 0, 2)
    u, v = b - a, c - a
    x, y = (np.asarray(xy) - a[:, :2]).T
    det = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    inv = np.divide(1., det, out=np.zeros_like(det), where=abs(det) > 1.e-8)
    s = (x * v[:, 1] - y * v[:, 0]) * inv
    t = (y * u[:, 0] - x * u[:, 1]) * inv
    inside = (inv != 0) & (s >= -1.e-6) & (t >= -1.e-6) & (s+t <= 1.000001)
    if not inside.any():
        raise ValueError(f'Missing bridge surface at {xy}')
    return (a[:, 2] + s * u[:, 2] + t * v[:, 2])[inside].max()


def verify_bridges(placements):
    """Reject a submerged road, high seam or hidden pier before a drive."""
    from worlds.cinematic.crossing_assets import BSA
    from worlds.crosscountry import native_horizon
    from worlds.crosscountry.records import GAME
    library = BSA(GAME / 'Fallout - Meshes.bsa')
    records = {key: bridge_faces(library.read(path))
               for key, path in native_horizon.models(GAME, {atlas.PIER, atlas.DECK})}
    deck = records[atlas.DECK]
    pier = records[atlas.PIER]
    low = deck[:, :, 2].min() + atlas.DECK_Z
    high = pier[:, :, 2].max() + atlas.PIER_Z
    if high >= low:
        raise ValueError(f'Pier projects into deck collision by {high-low:.2f}')
    # Cross the crown at the spindle centre and both sides of each wheel path.
    tread = [deck_height(deck, (x, y)) + atlas.DECK_Z
             for x in range(-255, 256, 15) for y in (0, -120, -105, -80, 80, 105, 120)]
    if not min(tread) >= -5 or not max(tread) <= 5.:
        raise ValueError(f'Bridge tyre paths out of grade {min(tread):.2f}..{max(tread):.2f}')
    built = {tuple(p) for p in placements if p[0] in records}
    expected = set()
    for stretch in highway.layout():
        region = stretch.region
        if region.bridge is None:
            continue
        for form, x, y, z, yaw in atlas.bridge_supports(region):
            expected.add((form, x, y + stretch.middle, z, yaw, 1))
        for delta in range(-2304, 2305, 512):
            expected.add((atlas.DECK, 0, region.bridge + stretch.middle + delta,
                          region.ridge + atlas.DECK_Z, 90, 1))
    if not expected or expected != built:
        raise ValueError(f'Divergent bridge layout, missing {len(expected-built)}, other {len(built-expected)}')
    print(f'{len(built)} bridge pieces, {low-high:.2f} units clearance below deck collision, '
          f'crown and wheel paths {min(tread):.2f}..{max(tread):.2f} from grade')


def surface_z(terrain, x, y):
    """Maximum interpolated elevation under either legal LAND diagonal."""
    u = (x - terrain.x0) / atlas.GAP + 1
    v = (y - terrain.y0) / atlas.GAP + 1
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    u, v = u - i, v - j
    h = terrain.heights
    if i.min() < 1 or j.min() < 1 or i.max() + 1 >= h.shape[1] or j.max() + 1 >= h.shape[0]:
        raise ValueError('Road surface extends outside surveyed land')
    a, b, c, d = h[j, i], h[j, i + 1], h[j + 1, i], h[j + 1, i + 1]
    base = a + (b - a) * u + (c - a) * v
    twist = a + d - b - c
    return 8 * (base + np.maximum(twist * np.minimum(u, v), twist * np.maximum(u + v - 1, 0)))


def pavement_samples(base, v, faces, width):
    """Check referenced vertices, face centres and edge midpoints in the paved lane."""
    a, b, c = v[faces].transpose(1, 0, 2)
    n = np.cross(b - a, c - a)
    mask = n[:, 2] > .5 * np.linalg.norm(n, axis=1)
    if not np.any(mask):
        raise ValueError(f'No upward paving for {base:08X}')
    mids = np.vstack(((a + b) / 2, (b + c) / 2, (a + c) / 2, (a + b + c) / 3))
    points = np.vstack((v[np.unique(faces[mask])], mids[np.tile(mask, 4)]))
    if base == atlas.ARC:
        side = np.linalg.norm(points[:, :2], axis=1) - 2048
    else:
        side = points[:, 1]
    return points[abs(side) <= width]


def paint_clearance(faces, *, split=None):
    """Closest separation across each overlapping pair of upward faces.

    Compare at all corners of each projected intersection. The height
    difference is affine there, so a sign change is a real crossing even
    if no sample along the centre line would find it.
    """
    from worlds.crosscountry import road_layers
    faces = np.asarray(faces, dtype=float)
    if split is not None and not 0 < split < len(faces):
        raise ValueError('Expected nonempty near and distant surfaces')
    normals, pairs = road_layers.neighbours(faces, np.zeros(len(faces), dtype=int))
    count, smallest, where = 0, math.inf, None
    for i, others in pairs.items():
        for j in others:
            if j <= i or (split is not None and not i < split <= j):
                continue
            points = faces[i]
            for a, b in zip(faces[j], faces[j, [1, 2, 0]], strict=True):
                distance = ((b[0]-a[0]) * (points[:, 1]-a[1]) - (b[1]-a[1]) * (points[:, 0]-a[0]))
                if distance.min() < 0.:
                    points, _ = road_layers.plane_split(points, distance)
                if len(points) < 3:
                    break
            # Do not count microscopic slivers from single-precision export.
            if road_layers.area(points) <= .001:
                continue
            gaps = (points - faces[j, 0]) @ normals[j]
            # When comparing levels the near model must win every depth
            # test, even if the distant paint is well above the near road.
            clearance = gaps.min() if split is not None else max(0., gaps.min(), -gaps.max())
            count += 1
            if clearance < smallest:
                smallest = float(clearance)
                where = (i, j, points.mean(axis=0).round(3).tolist())
    return count, smallest, where


def verify_layers(terrain, folder):
    """Inspect the game-ready meshes and the geometry used to build LOD."""
    for base, name in pavement.NAMES.items():
        path = folder / 'meshes' / route_shop.FOLDER / (name + '.nif')
        visible = [s['v'][s['t']] for s in nif_shapes.read(path) if not s['hidden']]
        far = terrain.atlas.meshes[base]
        close, remote = np.concatenate(visible), far.v[far.t]
        for level, faces, split in (('near', close, None), ('far', remote, None),
                                    ('handoff', np.concatenate([close, remote]), len(close))):
            n, gap, where = paint_clearance(faces, split=split)
            if not n or gap < .20:
                raise ValueError(f'{name} {level} has {n} overlays, minimum depth {gap:.4f} at {where}')
            print(f'{name} {level} {n} overlaps, minimum separation {gap:.3f}')


def gaps(terrain, placements, near_folder, width=230):
    objects = route_shop.ids(highway.SELF)
    donors = {objects[name]: base for base, name in pavement.NAMES.items()}
    entries = defaultdict(list)
    for base, x, y, z, angle, scale in placements:
        if base in PAVING:
            raise ValueError('Duplicate native pavement contact')
        if base in donors:
            a = math.radians(angle)
            entries[donors[base]].append((x, y, z, scale * math.cos(a), scale * math.sin(a), scale))
    if set(entries) != PAVING:
        raise ValueError('Missing paving class')
    for base, label in pavement.NAMES.items():
        path = near_folder / 'meshes' / route_shop.FOLDER / (label + '.nif')
        near = [s for s in nif_shapes.read(path)
                if norm(s['mat']['tex'][0]).endswith('/roads/roadwasteland01.dds') and not s['hidden']]
        if len(near) != 1:
            raise ValueError(f'Ambiguous paving in {path}')
        mesh = terrain.atlas.meshes[base]
        for detail, v, faces in (('near', near[0]['v'], near[0]['t']), ('far', mesh.v, mesh.t)):
            a, b, c = pavement_samples(base, v, faces, width).T
            count = contact = 0
            low, high, where = math.inf, -math.inf, None
            for start in range(0, len(entries[base]), 32):
                u, w, h, cs, sn, scale = np.asarray(entries[base][start:start + 32]).T[:, :, None]
                x, y, z = u + cs*a + sn*b, w + cs*b - sn*a, h + scale*c
                keep = (y <= -terrain.coast_north) & (y >= terrain.coast_north)
                diff = z[keep] - surface_z(terrain, x[keep], y[keep])
                count += len(diff)
                high = max(high, float(diff.max()))
                contact += np.count_nonzero(diff <= 0)
                if diff.min() < low:
                    i = diff.argmin()
                    low, where = diff[i], (x[keep][i], y[keep][i], z[keep][i])
            yield base, detail, count, int(contact), float(low), high, tuple(round(float(p), 1) for p in where)


def verify_detail(terrain, folder):
    """Check actual vertices and the morph target, all rings under the road."""
    count = 0
    for level in (4, 8, 16):
        start = terrain.coast_north // (level * atlas.CELL) * level
        for y in range(start, -start, level):
            for x in (-level, 0):
                view = terrain.detail(level, x, y)
                if not view:
                    raise ValueError('Missing refinement at the carriageway')
                args = terrain.r, level, x, y
                mesh, day, _ = horizon.filenames(*args)
                raw = (folder / mesh.relative_to(DATA)).read_bytes()
                if raw != horizon.layer(terrain, level, x, y):
                    raise ValueError(f'Stale terrain tile {mesh.name}')
                length = len(str(day.relative_to(DATA)))
                water = horizon.distant_water.table(terrain, level, x, y)
                _, _, addresses, base = horizon.template(length, view, water)
                vertices = np.frombuffer(raw, dtype='<f4', count=base*3, offset=addresses[5]).reshape(-1, 3)
                morph = np.frombuffer(raw, dtype='<f4', count=base, offset=addresses[4])
                a = vertices[:, 0] + x * atlas.CELL
                b = vertices[:, 1] + y * atlas.CELL
                lane = (abs(a) <= atlas.CELL) & (abs(b) <= -terrain.coast_north)
                owned = (atlas.CELL // atlas.GAP + 1) * len(np.unique(b[lane]))
                if (lane.sum() != owned or not np.array_equal(morph[lane], vertices[lane, 2])
                        or not np.array_equal(vertices[lane, 2], surface_z(terrain, a[lane], b[lane]))):
                    raise ValueError(f'Unmatched terrain samples or morph target {mesh.name}')
                count += int(lane.sum())
    return count
