"""doors.py <esm> <word>: rooms whose name has the word, their doors to somewhere else, and where those lead."""
import struct, zlib, sys
b = open(sys.argv[1], 'rb').read(); U = struct.unpack_from; cells, doors, name = {}, {}, {}
def walk(p, end, room=None):
    while p < end:
        t, n = b[p:p + 4], U('<I', b, p + 4)[0]
        if t == b'GRUP':
            kind = U('<I', b, p + 12)[0]
            if kind or b[p + 8:p + 12] in (b'CELL', b'WRLD'): walk(p + 24, p + n, U('<I', b, p + 8)[0] if kind in (6, 8, 9) else room)
            p += n; continue
        if t in (b'CELL', b'REFR'):
            flags, form = U('<II', b, p + 8); r = b[p + 24:p + 24 + n]
            if t == b'CELL' or b'XTEL' in r or b'XMRK' in r or flags & 0x40000:
                r = zlib.decompress(r[4:]) if flags & 0x40000 else r; f = {}; k = 0
                while k + 6 <= len(r): m = U('<H', r, k + 4)[0]; f.setdefault(r[k:k + 4], r[k + 6:k + 6 + m]); k += 6 + m
                if t == b'CELL': cells[form] = f.get(b'EDID', b'').rstrip(b'\0').decode('latin1')
                elif b'XTEL' in f: doors[form] = (room, U('<3f', f[b'DATA']), U('<I', f[b'XTEL'])[0], [round(v, 1) for v in U('<6f', f[b'XTEL'], 4)]); 
                elif b'XMRK' in f: name[form] = (f.get(b'FULL', b'').rstrip(b'\0').decode('latin1'), U('<3f', f[b'DATA']))
        p += 24 + n
walk(24 + U('<I', b, 4)[0], len(b))
for form, (room, at, to, there) in doors.items():
    if sys.argv[2].lower() in cells.get(room, '').lower(): print(f'{form:06X} in {cells[room]} at', [round(v) for v in at], f'leads to {to:06X} in', cells.get(doors.get(to, (0,))[0], '?') or 'the open land', 'arrives', there)
for form, (what, at) in name.items():
    if any(w in what for w in sys.argv[3:]): print('MARK', f'{form:06X}', what, [round(v) for v in at])
for form in [int(w, 16) for w in sys.argv[3:] if len(w) == 7 and w[0] == '6']: print(f'{form:06X}', doors.get(form))
