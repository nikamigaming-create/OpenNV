"""Shapes of the game's models, and files out of its archives."""
import io
import mmap
import struct
import time
import zlib
import numpy as np

time.clock=time.perf_counter          # PyFFI still asks for it, Python no longer has it


def local(o):
    m = np.eye(4); r = o.rotation; t = o.translation
    m[:3, :3] = np.array([[r.m_11, r.m_12, r.m_13], [r.m_21, r.m_22, r.m_23], [r.m_31, r.m_32, r.m_33]]) * o.scale
    m[3, :3] = t.x, t.y, t.z
    return m


def read(path, bones=None):
    """Every visible shape in a NIF as world-space arrays.

    bones holds the player skeleton the game poses characters on, so heads,
    hands and head-mounted parts sit where they do in play.
    """
    with open(path, 'rb') as f:
        return read_stream(f, bones)


def sound(raw):
    """A model file as the reader wants it.

    How many sets of picture corners a shape has is one bit in these games. Some tools left rubbish in the bits beside it, and
    the reader takes those for a number and runs off the end of the file (the solar tower of HELIOS One).
    """
    at = raw.index(b'\n') + 1
    if raw[at:at + 4] != bytes((7, 0, 2, 20)):
        return raw
    blocks, = struct.unpack_from('<I', raw, at + 9)
    at += 17
    for _ in range(3):
        at += 1 + raw[at]
    many, = struct.unpack_from('<H', raw, at)
    at += 2
    kinds = []
    for _ in range(many):
        long, = struct.unpack_from('<I', raw, at)
        kinds.append(raw[at + 4:at + 4 + long])
        at += 4 + long
    which = struct.unpack_from(f'<{blocks}H', raw, at)
    sizes = struct.unpack_from(f'<{blocks}I', raw, at + 2 * blocks)
    at += 6 * blocks
    names, = struct.unpack_from('<I', raw, at)
    at += 8
    for _ in range(names):
        at += 4 + struct.unpack_from('<I', raw, at)[0]
    at += 4 + 4 * struct.unpack_from('<I', raw, at)[0]
    out = bytearray(raw)
    for kind, size in zip(which, sizes):
        if kinds[kind & 0x7fff] in (b'NiTriShapeData', b'NiTriStripsData'):
            points, _, _, has = struct.unpack_from('<H3B', raw, at + 4)
            sets = at + 9 + 12 * points * has
            struct.pack_into('<H', out, sets, struct.unpack_from('<H', raw, sets)[0] & 0xf001)
        at += size
    return bytes(out)


def read_stream(stream, bones=None):
    """Read an open file or archive member without an extracted copy."""
    from pyffi.formats.nif import NifFormat as N
    data = N.Data()
    data.read(io.BytesIO(sound(stream.read())))
    world, shapes = {}, []

    def walk(o, parent, hidden):
        if not isinstance(o, N.NiAVObject):
            return
        m = local(o) @ parent
        name = o.name.decode('latin1')
        world[id(o)] = m
        if bones is not None and not isinstance(o, N.NiGeometry):
            world[id(o)] = bones.get(name, m)
        hidden = hidden or bool(o.flags & 1)
        if isinstance(o, (N.NiTriShape, N.NiTriStrips)) and o.data and o.data.num_vertices:
            shapes.append((o, m, hidden, name))
        for c in getattr(o, 'children', []):
            walk(c, m, hidden)
    rigid = bones and not any(isinstance(b, N.NiSkinInstance) for r in data.roots for b in r.tree())
    for root in data.roots:
        walk(root, bones['Bip01 Head'] if rigid else np.eye(4), False)
    out = []
    for o, m, hidden, name in shapes:
        d = o.data
        v = np.array([(p.x, p.y, p.z) for p in d.vertices], float)
        n = np.array([(p.x, p.y, p.z) for p in d.normals], float) if d.has_normals else None
        t = np.array(d.get_triangles(), np.uint32).reshape(-1, 3)
        t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
        if not len(t):
            continue
        skin = o.skin_instance
        if skin and skin.data:
            pos = np.zeros_like(v); nor = np.zeros_like(v); total = np.zeros(len(v))
            for bone, bd in zip(skin.bones, skin.data.bone_list):
                if bone is None:
                    continue
                k = local(type('T', (), dict(rotation=bd.skin_transform.rotation if hasattr(bd, 'skin_transform') else bd.rotation,
                                             translation=bd.skin_transform.translation if hasattr(bd, 'skin_transform') else bd.translation,
                                             scale=bd.skin_transform.scale if hasattr(bd, 'skin_transform') else bd.scale))) @ world.get(id(bone), np.eye(4))
                idx = np.array([w.index for w in bd.vertex_weights], int); wt = np.array([w.weight for w in bd.vertex_weights], float)
                if not len(idx):
                    continue
                pos[idx] += (v[idx] @ k[:3, :3] + k[3, :3]) * wt[:, None]; total[idx] += wt
                if n is not None:
                    nor[idx] += (n[idx] @ k[:3, :3]) * wt[:, None]
            ok = total > 1e-4
            pos[ok] /= total[ok, None]; pos[~ok] = v[~ok] @ m[:3, :3] + m[3, :3]
            v = pos; n = nor if n is not None else None
        else:
            v = v @ m[:3, :3] + m[3, :3]
            n = n @ m[:3, :3] if n is not None else None
        if n is not None:
            length = np.linalg.norm(n, axis=1, keepdims=True); n = np.where(length > 1e-6, n / np.maximum(length, 1e-6), [0, 0, 1])
        uv = np.array([(p.u, p.v) for p in d.uv_sets[0]], float) if len(d.uv_sets) else None
        col = np.array([(c.r, c.g, c.b, c.a) for c in d.vertex_colors], float) if d.has_vertex_colors else None
        mat = dict(tex=[], unlit=False, blend=False, cutoff=None, emissive=(0, 0, 0), alpha=1., double=False, shader=False, spec=True, vcol=True, valpha=False)
        for p in o.properties:
            if p is None:
                continue
            kind = type(p).__name__
            if kind == 'NiMaterialProperty':
                mat['emissive'] = (p.emissive_color.r, p.emissive_color.g, p.emissive_color.b); mat['alpha'] = p.alpha
                mat['name'] = p.name.decode('latin1')
            elif kind == 'NiAlphaProperty':
                mat['blend'] = bool(p.flags & 1); mat['additive'] = bool(p.flags & 1) and ((p.flags >> 5) & 15) == 0
                mat['cutoff'] = p.threshold / 255 if p.flags & 512 else None
            elif kind == 'NiStencilProperty':
                mat['double'] = True
            elif kind == 'NiTexturingProperty' and p.has_base_texture and p.base_texture.source:
                mat['shader'] = True; mat['tex'] = [p.base_texture.source.file_name.decode('latin1')]
            elif hasattr(p, 'texture_set') and p.texture_set:
                mat['shader'] = True; mat['tex'] = [x.decode('latin1') for x in p.texture_set.textures]
                mat['valpha'] = bool(getattr(p.shader_flags, 'sf_vertex_alpha', 0))
                mat['env'] = bool(getattr(p.shader_flags, 'sf_environment_mapping', 0))
            elif isinstance(getattr(p, 'file_name', None), bytes):
                mat['shader'] = True; mat['unlit'] = True; mat['tex'] = [p.file_name.decode('latin1')]; mat['valpha'] = True
        raw = np.array([(p.x, p.y, p.z) for p in d.vertices], float), np.array([(p.x, p.y, p.z) for p in d.normals], float)
        out.append(dict(name=name, hidden=hidden, raw=raw, v=v, n=n, t=t, uv=uv, col=col, mat=mat))
    return out


def norm(p):
    p = p.lower().replace('/', '\\').strip('\\\0 ')
    if p and not p.startswith('textures\\'):
        i = p.find('textures\\'); p = p[i:] if i >= 0 else 'textures\\' + p
    return p


def archives(want, order):
    """The wanted files out of the player's own game archives. The later archive wins."""
    found = {}
    for path in order:
        if not path.exists():
            continue
        with path.open('rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as d:
            _, _, off, flags, nf, _, _, names_len, _ = struct.unpack_from('<4sIIIIIIII', d, 0)
            pos = off + nf * 16; recs = []
            for c in [struct.unpack_from('<QII', d, off + k * 16)[1] for k in range(nf)]:
                ln = d[pos]; folder = d[pos + 1:pos + ln].decode('latin1').lower(); pos += 1 + ln
                for _ in range(c):
                    _, size, start = struct.unpack_from('<QII', d, pos); pos += 16; recs.append((folder, size, start))
            for (folder, size, start), nm in zip(recs, d[pos:pos + names_len].split(b'\0')):
                full = folder + '\\' + nm.decode('latin1').lower()
                if full in want:
                    raw = d[start:start + (size & 0x3fffffff)]
                    if flags & 0x100:
                        raw = raw[1 + raw[0]:]
                    if bool(flags & 4) ^ bool(size & 0x40000000):
                        raw = zlib.decompress(raw[4:])
                    found[full] = raw
    return found
