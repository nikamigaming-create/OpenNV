"""Bags and pajamas in FalloutNV.esm, and everything near the way out of a named room. find.py <editor id of the room>"""
import struct, zlib, sys
b = open('D:/SteamLibrary/steamapps/common/Fallout New Vegas/Data/FalloutNV.esm', 'rb').read(); U = struct.unpack_from
def fields(q):
    n, flags, form = U('<III', b, q + 4); r = b[q + 24:q + 24 + n]; r = zlib.decompress(r[4:]) if flags & 0x40000 else r; f = {}; k = 0
    while k + 6 <= len(r): t, m = r[k:k + 4], U('<H', r, k + 4)[0]; f.setdefault(t, r[k + 6:k + 6 + m]); k += 6 + m
    return form, f
text = lambda f, t: f.get(t, b'').split(b'\0')[0].decode('latin1'); names = {}
def walk(p, end, room=None):
    while p < end:
        t, n = b[p:p + 4], U('<I', b, p + 4)[0]
        if t == b'GRUP':
            label, kind = b[p + 8:p + 12], U('<I', b, p + 12)[0]
            if kind or label in (b'ARMO', b'CONT', b'DOOR', b'STAT', b'FURN', b'ACTI', b'CELL'): walk(p + 24, p + n, U('<I', label)[0] if kind in (6, 8, 9) else None)
            p += n; continue
        if t in (b'ARMO', b'CONT', b'DOOR', b'STAT', b'FURN', b'ACTI'):
            form, f = fields(p); names[form] = f'{t.decode()} {text(f, b"EDID")} {text(f, b"MODL")}'
            if any(w in names[form].lower() for w in ('duffel', 'duffle', 'suitcase', 'pajama', 'sleepwear', 'footlocker', 'backpack')) or (t == b'ARMO' and 'prewar' in names[form].lower()): print(f'{form:06X}', names[form], '|', text(f, b'FULL'))
        elif t == b'CELL':
            form, f = fields(p)
            if text(f, b'EDID') == sys.argv[1]: wanted.append(form); print('room', f'{form:06X}')
        elif t == b'REFR' and room in wanted:
            form, f = fields(p); base = U('<I', f[b'NAME'])[0]; x, y, z, *_, turn = U('<6f', f[b'DATA']); refs.append((form, base, x, y, z, turn * 57.2958, b'XTEL' in f))
        p += 24 + n
wanted, refs = [], []; walk(24 + U('<I', b, 4)[0], len(b))
for door in [r for r in refs if r[-1]]:
    print('WAY OUT', f'{door[0]:06X}', names.get(door[1]), [round(v) for v in door[2:6]])
    for r in sorted(refs, key=lambda r: sum((r[i] - door[i]) ** 2 for i in (2, 3, 4)))[1:22]: print('   ', f'{r[0]:06X}', names.get(r[1], hex(r[1])), [round(v) for v in r[2:6]])
