"""Reads single files of the owned Fallout 1 and 2 archives in place, and pictures as RGBA. Nothing read here goes into the project."""
import struct, zlib, os
import numpy as np
HOME = 'D:/SteamLibrary/steamapps/common/'
class Two:
    def __init__(s, path):
        s.f = open(path, 'rb'); s.f.seek(-8, 2); size = s.f.tell() + 8
        tree, whole = struct.unpack('<II', s.f.read(8)); s.f.seek(size - 8 - tree); raw = s.f.read(tree)
        n, = struct.unpack_from('<I', raw); at = 4; s.d = {}
        for _ in range(n):
            l, = struct.unpack_from('<I', raw, at); at += 4
            name = raw[at:at+l].decode('latin1').lower().replace('\\', '/'); at += l
            s.d[name] = struct.unpack_from('<BIII', raw, at); at += 13
    def read(s, name):
        t, real, packed, off = s.d[name]; s.f.seek(off); b = s.f.read(packed)
        return zlib.decompress(b) if t else b
class One:
    def __init__(s, path):
        s.f = f = open(path, 'rb'); s.d = {}
        u = lambda n: struct.unpack('>%dI' % n, f.read(4*n))
        p = lambda: f.read(f.read(1)[0]).decode('latin1').lower().replace('\\', '/')
        n = u(4)[0]; dirs = [p() for _ in range(n)]
        for d in dirs:
            for _ in range(u(4)[0]):
                name = p(); s.d[(d + '/' if d != '.' else '') + name] = u(4)
    def read(s, name):
        kind, off, real, packed = s.d[name]; s.f.seek(off)
        if kind == 0x20 or packed == 0: return s.f.read(real)
        src = s.f.read(packed); out = bytearray(); at = 0
        while len(out) < real:
            n, = struct.unpack_from('>h', src, at); at += 2
            if n == 0: break
            if n < 0: out += src[at:at-n]; at -= n; continue
            end = at + n; ring = bytearray(b' ' * 4096); r = 4078
            while at < end:
                flags = src[at]; at += 1
                for _ in range(8):
                    if at >= end: break
                    if flags & 1:
                        c = src[at]; at += 1; out.append(c); ring[r] = c; r = (r + 1) & 4095
                    else:
                        lo, hi = src[at], src[at+1]; at += 2; o = lo | (hi & 0xf0) << 4
                        for k in range((hi & 15) + 3):
                            c = ring[(o + k) & 4095]; out.append(c); ring[r] = c; r = (r + 1) & 4095
                    flags >>= 1
        return bytes(out)
def frm(b, pal):
    ox, = struct.unpack_from('>h', b, 10); oy, = struct.unpack_from('>h', b, 22)
    w, h, size, fx, fy = struct.unpack_from('>HHIhh', b, 62)
    i = np.frombuffer(b, np.uint8, w*h, 74).reshape(h, w)
    p = np.minimum(np.frombuffer(pal, np.uint8, 768).reshape(256, 3).astype(int) * 4, 255).astype(np.uint8)
    return np.dstack([p[i], np.where(i > 0, 255, 0).astype(np.uint8)]), i, (ox, oy, fx, fy)
