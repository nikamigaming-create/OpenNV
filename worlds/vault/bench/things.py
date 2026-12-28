"""things.py <word…>: what New Vegas has under a word: kind, number, name and model. Reads FalloutNV.esm in memory only."""
import struct, sys, zlib
sys.stdout.reconfigure(encoding='latin1')
b = open('D:/SteamLibrary/steamapps/common/Fallout New Vegas/Data/FalloutNV.esm', 'rb').read(); U = struct.unpack_from; words = [w.lower() for w in sys.argv[1:]]
def walk(p, end):
    while p < end:
        kind, size = b[p:p + 4], U('<I', b, p + 4)[0]
        if kind == b'GRUP':
            if U('<I', b, p + 12)[0] == 0 and b[p + 8:p + 12] not in (b'CELL', b'WRLD', b'DIAL'): walk(p + 24, p + size)
            p += size; continue
        flags, form = U('<II', b, p + 8); r = b[p + 24:p + 24 + size]; r = zlib.decompress(r[4:]) if flags & 0x40000 else r; f = {}; k = 0
        while k + 6 <= len(r): n = U('<H', r, k + 4)[0]; f.setdefault(r[k:k + 4], r[k + 6:k + 6 + n]); k += 6 + n
        said = [f.get(t, b'').rstrip(b'\0').decode('latin1') for t in (b'EDID', b'FULL', b'MODL')]
        if any(w in ' '.join(said).lower() for w in words): print(kind.decode(), f'{form:06X}', *said, sep='  ')
        p += 24 + size
walk(24 + U('<I', b, 4)[0], len(b))
