"""The fields of single records of FalloutNV.esm, by number: raw.py <number> ..."""
import struct, zlib, sys
b = open('D:/SteamLibrary/steamapps/common/Fallout New Vegas/Data/FalloutNV.esm', 'rb').read(); U = struct.unpack_from; want = {int(a, 16) for a in sys.argv[1:]}
def walk(p, end):
    while p < end:
        n = U('<I', b, p + 4)[0]
        if b[p:p + 4] == b'GRUP':
            if U('<I', b, p + 12)[0] or b[p + 8:p + 12] in (b'ARMO', b'CONT', b'NOTE', b'QUST', b'STAT', b'ALCH', b'SOUN'): walk(p + 24, p + n)
            p += n; continue
        flags, form = U('<II', b, p + 8)
        if form in want:
            r = b[p + 24:p + 24 + n]; r = zlib.decompress(r[4:]) if flags & 0x40000 else r; k = 0; print('==', b[p:p + 4].decode(), f'{form:06X} flags {flags:X} version {b[p + 20:p + 24].hex()}')
            while k + 6 <= len(r): t, m = r[k:k + 4], U('<H', r, k + 4)[0]; d = r[k + 6:k + 6 + m]; print('  ', t.decode(), m, d[:90] if d[:-1].isascii() and m > 4 and d[-1:] == b'\0' and all(c > 8 for c in d[:-1]) else d[:120].hex()); k += 6 + m
        p += 24 + n
walk(24 + U('<I', b, 4)[0], len(b))
