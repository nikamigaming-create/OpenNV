"""Offline contact checks on the actual visible road-car triangles.

Two bounding boxes meeting is not sufficient evidence of a mount. Test the
surface triangles of the imported pieces, keeping UV seams and thin plates.
A connected assembly is necessary, but says nothing about its strength.
"""
from dataclasses import dataclass

import numpy as np


def dot(a, b):
    return np.einsum('...i,...i->...', a, b)


def ratio(a, b):
    return np.divide(a, b, out=np.zeros_like(a), where=np.abs(b) > 1e-12)


def edges(f):
    return np.roll(f, -1, axis=1) - f


def separated(points, faces, gap):
    """Return false for an edge crossing the face or a vertex over its interior."""
    a = faces[:, 0]
    e = edges(faces)
    n = np.cross(e[:, 0], -e[:, 2])
    d = dot(points - a[:, None], n[:, None])
    step = np.roll(d, -1, axis=1) - d
    t = ratio(-d, step)
    crossing = (np.abs(step) > 1e-12) & (0 <= t) & (t <= 1)
    near = d * d <= (gap * gap + 1e-10) * dot(n, n)[:, None]
    for mask, probes in ((crossing, points + t[:, :, None] * edges(points)), (near, points)):
        mask = mask & (dot(n, n)[:, None] > 1e-12)
        if not np.any(mask):
            continue
        for j in range(3):
            inside = np.cross(n, e[:, j])
            mask &= dot(inside[:, None], probes - faces[:, j:j + 1]) >= -1e-8
        if np.any(mask):
            return False
    return True


def close_edges(a, b, gap):
    # Closest points of two line segments. When the unconstrained optimum
    # lies outside the segments, the closest pair includes an endpoint.
    u = edges(a)[:, :, None]
    v = edges(b)[:, None]
    w = a[:, :, None] - b[:, None]
    uu, vv, uv, uw, vw = dot(u, u), dot(v, v), dot(u, v), dot(u, w), dot(v, w)
    det = uu * vv - uv * uv
    s = ratio(uv * vw - vv * uw, det)
    t = ratio(uu * vw - uv * uw, det)
    interior = (det > 1e-12) & (0 <= s) & (s <= 1) & (0 <= t) & (t <= 1)
    for valid, diff in ((interior, w + u * s[..., None] - v * t[..., None]),
                        (True, w + u * ratio(-uw, uu).clip(0, 1)[..., None]),
                        (True, w - v * ratio(vw, vv).clip(0, 1)[..., None])):
        if np.any(valid & (dot(diff, diff) <= gap * gap + 1e-10)):
            return True
    return False


@dataclass(eq=False)
class Surface:
    label: str
    faces: np.ndarray

    def __post_init__(self):
        self.faces = np.asarray(self.faces, dtype=float)
        if (self.faces.ndim != 3 or self.faces.shape[1:] != (3, 3) or not len(self.faces)
                or not np.isfinite(self.faces).all()):
            raise ValueError('Expected finite triangles')
        self.lo = self.faces.min(1)
        self.hi = self.faces.max(1)
        self.lower = self.lo.min(0)
        self.upper = self.hi.max(0)

    def candidates(self, low, high):
        return np.flatnonzero(np.all((self.lo <= high) & (self.hi >= low), axis=1))

    def touches(self, other, gap=0.):
        if gap < 0 or not np.isfinite(gap):
            raise ValueError('Invalid contact tolerance')
        lo = np.maximum(self.lower, other.lower)
        hi = np.minimum(self.upper, other.upper)
        if np.any(lo > hi + gap):
            return False
        a = self.candidates(lo - gap, hi + gap)
        b = other.candidates(lo - gap, hi + gap)
        for i in range(0, len(a), 64):
            subset = a[i:i + 64]
            for j in range(0, len(b), 512):
                target = b[j:j + 512]
                x, y = np.nonzero(np.all((self.lo[subset, None] <= other.hi[target] + gap) &
                                         (other.lo[target] <= self.hi[subset, None] + gap), axis=2))
                for k in range(0, len(x), 512):
                    f = self.faces[subset[x[k:k + 512]]]
                    g = other.faces[target[y[k:k + 512]]]
                    if not separated(f, g, gap) or not separated(g, f, gap) or close_edges(f, g, gap):
                        return True
        return False


def surfaces(rig):
    """Use the fitted mesh of each joint, in vehicle space at rest."""
    moving = {key: iter(enumerate(group)) for key, (_, group) in rig.joints.items()}
    static = iter(rig.fixed)
    for i, receipt in enumerate(rig.receipt):
        joint = receipt['joint']
        if joint:
            index, mesh = next(moving[joint])
            if (f'{joint}:{index}' not in rig.unfitted) != receipt['fitted']:
                raise ValueError('Visible and declared loadout differ')
            if not receipt['fitted']:
                continue
            translation = rig.joints[joint][0]
        else:
            mesh = next(static)
            translation = 0.
        yield Surface(f"{i} {receipt['shape']}", mesh.v[mesh.t] + translation)


def disconnected(pieces, gap=0.):
    """Return the pieces outside the connected component of the first mesh."""
    pending = list(pieces)
    if not pending:
        raise ValueError('Missing chassis')
    active = [pending.pop(0)]
    while active:
        owner = active.pop()
        for candidate in pending[:]:
            if owner.touches(candidate, gap):
                active.append(candidate)
                pending.remove(candidate)
    return pending


def tire_clearance(rig, angles=(-26., -13., 0., 13., 26.), travel=(-16., 0., 12.)):
    """Test the actual tread in a grid of steering and suspension positions.

    Ignore the rotating rim and intended axle-to-hub contacts. The outer
    tread must clear all fixed geometry including the bumper and exhaust.
    This is a discrete sample, not a continuous swept-volume proof.
    """
    body = [Surface(f"{i} {data['shape']}", mesh.v[mesh.t])
            for i, (mesh, data) in enumerate(zip(rig.fixed, (r for r in rig.receipt if not r['joint']), strict=True))]
    for key, angle, z, tread in swept_tires(rig, angles, travel):
        for part in body:
            if tread.touches(part):
                yield key, angle, z, part.label


def rolling_parts(rig, key):
    """Require one matched tire and rim, with a spindle on sprung pickup hubs."""
    from . import pickup
    records = [r for r in rig.receipt if r['joint'] == key]
    _, parts = rig.joints[key]
    fitted = [(r, m) for i, (r, m) in enumerate(zip(records, parts, strict=True))
              if f'{key}:{i}' not in rig.unfitted]
    if (len(fitted) not in (2, 3) or fitted[0][0]['shape'] not in ('Tire03:0', 'Tire04:0', 'Object08:2')
            or fitted[1][0]['shape'] != 'AutoWheel01:7'):
        raise ValueError(f'Expected one tire and rim at {key}')
    if len(fitted) == 3:
        link = fitted[2][0]
        if not link.get('spindle') or link['mesh'] != pickup.TRUCK or link['triangles'] != 8:
            raise ValueError(f'Unexpected rotating part at {key}')
    return [part for _, part in fitted]


def swept_tires(rig, angles=(-26., -13., 0., 13., 26.), travel=(-16., 0., 12.)):
    """The same fitted tires in the same poses for the whole garage."""
    from .salvage import rotation
    for key in ('FrontL', 'FrontR', 'RearL', 'RearR'):
        pivot, _ = rig.joints[key]
        tire = rolling_parts(rig, key)[0]
        for angle in angles if key.startswith('Front') else (0.,):
            v = tire.v @ rotation('z', angle) + pivot
            for z in travel:
                tread = Surface(key, v[tire.t] + (0., 0., z))
                yield key, angle, z, tread
