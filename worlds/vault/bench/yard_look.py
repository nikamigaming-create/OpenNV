"""yard_look.py <picture>: the stop as it is laid out in map-world/stop.py, in grey, from above and from the road, without the game."""
import sys, struct, numpy as np, cv2
out = sys.argv[1]; sys.argv = ['shape', out]
sys.path[:0] = ['D:/code/OpenNV/local/map-world']
source = open('D:/code/OpenNV/local/bench/shape.py', encoding='utf-8').read(); exec(source[:source.index('\ndef drawn')])
import stop, importlib, subprocess, re
listed = subprocess.run([sys.executable, '-B', 'things.py', '.nif'], capture_output=True, text=True, encoding='latin1').stdout
model = {int(m[1], 16): m[2].lower() for m in re.finditer(r'^\w{4}  ([0-9A-F]{6}).*  (\S.*?\.nif)\s*$', listed, re.M | re.I)}
rows = stop.rows(); paths = {n: 'meshes\\' + model[n] for n in {r[0] for r in rows} if n in model}; raw = taken(set(paths.values())); print('without a model', [hex(r[0]) for r in rows if paths.get(r[0]) not in raw][:9])
shapes = {n: mesh(raw[p]) for n, p in paths.items() if p in raw}
parts = []
for n, x, y, z, turn, size in rows:
    if n not in shapes: continue
    v, t = shapes[n]; a = np.radians(turn); q = v * size; parts.append((np.c_[q[:, 0] * np.cos(a) + q[:, 1] * np.sin(a) + x, -q[:, 0] * np.sin(a) + q[:, 1] * np.cos(a) + y, q[:, 2] + z], t))
sx, sy = np.meshgrid(np.arange(-7168, 7169, 256.), np.arange(-7168, 7169, 256.)); n = sx.shape[1]; i = (np.arange(n - 1) + np.arange(n - 1)[:, None] * n).ravel()
parts.append((np.c_[sx.ravel(), sy.ravel(), stop.height(sx.ravel(), sy.ravel())], np.r_[np.c_[i, i + 1, i + n + 1], np.c_[i, i + n + 1, i + n]]))
def view(eye, to, wide=62, size=(1280, 720)):
    eye, to = np.array(eye, float), np.array(to, float); f = to - eye; f /= np.linalg.norm(f); r = np.cross(f, (0, 0, 1.)); r = r / np.linalg.norm(r) if np.linalg.norm(r) > .01 else np.array((1., 0, 0)); u = np.cross(r, f)
    picture = np.full((size[1], size[0], 3), (225, 200, 170), 'u1'); every = []; scale = size[0] / 2 / np.tan(np.radians(wide / 2))
    for k, (v, t) in enumerate(parts):
        q = (v - eye) @ np.c_[r, u, f]; ok = (q[t][:, :, 2] > 20).all(1); t = t[ok]; tri = v[t]; nn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); nn /= np.linalg.norm(nn, axis=1)[:, None] + 1e-9
        lit = .45 + .55 * np.abs(nn @ np.array((.5, -.3, .8))); p = np.c_[q[:, 0] / q[:, 2].clip(1) * scale + size[0] / 2, size[1] / 2 - q[:, 1] / q[:, 2].clip(1) * scale]; tint = (120, 165, 200) if k == len(parts) - 1 else (215, 215, 215)
        every += [(q[a][:, 2].mean() + (400 if k == len(parts) - 1 else 0), p[a], np.array(tint) * l) for a, l in zip(t, lit)]
    for _, p, c in sorted(every, key=lambda e: -e[0]):
        if (np.abs(p) < 9000).all(): cv2.fillConvexPoly(picture, p.astype(int), tuple(map(int, c)))
    return picture
a = [view((2300, -3400, 330), (900, 600, 200)), view((2900, 600, 420), (500, 700, 100)), view((700, 700, 6200), (701, 760, 0), 60), view((-1700, 3600, 700), (700, 900, 100))]
cv2.imwrite(out, np.vstack([np.hstack(a[:2]), np.hstack(a[2:])]))
