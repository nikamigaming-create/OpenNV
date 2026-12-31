"""Finished light -> compressed pictures for the game (DXT1), with all their smaller copies."""
import sys, struct, numpy as np, cv2
P = struct.pack
def halves(a): return a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2, 3).mean((1, 3))
def dxt1(a):
    """a: rows of r, g, b from 0 to 255. Ends of each block's line by its main direction, then set once more by least squares."""
    h, w = a.shape[:2]; h4, w4 = max(h, 4), max(w, 4)
    if (h4, w4) != (h, w): a = np.tile(a, (h4 // h, w4 // w, 1))
    out = []
    for y in range(0, h4, 512):
        b = a[y:y + 512].astype('f4'); b = b.reshape(b.shape[0] // 4, 4, w4 // 4, 4, 3).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 3); mid = b.mean(1, keepdims=True); d = b - mid; c = np.einsum('nij,nik->njk', d, d); x = np.ones((len(b), 3), 'f4') / 3 ** .5
        for _ in range(6): x = np.einsum('njk,nk->nj', c, x); x /= np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-9)
        s = np.einsum('nij,nj->ni', d, x); lo, hi = mid[:, 0] + x * s.min(1, keepdims=True), mid[:, 0] + x * s.max(1, keepdims=True); grid = np.array((31, 63, 31), 'f4')
        def ends(p): return np.clip(np.rint(p / 255 * grid), 0, grid)
        def choose(p, q):
            A, B = p / grid * 255, q / grid * 255; pal = np.stack([A, B, (2 * A + B) / 3, (A + 2 * B) / 3], 1); e = ((b[:, :, None] - pal[:, None]) ** 2).sum(-1); k = e.argmin(-1); return k, np.take_along_axis(e, k[..., None], -1)[..., 0].sum(1)
        p, q = ends(hi), ends(lo); k, e = choose(p, q); wt = np.array((1, 0, 2 / 3, 1 / 3), 'f4')[k]; aa, bb, ab = (wt ** 2).sum(1), ((1 - wt) ** 2).sum(1), (wt * (1 - wt)).sum(1); det = aa * bb - ab ** 2; ok = det > 1e-3; det = np.where(ok, det, 1); ax, bx = np.einsum('ni,nij->nj', wt, b), np.einsum('ni,nij->nj', 1 - wt, b); p2, q2 = ends((ax * bb[:, None] - bx * ab[:, None]) / det[:, None]), ends((bx * aa[:, None] - ax * ab[:, None]) / det[:, None]); k2, e2 = choose(p2, q2); better = ok & (e2 < e); p[better], q[better], k[better] = p2[better], q2[better], k2[better]
        code = lambda c: (c[:, 0].astype('u4') << 11 | c[:, 1].astype('u4') << 5 | c[:, 2].astype('u4')); A, B = code(p), code(q); swap = A < B; A[swap], B[swap] = B[swap], A[swap].copy() if False else B[swap] * 0 + code(p)[swap]
        k[swap] = np.array((1, 0, 3, 2))[k[swap]]; k[A == B] = 0; bits = (k.astype('u4') << (2 * np.arange(16, dtype='u4'))).sum(1).astype('u4'); block = np.empty(len(b), [('a', '<u2'), ('b', '<u2'), ('k', '<u4')]); block['a'], block['b'], block['k'] = A, B, bits; out.append(block.tobytes())
    return b''.join(out)
def dds(a):
    h, w = a.shape[:2]; levels = []; seed = np.random.default_rng(1)
    while True:
        levels.append(dxt1(np.clip(a + seed.uniform(-.9, .9, a.shape[:2])[..., None], 0, 255)))
        if h == w == 1: break
        if h > 1 and w > 1: a = halves(a)
        elif w > 1: a = a.reshape(1, w // 2, 2, 3).mean(2)
        else: a = a.reshape(h // 2, 2, 1, 3).mean(1)
        h, w = a.shape[:2]
    H, W = max(1, 0), 0; first = len(levels[0]); return first, levels
def write(png, path):
    a = cv2.imread(png, cv2.IMREAD_UNCHANGED)[..., 2::-1].astype('f4') / 257.; h, w = a.shape[:2]; first, levels = dds(a); head = P('<4s7I44x', b'DDS ', 124, 0xA1007, h, w, first, 0, len(levels)) + P('<2I4s5I', 32, 4, b'DXT1', 0, 0, 0, 0, 0) + P('<5I', 0x401008, 0, 0, 0, 0); open(path, 'wb').write(head + b''.join(levels)); return sum(map(len, levels))
def alpha(a):
    """The alpha half of a DXT5 block: two ends and six steps between."""
    h, w = a.shape; b = np.pad(a, ((0, max(0, 4 - h)), (0, max(0, 4 - w))), 'edge') if min(h, w) < 4 else a; h, w = b.shape; b = b.reshape(h // 4, 4, w // 4, 4).transpose(0, 2, 1, 3).reshape(-1, 16).astype('f4'); hi, lo = np.ceil(b.max(1)), np.floor(b.min(1)); hi = np.minimum(np.where(hi <= lo, lo + 1, hi), 255); lo = np.minimum(lo, hi - 1); k = np.rint((hi[:, None] - b) / (hi - lo)[:, None] * 7).clip(0, 7).astype('u8'); k = np.array((0, 2, 3, 4, 5, 6, 7, 1), 'u8')[k]; bits = (k << (3 * np.arange(16, dtype='u8'))).sum(1, dtype='u8'); out = np.empty((len(b), 8), 'u1'); out[:, 0], out[:, 1] = hi, lo
    for i in range(6): out[:, 2 + i] = bits >> np.uint64(8 * i) & np.uint64(255)
    return out
def relief(n, shine, path):
    """Normals (-1 to 1, green pointing down the picture as the game wants it) with the shine in the alpha."""
    levels = []; n, s = n.astype('f4'), shine.astype('f4')
    while True:
        h, w = s.shape; c = np.frombuffer(dxt1(np.clip(127.5 + 127.5 * n, 0, 255)), 'u1').reshape(-1, 8); a = alpha(np.clip(s, 0, 255)); levels.append(np.hstack([a, c]).tobytes())
        if h == w == 1: break
        if h > 1 and w > 1: n = halves(n); s = s.reshape(h // 2, 2, w // 2, 2).mean((1, 3))
        elif w > 1: n = n.reshape(1, w // 2, 2, 3).mean(2); s = s.reshape(1, w // 2, 2).mean(2)
        else: n = n.reshape(h // 2, 2, 1, 3).mean(1); s = s.reshape(h // 2, 2, 1).mean(1)
        n = n / np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)
    h, w = shine.shape; head = P('<4s7I44x', b'DDS ', 124, 0xA1007, h, w, len(levels[0]), 0, len(levels)) + P('<2I4s5I', 32, 4, b'DXT5', 0, 0, 0, 0, 0) + P('<5I', 0x401008, 0, 0, 0, 0); open(path, 'wb').write(head + b''.join(levels)); return sum(map(len, levels))
def colour(a, path):
    h, w = a.shape[:2]; first, levels = dds(a.astype('f4')); head = P('<4s7I44x', b'DDS ', 124, 0xA1007, h, w, first, 0, len(levels)) + P('<2I4s5I', 32, 4, b'DXT1', 0, 0, 0, 0, 0) + P('<5I', 0x401008, 0, 0, 0, 0); open(path, 'wb').write(head + b''.join(levels)); return sum(map(len, levels))
def calm(png, strength=3.):
    """Takes the grain out of a baked picture without softening its edges."""
    a = cv2.imread(png, cv2.IMREAD_UNCHANGED).astype('f4') / 65535; b = cv2.bilateralFilter(a, 5, .035, 1.6); cv2.imwrite(png, (np.clip(b, 0, 1) * 65535).astype('u2'))
if __name__ == '__main__':
    x = (np.random.default_rng(0).random((64, 64, 3)) * 40 + np.linspace(0, 200, 64)[:, None, None]).astype('f4'); import time; t = time.time(); raw = dxt1(x)
    from PIL import Image; import io; head = P('<4s7I44x', b'DDS ', 124, 0xA1007, 64, 64, len(raw), 0, 1) + P('<2I4s5I', 32, 4, b'DXT1', 0, 0, 0, 0, 0) + P('<5I', 0x1000, 0, 0, 0, 0); y = np.array(Image.open(io.BytesIO(head + raw)).convert('RGB'), 'f4'); print('mean error', abs(y - x).mean(), 'noise alone', 10)
