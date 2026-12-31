"""A quick picture of the built models, before the game's turn comes: python look.py <mod> <picture> x y z  tx ty tz [fov]"""
import io, sys, numpy as np
from pathlib import Path
from PIL import Image
ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'worlds/classic/nif.py').is_file())
sys.path.insert(0, str(ROOT))
from worlds.classic import nif
import build as B
W, H = 1280, 720
eye, to = np.array(sys.argv[3:6], float), np.array(sys.argv[6:9], float); fov = float(sys.argv[9]) if len(sys.argv) > 9 else 75
f = to - eye; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1.]); r /= np.linalg.norm(r); u = np.cross(r, f); k = W / 2 / np.tan(np.radians(fov / 2))
depth, colour = np.full(W * H, 1e9), np.zeros((W * H, 3))
def walk(node, turn, at):
    m = np.array([[getattr(node.rotation, f'm_{i+1}{j+1}') for j in range(3)] for i in range(3)]).T; p = node.translation
    here, spin = at + turn @ np.array([p.x, p.y, p.z]), turn @ m
    if type(node).__name__ == 'NiTriShape':
        d = node.data; v = np.array([(q.x, q.y, q.z) for q in d.vertices]) @ spin.T + here; c = np.array([(q.r, q.g, q.b) for q in d.vertex_colors]); yield v, c, np.array([(t.v_1, t.v_2, t.v_3) for t in d.triangles])
    for child in getattr(node, 'children', []):
        if child: yield from walk(child, spin, here)
for name in ('Room', 'Title', 'Map', 'Run1', 'Run2', 'Run3', 'Trucks'):
    root = nif.check((Path(sys.argv[1]) / f'meshes/OpenNV/{name}.nif').read_bytes())[0].roots[0]
    for v, c, t in walk(root, np.eye(3), np.array([0, 0, 0 if name in ('Room', 'Title') else B.SUNK])):
        # Points scattered over each triangle, as many as it covers on the picture; faces turned away are left out as in the game.
        a, b, d = (v[t[:, i]] for i in range(3)); face = np.cross(b - a, d - a); front = ((eye - a) * face).sum(1) > 0; t = t[front]; a, b, d = a[front], b[front], d[front]
        if not len(t): continue
        e = v - eye; z = e @ f; s = np.c_[W / 2 + k * (e @ r) / np.maximum(z, 1), H / 2 - k * (e @ u) / np.maximum(z, 1)]; q = s[t]; area = np.abs(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])) / 2
        ok = (z[t] > 2).any(1); area = np.clip(area[ok], .5, 150000); t = t[ok]; a, b, d = a[ok], b[ok], d[ok]
        count = np.ceil(area * 2.2).astype(int); who = np.repeat(np.arange(len(t)), count); g = np.random.default_rng(1).random((len(who), 2)); over = g.sum(1) > 1; g[over] = 1 - g[over]
        p = a[who] + g[:, :1] * (b - a)[who] + g[:, 1:] * (d - a)[who]; w = c[t[who, 0]] * (1 - g.sum(1))[:, None] + c[t[who, 1]] * g[:, :1] + c[t[who, 2]] * g[:, 1:]
        e = p - eye; z = e @ f; ok = z > 2; x, y = (W / 2 + k * (e @ r)[ok] / z[ok]).astype(int), (H / 2 - k * (e @ u)[ok] / z[ok]).astype(int); z, w = z[ok], w[ok]; ok = (x >= 0) & (x < W) & (y >= 0) & (y < H); at = y[ok] * W + x[ok]; z, w = z[ok], w[ok]
        order = np.argsort(-z); at, z, w = at[order], z[order], w[order]; near = z < depth[at]; depth[at[near]] = z[near]; colour[at[near]] = w[near]
Image.fromarray((colour.reshape(H, W, 3) * 255).astype('u1')).save(sys.argv[2])
