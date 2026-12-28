"""Map markers of the Mojave with their places, those nearest to Goodsprings first; a short quest with one goal; a written note."""
import struct, zlib
b = open('D:/SteamLibrary/steamapps/common/Fallout New Vegas/Data/FalloutNV.esm', 'rb').read(); U = struct.unpack_from; marks, notes, quests = [], [], []
def walk(p, end):
    while p < end:
        n = U('<I', b, p + 4)[0]; t = b[p:p + 4]
        if t == b'GRUP':
            if U('<I', b, p + 12)[0] or b[p + 8:p + 12] in (b'NOTE', b'QUST', b'WRLD'): walk(p + 24, p + n)
            p += n; continue
        if t in (b'REFR', b'NOTE', b'QUST'):
            flags, form = U('<II', b, p + 8); r = b[p + 24:p + 24 + n]
            if t != b'REFR' or b'XMRK' in r:
                r = zlib.decompress(r[4:]) if flags & 0x40000 else r; f = []; k = 0
                while k + 6 <= len(r): m = U('<H', r, k + 4)[0]; f.append((r[k:k + 4], r[k + 6:k + 6 + m])); k += 6 + m
                (marks if t == b'REFR' else notes if t == b'NOTE' else quests).append((form, f))
        p += 24 + n
walk(24 + U('<I', b, 4)[0], len(b)); get = lambda f, t: next((d for k, d in f if k == t), b'')
places = [(get(f, b'FULL').rstrip(b'\0').decode('latin1'), form, U('<3f', get(f, b'DATA'))) for form, f in marks]; home = next(p for n, _, p in places if n == 'Goodsprings')
for n, form, p in sorted(places, key=lambda q: sum((a - c) ** 2 for a, c in zip(q[2], home)))[:14]: print(n, f'{form:06X}', [round(v) for v in p])
show = lambda what, form, f: (print(what, f'{form:06X}'), [print('  ', k.decode(), len(d), d[:160] if k in (b'EDID', b'FULL', b'TNAM', b'CNAM', b'NNAM', b'SCTX', b'ICON') else d[:60].hex()) for k, d in f])
show('NOTE', *next(q for q in notes if get(q[1], b'DATA') == b'\1' and len(get(q[1], b'TNAM')) > 150))
show('QUEST', *next(q for q in quests if sum(k == b'QOBJ' for k, _ in q[1]) == 2 and sum(k == b'QSTA' for k, _ in q[1]) >= 2 and len(q[1]) < 60))
