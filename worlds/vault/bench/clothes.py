"""Every piece of clothing in FalloutNV.esm: number, name, model, slots."""
import struct, zlib, sys
b = open('D:/SteamLibrary/steamapps/common/Fallout New Vegas/Data/FalloutNV.esm', 'rb').read(); p = 24 + struct.unpack_from('<I', b, 4)[0]
while p < len(b):
    size = struct.unpack_from('<I', b, p + 4)[0]
    if b[p + 8:p + 12] == b'ARMO':
        q = p + 24
        while q < p + size:
            n, flags, form = struct.unpack_from('<III', b, q + 4); r = b[q + 24:q + 24 + n]; r = zlib.decompress(r[4:]) if flags & 0x40000 else r; f = {}; k = 0
            while k < len(r): t, m = r[k:k + 4], struct.unpack_from('<H', r, k + 4)[0]; f.setdefault(t, r[k + 6:k + 6 + m]); k += 6 + m
            s = lambda t: f.get(t, b'').split(b'\0')[0].decode('latin1'); print(f'{form:08X}|{s(b"EDID")}|{s(b"FULL")}|{s(b"MODL")}|{s(b"MOD3")}|{struct.unpack_from("<I", f[b"BMDT"])[0]:X}|{s(b"ICON")}'); q += 24 + n
        break
    p += size
