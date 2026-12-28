"""Sheet, pipe and bolt: parts that carry a repeating picture, for rooms built of steel."""
from places import *


def proj_uv(part, metres, turn=False):
    """Each face takes the picture from the side it looks to, upright on walls."""
    jump = CHANCE.random(2) * 7; out = []
    for f in part.f:
        q = part.v[f]; n = np.abs(np.cross(q[1] - q[0], q[2] - q[0])); k = n.argmax(); u, w = (q[:, 1], q[:, 2]) if k == 0 else (q[:, 0], q[:, 2]) if k == 1 else (q[:, 0], q[:, 1]); out.append(np.stack([w, u] if turn else [u, w], 1) / metres + jump)
    part.uv = np.concatenate(out); return part


SIDES = [(0, 1), (0, -1), (1, 1), (1, -1), (2, 1), (2, -1)]


def plate(at, size, mat, metres, edge=.006, turn=False, less=(), swing=None):
    """A sheet or box with rounded edges that shade softly; less: sides nobody sees, as (axis, sign)."""
    half = np.array(size, float) / 2; edge = min(edge, *(half * .8)); v, n, where = [], [], {}
    for a, s in SIDES:
        for i in (-1, 1):
            for j in (-1, 1): b, c = [k for k in range(3) if k != a]; p = np.zeros(3); p[a] = s * half[a]; p[b] = i * (half[b] - edge); p[c] = j * (half[c] - edge); m = np.zeros(3); m[a] = s; key = [0, 0, 0]; key[a], key[b], key[c] = s, i, j; where[a, tuple(key)] = len(v); v.append(p); n.append(m)
    f = []
    for a, s in SIDES:
        if (a, s) in less: continue
        b, c = [k for k in range(3) if k != a]; ring = []
        for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)): key = [0, 0, 0]; key[a], key[b], key[c] = s, i, j; ring.append(where[a, tuple(key)])
        f.append(ring)
    for a in range(3):          # along each edge, between two sides
        b, c = [k for k in range(3) if k != a]
        for i in (-1, 1):
            for j in (-1, 1):
                if (b, i) in less or (c, j) in less: continue
                ring = []
                for side, s in ((b, -1), (b, 1), (c, 1), (c, -1)): key = [0, 0, 0]; key[a], key[b], key[c] = s, i, j; ring.append(where[side, tuple(key)])
                f.append(ring)
    for i in (-1, 1):
        for j in (-1, 1):
            for k in (-1, 1):
                if (0, i) in less or (1, j) in less or (2, k) in less: continue
                f.append([where[a, (i, j, k)] for a in range(3)])
    v, n = np.array(v), np.array(n); f = [q if np.cross(v[q[1]] - v[q[0]], v[q[2]] - v[q[0]]) @ v[q].mean(0) > 0 else q[::-1] for q in f]; used = sorted({i for q in f for i in q}); new = {o: i for i, o in enumerate(used)}; p = Part(v[used], [[new[i] for i in q] for q in f], mat); p.n = n[used].astype(np.float32); proj_uv(p, metres, turn); return placed(p, at, swing)


def sheet_of(corner, u, w, nu, nw, mat, metres, us=None, ws=None, out=None):
    """A wall as a net, so that shade and stains can change along it."""
    corner, u, w = (np.array(k, float) for k in (corner, u, w)); us = np.linspace(0, 1, nu + 1) if us is None else np.asarray(us); ws = np.linspace(0, 1, nw + 1) if ws is None else np.asarray(ws); a, b = np.meshgrid(us, ws); a, b = a.ravel(), b.ravel(); v = corner + a[:, None] * u + b[:, None] * w; f = grid_faces(len(ws), len(us)); n = np.cross(u, w); n /= length(n)
    if out is not None and n @ np.array(out) < 0: f, n = f[:, ::-1], -n
    p = Part(v, f, mat); p.n = np.tile(n, (len(v), 1)).astype(np.float32); p.uv = (np.stack([a * length(u), b * length(w)], 1)[f].reshape(-1, 2) / metres) + CHANCE.random(2) * 5; return p


def spun(profile, sides, mat, metres, sharp=32):
    """Turned on a lathe round Z, outline from the bottom up: hard edges stay hard."""
    pr = np.array(profile, float); d = np.diff(pr, axis=0); long = length(d); keep = long > 1e-7; pr = np.r_[pr[:1], pr[1:][keep]]; d, long = d[keep], long[keep]; m = np.stack([d[:, 1], -d[:, 0]], 1) / long[:, None]; run = np.r_[0, np.cumsum(long)]; g = np.arange(sides + 1) / sides * 2 * math.pi; R = max(pr[:, 0].max(), .01); round_ = max(1, round(2 * math.pi * R / metres * 2) / 2); V, N, U, F, at = [], [], [], [], 0; ang = np.degrees(np.arccos(np.clip((m[:-1] * m[1:]).sum(1), -1, 1)))
    for i in range(len(d)):
        for e in (0, 1):
            k = m[i].copy(); j = i - 1 if e == 0 else i + 1
            if 0 <= j < len(d) and ang[min(i, j)] < sharp: k = k + m[j]; k /= length(k)
            V.append(np.stack([pr[i + e, 0] * np.cos(g), pr[i + e, 0] * np.sin(g), np.full(sides + 1, pr[i + e, 1])], 1)); N.append(np.stack([k[0] * np.cos(g), k[0] * np.sin(g), np.full(sides + 1, k[1])], 1)); U.append(np.stack([g / (2 * math.pi) * round_, np.full(sides + 1, run[i + e] / metres)], 1))
        q = grid_faces(2, sides + 1) + at; q = q if m[i] @ (1, 0) != 0 or True else q; F.append(q); at += 2 * (sides + 1)
    V, N, U, F = np.concatenate(V), np.concatenate(N), np.concatenate(U), np.concatenate(F); c = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 0]]); c2 = np.cross(V[F[:, 2]] - V[F[:, 1]], V[F[:, 3]] - V[F[:, 1]]); wrong = ((c + c2) * N[F].mean(1)).sum(1) < 0; F[wrong] = F[wrong][:, ::-1]; faces, uv = [], []; U = U + CHANCE.random(2) * 5
    for q in F:          # triangles where it comes to a point
        k = [i for j, i in enumerate(q) if length(V[i] - V[q[j - 1]]) > 1e-7]
        if len(k) > 2: faces.append([int(i) for i in k]); uv.append(U[k])
    p = Part(V, faces, mat); p.n = N.astype(np.float32); p.uv = np.concatenate(uv); return p


def bends(points, radius, steps=5):
    """A line of straight runs with round elbows."""
    pts = [np.array(p, float) for p in points]; out = [pts[0]]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        if length(np.cross(b - a, c - b)) < 1e-6 * length(b - a) * length(c - b) + 1e-9: continue
        u, w = (a - b) / length(a - b), (c - b) / length(c - b); half = math.acos(np.clip(u @ w, -1, 1)) / 2; t = min(radius / math.tan(half), length(a - b) * .49, length(c - b) * .49); r_ = t * math.tan(half); mid = (u + w) / length(u + w) * (r_ / math.sin(half)) + b; p0, p1 = b + u * t, b + w * t; e0, e1 = p0 - mid, p1 - mid; total = math.pi - 2 * half
        for k in range(steps + 1): s = k / steps; out.append(mid + (math.sin((1 - s) * total) * e0 + math.sin(s * total) * e1) / math.sin(total))
    return np.array(out + [pts[-1]])


def pipe(line, radius, mat, metres, sides=14, sag=0.):
    """Round, without ends; long straight runs are cut so that shade can change along them."""
    line = np.asarray(line, float); full = [line[0]]
    for a, b in zip(line, line[1:]): k = max(1, int(length(b - a) / .75)); full += [a + (b - a) * (i + 1) / k for i in range(k)]
    path = np.array(full); t, a, b = frames(path); n = len(path); g = np.arange(sides + 1) / sides * 2 * math.pi; ring = np.cos(g)[None, :, None] * a[:, None] + np.sin(g)[None, :, None] * b[:, None]; run = np.r_[0, np.cumsum(length(np.diff(path, axis=0)))]; around = max(.5, round(2 * math.pi * radius / metres * 2) / 2); uv = np.stack([np.repeat(run / metres, sides + 1), np.tile(g / (2 * math.pi) * around, n)], 1) + CHANCE.random(2) * 5; f = grid_faces(n, sides + 1); p = Part((path[:, None] + radius * ring).reshape(-1, 3), f, mat); p.n = ring.reshape(-1, 3).astype(np.float32); v = p.v; q = f[0]
    if np.cross(v[q[1]] - v[q[0]], v[q[2]] - v[q[0]]) @ p.n[q[0]] < 0: f = f[:, ::-1]; p.f = f.tolist()
    p.uv = uv[f].reshape(-1, 2); return p


def towards(way):
    """Turns what stands along Z so that it points this way."""
    w = np.array(way, float); w /= length(w); u = np.cross((0, 0, 1.), w) if abs(w[2]) < .9 else np.cross((0, 1., 0), w); u /= length(u); return np.stack([u, np.cross(w, u), w], 1)


def bolt(size, mat): return spun([(size * 1.35, 0), (size * 1.35, size * .22), (size, size * .24), (size, size * .95), (size * .8, size * 1.1), (0, size * 1.1)], 6, mat, .3)


def flange(at, way, radius, mat, metres, bolts=8, thick=.022, sides=20, out=1.42):
    """Two rings held together by bolts."""
    R = radius * out + .012; T = towards(way); b = max(.006, radius * .085); parts = [placed(spun([(radius, -thick - .02), (radius + .010, -thick - .004), (radius + .012, -thick), (R - .004, -thick), (R, -thick + .004), (R, -.002), (R - .006, 0), (R, .002), (R, thick - .004), (R - .004, thick), (radius + .012, thick), (radius + .010, thick + .004), (radius, thick + .02)], sides, mat, metres), at, T)]; one = bolt(b, mat)
    for i in range(bolts):
        g = (i + .5) / bolts * 2 * math.pi; c = np.array([math.cos(g), math.sin(g), 0]) * (radius + R + .006) / 2
        for s in (-1, 1): k = again(one); parts.append(placed(placed(k, c + np.array([0, 0, s * thick]), None if s > 0 else turned(x=180)), at, T))
    return parts


def net_of_bars(x0, x1, y0, y1, mat, metres, gap=.034, deep=.032, thick=.0055, rods=.10):
    """A grating: bars on edge, twisted rods across them, a frame round it."""
    V, N, U, F = [], [], [], []
    def strip(a, b, c, d, n, u): k = len(V); V.extend([a, b, c, d]); N.extend([n] * 4); U.extend(u); F.append([k, k + 1, k + 2, k + 3])
    for y in np.arange(y0 + gap, y1 - gap * .5, gap):
        j = CHANCE.random() * 5; a, b = y - thick / 2, y + thick / 2; L = (x1 - x0) / metres; w = thick / metres; h = deep / metres
        strip((x0, a, 0), (x1, a, 0), (x1, b, 0), (x0, b, 0), (0, 0, 1), [(j, j), (j + L, j), (j + L, j + w), (j, j + w)])
        strip((x0, a, -deep), (x1, a, -deep), (x1, a, 0), (x0, a, 0), (0, -1, 0), [(j, j), (j + L, j), (j + L, j + h), (j, j + h)]); strip((x1, b, -deep), (x0, b, -deep), (x0, b, 0), (x1, b, 0), (0, 1, 0), [(j, j), (j + L, j), (j + L, j + h), (j, j + h)])
    for x in np.arange(x0 + rods / 2, x1, rods): j = CHANCE.random() * 5; L = (y1 - y0) / metres; strip((x - .003, y0, -.002), (x + .003, y0, -.002), (x + .003, y1, -.002), (x - .003, y1, -.002), (0, 0, 1), [(j, j), (j + .006, j), (j + .006, j + L), (j, j + L)])
    p = Part(np.array(V), F, mat, uv=np.array(U)); p.uv = np.array(U); p.n = np.array(N, np.float32); edge = [plate(((x0 + x1) / 2, y, -.016), (x1 - x0, .008, .040), mat, metres, .002) for y in (y0 + .005, y1 - .005)] + [plate((x, (y0 + y1) / 2, -.016), (.008, y1 - y0, .040), mat, metres, .002) for x in (x0 + .005, x1 - .005)]; return [p] + edge
