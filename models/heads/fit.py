"""fit.py <person>...: finds the camera of the portrait from marks read off it (marks.json), for the comparison picture. It never touches the form of a head:
it prints which part is off and which way, and the form is then changed by eye. Everything it reads and writes is private and stays under local/."""
import sys; sys.path.insert(0, 'D:/code/OpenNV/local/heads')
from kit import *
import importlib, json
from anatomy import lobe
HERE_ = Path('D:/code/OpenNV/local/heads'); MARKS = json.loads((HERE_ / 'marks.json').read_text())
VIEW = dict(yaw=8., pitch=7., roll=3., size=6., cx=40., cy=40.)
grid = [np.arange(a, b, .55) for a, b in ((-9.9, 10, ), (-2, 12.2), (-14, 11.5))]; X, Y, Z = np.meshgrid(*grid, indexing='ij'); GRID = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1).astype(F)

def project(P, v):
    a, e, r = np.radians([v['yaw'], -v['pitch'], v['roll']]); f = np.array([np.sin(a) * np.cos(e), np.cos(a) * np.cos(e), np.sin(e)]); right = np.array([-np.cos(a), np.sin(a), 0.]); up = np.cross(right, -f); up *= np.sign(up[2]); right, up = right * np.cos(r) + up * np.sin(r), up * np.cos(r) - right * np.sin(r)
    q = P - np.array([0, 2., .5]); D = v['far']; k = v['size'] * D / (D - q @ f); return np.stack([v['cx'] + k * (q @ right), v['cy'] - k * (q @ up)], 1)

def marks_of(h, v, drop, line, want):
    bare = h.d['with_ears']; h.with_ears = False; d = h.solid(GRID).reshape(X.shape); g = np.stack(np.gradient(d, .55), -1).reshape(-1, 3); d = d.ravel(); near = np.abs(d) < .6; S = GRID[near] - g[near] * (d[near] / np.maximum((g[near] ** 2).sum(1), .2))[:, None]
    def front(pts):
        y = np.linspace(12.5, 0, 90); Q = np.array([[(x, b, z) for b in y] for x, z in pts], F).reshape(-1, 3); f = h.solid(Q).reshape(len(pts), -1); i = np.maximum((f < 0).argmax(1), 1); a, b = f[np.arange(len(pts)), i - 1], f[np.arange(len(pts)), i]; return np.array([(x, y[j - 1] + (y[j] - y[j - 1]) * u / max(u - w, 1e-6), z) for (x, z), j, u, w in zip(pts, i, a, b)])
    h.with_ears = bare; T = {}; r = h.eye_r + h.bulge * .8
    for side, k in (('L', 1), ('R', -1)):
        for n, u in (('o', 1), ('i', -1)): x = u * h.slit_w; T[f'eye{side}{n}'] = ((h.eye + V3(x, np.sqrt(max(r * r - min(x * x, 1.1), .05)) - 1.3 * max(abs(x) - 1.05, 0), h.tilt * u)) * V3(k, 1, 1))
        T[f'iris{side}'] = (h.eye + V3(0, h.eye_r, 0)) * V3(k, 1, 1); lean = 1 - .14 * h.nose_soft; T[f'wing{side}'] = V3(k * (1.24 * h.nose_wide + .62 * h.wing * lean) - h.crooked, 9.35 + .5 * h.nose_out, h.base_z + .55)
        T[f'lobe{side}'] = lobe(h, k); s = h.ear * .93; T[f'earTop{side}'] = V3(k * (6.85 * h.wide + .1 + .3 * h.ear_out + .9 * s), -1.7, -1.25 + h.ear_z + 3.0 * s)
    T['tip'] = V3(-h.crooked, 11.4 + h.nose_out, h.tip_z - .45); m = h.mouth_w; P = front([(m, h.line(m)), (-m, h.line(m)), (0, h.mouth_z - .1), (0, .75)]); T['mouthL'], T['mouthR'], T['lip'], T['root'] = P[0], P[1], P[2], P[3]
    if line:
        c = front([(k * a, b + drop + h.brow_z) for k in (1, -1) for a, b in (line[0], line[-1])]); T['browLi'], T['browLo'], T['browRi'], T['browRo'] = c
    out, name = [], []
    for k, at in want.items():
        if k.startswith('side'): continue
        if k == 'chin': u = project(S[(np.abs(S[:, 0]) < 1.6) & (S[:, 1] > 4) & (S[:, 2] > -14)], v); out.append((u[:, 0].mean() - at[0]) * .5); out.append(np.sort(u[:, 1])[-4:].mean() - at[1])
        elif k in T: u = project(np.asarray(T[k], float)[None], v)[0]; out += [u[0] - at[0], u[1] - at[1]]
        else: continue
        name += [k + ' x', k + ' y']
    U = project(S[(S[:, 2] > h.chin_z - 1.6) & (S[:, 1] > -1.6)], v)
    for side, k in (('sideL', -1), ('sideR', 1)):
        for x, y in want.get(side, []):
            row = U[np.abs(U[:, 1] - y) < 9]; out.append((np.sort(row[:, 0] * k)[-3:].mean() * k if len(row) > 3 else x) - x); name.append(f'{side} {y}')
    return np.array(out), name

def settle(name):
    """Solves the camera alone; the head stays as it was sculpted. What is left says where to look, nothing more."""
    who = importlib.import_module('people.' + name).person; want = MARKS[name]; h = who.head; line = who.tone['brow'][0] if 'brow' in who.tone else None; line = [(a, b - h.brow_z) for a, b in line] if line else None
    keys = list(VIEW); eyes = [want[k] for k in want if k.startswith(('eye', 'iris'))]; high = float(np.mean([e[1] for e in eyes])); v0 = dict(yaw=0., pitch=-2., roll=0., size=(want['chin'][1] - high) / 10.8, cx=float(np.mean([want['lip'][0], want['chin'][0]])), cy=high, far=95.)
    def left(z): v = {**v0, **{k: v0[k] + z[i] * VIEW[k] for i, k in enumerate(keys)}}; return *marks_of(h, v, h.brow_drop, line, want), v
    width = want['sideR'][0][0] - want['sideL'][0][0]; near = width * .012; z = np.zeros(len(keys))
    for _ in range(6):
        r = left(z)[0]; J = np.stack([(left(z + .12 * np.eye(len(z))[i])[0] - r) / .12 for i in range(len(z))], 1); w = 1 / np.maximum(1, np.abs(r / near) / 4); z += np.clip(np.linalg.solve(J.T @ (J * w[:, None]) / near ** 2 + .015 * np.eye(len(z)), -(J.T @ (r * w)) / near ** 2 - .015 * z), -1.2, 1.2)
    r, n, v = left(z); log(name, 'camera', {k: round(float(a), 1) for k, a in v.items()}, 'mean %.1f%%' % (np.abs(r).mean() / width * 100))
    for a, b in sorted(zip(n, r), key=lambda t: -abs(t[1])):
        if abs(b) / width > .02: print('   %-12s ours is %.0f%% too far %s' % (a, abs(b) / width * 100, ('right' if b > 0 else 'left') if a.endswith('x') or a.startswith('side') else ('down' if b > 0 else 'up')))
    (HERE_ / 'fit' / f'{name}.json').write_text(json.dumps(dict(view={k: float(a) for k, a in v.items()})))

for n in sys.argv[sys.argv.index('--') + 1:]: settle(n)
