"""Every weapon of the owned Fallout 3 and New Vegas: its record, its model and its surfaces, read straight from the install. Nothing is stored."""
import glob, os, re, struct, zlib, math
STEAM = r'D:\SteamLibrary\steamapps\common'
GAMES = [('New Vegas', STEAM + r'\Fallout New Vegas\Data', ['FalloutNV.esm', 'DeadMoney.esm', 'HonestHearts.esm', 'OldWorldBlues.esm', 'LonesomeRoad.esm', 'GunRunnersArsenal.esm', 'CaravanPack.esm', 'ClassicPack.esm', 'MercenaryPack.esm', 'TribalPack.esm']),
    ('Fallout 3', STEAM + r'\Fallout 3 goty\Data', ['Fallout3.esm', 'Anchorage.esm', 'ThePitt.esm', 'BrokenSteel.esm', 'PointLookout.esm', 'Zeta.esm'])]
DLC = {'DeadMoney': 'Dead Money', 'HonestHearts': 'Honest Hearts', 'OldWorldBlues': 'Old World Blues', 'LonesomeRoad': 'Lonesome Road', 'GunRunnersArsenal': "Gun Runners' Arsenal", 'CaravanPack': 'Caravan Pack', 'ClassicPack': 'Classic Pack', 'MercenaryPack': 'Mercenary Pack', 'TribalPack': 'Tribal Pack', 'Anchorage': 'Operation: Anchorage', 'ThePitt': 'The Pitt', 'BrokenSteel': 'Broken Steel', 'PointLookout': 'Point Lookout', 'Zeta': 'Mothership Zeta'}
KIND = {0: 'Fist weapons', 1: 'Melee', 2: 'Melee', 3: 'Pistols', 4: 'Pistols', 5: 'Rifles and heavy guns', 6: 'Rifles and heavy guns', 7: 'Rifles and heavy guns', 8: 'Rifles and heavy guns', 9: 'Launchers', 10: 'Grenades and mines', 11: 'Grenades and mines', 12: 'Grenades and mines', 13: 'Thrown'}

class Archives:
    """One game's archives by path. Later add-ons win."""
    def __init__(self, data):
        self.data, self.where = data, {}
        first = lambda p: (0 if os.path.basename(p).startswith('Fallout') else 2 if os.path.basename(p) == 'Update.bsa' else 1, p)
        for path in sorted(glob.glob(data + r'\*.bsa'), key=first):
            if re.search('Voice|Sound', path): continue
            with open(path, 'rb') as d:
                m, v, off, fl, nf, nfi, lf, ln, ff = struct.unpack('<4s8I', d.read(36)); recs = [struct.unpack('<QII', d.read(16)) for _ in range(nf)]; fs = []
                for _, c, o in recs:
                    n = d.read(1)[0]; name = d.read(n)[:-1].decode('latin1'); block = d.read(16 * c); fs += [(name, *struct.unpack_from('<II', block, 16 * i + 8)) for i in range(c)]
                for (folder, size, at), name in zip(fs, d.read(ln).split(b'\0')): self.where[(folder + '/' + name.decode('latin1')).replace('\\', '/').lower()] = (path, fl, size, at)
    def read(self, name):
        name = name.replace('\\', '/').lower(); loose = os.path.join(self.data, name)
        if os.path.isfile(loose): return open(loose, 'rb').read()
        path, fl, size, at = self.where[name]
        with open(path, 'rb') as d: d.seek(at); b = d.read(size & 0x3fffffff)
        if fl & 0x100: b = b[1 + b[0]:]
        return zlib.decompress(b[4:]) if bool(fl & 4) ^ bool(size & 0x40000000) else b

def records(path, sig):
    with open(path, 'rb') as d:
        d.seek(4); size = struct.unpack('<I', d.read(4))[0]; d.seek(24 + size); end = os.path.getsize(path)
        while d.tell() < end:
            at = d.tell(); h = d.read(24); s, size, label = h[:4], struct.unpack_from('<I', h, 4)[0], h[8:12]
            if s == b'GRUP' and label == sig.encode():
                b = d.read(size - 24); p = 0
                while p < len(b):
                    t, n, fl, form = struct.unpack_from('<4sIII', b, p); body = b[p + 24:p + 24 + n]; p += 24 + n
                    if fl & 0x40000: body = zlib.decompressobj(-15).decompress(body[6:])
                    out, q, big = [], 0, 0
                    while q + 6 <= len(body):
                        name, m = struct.unpack_from('<4sH', body, q); q += 6
                        if name == b'XXXX': big = struct.unpack_from('<I', body, q)[0]; q += m; continue
                        m = big or m; big = 0; out.append((name.decode('latin1'), body[q:q + m])); q += m
                    yield form, fl, out
                return
            d.seek(at + size)

def masters(path):
    with open(path, 'rb') as d: d.seek(4); n = struct.unpack('<I', d.read(4))[0]; d.seek(24); b = d.read(n)
    p, out = 0, []
    while p < n:
        s, m = struct.unpack_from('<4sH', b, p)
        if s == b'MAST': out.append(b[p + 6:p + 5 + m].decode('latin1'))
        p += 6 + m
    return out

def listed():
    text = lambda b: b.split(b'\0')[0].decode('cp1252', 'replace')
    for game, data, plugins in GAMES:
        found = {}
        for plugin in plugins:
            path = os.path.join(data, plugin); own = masters(path) + [plugin]
            for form, flags, fields in records(path, 'WEAP'):
                key = (own[min(form >> 24, len(own) - 1)].lower(), form & 0xffffff); f = {}
                for k, v in fields: f.setdefault(k, v)
                found[key] = (own[min(form >> 24, len(own) - 1)], dict(f, source=plugin))
        for (home, form), (plugin, f) in found.items():
            if 'MODL' not in f or 'DNAM' not in f: continue
            d = f.get('DATA', b''); value, health, weight, damage, clip = struct.unpack_from('<iifhB', d) if len(d) >= 15 else (0, 0, 0, 0, 0)
            kind = f['DNAM'][0]
            yield dict(game=game, plugin=plugin, form=form, edid=text(f.get('EDID', b'')), name=text(f.get('FULL', b'')), path='meshes/' + text(f['MODL']).replace('\\', '/').lower(), kind=KIND.get(kind, 'Other'), type=kind, damage=damage, clip=clip, weight=round(weight, 2), value=value,
                source=f['source'], raw=f.get('MODS'), mods=[(k, 'meshes/' + text(v).replace('\\', '/').lower()) for k, v in f.items() if k.startswith('MWD')])

class Nif:
    """The visible shapes of a model: place, corners, normals, surface coordinates, triangles and pictures."""
    def __init__(self, b):
        self.b = b; p = b.index(b'\n') + 1; ver, end, user, count, bs = struct.unpack_from('<IBIII', b, p); p += 17
        for _ in range(3): p += 1 + b[p]
        n = struct.unpack_from('<H', b, p)[0]; p += 2; types = []
        for _ in range(n): m = struct.unpack_from('<I', b, p)[0]; types.append(b[p + 4:p + 4 + m].decode('latin1')); p += 4 + m
        kinds = struct.unpack_from(f'<{count}H', b, p); p += 2 * count; sizes = struct.unpack_from(f'<{count}I', b, p); p += 4 * count
        strings, _ = struct.unpack_from('<II', b, p); p += 8; self.strings = []
        for _ in range(strings): m = struct.unpack_from('<I', b, p)[0]; self.strings.append(b[p + 4:p + 4 + m].decode('latin1')); p += 4 + m
        p += 4 + 4 * struct.unpack_from('<I', b, p)[0]; self.blocks = []; self.bs = bs
        for k, s in zip(kinds, sizes): self.blocks.append((types[k & 0x7fff], p)); p += s
        kids = set(); self.shapes = []
        for t, at in self.blocks:
            if t.endswith('Node'): kids |= set(self.thing(at)[-1])
        for i, (t, at) in enumerate(self.blocks):
            if t.endswith('Node') and i not in kids: self.walk(i, ([1, 0, 0, 0, 1, 0, 0, 0, 1], [0, 0, 0], 1.0), [])
    def refs(self, p): n = struct.unpack_from('<I', self.b, p)[0]; return list(struct.unpack_from(f'<{n}i', self.b, p + 4)), p + 4 + 4 * n
    def net(self, p): name = struct.unpack_from('<i', self.b, p)[0]; _, p = self.refs(p + 4); return self.strings[name] if name >= 0 else '', p + 4
    def thing(self, p):
        name, p = self.net(p); flags = struct.unpack_from('<I' if self.bs > 26 else '<H', self.b, p)[0]; p += 4 if self.bs > 26 else 2
        f = struct.unpack_from('<13f', self.b, p); props, p = self.refs(p + 52); p += 4; kids = self.refs(p)[0] if True else []
        return name, flags, (list(f[3:12]), list(f[:3]), f[12]), props, p, kids if len(kids) < 4000 else []
    def walk(self, i, up, props):
        t, at = self.blocks[i]; shape = t in ('NiTriShape', 'NiTriStrips', 'BSSegmentedTriShape')
        if not shape and not t.endswith('Node'): return
        if shape:
            name, p = self.net(at); q = p + (4 if self.bs > 26 else 2); flags = struct.unpack_from('<I' if self.bs > 26 else '<H', self.b, p)[0]; f = struct.unpack_from('<13f', self.b, q); own, q = self.refs(q + 52); q += 4; here = (list(f[3:12]), list(f[:3]), f[12])
        else: name, flags, here, own, q, kids = self.thing(at)
        if flags & 1 or re.search('flash|smoke|##muz', name, re.I): return
        R, T, S = up; r, v, s = here
        rot = [sum(R[3 * a + k] * r[3 * k + c] for k in range(3)) for a in range(3) for c in range(3)]; move = [T[a] + S * sum(R[3 * a + k] * v[k] for k in range(3)) for a in range(3)]; now = (rot, move, S * s); props = props + [x for x in own if x >= 0]
        if not shape:
            for k in (kids[:1] if t == 'NiSwitchNode' else kids):
                if 0 <= k < len(self.blocks): self.walk(k, now, props)
            return
        data = struct.unpack_from('<i', self.b, q)[0]; look = self.look(props)
        if data >= 0 and look: self.shapes.append((name, now, self.geometry(data), look))
    def look(self, props):
        out = dict(maps=[], cut=0, blend=False, glow=[0, 0, 0], unlit=False)
        for i in props:
            t, at = self.blocks[i]
            if t == 'NiAlphaProperty': _, p = self.net(at); f, k = struct.unpack_from('<HB', self.b, p); out['cut'] = k if f & 512 else 0; out['blend'] = bool(f & 1); out['add'] = bool(f & 1) and (f >> 5 & 15) == 0
            elif t == 'NiMaterialProperty': _, p = self.net(at); m = struct.unpack_from('<9f', self.b, p); out['glow'] = [min(4, x * m[8]) for x in m[3:6]]
            elif t in ('BSShaderPPLightingProperty', 'Lighting30ShaderProperty'):
                _, p = self.net(at); s = struct.unpack_from('<i', self.b, p + 2 + 16 + 4)[0]
                if s >= 0:
                    q = self.blocks[s][1]; n = struct.unpack_from('<I', self.b, q)[0]; q += 4; out['maps'] = []
                    for _ in range(n): m = struct.unpack_from('<I', self.b, q)[0]; out['maps'].append(self.b[q + 4:q + 4 + m].decode('latin1').strip('\0').replace('\\', '/').lower()); q += 4 + m
            elif t == 'BSShaderNoLightingProperty': _, p = self.net(at); q = p + 22; m = struct.unpack_from('<I', self.b, q)[0]; out['maps'] = [self.b[q + 4:q + 4 + m].decode('latin1').strip('\0').replace('\\', '/').lower()]; out['unlit'] = True
        # Beams, flashes and sight glows are effects, not part of the weapon.
        return None if out['unlit'] and out['blend'] else out
    def geometry(self, i):
        t, p = self.blocks[i]; b = self.b; n = struct.unpack_from('<H', b, p + 4)[0]; p += 8; v = nrm = uv = None
        if b[p]: v = struct.unpack_from(f'<{3 * n}f', b, p + 1); p += 12 * n
        p += 1; flags = struct.unpack_from('<H', b, p)[0]; p += 2; has = b[p]; p += 1
        if has:
            nrm = struct.unpack_from(f'<{3 * n}f', b, p); p += 12 * n
            if flags & 0xf000: p += 24 * n
        p += 16; colours = b[p]; p += 1 + (16 * n if colours else 0)
        if flags & 1: uv = struct.unpack_from(f'<{2 * n}f', b, p); p += 8 * n
        p += 6; count = struct.unpack_from('<H', b, p)[0]; p += 2
        if t == 'NiTriShapeData': p += 4; tris = struct.unpack_from(f'<{3 * count}H', b, p + 1) if b[p] else ()
        else:
            k = struct.unpack_from('<H', b, p)[0]; p += 2; lens = struct.unpack_from(f'<{k}H', b, p); p += 2 * k; tris = []
            if b[p]:
                p += 1
                for m in lens:
                    s = struct.unpack_from(f'<{m}H', b, p); p += 2 * m
                    for j in range(m - 2):
                        a, c, d = s[j:j + 3]
                        if a != c and c != d and a != d: tris += (a, c, d) if j % 2 == 0 else (a, d, c)
        return v or (), nrm, uv, tris

def build(archives, w):
    """One weapon as a glb in memory, lying along the page, one unit to a metre."""
    import json
    nif = Nif(archives.read(w['path'])); swaps = {}; swaps.update(w.get('swaps') or {}); parts = []; low, high = [1e9] * 3, [-1e9] * 3
    # A held weapon points along X with Y up; the ones made to lie on the ground have Z up. A bare box named after the weapon marks a place and is not drawn.
    painted = any(s[3]['maps'][:1] and s[3]['maps'][0] for s in nif.shapes); ground = re.search(r'(worldobject|_go|go)\.nif$', w['path']); up = (lambda q: (q[0], q[2], -q[1])) if ground else (lambda q: tuple(q))
    for index, (name, (R, T, S), (v, nrm, uv, tris), look) in enumerate(nif.shapes):
        if painted and not (look['maps'] and look['maps'][0]): continue
        if not v or not tris: continue
        pos, dirs = [], []
        for i in range(0, len(v), 3):
            x, y, z = v[i:i + 3]; q = [(T[a] + S * (R[3 * a] * x + R[3 * a + 1] * y + R[3 * a + 2] * z)) / 70 for a in range(3)]; q = up(q); pos.append(q)
            for k in range(3): low[k] = min(low[k], q[k]); high[k] = max(high[k], q[k])
            if nrm: x, y, z = nrm[i:i + 3]; q = [R[3 * a] * x + R[3 * a + 1] * y + R[3 * a + 2] * z for a in range(3)]; m = math.hypot(*q) or 1; dirs.append(up([c / m for c in q]))
        maps = [*look['maps']]; new = swaps.get(name)
        if new: maps = [new.get(i) or (maps[i] if i < len(maps) else '') for i in range(max(len(maps), 6))]
        parts.append((name, pos, dirs, uv, tris, dict(look, maps=[('textures/' + m if m and not m.startswith('textures/') else m) for m in maps])))
    if not parts: raise ValueError('nothing visible')
    long = [high[k] - low[k] for k in range(3)]; stand = long[1] > max(long[0], long[2]) * 1.5 and not re.search('grenade|bottle|mine', w['path']); turn = not stand and long[2] > long[0]; body, views, acc, prims, mats = bytearray(), [], [], [], []
    def put(data, kind, form, count, target, **more):
        while len(body) % 4: body.append(0)
        views.append(dict(buffer=0, byteOffset=len(body), byteLength=len(data), target=target)); body.extend(data); acc.append(dict(bufferView=len(views) - 1, componentType=form, count=count, type=kind, **more)); return len(acc) - 1
    total = 0; low, high = [1e9] * 3, [-1e9] * 3
    for name, pos, dirs, uv, tris, look in parts:
        spin = (lambda q: (-q[2], q[1], q[0])) if turn else (lambda q: (q[1], -q[0], q[2])) if stand else (lambda q: q); pos = [spin(q) for q in pos]; dirs = [spin(q) for q in dirs]
        lo = [min(q[k] for q in pos) for k in range(3)]; hi = [max(q[k] for q in pos) for k in range(3)]; low = [min(a, c) for a, c in zip(low, lo)]; high = [max(a, c) for a, c in zip(high, hi)]
        at = dict(POSITION=put(struct.pack(f'<{3 * len(pos)}f', *[c for q in pos for c in q]), 'VEC3', 5126, len(pos), 34962, min=lo, max=hi))
        if dirs: at['NORMAL'] = put(struct.pack(f'<{3 * len(dirs)}f', *[c for q in dirs for c in q]), 'VEC3', 5126, len(dirs), 34962)
        if uv: at['TEXCOORD_0'] = put(struct.pack(f'<{len(uv)}f', *uv), 'VEC2', 5126, len(uv) // 2, 34962)
        prims.append(dict(attributes=at, indices=put(struct.pack(f'<{len(tris)}H', *tris), 'SCALAR', 5123, len(tris), 34963), material=len(mats))); mats.append(dict(name=name or 'part', extras=look)); total += len(tris) // 3
    j = json.dumps(dict(asset=dict(version='2.0'), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(mesh=0)], meshes=[dict(primitives=prims)], materials=mats, buffers=[dict(byteLength=len(body))], bufferViews=views, accessors=acc)).encode(); j += b' ' * (-len(j) % 4); body += b'\0' * (-len(body) % 4)
    return struct.pack('<4sIII4s', b'glTF', 2, 28 + len(j) + len(body), len(j), b'JSON') + j + struct.pack('<I4s', len(body), b'BIN\0') + bytes(body), total, [h - l for l, h in zip(low, high)], mats

def everything():
    """Each named weapon once per look, with what it does. Where both games have the same one, New Vegas's is kept."""
    archives = {g: Archives(d) for g, d, _ in GAMES}; seen, out, faults = {}, [], []; text = lambda b: b.split(b'\0')[0].decode('latin1').replace('\\', '/').lower()
    sets = {}
    for game, data, plugins in GAMES:
        for plugin in plugins:
            own = masters(os.path.join(data, plugin)) + [plugin]
            for form, _, fields in records(os.path.join(data, plugin), 'TXST'): sets[game, own[min(form >> 24, len(own) - 1)].lower(), form & 0xffffff] = {int(k[2:]): text(v) for k, v in fields if k.startswith('TX0')}
    for w in listed():
        if not w['name']: continue
        swaps = {}; raw = w.pop('raw')
        if raw:
            n = struct.unpack_from('<I', raw)[0]; p = 4; own = masters(os.path.join(dict((g, d) for g, d, _ in GAMES)[w['game']], w['source'])) + [w['source']]
            for _ in range(n): m = struct.unpack_from('<I', raw, p)[0]; part = raw[p + 4:p + 4 + m].decode('latin1'); form = struct.unpack_from('<I', raw, p + 4 + m)[0]; p += 12 + m; swaps[part] = sets.get((w['game'], own[min(form >> 24, len(own) - 1)].lower(), form & 0xffffff), {})
        w['swaps'] = swaps; key = (w['name'].lower(), w['path'], repr(sorted(swaps.items())))
        if key in seen: seen[key]['games'].add(w['game']); continue
        w['games'] = {w['game']}; seen[key] = w; out.append(w)
        full = max(w['mods'], key=lambda m: bin(int(m[0][3:] or 0)).count('1'), default=None)
        if full: out.append(dict(w, name=w['name'] + ' (all mods)', path=full[1], swaps={}, games={w['game']}, modded=True))
    rows = []
    for w in out:
        try: glb, tris, size, mats = build(archives[w['game']], w)
        except Exception as e: faults.append((w['name'], w['path'], repr(e))); continue
        rows.append((w, glb, tris, size, [m for x in mats for m in x['extras']['maps'][:3] if m]))
    return archives, rows, faults
