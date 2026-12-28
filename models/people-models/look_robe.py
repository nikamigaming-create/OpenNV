import sys, struct, zlib; sys.dont_write_bytecode = True; sys.path.insert(0, 'D:/code/OpenNV/local/bench/cast')
import dat
import numpy as np
pal = np.frombuffer(dat.read('fallout-2', 'color.pal')[:768], np.uint8).reshape(256, 3); pal = np.minimum(255, pal.astype(int) * 4).astype(np.uint8); pal[0] = 90; names = ('aa', 'an', 'ao', 'ba', 'bo', 'ch', 'cj', 'na', 'ra', 'ro', 'at'); out = np.full((130 * len(names), 1400, 3), 90, np.uint8)
for r, a in enumerate(names):
    d = dat.read('fallout-2', f'art\\critters\\marobe{a}.frm'); n = struct.unpack('>H', d[8:10])[0]; p = 62 + struct.unpack('>I', d[42:46])[0]; fr = []
    for i in range(n):
        w, h, s = struct.unpack('>HHI', d[p:p + 8]); fr.append(np.frombuffer(d[p + 12:p + 12 + s], np.uint8).reshape(h, w)); p += 12 + s
    for k in range(12):
        f = fr[round(k * (n - 1) / 11)][-128:, :114]; h, w = f.shape; out[r * 130 + 129 - h:r * 130 + 129, k * 115:k * 115 + w] = pal[f]
    print(a, n)
def chunk(t, b): return struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b))
raw = b''.join(b'\0' + row.tobytes() for row in out); open('ref/robe.png', 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', out.shape[1], out.shape[0], 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))
