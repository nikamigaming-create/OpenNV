"""What stops people in Fallout 4: triangles out of the Havok package a `bhkPhysicsSystem` holds.

Written from published descriptions of the layout (OFFSETS.md names them) and checked against the drawn shapes.
Lengths in the package are Havok's. One of them is 69.99125 units of the game.
"""
import struct
from collections import Counter

import numpy as np

UNIT = 69.99125
MAGIC = bytes.fromhex('57e0e05710c0c010')


def turn(q):
    """Rows of a quaternion x y z w, for points on the left: p @ turn(q)."""
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w)],
                     [2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w)],
                     [2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)]])


def hull(points):
    """The convex skin of a few points. It begins as a flat two-sided triangle and grows round every point that is still outside."""
    p = np.unique(np.asarray(points, float), axis=0)
    if len(p) < 3:
        return None
    a = np.argmax(np.linalg.norm(p - p[0], axis=1))
    b = np.argmax(np.linalg.norm(p - p[a], axis=1))
    area = np.linalg.norm(np.cross(p - p[a], p[b] - p[a]), axis=1)
    c, size = np.argmax(area), np.linalg.norm(p[b] - p[a])
    if area[c] <= 1e-9 * size * size:
        return None                             # a line: nothing to stand on
    middle = np.cross(p[b] - p[a], p[c] - p[a])
    height = (p - p[a]) @ middle
    order = np.argsort(-np.abs(height))         # the point that stands out most makes it a solid
    faces, slack = [(a, b, c), (a, c, b)], 1e-7 * size
    for one in order:
        t = np.array(faces)
        way = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
        out = np.einsum('ij,ij->i', way, p[one] - p[t[:, 0]]) > slack * np.maximum(np.linalg.norm(way, axis=1), 1e-12)
        if not out.any():
            continue
        seen = {(x, y) for f in t[out].tolist() for x, y in zip(f, f[1:] + f[:1])}
        faces = [tuple(f) for f in t[~out].tolist()] + [(x, y, one) for x, y in seen if (y, x) not in seen]
    if len(faces) == 2:                         # flat: a sheet with two sides, round its middle
        across = p[b] - p[a]
        flat = p - p.mean(0)
        ring = np.argsort(np.arctan2(flat @ np.cross(middle, across) / np.linalg.norm(middle), flat @ across))
        faces = [f for x, y in zip(ring[1:], ring[2:]) for f in ((ring[0], x, y), (ring[0], y, x))]
    return p, np.array(faces)


def ball(centre, radius):
    p = np.array([[x, y, z] for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if x or y or z], float)
    return np.asarray(centre) + p / np.linalg.norm(p, axis=1, keepdims=True) * radius


class Package:
    """One Havok package. ``bodies`` are (shape, layer, place, turn)."""

    def __init__(self, raw):
        self.raw, self.unread = raw, Counter()
        if raw[:8] != MAGIC or raw[16:20] != b'\x08\x01\x00\x01':
            raise ValueError('No Havok package of Fallout 4')
        sections, self.links, self.kinds = [struct.unpack_from('<7I', raw, 0x40 + 0x40 * i + 0x14) for i in range(3)], {}, {}
        names, base = sections[0][0], sections[2][0]
        self.base, (_, near, far, kinds, end, _, _) = base, sections[2]
        for at in range(near, far - 7, 8):
            a, b = struct.unpack_from('<II', raw, base + at)
            if a != 0xffffffff:
                self.links[a] = b
        for at in range(far, kinds - 11, 12):
            a, _, b = struct.unpack_from('<III', raw, base + at)
            if a != 0xffffffff:
                self.links[a] = b
        for at in range(kinds, end - 11, 12):
            a, _, b = struct.unpack_from('<III', raw, base + at)
            if a != 0xffffffff:
                self.kinds[a] = raw[names + b:raw.index(b'\0', names + b)].decode()
        self.system = next(a for a, k in self.kinds.items() if k == 'hknpPhysicsSystemData')
        at, count = self.list(self.system + 0x40)
        self.bodies = []
        for i in range(count):
            b = at + 0x60 * i
            self.bodies.append((self.links.get(b), self.read('<I', b + 0x14)[0] & 0x7f, self.read('<3f', b + 0x30), self.read('<4f', b + 0x40)))

    def read(self, form, at):
        return struct.unpack_from(form, self.raw, self.base + at)

    def list(self, at):
        return self.links.get(at, 0), self.read('<I', at + 8)[0]

    def rows(self, at, kind, width=1):
        start, count = self.list(at)
        return np.frombuffer(self.raw, kind, count * width, self.base + start).reshape(-1, width) if count else np.empty((0, width), kind)

    def pieces(self, shape):
        """(points, triangles) of a shape and of everything in it, in Havok's lengths."""
        kind = self.kinds.get(shape)
        if kind == 'hknpCompressedMeshShape':
            yield from self.mesh(self.links[shape + 0x60], self.read('<f', shape + 0x14)[0])
        elif kind in ('hknpConvexPolytopeShape', 'hknpConvexShape'):
            yield self.polytope(shape)
        elif kind in ('hknpSphereShape', 'hknpCapsuleShape'):
            radius, = self.read('<f', shape + 0x14)
            ends = [self.read('<3f', shape + 0x40)] if kind == 'hknpSphereShape' else [self.read('<3f', shape + a) for a in (0x50, 0x60)]
            yield hull(np.concatenate([ball(e, radius) for e in ends]))
        elif kind == 'hknpScaledConvexShape':
            scale, move = self.read('<3f', shape + 0x40), self.read('<3f', shape + 0x50)
            for v, t in filter(None, self.pieces(self.links[shape + 0x30])):
                yield v * scale + move, t
        elif kind in ('hknpDynamicCompoundShape', 'hknpStaticCompoundShape'):
            at, count = self.list(shape + 0x60)
            for i in range(count):
                b = at + 0x80 * i
                inner = self.links.get(b + 0x50)
                if inner is None:               # an empty place in the list
                    continue
                m = np.array(self.read('<16f', b)).reshape(4, 4)
                scale = self.read('<3f', b + 0x40)
                for v, t in filter(None, self.pieces(inner)):
                    yield v * scale @ m[:3, :3] + m[3, :3], t
        else:
            self.unread[kind or 'nothing'] += 1

    def near(self, at, kind, width=1):
        """A list that is stored close by: its length, and how far from here it begins."""
        count, offset = self.read('<HH', at)
        return np.frombuffer(self.raw, kind, count * width, self.base + at + offset).reshape(-1, width)

    def polytope(self, shape):
        points = self.near(shape + 0x30, '<f4', 4)[:, :3]
        if self.kinds[shape] == 'hknpConvexShape':
            return hull(points)
        rings, corners = self.near(shape + 0x44, 'u1', 4).astype(int), self.near(shape + 0x48, 'u1')[:, 0].astype(int)
        faces = []
        for low, high, many, _ in rings:
            ring = corners[low + 256 * high:][:many]
            faces += [(ring[0], a, b) for a, b in zip(ring[1:], ring[2:])]
        return points, np.array(faces)

    def boxes(self, section):
        """The box of every primitive in a section, out of its search tree. Each step takes a little off the box of the step before."""
        nodes, found = self.rows(section, 'u1', 4).astype(int), {}
        ahead = [(0, np.array(self.read('<3f', section + 0x10)), np.array(self.read('<3f', section + 0x20)))]
        while ahead:
            i, low, high = ahead.pop()
            sides, more = nodes[i, :3], nodes[i, 3]
            part = (high - low) / 226
            low, high = low + (sides >> 4) ** 2 * part, high - (sides & 15) ** 2 * part
            if more & 1:
                ahead += [(i + 1, low, high), (i + (more & 0xfe), low, high)]
            else:
                found[more >> 1] = low, high
        return found

    def mesh(self, data, radius):
        low, high = np.array(self.read('<3f', data + 0x20)), np.array(self.read('<3f', data + 0x30))
        fours, extra = self.rows(data + 0x60, 'u1', 4).astype(int), self.rows(data + 0x70, '<u2')[:, 0].astype(int)
        packed, shared = self.rows(data + 0x80, '<u4')[:, 0], self.rows(data + 0x90, '<u8')[:, 0]
        cut = lambda p, bits: np.c_[p & (1 << bits[0]) - 1, p >> bits[0] & (1 << bits[1]) - 1, p >> bits[0] + bits[1]].astype(float)
        wide = cut(shared, (21, 21, 22)) / ((1 << 21) - 1, (1 << 21) - 1, (1 << 22) - 1) * (high - low) + low
        halves = shared.view('<u4') if len(shared) else np.empty(0, '<u4')
        at, count = self.list(data + 0x50)
        for i in range(count):
            s = at + 0x60 * i
            place, first = np.array(self.read('<6f', s + 0x30)), self.read('<I', s + 0x48)[0]
            links, prims, own = self.read('<I', s + 0x4c)[0] >> 8, self.read('<I', s + 0x50)[0], self.read('<B', s + 0x58)[0]
            points = cut(packed[first:first + own], (11, 11, 10)) * place[3:] + place[:3]
            rows = fours[prims >> 8:(prims >> 8) + (prims & 255)]
            empty = (rows == (0xde, 0xad, 0xde, 0xad)).all(1)
            round_ = (rows[:, 1] == rows[:, 2]) & (rows[:, 2] == rows[:, 3]) & ~empty
            flat = rows[~round_ & ~empty]
            if len(flat):
                far = np.unique(flat[flat >= own])
                numbers = np.full(256, -1)
                numbers[:own] = np.arange(own)
                numbers[far] = own + np.arange(len(far))
                v = np.concatenate([points, wide[extra[links + far - own]]]) if len(far) else points
                q = numbers[flat]
                yield v, np.concatenate([q[:, :3], q[flat[:, 2] != flat[:, 3]][:, [0, 2, 3]]])
            boxes = self.boxes(s) if round_.any() else {}
            for number, a in zip(np.flatnonzero(round_), rows[round_][:, 0]):
                low_, high_ = boxes[number]
                head = links + a - own
                many, kind, start = extra[head] >> 8, extra[head] & 255, extra[head + 1]
                thick = struct.unpack('<f', struct.pack('<I', int(extra[head + 2]) << 16))[0] if kind & 0x40 else radius
                p = cut(halves[start * 2:start * 2 + many], (11, 11, 10)) / (2047, 2047, 1023) * (high_ - low_) + low_
                yield hull(np.concatenate([ball(e, thick) for e in p]) if kind in (0x50, 0x51) else p)

    def triangles(self, body, own_place=False):
        """All triangles of one body in units of the game, and its layer."""
        shape, layer, place, way = self.bodies[body]
        v, t, base = [], [], 0
        for points, faces in filter(None, self.pieces(shape)) if shape is not None else ():
            v.append(points)
            t.append(faces + base)
            base += len(points)
        if not v:
            return np.empty((0, 3)), np.empty((0, 3), int), layer
        v = np.concatenate(v)
        if own_place:
            v = v @ turn(way) + place
        return v * UNIT, np.concatenate(t), layer
