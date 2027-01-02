"""Fallout 4's models: what is drawn, what Bethesda merged, and what is solid. All in units of the game, as rows of numbers."""
import struct
from dataclasses import dataclass, field

import numpy as np

from .owned import text
from .solid import Package

DRAWN = {'BSTriShape', 'BSSubIndexTriShape', 'BSMeshLODTriShape', 'BSLODTriShape', 'BSDynamicTriShape'}
FADES = 8                                                    # in the first word of flags of a surface
MERGED = 'BSPackedCombinedSharedGeomDataExtra'
FULL, COLOURED, NORMALS, TANGENTS, HELD = 1 << 54, 1 << 49, 1 << 47, 1 << 48, 1 << 50


@dataclass
class Shape:
    v: np.ndarray
    n: np.ndarray
    uv: np.ndarray
    c: np.ndarray | None
    t: np.ndarray
    material: str
    textures: tuple = ()
    blend: tuple | None = None                  # flags and threshold of an NiAlphaProperty
    row: float | None = None                    # the row of its colour ramp, where a merged piece names one
    name: str = ''
    bones: tuple = ()                           # on a person: the bones that hold it, by name
    hold: np.ndarray | None = None              # and how much of each point each of them holds
    seats: tuple = ()                           # for each bone the way from the shape's own places to places seen from the bone
    slots: np.ndarray | None = None             # for each triangle the slot of the body that it lies in, as clothes count them: 30 is the top of the hair


@dataclass
class Model:
    drawn: list = field(default_factory=list)
    solid: list = field(default_factory=list)   # (points, triangles, layer)
    unread: dict = field(default_factory=dict)


class Nif:
    """The blocks of one file and the few of them that matter here."""

    def __init__(self, raw):
        self.raw, at = raw, raw.index(b'\n') + 1
        version, _, _, count, self.stream = struct.unpack_from('<IBIII', raw, at)
        if version != 0x14020007 or self.stream not in (100, 130):
            raise ValueError(f'Unknown model {version:x} {self.stream}')
        at += 17
        for _ in range(4 if self.stream == 130 else 3):
            at += 1 + raw[at]
        kinds, = struct.unpack_from('<H', raw, at)
        at += 2
        names = []
        for _ in range(kinds):
            size, = struct.unpack_from('<I', raw, at)
            names.append(raw[at + 4:at + 4 + size].decode())
            at += 4 + size
        self.kinds = [names[i & 0x7fff] for i in struct.unpack_from(f'<{count}H', raw, at)]
        at += 2 * count
        sizes = struct.unpack_from(f'<{count}I', raw, at)
        at += 4 * count
        many, _ = struct.unpack_from('<II', raw, at)
        at += 8
        self.strings = []
        for _ in range(many):
            size, = struct.unpack_from('<I', raw, at)
            self.strings.append(raw[at + 4:at + 4 + size].decode('cp1252'))
            at += 4 + size
        groups, = struct.unpack_from('<I', raw, at)
        at += 4 + 4 * groups
        self.at = np.cumsum([at, *sizes]).tolist()

    def u(self, form, at):
        return struct.unpack_from('<' + form, self.raw, at)

    def links(self, at):
        many, = self.u('I', at)
        return self.u(f'{many}i', at + 4), at + 4 + 4 * many

    def object(self, i):
        """Name, extra data, whether it is hidden, its own matrix, its collision, and where the rest begins."""
        name, = self.u('i', self.at[i])
        extra, at = self.links(self.at[i] + 4)
        _, flags = self.u('iI', at)
        n = self.u('13f', at + 8)
        m = np.eye(4)
        m[:3, :3] = np.array(n[3:12]).reshape(3, 3).T * n[12]
        m[3, :3] = n[:3]
        return self.strings[name] if name >= 0 else '', extra, bool(flags & 1), m, self.u('i', at + 60)[0], at + 64

    def shader(self, i):
        """The material's name and the pictures it falls back on."""
        if i < 0 or self.kinds[i] not in ('BSLightingShaderProperty', 'BSEffectShaderProperty'):
            return '', ()
        at = self.at[i]
        lit = self.kinds[i] == 'BSLightingShaderProperty'
        name, = self.u('i', at + 4 * (lit and self.stream == 100))
        for start in (at, at + 4):              # the kind of shader stands before the name in some files
            number, = self.u('i', start)
            if 0 <= number < len(self.strings) and self.strings[number].lower().endswith(('.bgsm', '.bgem')):
                return self.strings[number], ()
        if not lit:
            return '', ()
        _, after = self.links(at + 8)
        put, = self.u('i', after + 28)
        if not 0 <= put < len(self.kinds) or self.kinds[put] != 'BSShaderTextureSet':
            return '', ()
        many, = self.u('I', self.at[put])
        pictures, a = [], self.at[put] + 4
        for _ in range(many):
            size, = self.u('I', a)
            pictures.append(text(self.raw[a + 4:a + 4 + size]))
            a += 4 + size
        return '', tuple(pictures)

    def fades(self, i):
        """Whether the corners' alpha makes a surface fade. Grass keeps its wind there, and much else a number that nothing uses."""
        if i < 0 or self.kinds[i] != 'BSLightingShaderProperty':
            return True
        _, after = self.links(self.at[i] + 8)
        return bool(self.u('I', after + 4)[0] & FADES)

    def alpha(self, i):
        if i < 0:
            return None
        _, after = self.links(self.at[i] + 4)
        return self.u('HB', after + 4)


def opaque(colours):
    return None if colours is None else np.column_stack([colours[:, :3], np.ones(len(colours), colours.dtype)])


def held(raw, count, layout, stride, half, bones):
    """How much of each point each bone holds: four shares and four numbers of bones in every corner."""
    at = (layout >> 28 & 15) * 4 - (8 if half and layout & FULL else 0)
    rows = np.frombuffer(raw, 'u1', count * stride).reshape(count, stride)[:, at:at + 12].copy()
    hold = np.zeros((count, bones))
    np.add.at(hold, (np.arange(count)[:, None], rows[:, 8:]), rows[:, :8].copy().view('<f2').astype(float))
    return hold


def seats(f, skin):
    """Where the shape lies, seen from each of its bones."""
    data, = f.u('i', f.at[skin] + 4)
    count, = f.u('I', f.at[data])
    out = []
    for k in range(count):
        row = f.u('17f', f.at[data] + 4 + 68 * k)
        m = np.eye(4)
        m[:3, :3] = np.array(row[4:13]).reshape(3, 3).T * row[16]
        m[3, :3] = row[13:16]
        out.append(m)
    return tuple(out)


def slots(f, at, faces):
    """The slot that each triangle lies in. A hat takes away what lies in a slot that it covers."""
    _, many, every = f.u('3I', at)
    at += 12
    spans = []
    for _ in range(many):
        start, count, _, below = f.u('4I', at)
        at += 16
        spans.append((start, count))
        for _ in range(below):
            spans.append(f.u('2I', at))
            at += 16
    out = np.zeros(faces, int)
    if many >= every:
        return out
    at += 8 + 4 * many
    for start, count in spans:
        slot, _, cuts = f.u('3I', at)
        at += 12 + 4 * cuts
        out[start // 3:start // 3 + count] = slot
    return out


def corners(raw, count, layout, stride, half):
    """Points, normals, places in the picture and colours out of packed corners."""
    rows = np.frombuffer(raw, 'u1', count * stride).reshape(count, stride)
    part = lambda at, kind, many: rows[:, at:at + many * np.dtype(kind).itemsize].copy().view(kind).astype('f4')
    place = lambda shift: (layout >> shift & 15) * 4 - (8 if half and layout & FULL else 0)
    v = part(0, '<f2', 3) if half else part(0, '<f4', 3)
    uv = part(place(8), '<f2', 2) if layout >> 8 & 15 else np.zeros((count, 2), 'f4')
    n = part(place(16), 'u1', 3) / 127.5 - 1 if layout & NORMALS else np.tile(np.float32([0, 0, 1]), (count, 1))
    c = part(place(24), 'u1', 4) / 255 if layout & COLOURED else None
    return v, n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6), uv, c


def placed(m, v, n):
    way = m[:3, :3] / max(1e-9, np.linalg.norm(m[0, :3]))
    return v @ m[:3, :3] + m[3, :3], n @ way


def read(raw, shared=None):
    """One model. ``shared`` gives the merged geometry, by the number that the model names it with."""
    f, model = Nif(raw), Model()
    packages, seen = {}, set()

    def merged(i, material, pictures, blend, fades):
        at = f.at[i] + 4
        _, _, _, _, _, count = f.u('QIIIII', at)
        at += 28
        homes = [f.u('II', at + 8 * k) for k in range(count)]
        at += 8 * count
        for whose, where in homes:
            many, _, *lods, places = f.u('9I', at)
            at += 36
            spots = [f.u('18f', at + 72 * k) for k in range(places)]
            at += 72 * places
            layout, = f.u('Q', at)
            at += 8
            stride = (layout & 15) * 4 - 8 * bool(layout & FULL)
            total = sum(lods[::2])
            blob = shared[whose].read(where, many * stride + total * 6)
            v, n, uv, c = corners(blob, many, layout, stride, True)
            c = c if fades else opaque(c)
            t = np.frombuffer(blob, '<u2', total * 3, many * stride).reshape(-1, 3).astype(int)
            for s in spots:
                own = np.eye(4)
                own[:3, :3] = np.array(s[1:10]).reshape(3, 3).T * s[13]
                own[3, :3] = s[10:13]
                p, q = placed(own, v, n)         # these places are the world's already
                model.drawn.append(Shape(p, q, uv, c, t, material, pictures, blend, s[0]))

    def walk(i, parent):
        if i < 0 or i in seen:
            return
        seen.add(i)
        kind = f.kinds[i]
        node = kind.endswith('Node')
        if not node and kind not in DRAWN:
            return
        name, extra, hidden, own, hit, at = f.object(i)
        m = own @ parent
        if hit >= 0 and f.kinds[hit] == 'bhkNPCollisionObject':
            _, _, system, body = f.u('iHii', f.at[hit])
            if system >= 0 and f.kinds[system] == 'bhkPhysicsSystem':
                if system not in packages:
                    size, = f.u('I', f.at[system])
                    packages[system] = Package(f.raw[f.at[system] + 4:f.at[system] + 4 + size])
                v, t, layer = packages[system].triangles(body)
                if len(t):
                    model.solid.append((v @ m[:3, :3] + m[3, :3], t, layer))
        if hidden or name.startswith('EditorMarker'):
            return
        if node:
            for child in f.links(at)[0]:
                walk(child, m)
            return
        _, _, _, _, skin, shader, alpha, layout = f.u('4fiiiQ', at)
        at += 36
        faces, = f.u('I' if f.stream == 130 else 'H', at)
        at += 4 if f.stream == 130 else 2
        many, size = f.u('HI', at)
        at += 6
        material, pictures = f.shader(shader)
        blend, fades = f.alpha(alpha), f.fades(shader)
        for e in extra:
            if e >= 0 and f.kinds[e] == MERGED:
                merged(e, material, pictures, blend, fades)
        if not size:
            return
        stride = (layout & 15) * 4
        half = f.stream == 130 and not layout & FULL
        v, n, uv, c = corners(f.raw[at:at + many * stride], many, layout, stride, half)
        c = c if fades else opaque(c)
        t = np.frombuffer(f.raw, '<u2', faces * 3, at + many * stride).reshape(-1, 3).astype(int)
        made = Shape(*placed(m, v, n), uv, c, t, material, pictures, blend, name=name)
        if skin >= 0 and layout & HELD:
            count, = f.u('I', f.at[skin] + 8)
            made.bones = tuple(f.object(b)[0] for b in f.u(f'{count}i', f.at[skin] + 12))
            made.hold = held(f.raw[at:at + many * stride], many, layout, stride, half, count)
            made.seats = seats(f, skin)
            if kind == 'BSSubIndexTriShape':
                made.slots = slots(f, at + size, faces)
        model.drawn.append(made)

    roots, = f.u('I', f.at[-1])
    for root in f.u(f'{roots}i', f.at[-1] + 4):
        walk(root, np.eye(4))
    for package in packages.values():
        for kind, count in package.unread.items():
            model.unread[kind] = model.unread.get(kind, 0) + count
    return model
