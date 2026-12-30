"""Geometric inspection of the two road surfaces against the matching LAND."""
from collections import defaultdict
import math

import numpy as np

from worlds import nif_shapes
from worlds.cinematic.crossing_assets import norm
from worlds.crosscountry import atlas, highway, horizon, pavement, route_shop
from worlds.crosscountry.native_horizon import PAVING
from worlds.crosscountry.records import DATA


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
                _, _, addresses, base = horizon.template(length, view)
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
