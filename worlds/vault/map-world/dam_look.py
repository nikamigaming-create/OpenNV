"""dam_look.py <out.jpg>: the map's own dam and the game's dam from their ends, drawn like the game does: only the fronts of the faces."""
import sys
import cv2, numpy as np
import shapes; sys.path.append('../vault-model'); import mini
MAGENTA = (200, 0, 200)
def draw(tris, eye, at, size=(900, 560), wide=1.1):
    eye, at = np.array(eye, float), np.array(at, float); f = at - eye; f /= np.linalg.norm(f); r = np.cross(f, (0, 0, 1)); r /= np.linalg.norm(r); u = np.cross(r, f); W, H = size
    im = np.full((H, W, 3), 60, np.uint8); im[:] = (90, 60, 40); n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]); L = np.linalg.norm(n, axis=1); ok = L > 1e-9; tris, n = tris[ok], n[ok] / L[ok, None]
    front = ((eye - tris[:, 0]) * n).sum(1) > 0; d = tris - eye; z = d @ f; keep = z.min(1) > .5; k = W / 2 / np.tan(wide / 2)
    for i in np.argsort(-z.mean(1)):
        if not keep[i] or not front[i]: continue
        p = np.c_[W / 2 + k * (d[i] @ r) / z[i], H / 2 - k * (d[i] @ u) / z[i]]
        if np.abs(p).max() > 1e4: continue
        cv2.fillConvexPoly(im, np.round(p * 16).astype(np.int32), tuple(float(c) for c in np.array((150, 175, 185)) * (.45 + .55 * abs(n[i] @ (.4, .3, .85)))), 16, 4)
    return im
def ours():
    k = mini.Kit(); g = np.random.default_rng(1); mini.dam(k, g); out = []
    for q, *_ in k.painted + k.shining: out += [(q[0], q[i], q[i + 1]) for i in range(1, len(q) - 1)]
    return np.array(out)
def games():
    out = []; wanted = [l.split()[1].lower() for l in open('stage/tales/mojave.txt') if l.startswith('model architecture\\hooverdam')]; RAW = shapes.taken(['meshes\\' + w for w in wanted]); RAW = {k.lower().removeprefix('meshes\\'): v for k, v in RAW.items()}
    for line in open('stage/tales/mojave.txt'):
        w = line.split()
        if line.startswith('model architecture\\hooverdam'):
            v, t = shapes.mesh(RAW[w[1].lower()]); out.append((v + np.array(w[2:5], float))[t])
    return np.concatenate(out)
def rock():
    k = mini.Kit(); [mini.canyon(k, side, 8820 / 1700, -4200 / 1700, -1200 / 1700, 3425 / 1700, seed=3) for side in (-1, 1)]; return np.array([(q[0], q[i], q[i + 1]) for q, *_ in k.painted for i in range(1, len(q) - 1)]) * 1700.
if __name__ == '__main__':
    a = ours(); a = a[np.abs(a[..., 2]).max(1) < 9]; b = np.concatenate([games(), rock()]); views = ((-26, 9, 9), (26, 9, 9), (-14, -22, 9), (14, -22, 9)); rows = []
    for t, k in ((a, 1.), (b, 1700.)): r = [draw(t / k, v, (np.sign(v[0]) * 3, -1, 1.), wide=.75) for v in views]; rows += [np.hstack(r[:2]), np.hstack(r[2:])]
    cv2.imwrite(sys.argv[1], np.vstack(rows))
